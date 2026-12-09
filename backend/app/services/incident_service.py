from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.services.notification_service import (
    get_incident_recipients,
    notify_users,
)


def create_storage_incident(
    db: Session,
    camera_id: UUID,
    camera_name: str,
) -> tuple[Incident, bool]:
    active_key = f"storage:{camera_id}"

    existing = db.scalar(select(Incident).where(Incident.active_key == active_key))

    if existing is not None:
        return existing, False

    incident = Incident(
        incident_type="storage",
        camera_id=camera_id,
        camera_name_snapshot=camera_name,
        status="active",
        active_key=active_key,
        details={"reason": "insufficient_storage"},
        started_at=datetime.now(UTC),
    )

    db.add(incident)
    db.flush()

    recipients = get_incident_recipients(db, camera_id)

    notify_users(
        db=db,
        users=recipients,
        notification_type="storage_incident",
        title="Recording stopped due to low storage",
        message=(
            f"Recording for camera '{camera_name}' was stopped "
            "because available storage is insufficient."
        ),
        related_entity_type="incident",
        related_entity_id=str(incident.id),
        details={
            "incident_id": str(incident.id),
            "camera_id": str(camera_id),
            "camera_name": camera_name,
            "status": "active",
        },
    )

    return incident, True


def resolve_storage_incident(
    db: Session,
    camera_id: UUID,
) -> Incident | None:
    active_key = f"storage:{camera_id}"

    incident = db.scalar(
        select(Incident).where(
            Incident.active_key == active_key,
            Incident.status == "active",
        )
    )

    if incident is None:
        return None

    incident.status = "resolved"
    incident.active_key = None
    incident.resolved_at = datetime.now(UTC)
    db.flush()

    recipients = get_incident_recipients(db, camera_id)

    notify_users(
        db=db,
        users=recipients,
        notification_type="storage_resolved",
        title="Storage issue resolved",
        message=(
            f"Available storage has recovered for camera "
            f"'{incident.camera_name_snapshot}'. Recording has not "
            "been restarted automatically."
        ),
        related_entity_type="incident",
        related_entity_id=str(incident.id),
        details={
            "incident_id": str(incident.id),
            "camera_id": str(camera_id),
            "camera_name": incident.camera_name_snapshot,
            "status": "resolved",
        },
    )

    return incident


def get_active_incidents(
    db: Session,
    camera_id: UUID | None = None,
) -> list[Incident]:
    query = select(Incident).where(Incident.status == "active")

    if camera_id is not None:
        query = query.where(Incident.camera_id == camera_id)

    query = query.order_by(Incident.started_at.desc())
    return list(db.scalars(query).all())


def get_incidents(
    db: Session,
    status: str | None = None,
    camera_id: UUID | None = None,
) -> list[Incident]:
    query = select(Incident)
    if status is not None:
        query = query.where(Incident.status == status)
    if camera_id is not None:
        query = query.where(Incident.camera_id == camera_id)
    query = query.order_by(Incident.started_at.desc())
    return list(db.scalars(query).all())
