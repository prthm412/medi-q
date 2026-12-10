from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.core.config import settings
from app.db.session import get_db
from app.models.enums import UserRole
from app.services.demo import ensure_demo_fresh, reset_demo_data

router = APIRouter(prefix="/demo", tags=["demo"])


@router.get("/status")
def demo_status():
    return {"enabled": settings.DEMO_MODE}


@router.post("/reset", dependencies=[Depends(require_role(UserRole.admin))])
def reset_demo(db: Session = Depends(get_db)):
    if not settings.DEMO_MODE:
        raise HTTPException(status_code=404, detail="Not found")
    reset_demo_data(db)
    return {"status": "reset"}


@router.post("/ensure-fresh")
def ensure_fresh(db: Session = Depends(get_db)):
    if not settings.DEMO_MODE:
        raise HTTPException(status_code=404, detail="Not found")
    return {"reset": ensure_demo_fresh(db)}