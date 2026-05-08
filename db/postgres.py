import asyncpg
import os
import math
PG_URL = os.getenv("PG_URL", "postgresql://postgres:postgres@localhost/roadsos")

async def get_conn():
    return await asyncpg.connect(PG_URL)

async def create_services_table():
    conn = await get_conn()
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS services (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR NOT NULL,
            category VARCHAR NOT NULL,  -- AMBULANCE, FIRE, POLICE, HOSPITAL
            lat FLOAT NOT NULL,
            lng FLOAT NOT NULL,
            phone VARCHAR NOT NULL,
            whatsapp VARCHAR,
            is_available BOOLEAN DEFAULT TRUE,
            response_time INT  -- minutes
        )
    """)
    await conn.close()

async def query_services(category: str, lat: float, lng: float) -> list[dict]:
    conn = await get_conn()
    rows = await conn.fetch("""
        SELECT *,
            (6371 * acos(
                cos(radians($2)) * cos(radians(lat)) *
                cos(radians(lng) - radians($3)) +
                sin(radians($2)) * sin(radians(lat))
            )) AS distance_km
        FROM services
        WHERE category = $1
        ORDER BY
            (CASE WHEN is_available THEN 0 ELSE 1 END) ASC,
            distance_km ASC,
            response_time ASC
        LIMIT 3
    """, category, lat, lng)
    await conn.close()
    return [dict(r) for r in rows]