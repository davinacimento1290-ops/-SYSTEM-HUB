import json
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import current_user, project_access
from app.models import Backup, FileVersion, ProjectFile, User
from app.storage import storage
from app.quota import ensure_quota

router = APIRouter(prefix="/api/v1/projects/{project_id}/backups", tags=["backups"])

@router.get("")
def list_backups(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project_access(project_id, user, db)
    rows = db.query(Backup).filter(Backup.project_id == project_id).order_by(Backup.created_at.desc()).all()
    return [{"id": b.id, "status": b.status, "created_at": b.created_at} for b in rows]

@router.post("", status_code=201)
def create_backup(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = project_access(project_id, user, db)
    files = db.query(ProjectFile).filter(ProjectFile.project_id == project_id).all()
    backup_bytes = sum(
        int(version.size)
        for item in files
        for version in db.query(FileVersion).filter(FileVersion.file_id == item.id).all()
    )
    ensure_quota(db, project.owner_id, backup_bytes)
    backup_key = uuid.uuid4().hex
    manifest = {"format": 1, "project_id": project_id, "files": []}
    copied = []
    try:
        for item in files:
            versions = db.query(FileVersion).filter(FileVersion.file_id == item.id).order_by(FileVersion.version.asc()).all()
            file_record = {"name": item.name, "content_type": item.content_type, "current_version": item.current_version, "versions": []}
            for version in versions:
                key = f"backups/{project_id}/{backup_key}/{item.id}/v{version.version}"
                storage.put(key, storage.get(version.object_key), version.content_type)
                copied.append(key)
                file_record["versions"].append({"version": version.version, "key": key, "size": version.size, "sha256": version.sha256, "content_type": version.content_type})
            manifest["files"].append(file_record)
        backup = Backup(project_id=project_id, created_by=user.id, status="completed", manifest=json.dumps(manifest))
        db.add(backup)
        db.commit()
        db.refresh(backup)
        return {"id": backup.id, "status": backup.status, "file_count": len(files), "created_at": backup.created_at}
    except Exception:
        db.rollback()
        for key in copied:
            try: storage.delete(key)
            except Exception: pass
        raise HTTPException(500, "Não foi possível concluir o backup")

@router.post("/{backup_id}/restore", status_code=200)
def restore_backup(project_id: int, backup_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = project_access(project_id, user, db)
    backup = db.query(Backup).filter(Backup.id == backup_id, Backup.project_id == project_id).first()
    if not backup:
        raise HTTPException(404, "Backup não encontrado")
    manifest = json.loads(backup.manifest)
    restored = 0
    restore_bytes = sum(int(v.get("size", 0)) for entry in manifest.get("files", []) for v in entry.get("versions", []))
    ensure_quota(db, project.owner_id, restore_bytes)
    try:
        for entry in manifest["files"]:
            versions = entry["versions"]
            if not versions:
                continue
            current = int(entry["current_version"])
            current_entry = next((v for v in versions if int(v["version"]) == current), versions[-1])
            new_key = f"projects/{project_id}/restored/{uuid.uuid4().hex}/v{current}"
            storage.put(new_key, storage.get(current_entry["key"]), current_entry.get("content_type", entry["content_type"]))
            item = ProjectFile(project_id=project_id, name=entry["name"], object_key=new_key,
                size=int(current_entry["size"]), content_type=entry["content_type"], current_version=current)
            db.add(item)
            db.flush()
            for version in versions:
                version_key = new_key if int(version["version"]) == current else f"projects/{project_id}/restored/{uuid.uuid4().hex}/v{version['version']}"
                if version_key != new_key:
                    storage.put(version_key, storage.get(version["key"]), version.get("content_type", entry["content_type"]))
                db.add(FileVersion(file_id=item.id, version=int(version["version"]), object_key=version_key,
                    size=int(version["size"]), sha256=version["sha256"], content_type=version.get("content_type", entry["content_type"]), created_by=user.id))
            restored += 1
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(500, "Restauração interrompida; verifique o armazenamento antes de repetir")
    return {"backup_id": backup.id, "restored_files": restored, "status": "restored"}

@router.delete("/{backup_id}", status_code=204)
def delete_backup(project_id: int, backup_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project_access(project_id, user, db)
    backup = db.query(Backup).filter(Backup.id == backup_id, Backup.project_id == project_id).first()
    if not backup:
        raise HTTPException(404, "Backup não encontrado")
    manifest = json.loads(backup.manifest)
    for entry in manifest.get("files", []):
        for version in entry.get("versions", []):
            storage.delete(version["key"])
    db.delete(backup)
    db.commit()
