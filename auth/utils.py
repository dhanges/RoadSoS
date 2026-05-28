# auth/utils.py
"""
JWT utilities for RoadSoS authentication
- Bystander session tokens (24h expiry)
- Responder dispatch tokens (2h expiry, scoped to service + incident)
"""
import jwt
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

BYSTANDER_JWT_SECRET = os.getenv("BYSTANDER_JWT_SECRET")
RESPONDER_JWT_SECRET = os.getenv("RESPONDER_JWT_SECRET")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
BYSTANDER_JWT_EXPIRY_HOURS = int(os.getenv("BYSTANDER_JWT_EXPIRY_HOURS", "24"))
RESPONDER_JWT_EXPIRY_HOURS = int(os.getenv("RESPONDER_JWT_EXPIRY_HOURS", "2"))


def create_jwt(user_id: str, name: str, phone: str, is_admin: bool = False) -> str:
    """
    Create bystander session JWT
    Payload: user_id, name, phone, exp
    Signed with BYSTANDER_JWT_SECRET
    """
    if not BYSTANDER_JWT_SECRET:
        raise ValueError("BYSTANDER_JWT_SECRET not set in environment")
    
    payload = {
        "user_id": user_id,
        "name": name,
        "phone": phone,
        "is_admin": is_admin,
        "exp": datetime.now(timezone.utc) + timedelta(hours=BYSTANDER_JWT_EXPIRY_HOURS)
    }
    
    return jwt.encode(payload, BYSTANDER_JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_jwt(token: str) -> dict:
    """
    Decode and verify bystander JWT
    Raises jwt.ExpiredSignatureError if expired
    Raises jwt.InvalidTokenError if signature invalid
    """
    if not BYSTANDER_JWT_SECRET:
        raise ValueError("BYSTANDER_JWT_SECRET not set in environment")
    
    return jwt.decode(token, BYSTANDER_JWT_SECRET, algorithms=[JWT_ALGORITHM])


def create_responder_token(service_id: str, report_id: str) -> str:
    """
    Create responder dispatch token
    Payload: service_id, report_id, exp
    Signed with RESPONDER_JWT_SECRET
    Scoped to one service + one incident
    """
    if not RESPONDER_JWT_SECRET:
        raise ValueError("RESPONDER_JWT_SECRET not set in environment")
    
    payload = {
        "service_id": service_id,
        "report_id": report_id,
        "exp": datetime.now(timezone.utc) + timedelta(hours=RESPONDER_JWT_EXPIRY_HOURS)
    }
    
    return jwt.encode(payload, RESPONDER_JWT_SECRET, algorithm=JWT_ALGORITHM)


def verify_responder_token(token: str) -> dict:
    """
    Decode and verify responder JWT
    Returns {service_id, report_id} on success
    Raises jwt.ExpiredSignatureError if expired
    Raises jwt.InvalidTokenError if signature invalid
    """
    if not RESPONDER_JWT_SECRET:
        raise ValueError("RESPONDER_JWT_SECRET not set in environment")
    
    return jwt.decode(token, RESPONDER_JWT_SECRET, algorithms=[JWT_ALGORITHM])