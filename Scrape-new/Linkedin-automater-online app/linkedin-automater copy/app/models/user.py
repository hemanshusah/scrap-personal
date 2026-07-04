from sqlalchemy import Boolean, Column, Integer, String, DateTime, Float, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from ..database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    password = Column(String)
    is_active = Column(Boolean, default=True)
    is_premium = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Subscription related fields
    subscription_start = Column(DateTime, nullable=True)
    subscription_end = Column(DateTime, nullable=True)
    requests_remaining = Column(Integer, default=0)
    runs_remaining = Column(Integer, default=0)
    last_run_time = Column(DateTime, nullable=True)
    
    # Relationships
    automation_runs = relationship("AutomationRun", back_populates="user")
    payments = relationship("Payment", back_populates="user")

class AutomationRun(Base):
    __tablename__ = "automation_runs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    keywords = Column(String)
    connection_note = Column(String)
    total_requests = Column(Integer)
    requests_sent = Column(Integer, default=0)
    skipped_premium = Column(Integer, default=0)
    status = Column(String)  # pending, running, completed, failed
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    error_message = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="automation_runs")

class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    amount = Column(Float)
    payment_id = Column(String)  # Razorpay payment ID
    order_id = Column(String)    # Razorpay order ID
    status = Column(String)      # success, pending, failed
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="payments")