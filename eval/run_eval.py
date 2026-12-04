"""
RoadSOS evaluation harness.

Runs against the real local stack (Postgres, MongoDB, OpenAI, MCP servers) and
writes every measured number to eval/results.json. Nothing is hardcoded.

    python eval/run_eval.py                 # everything
    python eval/run_eval.py --only sms ranking
    python eval/run_eval.py --runs 1 --limit 5
"""
import argparse
import asyncio
import importlib.util
import json
import math
import os
import random
import statistics
import sys
import time
from datetime import datetime, timezone
from types import SimpleNamespace

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
# MCP servers are spawned as `python3 ...`; make that resolve to this interpreter's env (venv).
os.environ["PATH"] = os.path.dirname(sys.executable) + os.pathsep + os.environ.get("PATH", "")

from dotenv import load_dotenv
load_dotenv(os.path.join(ROOT, ".env"))

from bson import ObjectId
import roadsos_agents.ea_agent as ea_agent
from roadsos_agents.dispatch_agent import CATEGORY_TO_SERVICES
from db.mongo import get_report, reports
from db.postgres import get_conn
from utils.country import detect_country
from api.sms_inbound import parse_sms

SCENARIOS_PATH = os.path.join(ROOT, "eval", "scenarios.json")
RESULTS_PATH = os.path.join(ROOT, "eval", "results.json")

CREATED_REPORTS: list[str] = []


def _load_emergency_db_server():
    """Import mcp_servers/emergency_db/server.py to call tool_query_services directly."""
    path = os.path.join(ROOT, "mcp_servers", "emergency_db", "server.py")
    spec = importlib.util.spec_from_file_location("emergency_db_server", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── helpers ──────────────────────────────────────────────────────────

def pct(values, q):
    """Linear-interpolated percentile (q in 0..100)."""
    if not values:
        return None
    v = sorted(values)
    if len(v) == 1:
        return v[0]
    k = (len(v) - 1) * q / 100
    lo, hi = math.floor(k), math.ceil(k)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def lat_stats(values):
    return {"n": len(values), "p50": pct(values, 50), "p95": pct(values, 95),
            "max": max(values) if values else None}


def haversine_km(lat1, lng1, lat2, lng2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def service_types_from_assessment(assessment: dict) -> list[str]:
    """Same category->service selection as roadsos_agents/dispatch_agent.py run()."""
    cats = list(CATEGORY_TO_SERVICES.get(assessment["category"], ["AMBULANCE"]))
    if assessment.get("escalation_police") and "POLICE" not in cats:
        cats.append("POLICE")
    if assessment.get("needs_towing"):
        cats.append("TOWING")
    return sorted(set(cats))


def with_country(location: dict) -> dict:
    return {**location, "country": detect_country(location["lat"], location["lng"])}


class _ForcedFailureCompletions:
    async def create(self, *args, **kwargs):
        raise RuntimeError("forced OpenAI failure (eval monkeypatch)")


FAILING_CLIENT = SimpleNamespace(chat=SimpleNamespace(completions=_ForcedFailureCompletions()))


# ── 1. routing + EA latency ──────────────────────────────────────────

async def eval_routing(scenarios, bystander, runs):
    per_scenario, ea_times = [], []
    for sc in scenarios:
        expected = sorted(sc["expected_service_types"])
        run_results = []
        for i in range(runs):
            t0 = time.perf_counter()
            report_id = await ea_agent.run(sc["answers"], bystander, with_country(sc["location"]))
            ea_s = time.perf_counter() - t0
            CREATED_REPORTS.append(report_id)
            ea_times.append(ea_s)
            a = (await get_report(report_id))["assessment"]
            got = service_types_from_assessment(a)
            run_results.append({
                "run": i + 1, "ea_seconds": round(ea_s, 3), "service_types": got,
                "category": a["category"], "severity_score": a["severity_score"],
                "victim_count": a["victim_count"], "escalation_police": a["escalation_police"],
                "needs_towing": a["needs_towing"], "source": a.get("source"),
                "exact_match": got == expected,
            })
            print(f"  [routing] {sc['id']} run {i+1}: {got} (expected {expected}) "
                  f"{'OK' if got == expected else 'MISS'} ea={ea_s:.2f}s src={a.get('source')}")
        per_scenario.append({
            "id": sc["id"], "group": sc["group"], "ambiguous": sc["ambiguous"],
            "expected": expected, "runs": run_results,
            "all_runs_agree": len({tuple(r["service_types"]) for r in run_results}) == 1,
        })

    all_runs = [r for s in per_scenario for r in s["runs"]]
    amb = [r for s in per_scenario if s["ambiguous"] for r in s["runs"]]
    non_amb = [r for s in per_scenario if not s["ambiguous"] for r in s["runs"]]
    acc = lambda rs: (sum(r["exact_match"] for r in rs) / len(rs)) if rs else None
    by_group = {}
    for s in per_scenario:
        by_group.setdefault(s["group"], []).extend(s["runs"])
    summary = {
        "runs_per_scenario": runs,
        "exact_match_accuracy": acc(all_runs),
        "exact_match_accuracy_non_ambiguous": acc(non_amb),
        "exact_match_accuracy_ambiguous": acc(amb),
        "accuracy_by_group": {g: acc(rs) for g, rs in by_group.items()},
        "run_to_run_consistency": sum(s["all_runs_agree"] for s in per_scenario) / len(per_scenario),
        "llm_fallbacks_observed": sum(1 for r in all_runs if r["source"] == "fallback"),
    }
    return {"summary": summary, "scenarios": per_scenario}, ea_times


# ── 2. ranking correctness ───────────────────────────────────────────

async def eval_ranking(n_points, seed):
    server = _load_emergency_db_server()
    conn = await get_conn()
    rows = [dict(r) for r in await conn.fetch(
        "SELECT id, name, category, country, lat, lng, is_available, current_load, capacity, response_time FROM services")]
    await conn.close()

    # sample only categories that exist in the table (e.g. HOSPITAL has no seeded rows)
    categories = sorted({r["category"] for r in rows})
    rng = random.Random(seed)
    centers = sorted({(round(r["lat"], 1), round(r["lng"], 1)) for r in rows})
    points, matched, matched_tol, correct_country, empty = [], 0, 0, 0, 0
    for _ in range(n_points):
        clat, clng = rng.choice(centers)
        lat = round(clat + rng.uniform(-0.15, 0.15), 6)
        lng = round(clng + rng.uniform(-0.15, 0.15), 6)
        category = rng.choice(categories)
        country = detect_country(lat, lng)

        top_db = await server.tool_query_services(category, lat, lng, country)

        candidates = [r for r in rows if r["category"] == category and (country is None or r["country"] == country)]

        def key(r):
            avail = 0 if (r["is_available"] and r["current_load"] < r["capacity"]) else (1 if r["is_available"] else 2)
            return (avail, haversine_km(lat, lng, r["lat"], r["lng"]), r["response_time"])
        brute = min(candidates, key=key) if candidates else None

        rec = {"lat": lat, "lng": lng, "category": category, "point_country": country,
               "db_top": None, "brute_top": None, "id_match": False, "match_within_1m": False,
               "db_top_country_correct": None}
        if brute:
            rec["brute_top"] = {"id": str(brute["id"]), "name": brute["name"], "country": brute["country"],
                                "distance_km": round(key(brute)[1], 4)}
        if top_db:
            t = top_db[0]
            rec["db_top"] = {"id": str(t["id"]), "name": t["name"], "country": t["country"],
                             "distance_km": round(float(t["distance_km"]), 4)}
            rec["db_top_country_correct"] = (t["country"] == country)
            correct_country += rec["db_top_country_correct"]
        if not top_db and not brute:
            rec["id_match"] = rec["match_within_1m"] = True  # both agree: nothing in this country/category
            empty += 1
        elif top_db and brute:
            rec["id_match"] = rec["db_top"]["id"] == rec["brute_top"]["id"]
            rec["match_within_1m"] = rec["id_match"] or abs(rec["db_top"]["distance_km"] - rec["brute_top"]["distance_km"]) < 0.001
        matched += rec["id_match"]
        matched_tol += rec["match_within_1m"]
        points.append(rec)

    with_results = sum(1 for p in points if p["db_top"])
    summary = {
        "points": n_points, "seed": seed, "categories_sampled": categories,
        "top1_id_match_pct": 100 * matched / n_points,
        "top1_match_within_1m_pct": 100 * matched_tol / n_points,
        "points_with_no_service_in_country_category": empty,
        "points_with_results": with_results,
        "correct_country_pct_of_results": (100 * correct_country / with_results) if with_results else None,
        "points_outside_known_countries": sum(1 for p in points if p["point_country"] is None),
    }
    return {"summary": summary, "points": points}


# ── 3/4. full submit pipeline (latency + fallback) ───────────────────

async def _service_categories(ids):
    if not ids:
        return {}
    conn = await get_conn()
    rows = await conn.fetch("SELECT id, category FROM services WHERE id = ANY($1::uuid[])", ids)
    await conn.close()
    return {str(r["id"]): r["category"] for r in rows}


async def submit_and_watch(sc, bystander, first_timeout=90, settle=4.0):
    """POST-equivalent of /api/report (calls the real handler), then watch Mongo for
    the first dispatch.services_notified push. Stops the pipeline before it waits
    for human acceptance."""
    from tracer.api import submit_report, ReportRequest

    before = asyncio.all_tasks()
    t0 = time.perf_counter()
    resp = await submit_report(ReportRequest(bystander=bystander, location=dict(sc["location"]), answers=sc["answers"]))
    report_id = resp["report_id"]
    CREATED_REPORTS.append(report_id)
    pipeline_tasks = asyncio.all_tasks() - before - {asyncio.current_task()}

    first_s, notified, last_change = None, [], None
    try:
        while True:
            doc = await reports.find_one({"_id": ObjectId(report_id)}, {"dispatch.services_notified": 1})
            cur = (doc or {}).get("dispatch", {}).get("services_notified", [])
            now = time.perf_counter()
            if cur and first_s is None:
                first_s = now - t0
            if len(cur) != len(notified):
                notified, last_change = list(cur), now
            if first_s is None and now - t0 > first_timeout:
                break
            # all categories are notified in parallel; stop once the list is stable
            if first_s is not None and now - last_change > settle:
                break
            if all(t.done() for t in pipeline_tasks) and first_s is None:
                break
            await asyncio.sleep(0.05)
    finally:
        for t in pipeline_tasks:
            t.cancel()
        await asyncio.gather(*pipeline_tasks, return_exceptions=True)

    cat_by_id = await _service_categories(notified)
    dispatched = sorted({cat_by_id[i] for i in notified if i in cat_by_id})
    a = (await get_report(report_id) or {}).get("assessment", {})
    return {
        "report_id": report_id,
        "submit_to_first_notified_s": round(first_s, 3) if first_s is not None else None,
        "dispatched_service_types": dispatched,
        "expected": sorted(sc["expected_service_types"]),
        "dispatched_correct": dispatched == sorted(sc["expected_service_types"]),
        "assessment_source": a.get("source"),
        "assessment_category": a.get("category"),
        "assessment_severity": a.get("severity_score"),
    }


async def eval_latency(scenarios, bystander):
    out = []
    for sc in scenarios:
        r = await submit_and_watch(sc, bystander)
        r["id"] = sc["id"]
        print(f"  [latency] {sc['id']}: first notify {r['submit_to_first_notified_s']}s dispatched={r['dispatched_service_types']}")
        out.append(r)
    times = [r["submit_to_first_notified_s"] for r in out if r["submit_to_first_notified_s"] is not None]
    return {"summary": {"submit_to_first_services_notified_s": lat_stats(times),
                        "runs_without_any_notification": sum(1 for r in out if r["submit_to_first_notified_s"] is None),
                        "pipeline_dispatched_correct_types_pct": 100 * sum(r["dispatched_correct"] for r in out) / len(out)},
            "scenarios": out}


async def eval_fallback(scenarios, bystander):
    real_client = ea_agent.client
    ea_agent.client = FAILING_CLIENT  # only the EA's OpenAI call is forced to fail
    out = []
    try:
        for sc in scenarios:
            r = await submit_and_watch(sc, bystander)
            r["id"] = sc["id"]
            print(f"  [fallback] {sc['id']}: src={r['assessment_source']} dispatched={r['dispatched_service_types']} "
                  f"expected={r['expected']} {'OK' if r['dispatched_correct'] else 'MISS'}")
            out.append(r)
    finally:
        ea_agent.client = real_client
    n = len(out)
    return {"summary": {
        "scenarios": n,
        "fallback_used_pct": 100 * sum(r["assessment_source"] == "fallback" for r in out) / n,
        "dispatched_anything_pct": 100 * sum(bool(r["dispatched_service_types"]) for r in out) / n,
        "dispatched_correct_types_pct": 100 * sum(r["dispatched_correct"] for r in out) / n,
        "submit_to_first_services_notified_s": lat_stats([r["submit_to_first_notified_s"] for r in out if r["submit_to_first_notified_s"] is not None]),
    }, "scenarios": out}


# ── 5. offline SMS ───────────────────────────────────────────────────

def _clean(v):
    """Mirror of clean() in offline.html: '|' is the field separator."""
    return v.replace("|", "/")


def build_offline_sms(sc, bystander, sanitize=True):
    """Mirror of sendReport() in frontend/public/offline.html.
    sanitize=False reproduces an older client that did not strip '|'."""
    c = _clean if sanitize else (lambda v: v)
    a, loc = sc["answers"], sc["location"]
    lat, lng = f"{loc['lat']:.4f}", f"{loc['lng']:.4f}"   # JS toFixed(4)
    coords = f"{lat},{lng}" if lat and lng else "0,0"
    return "|".join([
        "ROADSOS",
        a.get("category") or "TRAUMA",
        c(loc.get("address", "").strip()) or "Unknown",
        coords,
        a.get("victims") or "1",
        a.get("conscious") or "unknown",
        a.get("bleeding") or "unknown",
        c(bystander["name"]),
        c(bystander["phone"]),
    ]), lat, lng


def eval_sms(scenarios, bystander):
    out = []
    for sc in scenarios:
        out.append(_check_sms(sc, bystander, sanitize=True))
    # parser robustness: what an older client (no '|' stripping) sends for '|' addresses
    legacy = [_check_sms(sc, bystander, sanitize=False) for sc in scenarios if "|" in sc["location"]["address"]]
    return _sms_summary(out, legacy)


def _check_sms(sc, bystander, sanitize):
    msg, lat, lng = build_offline_sms(sc, bystander, sanitize)
    parsed = parse_sms(msg)
    a, loc = sc["answers"], sc["location"]
    expected = {
        # '|' in user input always ends up as '/' (client-side clean or server-side rejoin)
        "category": (a.get("category") or "TRAUMA").upper(), "address": _clean(loc["address"]),
        "lat": float(lat), "lng": float(lng), "victims": a.get("victims") or "1",
        "conscious": a.get("conscious") or "unknown", "bleeding": a.get("bleeding") or "unknown",
        "name": bystander["name"], "phone": bystander["phone"],
        "country": sc["expected_country"],
    }
    got = None
    if parsed:
        got = {
            "category": parsed["answers"]["category"], "address": parsed["location"]["address"],
            "lat": parsed["location"]["lat"], "lng": parsed["location"]["lng"],
            "victims": parsed["answers"]["victims"], "conscious": parsed["answers"]["conscious"],
            "bleeding": parsed["answers"]["bleeding"], "name": parsed["bystander"]["name"],
            "phone": parsed["bystander"]["phone"], "country": parsed["location"]["country"],
        }
    mismatched = [k for k in expected if got is None or got[k] != expected[k]]
    return {"id": sc["id"], "sms": msg, "length": len(msg), "parsed_ok": not mismatched,
            "mismatched_fields": mismatched, "parsed": got,
            "address_contains_pipe": "|" in loc["address"], "client_sanitized": sanitize}


def _sms_summary(out, legacy):
    lengths = [r["length"] for r in out]
    pipe_cases = [{"id": r["id"], "sms": r["sms"], "parsed_ok": r["parsed_ok"],
                   "mismatched_fields": r["mismatched_fields"], "parsed": r["parsed"]}
                  for r in out if r["address_contains_pipe"]]
    return {"summary": {
        "messages": len(out), "length_min": min(lengths), "length_median": statistics.median(lengths),
        "length_max": max(lengths), "over_160_chars": sum(1 for l in lengths if l > 160),
        "parsed_correctly_pct": 100 * sum(r["parsed_ok"] for r in out) / len(out),
        "pipe_in_address_cases": pipe_cases,
        "legacy_unsanitized_pipe_cases": legacy,
    }, "scenarios": out}


# ── main ─────────────────────────────────────────────────────────────

def fmt(v, suffix=""):
    if v is None:
        return "n/a"
    if isinstance(v, float):
        return f"{v:.2f}{suffix}"
    return f"{v}{suffix}"


def _p(v):
    return None if v is None else 100 * v


def print_summary(results):
    rows = []
    s = results.get("routing", {}).get("summary")
    if s:
        rows += [("Routing exact-match (all)", fmt(_p(s["exact_match_accuracy"]), "%")),
                 ("Routing exact-match (non-ambiguous)", fmt(_p(s["exact_match_accuracy_non_ambiguous"]), "%")),
                 ("Routing exact-match (ambiguous)", fmt(_p(s["exact_match_accuracy_ambiguous"]), "%")),
                 (f"Run-to-run consistency ({s['runs_per_scenario']} runs)", fmt(_p(s["run_to_run_consistency"]), "%")),
                 ("LLM fallbacks during routing", fmt(s["llm_fallbacks_observed"]))]
        rows += [(f"  accuracy {g}", fmt(_p(v), "%")) for g, v in s["accuracy_by_group"].items()]
    s = results.get("ranking", {}).get("summary")
    if s:
        rows += [("Ranking top-1 id match", fmt(s["top1_id_match_pct"], "%")),
                 ("Ranking top-1 match (≤1 m tie tolerance)", fmt(s["top1_match_within_1m_pct"], "%")),
                 ("Ranking results in correct country", fmt(s["correct_country_pct_of_results"], "%")),
                 ("Ranking points with no service (cat+country)", fmt(s["points_with_no_service_in_country_category"]))]
    s = results.get("latency", {})
    if s.get("ea_step_s"):
        e = s["ea_step_s"]
        rows.append(("EA step p50 / p95 / max", f"{fmt(e['p50'],'s')} / {fmt(e['p95'],'s')} / {fmt(e['max'],'s')}"))
    if s.get("summary"):
        e = s["summary"]["submit_to_first_services_notified_s"]
        rows.append(("Submit→first notify p50 / p95 / max", f"{fmt(e['p50'],'s')} / {fmt(e['p95'],'s')} / {fmt(e['max'],'s')}"))
        rows.append(("Full pipeline dispatched correct types", fmt(s["summary"]["pipeline_dispatched_correct_types_pct"], "%")))
    s = results.get("fallback", {}).get("summary")
    if s:
        rows += [("Fallback: source=fallback", fmt(s["fallback_used_pct"], "%")),
                 ("Fallback: dispatched anything", fmt(s["dispatched_anything_pct"], "%")),
                 ("Fallback: dispatched correct types", fmt(s["dispatched_correct_types_pct"], "%"))]
    s = results.get("sms", {}).get("summary")
    if s:
        rows += [("SMS length min / median / max", f"{s['length_min']} / {s['length_median']} / {s['length_max']}"),
                 ("SMS parsed correctly", fmt(s["parsed_correctly_pct"], "%"))]
        for c in s["pipe_in_address_cases"]:
            rows.append((f"  '|' in address ({c['id']}), current client",
                         "parsed OK" if c["parsed_ok"] else f"BROKEN: {', '.join(c['mismatched_fields'])}"))
        for c in s["legacy_unsanitized_pipe_cases"]:
            rows.append((f"  '|' in address ({c['id']}), raw '|' sent",
                         "parsed OK" if c["parsed_ok"] else f"BROKEN: {', '.join(c['mismatched_fields'])}"))
    w = max(len(r[0]) for r in rows) if rows else 0
    print("\n" + "=" * (w + 30))
    print("RoadSOS eval summary")
    print("=" * (w + 30))
    for k, v in rows:
        print(f"{k:<{w}}  {v}")
    print("=" * (w + 30))


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", choices=["routing", "ranking", "latency", "fallback", "sms"],
                    help="run only these sections (default: all)")
    ap.add_argument("--runs", type=int, default=3, help="EA runs per scenario for routing")
    ap.add_argument("--limit", type=int, default=None, help="use only the first N scenarios")
    ap.add_argument("--points", type=int, default=100, help="random points for ranking check")
    ap.add_argument("--fallback-n", type=int, default=10)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--keep-reports", action="store_true", help="don't delete Mongo reports created by the eval")
    args = ap.parse_args()
    sections = set(args.only or ["routing", "ranking", "latency", "fallback", "sms"])

    data = json.load(open(SCENARIOS_PATH))
    bystander, scenarios = data["bystander"], data["scenarios"][: args.limit]
    results = {"generated_at": datetime.now(timezone.utc).isoformat(), "args": vars(args),
               "n_scenarios": len(scenarios)}

    # sanity: scenario coordinates land in their labelled country
    results["scenario_country_check"] = {
        sc["id"]: detect_country(sc["location"]["lat"], sc["location"]["lng"]) == sc["expected_country"]
        for sc in scenarios}

    try:
        if "sms" in sections:
            print("\n== SMS ==")
            results["sms"] = eval_sms(scenarios, bystander)
        if "ranking" in sections:
            print("\n== Ranking ==")
            results["ranking"] = await eval_ranking(args.points, args.seed)
        if "routing" in sections:
            print("\n== Routing (real EA, OpenAI) ==")
            results["routing"], ea_times = await eval_routing(scenarios, bystander, args.runs)
            results.setdefault("latency", {})["ea_step_s"] = lat_stats(ea_times)
        if "latency" in sections:
            print("\n== Latency (submit -> first services_notified) ==")
            lat = await eval_latency(scenarios, bystander)
            results.setdefault("latency", {}).update(lat)
        if "fallback" in sections:
            print("\n== Fallback (EA OpenAI call forced to fail) ==")
            step = max(1, len(scenarios) // args.fallback_n)
            subset = scenarios[::step][: args.fallback_n]
            results["fallback"] = await eval_fallback(subset, bystander)
    finally:
        if CREATED_REPORTS and not args.keep_reports:
            res = await reports.delete_many({"_id": {"$in": [ObjectId(i) for i in CREATED_REPORTS]}})
            results["cleanup"] = {"reports_created": len(CREATED_REPORTS), "reports_deleted": res.deleted_count}
        with open(RESULTS_PATH, "w") as f:
            json.dump(results, f, indent=2, default=str)
        print(f"\nWrote {RESULTS_PATH}")

    print_summary(results)


if __name__ == "__main__":
    asyncio.run(main())
