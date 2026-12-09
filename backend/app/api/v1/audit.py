import re
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.audit import AuditLog
from app.models.user import User

router = APIRouter(prefix="/api/audit-logs", tags=["Activity Logs"])
MANAGER_ROLES = {"main_admin", "admin"}


@router.get("")
def list_audit_logs(
    q: str | None = Query(default=None, max_length=120),
    action: str | None = Query(default=None, max_length=120),
    user_id: UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role not in MANAGER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view activity logs.",
        )

    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The start date must not be later than the end date.",
        )

    query = select(AuditLog)
    count_query = select(func.count()).select_from(AuditLog)

    if current_user.role == "admin":
        role_filter = AuditLog.actor_role == "security_operator"
        query = query.where(role_filter)
        count_query = count_query.where(role_filter)

    if q:
        normalized = re.sub(r"[^a-z0-9 ]+", " ", q.lower()).strip()
        pattern = f"%{q.strip()}%"
        search_filter = or_(
            AuditLog.actor_name.ilike(pattern),
            AuditLog.actor_email.ilike(pattern),
            AuditLog.action.ilike(pattern),
            AuditLog.resource_type.ilike(pattern),
            AuditLog.resource_id.ilike(pattern),
            AuditLog.path.ilike(pattern),
            AuditLog.ip_address.ilike(pattern),
        )

        words = set(normalized.split())
        action_aliases = []
        if words.intersection({"camera", "cameras"}):
            if words.intersection(
                {"add", "added", "create", "created", "new", "register", "registered"}
            ):
                action_aliases.append("cameras.CREATE")
            if words.intersection({"edit", "edited", "update", "updated", "change", "changed"}):
                action_aliases.append("cameras.UPDATE")
            if words.intersection({"remove", "removed", "delete", "deleted"}):
                action_aliases.append("cameras.DELETE")
        if words.intersection({"recording", "recordings", "video", "videos"}):
            if words.intersection({"remove", "removed", "delete", "deleted"}):
                action_aliases.append("recordings.DELETE")
            if words.intersection({"download", "downloaded", "save", "saved"}):
                action_aliases.append("recordings.DOWNLOAD")
        if words.intersection({"user", "users", "account", "accounts"}):
            if words.intersection({"add", "added", "invite", "invited", "create", "created"}):
                action_aliases.extend(["users.CREATE", "users.INVITE"])
            if words.intersection({"edit", "edited", "update", "updated", "change", "changed"}):
                action_aliases.append("users.UPDATE")
            if words.intersection({"remove", "removed", "delete", "deleted"}):
                action_aliases.append("users.DELETE")
        if words.intersection({"login", "signin", "sign-in"}):
            action_aliases.append("auth.LOGIN")

        if action_aliases:
            search_filter = or_(
                search_filter,
                *(AuditLog.action == action for action in action_aliases),
            )
        query = query.where(search_filter)
        count_query = count_query.where(search_filter)

    if action:
        action_filter = AuditLog.action == action
        query = query.where(action_filter)
        count_query = count_query.where(action_filter)

    if user_id:
        actor_filter = AuditLog.actor_id == user_id
        query = query.where(actor_filter)
        count_query = count_query.where(actor_filter)

    if date_from:
        start_filter = AuditLog.created_at >= date_from
        query = query.where(start_filter)
        count_query = count_query.where(start_filter)

    if date_to:
        end_filter = AuditLog.created_at <= date_to
        query = query.where(end_filter)
        count_query = count_query.where(end_filter)

    total = db.scalar(count_query) or 0
    entries = db.scalars(
        query.order_by(AuditLog.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    return {
        "items": [
            {
                "id": str(item.id),
                "actor_id": str(item.actor_id) if item.actor_id else None,
                "actor_name": item.actor_name,
                "actor_email": item.actor_email,
                "actor_role": item.actor_role,
                "action": item.action,
                "resource_type": item.resource_type,
                "resource_id": item.resource_id,
                "method": item.method,
                "path": item.path,
                "status_code": item.status_code,
                "ip_address": item.ip_address,
                "user_agent": item.user_agent,
                "created_at": item.created_at,
            }
            for item in entries
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }
