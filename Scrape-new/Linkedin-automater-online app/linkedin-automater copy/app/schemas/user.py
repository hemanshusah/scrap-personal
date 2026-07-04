from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime

# User schemas
class UserBase(BaseModel):
    email: EmailStr

class UserCreate(UserBase):
    password: str

class UserLogin(UserBase):
    password: str

class UserOut(UserBase):
    id: int
    is_premium: bool
    requests_remaining: Optional[int] = 0
    runs_remaining: Optional[int] = 0
    subscription_end: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True

# Automation schemas
class AutomationBase(BaseModel):
    keywords: str
    connection_note: str
    total_requests: int

class AutomationCreate(AutomationBase):
    pass

class AutomationOut(AutomationBase):
    id: int
    user_id: int
    requests_sent: int
    skipped_premium: int
    status: str
    start_time: Optional[datetime]
    end_time: Optional[datetime]
    error_message: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True

# Payment schemas
class PaymentBase(BaseModel):
    amount: float

class PaymentCreate(PaymentBase):
    payment_id: str
    order_id: str
    status: str = "pending"

class PaymentOut(PaymentBase):
    id: int
    user_id: int
    payment_id: str
    order_id: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True

# Token schemas
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

class TokenData(BaseModel):
    email: Optional[str] = None