from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Any
from ..services.linkedin import LinkedInAutomater  # Update this line
from datetime import datetime

from ..database import get_db
from ..models import user as models
from ..schemas import user as schemas
from ..services import LinkedInAutomater
from .auth import get_current_user

router = APIRouter()

@router.post("/start")
async def start_automation(
    automation_data: schemas.AutomationCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
) -> Any:
    """
    Start a new automation run
    """
    # Check subscription status
    if not current_user.is_premium:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Active subscription required"
        )
    
    if current_user.requests_remaining <= 0 or current_user.runs_remaining <= 0:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request or run limit exceeded"
        )
    
    # Create automation run record
    run = models.AutomationRun(
        user_id=current_user.id,
        keywords=automation_data.keywords,
        connection_note=automation_data.connection_note,
        total_requests=automation_data.total_requests,
        status="pending",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    
    # Return the created run
    return {
        "id": run.id,
        "status": "pending",
        "message": "Automation run created successfully"
    }

@router.get("/status/{run_id}")
async def get_automation_status(
    run_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
) -> Any:
    """
    Get status of an automation run
    """
    run = db.query(models.AutomationRun).filter(
        models.AutomationRun.id == run_id,
        models.AutomationRun.user_id == current_user.id
    ).first()
    
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation run not found"
        )
    
    return {
        "id": run.id,
        "status": run.status,
        "requests_sent": run.requests_sent,
        "skipped_premium": run.skipped_premium,
        "error_message": run.error_message
    }

@router.get("/history")
async def get_automation_history(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
) -> Any:
    """
    Get automation run history
    """
    runs = db.query(models.AutomationRun).filter(
        models.AutomationRun.user_id == current_user.id
    ).order_by(models.AutomationRun.created_at.desc()).all()
    
    return runs