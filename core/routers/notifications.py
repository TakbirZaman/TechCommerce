"""
Notification API — poll in-app notifications.
Guest clients poll by guest_email; authenticated users by JWT.
"""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from core.database import get_db
from core.models.notification import Notification
from core.models.user import User
from core.services.token_service import verify_token

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])

def _get_guest_email(request: Request) -> str | None:
    return request.headers.get("X-Guest-Email") or request.query_params.get("guest_email")

def _get_current_user_opt(request: Request, db: Session) -> User | None:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    payload = verify_token(auth[7:])
    if not payload:
        return None
    uid = payload.get("user_id")
    if not uid:
        return None
    return db.get(User, uid)

@router.get("")
def list_notifications(request: Request, db: Session = Depends(get_db)):
    user = _get_current_user_opt(request, db)
    guest_email = _get_guest_email(request)
    q = db.query(Notification)
    if user:
        q = q.filter((Notification.user_id == user.id) | (Notification.guest_email == user.email))
    elif guest_email:
        q = q.filter(Notification.guest_email == guest_email)
    else:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Provide Authorization or guest_email")
    items = q.order_by(Notification.created_at.desc()).limit(50).all()
    return {"notifications": [
        {
            "id": n.id,
            "type": n.type,
            "title": n.title,
            "message": n.message,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        } for n in items
    ], "unread": sum(1 for n in items if not n.is_read)}

@router.post("/{notification_id}/read")
def mark_read(notification_id: int, request: Request, db: Session = Depends(get_db)):
    n = db.get(Notification, notification_id)
    if not n:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    # Simple ownership check: guest_email must match if no auth
    user = _get_current_user_opt(request, db)
    guest_email = _get_guest_email(request)
    if user and n.user_id != user.id and n.guest_email != user.email:
        raise HTTPException(status_code=403, detail="Not your notification")
    if not user and guest_email and n.guest_email != guest_email:
        raise HTTPException(status_code=403, detail="Not your notification")
    n.is_read = True
    from datetime import UTC, datetime
    n.read_at = datetime.now(UTC)
    db.commit()
    return {"ok": True}

@router.post("/read-all")
def mark_all_read(request: Request, db: Session = Depends(get_db)):
    user = _get_current_user_opt(request, db)
    guest_email = _get_guest_email(request)
    q = db.query(Notification).filter(Notification.is_read == False)
    if user:
        q = q.filter((Notification.user_id == user.id) | (Notification.guest_email == user.email))
    elif guest_email:
        q = q.filter(Notification.guest_email == guest_email)
    else:
        raise HTTPException(status_code=401, detail="Provide Authorization or guest_email")
    count = q.update({"is_read": True})
    db.commit()
    return {"updated": count}
