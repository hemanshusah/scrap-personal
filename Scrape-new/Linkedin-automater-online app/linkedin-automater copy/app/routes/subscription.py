from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Any
from datetime import datetime, timedelta
import razorpay

from ..database import get_db
from ..models import user as models
from ..schemas import user as schemas
from ..config import settings
from .auth import get_current_user

router = APIRouter()

# Initialize Razorpay client
client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))

@router.post("/create-order")
async def create_order(
    current_user: models.User = Depends(get_current_user)
) -> Any:
    """
    Create a new subscription order.
    """
    if current_user.is_premium and current_user.subscription_end > datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User already has an active subscription"
        )
    
    # Create Razorpay order
    try:
        order_data = {
            "amount": int(settings.SUBSCRIPTION_PRICE * 100),  # Amount in paisa
            "currency": "INR",
            "receipt": f"order_rcptid_{current_user.id}_{datetime.utcnow().timestamp()}"
        }
        order = client.order.create(data=order_data)
        return {
            "order_id": order["id"],
            "amount": order["amount"] / 100,
            "currency": order["currency"]
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/verify-payment")
async def verify_payment(
    payment: schemas.PaymentCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
) -> Any:
    """
    Verify payment and activate subscription.
    """
    try:
        # Verify payment signature
        params_dict = {
            'razorpay_payment_id': payment.payment_id,
            'razorpay_order_id': payment.order_id,
            'razorpay_signature': payment.signature
        }
        client.utility.verify_payment_signature(params_dict)
        
        # Update user subscription
        current_user.is_premium = True
        current_user.subscription_start = datetime.utcnow()
        current_user.subscription_end = datetime.utcnow() + timedelta(days=30)
        current_user.requests_remaining = settings.REQUESTS_PER_MONTH
        current_user.runs_remaining = settings.RUNS_PER_MONTH
        
        # Create payment record
        payment_record = models.Payment(
            user_id=current_user.id,
            amount=settings.SUBSCRIPTION_PRICE,
            payment_id=payment.payment_id,
            order_id=payment.order_id,
            status="success"
        )
        db.add(payment_record)
        db.commit()
        
        return {"status": "success", "message": "Subscription activated successfully"}
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment verification failed"
        )

@router.get("/status")
async def subscription_status(
    current_user: models.User = Depends(get_current_user)
) -> Any:
    """
    Get current subscription status.
    """
    return {
        "is_premium": current_user.is_premium,
        "subscription_end": current_user.subscription_end,
        "requests_remaining": current_user.requests_remaining,
        "runs_remaining": current_user.runs_remaining
    }