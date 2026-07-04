from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime, timedelta

from .database import get_db
from .config import settings
from .routes.auth import router as auth_router
from .routes.automation import router as automation_router
from .routes.subscription import router as subscription_router
from .models import user as models

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(
    auth_router,
    prefix=f"{settings.API_V1_STR}/auth",
    tags=["Authentication"]
)

app.include_router(
    automation_router,
    prefix=f"{settings.API_V1_STR}/automation",
    tags=["Automation"]
)

app.include_router(
    subscription_router,
    prefix=f"{settings.API_V1_STR}/subscription",
    tags=["Subscription"]
)

@app.get("/")
def read_root():
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "description": "LinkedIn Automation Service"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow()
    }