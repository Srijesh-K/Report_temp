from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import ActivityLog, Report, Template, User, UserSettings
from app.schemas import ActivityOut
from app.services.ai_service import has_any_ai_credentials

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/overview")
def get_overview(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    templates = (
        db.query(Template)
        .filter(Template.user_id == current_user.id)
        .order_by(Template.updated_at.desc())
        .all()
    )
    reports = (
        db.query(Report)
        .filter(Report.user_id == current_user.id)
        .order_by(Report.updated_at.desc())
        .all()
    )
    activities = (
        db.query(ActivityLog)
        .filter(ActivityLog.user_id == current_user.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(10)
        .all()
    )
    settings = db.query(UserSettings).filter(UserSettings.user_id == current_user.id).first()

    return {
        "stats": {
            "total_templates": len(templates),
            "confirmed_templates": sum(1 for t in templates if t.is_confirmed),
            "total_reports": len(reports),
            "ready_reports": sum(1 for r in reports if r.status == "ready"),
            "total_pages_generated": sum(r.page_count for r in reports if r.status == "ready"),
        },
        "ai_configured": has_any_ai_credentials(db, current_user.id),
        "ai_provider": settings.ai_provider if settings else "gemini",
        "recent_templates": [
            {
                "id": t.id,
                "name": t.name,
                "file_format": t.file_format,
                "page_count": t.page_count,
                "analysis_status": t.analysis_status,
                "is_confirmed": t.is_confirmed,
                "created_at": t.created_at,
            }
            for t in templates[:4]
        ],
        "recent_reports": [
            {
                "id": r.id,
                "title": r.title,
                "template_name": r.template_name,
                "status": r.status,
                "page_count": r.page_count,
                "created_at": r.created_at,
            }
            for r in reports[:4]
        ],
        "recent_activity": [
            {
                "id": a.id,
                "action_type": a.action_type,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "title": a.title,
                "details": a.details,
                "created_at": a.created_at,
            }
            for a in activities
        ],
    }


@router.get("/activity", response_model=List[ActivityOut])
def get_activity(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(ActivityLog)
        .filter(ActivityLog.user_id == current_user.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        ActivityOut(
            id=r.id,
            action_type=r.action_type,
            entity_type=r.entity_type,
            entity_id=r.entity_id,
            title=r.title,
            details=r.details,
            created_at=r.created_at,
        )
        for r in rows
    ]
