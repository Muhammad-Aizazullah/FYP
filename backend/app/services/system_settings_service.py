from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.system_setting import SystemSetting

STORAGE_POLICY_KEY = "storage_policy"


def get_storage_policy(
    db: Session | None = None,
    settings_override=None,
) -> dict[str, int | float]:
    settings = settings_override or get_settings()
    policy = {
        "maximum_gb": settings.max_storage_gb,
        "reserve_gb": settings.storage_reserve_gb,
        "retention_days": min(14, max(1, settings.recording_retention_days)),
    }

    if db is not None:
        stored = db.get(SystemSetting, STORAGE_POLICY_KEY)
        if stored is not None and isinstance(stored.value, dict):
            policy.update({
                "maximum_gb": float(stored.value.get("maximum_gb", policy["maximum_gb"])),
                "reserve_gb": float(stored.value.get("reserve_gb", policy["reserve_gb"])),
                "retention_days": int(stored.value.get("retention_days", policy["retention_days"])),
            })
        return policy

    from app.db.session import SessionLocal

    with SessionLocal() as session:
        stored = session.get(SystemSetting, STORAGE_POLICY_KEY)
        if stored is not None and isinstance(stored.value, dict):
            policy.update({
                "maximum_gb": float(stored.value.get("maximum_gb", policy["maximum_gb"])),
                "reserve_gb": float(stored.value.get("reserve_gb", policy["reserve_gb"])),
                "retention_days": int(stored.value.get("retention_days", policy["retention_days"])),
            })

    return policy
