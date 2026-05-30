# api/auth_routes.py
"""
RoadSoS Authentication Routes
Passwordless phone OTP flow
"""
from fastapi import APIRouter, HTTPException, Response, Depends
from pydantic import BaseModel
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from auth.otp import send_otp, verify_otp
from auth.utils import create_jwt
from db.users import create_user, get_user_by_phone, set_verified
from api.middleware import require_bystander

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    full_name: str
    phone: str  # E.164 format: +919876543210


class VerifyOTPRequest(BaseModel):
    phone: str
    code: str  # 6-digit OTP


class LoginRequest(BaseModel):
    phone: str


@router.post("/register")
async def register(req: RegisterRequest):
    """
    Step 1 of registration: Create unverified user and send OTP
    
    Flow:
    1. Check if phone already exists
    2. Create new user (is_verified=false)
    3. Send OTP via Twilio Verify
    4. Return success message
    """
    req.phone = req.phone.replace(" ", "")
    # Check if user already exists
    existing_user = await get_user_by_phone(req.phone)
    
    if existing_user:
        if existing_user["is_verified"]:
            raise HTTPException(
                status_code=400,
                detail="Phone number already registered. Please log in instead."
            )
        else:
            # User exists but not verified - resend OTP
            try:
                send_otp(req.phone)
                return {
                    "message": "OTP resent to your phone",
                    "phone": req.phone
                }
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Failed to send OTP: {str(e)}")
    
    # Create new user
    try:
        user_id = await create_user(req.full_name, req.phone)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create user: {str(e)}")
    
    # Send OTP
    try:
        send_otp(req.phone)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send OTP: {str(e)}")
    
    return {
        "message": "OTP sent to your phone. Please verify to complete registration.",
        "phone": req.phone,
        "user_id": user_id
    }


@router.post("/verify-otp")
async def verify_otp_endpoint(req: VerifyOTPRequest, response: Response):
    """
    Step 2 of registration OR login: Verify OTP and issue JWT
    
    Flow:
    1. Verify OTP with Twilio
    2. Set is_verified = true
    3. Generate JWT
    4. Set httpOnly cookie
    5. Return user data
    """
    # Get user
    user = await get_user_by_phone(req.phone)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Verify OTP
    otp_valid = verify_otp(req.phone, req.code)
    
    if not otp_valid:
        raise HTTPException(status_code=400, detail="Invalid or expired OTP code")
    
    # Set verified status
    await set_verified(req.phone)
    
    user = await get_user_by_phone(req.phone)
    print(f"[Auth] is_admin from DB: {user.get('is_admin')} for {req.phone}")
    # Generate JWT
    token = create_jwt(user["id"], user["full_name"], user["phone"], user.get("is_admin", False))
    
    # Set httpOnly cookie (24h expiry)
    response.set_cookie(
        key="roadsos_session",
        value=token,
        httponly=True,
        max_age=24 * 60 * 60,
        samesite="lax",
        secure=False,
        domain="localhost"
    )
    
    return {
        "message": "Authentication successful",
        "user": {
            "id": user["id"],
            "name": user["full_name"],
            "phone": user["phone"]
        }
    }


@router.post("/login")
async def login(req: LoginRequest):
    """
    Step 1 of login: Send OTP to existing user
    
    Flow:
    1. Check if user exists
    2. Send OTP
    3. User then calls /verify-otp with the code
    """
    user = await get_user_by_phone(req.phone)
    
    if not user:
        raise HTTPException(
            status_code=404,
            detail="Phone number not registered. Please register first."
        )
    
    # Send fresh OTP
    try:
        send_otp(req.phone)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send OTP: {str(e)}")
    
    return {
        "message": "OTP sent to your phone",
        "phone": req.phone
    }


@router.post("/logout")
async def logout(response: Response):
    """
    Clear session cookie
    """
    response.delete_cookie(key="roadsos_session")
    return {"message": "Logged out successfully"}


@router.get("/me")
async def get_current_user(user: dict = Depends(require_bystander)):
    """
    Get current authenticated user from JWT
    Used to pre-fill name and phone on bystander form
    
    Protected route - requires valid session cookie
    """
    return {
        "id": user["user_id"],
        "name": user["name"],
        "phone": user["phone"],
        "is_admin": user.get("is_admin", False)
    }