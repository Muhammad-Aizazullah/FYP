import shutil
from pathlib import Path

from app.core.config import get_settings

GIGABYTE = 1024**3
MINIMUM_RECORDING_HEADROOM_BYTES = 64 * 1024**2


def get_storage_path() -> Path:
    settings = get_settings()
    return Path(settings.storage_path).resolve()


def get_storage_status() -> dict:
    settings = get_settings()
    root = get_storage_path()
    root.mkdir(parents=True, exist_ok=True)

    maximum_bytes = settings.max_storage_gb * GIGABYTE
    reserve_bytes = settings.storage_reserve_gb * GIGABYTE

    used_bytes = sum(
        item.stat().st_size for item in root.rglob("*") if item.is_file() and not item.is_symlink()
    )

    disk = shutil.disk_usage(root)
    quota_available = max(0, maximum_bytes - used_bytes - reserve_bytes)
    physical_available = max(0, disk.free - reserve_bytes)
    available_bytes = min(quota_available, physical_available)

    retention_days = min(14, max(1, settings.recording_retention_days))

    return {
        "storage_path": str(root),
        "maximum_bytes": maximum_bytes,
        "used_bytes": used_bytes,
        "available_bytes": available_bytes,
        "reserve_bytes": reserve_bytes,
        "physical_total_bytes": disk.total,
        "physical_free_bytes": disk.free,
        "usage_percent": round(
            min(100, used_bytes / maximum_bytes * 100),
            2,
        )
        if maximum_bytes
        else 0,
        "can_record": (available_bytes >= MINIMUM_RECORDING_HEADROOM_BYTES),
        "minimum_recording_headroom_bytes": (MINIMUM_RECORDING_HEADROOM_BYTES),
        "retention_days": retention_days,
    }


def can_start_recording(
    required_bytes: int = MINIMUM_RECORDING_HEADROOM_BYTES,
) -> bool:
    if required_bytes < 0:
        return False

    status = get_storage_status()
    return status["available_bytes"] >= required_bytes


def validate_storage_file_path(file_path: str) -> Path:
    root = get_storage_path()
    candidate = Path(file_path).resolve()

    if not candidate.is_relative_to(root) or candidate == root:
        raise ValueError("Recording path is outside the storage directory.")

    return candidate


def get_recording_index_path(recording_id: str) -> Path:
    candidate = get_storage_path() / "search-index" / str(recording_id)
    return validate_storage_file_path(str(candidate))
