import json
from sqlalchemy.orm import Session
from app.config import settings
from app.models import Backup, FileVersion, Project, ProjectFile, User

def account_storage_usage(db: Session, user_id: int) -> dict:
    versions_query = (
        db.query(FileVersion.size)
        .join(ProjectFile, FileVersion.file_id == ProjectFile.id)
        .join(Project, ProjectFile.project_id == Project.id)
        .filter(Project.owner_id == user_id)
    )
    version_bytes = sum(int(row[0] or 0) for row in versions_query.all())
    backup_rows = (
        db.query(Backup.manifest)
        .join(Project, Backup.project_id == Project.id)
        .filter(Project.owner_id == user_id)
        .all()
    )
    backup_bytes = 0
    for (raw_manifest,) in backup_rows:
        try:
            manifest = json.loads(raw_manifest)
            backup_bytes += sum(
                int(version.get("size", 0))
                for entry in manifest.get("files", [])
                for version in entry.get("versions", [])
            )
        except (TypeError, ValueError, AttributeError):
            # Corrupt manifests must not make quota accounting under-report usage.
            raise RuntimeError("Não foi possível calcular o espaço dos backups")
    quota = settings.account_storage_quota_bytes
    used = version_bytes + backup_bytes
    return {
        "used_bytes": used,
        "quota_bytes": quota,
        "available_bytes": max(0, quota - used),
        "used_percent": round(min(100, used / quota * 100), 2) if quota else 100,
        "file_versions_bytes": version_bytes,
        "backups_bytes": backup_bytes,
    }

def ensure_quota(db: Session, user_id: int, additional_bytes: int) -> dict:
    # Serialize quota-changing requests per account on PostgreSQL to prevent concurrent over-allocation.
    db.query(User).filter(User.id == user_id).with_for_update().first()
    usage = account_storage_usage(db, user_id)
    if additional_bytes < 0 or usage["used_bytes"] + additional_bytes > usage["quota_bytes"]:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=413,
            detail={
                "code": "storage_quota_exceeded",
                "message": "Limite de armazenamento da conta atingido (2 GiB).",
                **usage,
                "required_bytes": max(0, additional_bytes),
            },
        )
    return usage
