"""
Idempotency test for /api/responder/accept and /decline.

Runs against the real local Mongo + Postgres through the real FastAPI router.
Creates a throwaway report, restores the touched services' current_load /
is_available afterwards, and deletes the report.

    python eval/test_responder_idempotency.py
"""
import asyncio
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
from dotenv import load_dotenv
load_dotenv(os.path.join(ROOT, ".env"))

import httpx
from bson import ObjectId
from fastapi import FastAPI

from api.responder_routes import router
from auth.utils import create_responder_token
from db.mongo import create_report, get_report, reports
from db.postgres import get_conn

app = FastAPI()
app.include_router(router)


async def service_state(service_id):
    conn = await get_conn()
    row = await conn.fetchrow("SELECT current_load, is_available FROM services WHERE id = $1::uuid", service_id)
    await conn.close()
    return row["current_load"], row["is_available"]


async def restore(service_id, load, available):
    conn = await get_conn()
    await conn.execute("UPDATE services SET current_load = $1, is_available = $2 WHERE id = $3::uuid",
                       load, available, service_id)
    await conn.close()


async def main():
    conn = await get_conn()
    rows = await conn.fetch("SELECT id FROM services WHERE category = 'AMBULANCE' ORDER BY name LIMIT 3")
    await conn.close()
    seq_id, conc_id, decl_id = (str(r["id"]) for r in rows)
    originals = {sid: await service_state(sid) for sid in (seq_id, conc_id, decl_id)}

    report_id = await create_report({
        "status": "ACTIVE",
        "bystander": {"name": "Idempotency Test", "phone": "+10000000000"},
        "location": {"lat": 0, "lng": 0, "address": "test", "country": None},
        "assessment": {"category": "TRAUMA", "severity_score": 5, "victim_count": 1},
        "report_summary": "idempotency test",
        "dispatch": {"locked": False, "services_notified": [], "services_accepted": [],
                     "services_declined": [], "services_timed_out": []},
    })

    def headers(sid):
        return {"Authorization": f"Bearer {create_responder_token(sid, report_id)}"}

    failures = []

    def check(name, cond, detail):
        print(f"  {'PASS' if cond else 'FAIL'}  {name}: {detail}")
        if not cond:
            failures.append(name)

    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            # 1. accept twice, sequentially, same token
            load0, _ = originals[seq_id]
            url = f"/api/responder/accept/{report_id}/{seq_id}"
            r1 = await c.post(url, headers=headers(seq_id))
            r2 = await c.post(url, headers=headers(seq_id))
            doc = await get_report(report_id)
            load1, _ = await service_state(seq_id)
            print("accept x2 (sequential)")
            check("first accept", r1.status_code == 200 and r1.json().get("message") == "Dispatch accepted",
                  f"{r1.status_code} {r1.json().get('message') or r1.json()}")
            check("second accept", r2.status_code == 200 and r2.json() == {"status": "already_accepted"},
                  f"{r2.status_code} {r2.json()}")
            check("services_accepted contains service once",
                  doc["dispatch"]["services_accepted"].count(seq_id) == 1,
                  f"count={doc['dispatch']['services_accepted'].count(seq_id)}")
            check("current_load increased by exactly 1", load1 - load0 == 1, f"{load0} -> {load1}")

            # 2. accept twice, concurrently (race)
            load0, _ = originals[conc_id]
            url = f"/api/responder/accept/{report_id}/{conc_id}"
            ra, rb = await asyncio.gather(c.post(url, headers=headers(conc_id)), c.post(url, headers=headers(conc_id)))
            doc = await get_report(report_id)
            load1, _ = await service_state(conc_id)
            print("accept x2 (concurrent)")
            check("one accepted, one already_accepted",
                  sorted([("message" in ra.json()), ("message" in rb.json())]) == [False, True],
                  f"{ra.json().get('message') or ra.json()} | {rb.json().get('message') or rb.json()}")
            check("services_accepted contains service once",
                  doc["dispatch"]["services_accepted"].count(conc_id) == 1,
                  f"count={doc['dispatch']['services_accepted'].count(conc_id)}")
            check("current_load increased by exactly 1", load1 - load0 == 1, f"{load0} -> {load1}")

            # 3. decline twice
            url = f"/api/responder/decline/{report_id}/{decl_id}"
            d1 = await c.post(url, headers=headers(decl_id))
            avail_after_first = (await service_state(decl_id))[1]
            # simulate the service coming back online between the two clicks
            await restore(decl_id, originals[decl_id][0], True)
            d2 = await c.post(url, headers=headers(decl_id))
            avail_after_second = (await service_state(decl_id))[1]
            doc = await get_report(report_id)
            print("decline x2")
            check("first decline marks unavailable", d1.status_code == 200 and avail_after_first is False,
                  f"{d1.status_code} is_available={avail_after_first}")
            check("second decline", d2.status_code == 200 and d2.json() == {"status": "already_declined"},
                  f"{d2.status_code} {d2.json()}")
            check("second decline does not flip is_available again", avail_after_second is True,
                  f"is_available={avail_after_second}")
            check("services_declined contains service once",
                  doc["dispatch"]["services_declined"].count(decl_id) == 1,
                  f"count={doc['dispatch']['services_declined'].count(decl_id)}")
    finally:
        for sid, (load, avail) in originals.items():
            await restore(sid, load, avail)
        await reports.delete_one({"_id": ObjectId(report_id)})

    print(f"\n{'ALL PASSED' if not failures else 'FAILED: ' + ', '.join(failures)}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    asyncio.run(main())
