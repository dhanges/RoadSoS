# api/middleware.py
"""
FastAPI dependencies for authentication
- require_bystander() - validates JWT cookie for bystander routes
- verify_responder_token() - validates responder JWT from Authorization header
"""
from fastapi import Cookie, HTTPException, Header
from typing import Optional
import jwt
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from auth.utils import decode_jwt, verify_responder_token as verify_resp_token


async def require_bystander(
    session: Optional[str] = Cookie(None, alias="roadsos_session")
) -> dict:
    """
    FastAPI dependency - validates bystander JWT from httpOnly cookie
    
    Usage:
        @app.post("/assess")
        async def assess(user: dict = Depends(require_bystander)):
            # user = {user_id, name, phone}
    
    Returns user payload {user_id, name, phone} on success
    Raises 401 if cookie missing or invalid
    """
    if not session:
        raise HTTPException(
            status_code=401,
            detail="Authentication required. No session cookie found."
        )
    
    try:
        payload = decode_jwt(session)
        return {
            "user_id": payload["user_id"],
            "name": payload["name"],
            "phone": payload["phone"],
            "is_admin": payload.get("is_admin", False)
        }
    
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Session expired. Please log in again.")
    
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid session token.")


async def verify_responder_token(
    authorization: Optional[str] = Header(None)
) -> dict:
    """
    FastAPI dependency - validates responder JWT from Authorization header
    
    Usage:
        @app.post("/accept/{report_id}/{service_id}")
        async def accept(
            report_id: str,
            service_id: str,
            token_data: dict = Depends(verify_responder_token)
        ):
            # token_data = {service_id, report_id}
            # MUST check token_data["service_id"] == service_id
    
    Returns token payload {service_id, report_id} on success
    Raises 401 if header missing, expired, or invalid
    """
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Authorization header required"
        )
    
    # Expected format: "Bearer {token}"
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="Invalid Authorization header format. Expected: Bearer <token>"
        )
    
    token = parts[1]
    
    try:
        payload = verify_resp_token(token)
        return {
            "service_id": payload["service_id"],
            "report_id": payload["report_id"]
        }
    
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="This dispatch link has expired."
        )
    
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid dispatch token."
        )
async def require_admin(
    session: Optional[str] = Cookie(None, alias="roadsos_session")
) -> dict:
    """
    FastAPI dependency - requires is_admin=True in JWT
    """
    if not session:
        raise HTTPException(status_code=401, detail="Authentication required.")
    try:
        payload = decode_jwt(session)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Session expired.")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid session token.")

    if not payload.get("is_admin", False):
        raise HTTPException(status_code=403, detail="Admin access required.")

    return {
        "user_id": payload["user_id"],
        "name": payload["name"],
        "phone": payload["phone"],
        "is_admin": True
    }