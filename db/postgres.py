# db/postgres.py (MODIFIED - users table added)
import asyncpg
import os
from dotenv import load_dotenv
import math

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

PG_URL = os.getenv("PG_URL", "postgresql://postgres:postgres@localhost/roadsos")

async def get_conn():
    return await asyncpg.connect(PG_URL)


# ═══════════════════════════════════════════════════════════════════
# NEW: USERS TABLE FOR AUTHENTICATION
# ═══════════════════════════════════════════════════════════════════

async def create_users_table():
    """Create users table - phone is unique identity, no password"""
    conn = await get_conn()
    
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            full_name VARCHAR(255) NOT NULL,
            phone VARCHAR(20) UNIQUE NOT NULL,
            is_verified BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    
    await conn.execute("CREATE INDEX IF NOT EXISTS idx_users_phone ON users(phone)")
    
    print("✅ Users table created")
    await conn.close()


# ═══════════════════════════════════════════════════════════════════
# EXISTING SERVICES TABLE (UNCHANGED)
# ═══════════════════════════════════════════════════════════════════

async def create_services_table():
    """Create services table with proper constraints and indexes"""
    conn = await get_conn()
    
    # Drop existing table (for development only!)
    await conn.execute("DROP TABLE IF EXISTS services CASCADE")
    
    # Create services table
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS services (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(255) NOT NULL,
            category VARCHAR(50) NOT NULL CHECK (category IN ('AMBULANCE', 'FIRE', 'POLICE', 'HOSPITAL')),
            lat FLOAT NOT NULL CHECK (lat BETWEEN -90 AND 90),
            lng FLOAT NOT NULL CHECK (lng BETWEEN -180 AND 180),
            phone VARCHAR(20) NOT NULL,
            whatsapp VARCHAR(20),
            email VARCHAR(255),
            is_available BOOLEAN DEFAULT TRUE,
            response_time INT CHECK (response_time > 0),  -- Average response time in minutes
            capacity INT DEFAULT 1,  -- How many simultaneous incidents they can handle
            current_load INT DEFAULT 0,  -- Current active incidents
            rating FLOAT CHECK (rating >= 0 AND rating <= 5),
            total_responses INT DEFAULT 0,
            successful_responses INT DEFAULT 0,
            created_at TIMESTAMP DEFAULT NOW(),
            updated_at TIMESTAMP DEFAULT NOW()
        )
    """)
    
    # Create indexes for performance
    await conn.execute("CREATE INDEX idx_services_category ON services(category)")
    await conn.execute("CREATE INDEX idx_services_available ON services(is_available)")
    await conn.execute("CREATE INDEX idx_services_location ON services(lat, lng)")
    
    print("✅ Services table created with indexes")
    await conn.close()


async def create_dispatch_log_table():
    """Track all dispatch attempts for analytics"""
    conn = await get_conn()
    
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS dispatch_log (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            report_id VARCHAR(24) NOT NULL,  -- MongoDB ObjectId as string
            service_id UUID NOT NULL REFERENCES services(id),
            notified_at TIMESTAMP DEFAULT NOW(),
            response VARCHAR(20),  -- 'accepted', 'declined', 'timed_out', 'pending'
            response_time_seconds INT,  -- How long until they responded
            accepted_at TIMESTAMP,
            declined_at TIMESTAMP,
            timeout_at TIMESTAMP,
            notes TEXT
        )
    """)
    
    await conn.execute("CREATE INDEX IF NOT EXISTS idx_services_category ON services(category)")
    await conn.execute("CREATE INDEX IF NOT EXISTS idx_services_available ON services(is_available)")
    await conn.execute("CREATE INDEX IF NOT EXISTS idx_services_location ON services(lat, lng)")
    
    print("✅ Dispatch log table created")
    await conn.close()


async def create_service_performance_view():
    """Create view for service analytics"""
    conn = await get_conn()
    
    await conn.execute("""
        CREATE OR REPLACE VIEW service_performance AS
        SELECT 
            s.id,
            s.name,
            s.category,
            s.rating,
            s.total_responses,
            s.successful_responses,
            ROUND(100.0 * s.successful_responses / NULLIF(s.total_responses, 0), 2) as success_rate,
            COUNT(dl.id) as total_dispatches,
            SUM(CASE WHEN dl.response = 'accepted' THEN 1 ELSE 0 END) as accepted_count,
            SUM(CASE WHEN dl.response = 'declined' THEN 1 ELSE 0 END) as declined_count,
            SUM(CASE WHEN dl.response = 'timed_out' THEN 1 ELSE 0 END) as timeout_count,
            AVG(dl.response_time_seconds) as avg_response_time_seconds
        FROM services s
        LEFT JOIN dispatch_log dl ON s.id = dl.service_id
        GROUP BY s.id, s.name, s.category, s.rating, s.total_responses, s.successful_responses
    """)
    
    print("✅ Service performance view created")
    await conn.close()


async def query_services(category: str, lat: float, lng: float, limit: int = 3) -> list[dict]:
    """
    Find nearest available services using Haversine formula
    Returns services sorted by: availability > distance > response_time
    """
    conn = await get_conn()
    rows = await conn.fetch("""
        SELECT *,
            -- Haversine distance calculation (in kilometers)
            (6371 * acos(
                cos(radians($2)) * cos(radians(lat)) *
                cos(radians(lng) - radians($3)) +
                sin(radians($2)) * sin(radians(lat))
            )) AS distance_km,
            -- Calculate score (lower is better)
            (CASE 
                WHEN is_available AND current_load < capacity THEN 0
                WHEN is_available AND current_load >= capacity THEN 1
                ELSE 2
            END) as availability_score
        FROM services
        WHERE category = $1
        ORDER BY
            availability_score ASC,
            distance_km ASC,
            response_time ASC
        LIMIT $4
    """, category, lat, lng, limit)
    await conn.close()
    return [dict(r) for r in rows]


async def log_dispatch_attempt(report_id: str, service_id: str) -> bool:
    """Log when a service is notified"""
    conn = await get_conn()
    await conn.execute("""
        INSERT INTO dispatch_log (report_id, service_id, response)
        VALUES ($1, $2, 'pending')
    """, report_id, service_id)
    await conn.close()
    return True


async def update_dispatch_response(report_id: str, service_id: str, response: str) -> bool:
    """Update dispatch log when service responds"""
    conn = await get_conn()
    
    if response == 'accepted':
        await conn.execute("""
            UPDATE dispatch_log 
            SET response = 'accepted', 
                accepted_at = NOW(),
                response_time_seconds = EXTRACT(EPOCH FROM (NOW() - notified_at))
            WHERE report_id = $1 AND service_id = $2
        """, report_id, service_id)
        
        # Increment service load
        await conn.execute("""
            UPDATE services SET current_load = current_load + 1 WHERE id = $1
        """, service_id)
        
    elif response == 'declined':
        await conn.execute("""
            UPDATE dispatch_log 
            SET response = 'declined', 
                declined_at = NOW(),
                response_time_seconds = EXTRACT(EPOCH FROM (NOW() - notified_at))
            WHERE report_id = $1 AND service_id = $2
        """, report_id, service_id)
        
    elif response == 'timed_out':
        await conn.execute("""
            UPDATE dispatch_log 
            SET response = 'timed_out', 
                timeout_at = NOW()
            WHERE report_id = $1 AND service_id = $2
        """, report_id, service_id)
    
    await conn.close()
    return True


async def get_service_stats(service_id: str) -> dict:
    """Get performance stats for a service"""
    conn = await get_conn()
    row = await conn.fetchrow("""
        SELECT * FROM service_performance WHERE id = $1
    """, service_id)
    await conn.close()
    return dict(row) if row else {}