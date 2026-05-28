# db/users.py
"""
User database functions for PostgreSQL
Phone is the identity — no password column
"""
import asyncpg
import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

PG_URL = os.getenv("PG_URL", "postgresql://postgres:postgres@localhost/roadsos")


async def get_conn():
    """Get PostgreSQL connection"""
    return await asyncpg.connect(PG_URL)


async def create_users_table():
    """
    Create users table
    Phone is unique identity, no password column
    """
    conn = await get_conn()
    
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            full_name VARCHAR(255) NOT NULL,
            phone VARCHAR(20) UNIQUE NOT NULL,
            is_verified BOOLEAN DEFAULT FALSE,
            is_admin BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    
    await conn.execute("CREATE INDEX IF NOT EXISTS idx_users_phone ON users(phone)")
    
    print("✅ Users table created")
    await conn.close()


async def create_user(full_name: str, phone: str) -> str:
    """
    Create new unverified user
    Returns user_id
    Raises exception if phone already exists
    """
    conn = await get_conn()
    
    row = await conn.fetchrow("""
        INSERT INTO users (full_name, phone, is_verified)
        VALUES ($1, $2, FALSE)
        RETURNING id
    """, full_name, phone)
    
    await conn.close()
    return str(row['id'])


async def get_user_by_phone(phone: str) -> Optional[dict]:
    """
    Get user by phone number
    Returns dict with id, full_name, phone, is_verified
    Returns None if not found
    """
    conn = await get_conn()
    
    row = await conn.fetchrow("""
        SELECT id, full_name, phone, is_verified, is_admin, created_at
        FROM users
        WHERE phone = $1
    """, phone)
    
    await conn.close()
    
    if not row:
        return None
    
    return {
        "id": str(row['id']),
        "full_name": row['full_name'],
        "phone": row['phone'],
        "is_verified": row['is_verified'],
        "is_admin": row['is_admin'],
        "created_at": row['created_at']
    }


async def set_verified(phone: str) -> bool:
    """
    Set is_verified = true for user
    Called after successful OTP verification
    Returns True if user was updated
    """
    conn = await get_conn()
    
    result = await conn.execute("""
        UPDATE users
        SET is_verified = TRUE
        WHERE phone = $1
    """, phone)
    
    await conn.close()
    
    # result is string like "UPDATE 1" if row was updated
    return "1" in result