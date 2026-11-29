import hashlib
import uuid
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db
from app.dependencies import current_user, project_access
from app.models import FileVersion, ProjectFile, User
from app.storage import storage
from app.quota import ensure_quota

router = APIRouter(prefix="/api/v1/projects/{project_id}/files", tags=["files"])

def safe_name(name: str) -> str:
    name = name.replace("\\", "/").split("/")[-1].strip()
    if not name or name in {".", ".."} or len(name) > 255 or any(ord(c) < 32 for c in name):
        raise HTTPException(400, "Nome de arquivo inválido")
    return name

@router.get("")
def list_files(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project_access(project_id, user, db)
    rows = db.query(ProjectFile).filter(ProjectFile.project_id == project_id).order_by(ProjectFile.created_at.desc()).all()
    return [{"id": f.id, "name": f.name, "size": f.size, "content_type": f.content_type, "current_version": f.current_version, "created_at": f.created_at} for f in rows]

@router.post("", status_code=201)
async def upload_file(project_id: int, upload: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = project_access(project_id, user, db)
    name = safe_name(upload.filename or "")
    data = await upload.read(settings.max_upload_bytes + 1)
    if not data or len(data) > settings.max_upload_bytes:
        raise HTTPException(413, "Arquivo vazio ou maior que o limite de upload")
    ensure_quota(db, project.owner_id, len(data))
    key = f"projects/{project_id}/files/{uuid.uuid4().hex}/v1"
    digest = hashlib.sha256(data).hexdigest()
    content_type = (upload.content_type or "application/octet-stream")[:255]
    storage.put(key, data, content_type)
    item = ProjectFile(project_id=project_id, name=name, object_key=key, size=len(data), content_type=content_type, current_version=1)
    db.add(item)
    db.flush()
    db.add(FileVersion(file_id=item.id, version=1, object_key=key, size=len(data), sha256=digest, content_type=content_type, created_by=user.id))
    db.commit()
    db.refresh(item)
    return {"id": item.id, "name": item.name, "size": item.size, "version": item.current_version, "sha256": digest}

@router.put("/{file_id}")
async def replace_file(project_id: int, file_id: int, upload: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = project_access(project_id, user, db)
    item = db.query(ProjectFile).filter(ProjectFile.id == file_id, ProjectFile.project_id == project_id).first()
    if not item:
        raise HTTPException(404, "Arquivo não encontrado")
    data = await upload.read(settings.max_upload_bytes + 1)
    if not data or len(data) > settings.max_upload_bytes:
        raise HTTPException(413, "Arquivo vazio ou maior que o limite de upload")
    ensure_quota(db, project.owner_id, len(data))
    version = item.current_version + 1
    key = f"projects/{project_id}/files/{uuid.uuid4().hex}/v{version}"
    content_type = (upload.content_type or item.content_type)[:255]
    storage.put(key, data, content_type)
    digest = hashlib.sha256(data).hexdigest()
    item.object_key, item.size, item.content_type, item.current_version = key, len(data), content_type, version
    db.add(FileVersion(file_id=item.id, version=version, object_key=key, size=len(data), sha256=digest, content_type=content_type, created_by=user.id))
    db.commit()
    return {"id": item.id, "version": version, "size": item.size, "sha256": digest}

@router.get("/{file_id}")
def download_file(project_id: int, file_id: int, version: int | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project_access(project_id, user, db)
    item = db.query(ProjectFile).filter(ProjectFile.id == file_id, ProjectFile.project_id == project_id).first()
    if not item:
        raise HTTPException(404, "Arquivo não encontrado")
    selected = item
    if version is not None:
        selected = db.query(FileVersion).filter(FileVersion.file_id == file_id, FileVersion.version == version).first()
        if not selected:
            raise HTTPException(404, "Versão não encontrada")
    data = storage.get(selected.object_key)
    return Response(content=data, media_type=selected.content_type, headers={"Content-Disposition": f'attachment; filename="{item.name.replace(chr(34), "")}"'})

@router.get("/{file_id}/versions")
def list_versions(project_id: int, file_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project_access(project_id, user, db)
    item = db.query(ProjectFile).filter(ProjectFile.id == file_id, ProjectFile.project_id == project_id).first()
    if not item:
        raise HTTPException(404, "Arquivo não encontrado")
    rows = db.query(FileVersion).filter(FileVersion.file_id == file_id).order_by(FileVersion.version.desc()).all()
    return [{"version": x.version, "size": x.size, "sha256": x.sha256, "created_at": x.created_at} for x in rows]

@router.delete("/{file_id}", status_code=204)
def delete_file(project_id: int, file_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project_access(project_id, user, db)
    item = db.query(ProjectFile).filter(ProjectFile.id == file_id, ProjectFile.project_id == project_id).first()
    if not item:
        raise HTTPException(404, "Arquivo não encontrado")
    versions = db.query(FileVersion).filter(FileVersion.file_id == file_id).all()
    for version in versions:
        storage.delete(version.object_key)
    db.delete(item)
    db.commit()
