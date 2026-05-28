# auth/otp.py
"""
Twilio Verify wrapper for passwordless OTP authentication
Twilio manages OTP storage, expiry, and rate limiting
"""
import os
from twilio.rest import Client

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_VERIFY_SID = os.getenv("TWILIO_VERIFY_SID")


def _get_client():
    """Initialize Twilio client with credentials from env"""
    if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_VERIFY_SID]):
        raise ValueError(
            "Missing Twilio credentials. Set TWILIO_ACCOUNT_SID, "
            "TWILIO_AUTH_TOKEN, and TWILIO_VERIFY_SID in .env"
        )
    return Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)


def send_otp(phone: str) -> bool:
    """
    Send OTP to phone via Twilio Verify
    Phone must be in E.164 format: +919876543210
    Returns True if sent successfully
    Raises TwilioException on failure
    """
    client = _get_client()
    
    verification = client.verify.v2.services(TWILIO_VERIFY_SID) \
        .verifications \
        .create(to=phone, channel='sms')
    
    return verification.status == 'pending'


def verify_otp(phone: str, code: str) -> bool:
    """
    Verify OTP code for phone
    Returns True if code is correct
    Returns False if code is incorrect or expired
    """
    client = _get_client()
    
    try:
        print(f"[OTP Verify] Checking phone={phone} code={code}")
        check = client.verify.v2.services(TWILIO_VERIFY_SID) \
            .verification_checks \
            .create(to=phone, code=code)
        
        print(f"[OTP Verify] Status={check.status}")
        return check.status == 'approved'
    
    except Exception as e:
        print(f"[OTP Verify] Failed: {e}")
        return False