import re
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import current_user
from app.models import FileVersion, Project, ProjectFile, User
from app.schemas import ProjectCreate, ProjectUpdate, ProjectPublic
from app.storage import storage

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])

def make_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:120]
    return slug or "project"

@router.get("", response_model=list[ProjectPublic])
def list_projects(db: Session = Depends(get_db), user: User = Depends(current_user)):
    query = db.query(Project)
    if user.role != "admin":
        query = query.filter(Project.owner_id == user.id)
    return query.order_by(Project.updated_at.desc()).all()

@router.post("", response_model=ProjectPublic, status_code=201)
def create_project(data: ProjectCreate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    base = make_slug(data.name)
    slug, suffix = base, 2
    while db.query(Project).filter(Project.owner_id == user.id, Project.slug == slug).first():
        slug, suffix = f"{base[:130]}-{suffix}", suffix + 1
    project = Project(owner_id=user.id, name=data.name.strip(), slug=slug, description=data.description)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project

@router.patch("/{project_id}", response_model=ProjectPublic)
def update_project(project_id: int, data: ProjectUpdate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = db.get(Project, project_id)
    if not project or (project.owner_id != user.id and user.role != "admin"):
        raise HTTPException(404, "Projeto não encontrado")
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(project, key, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(project)
    return project

@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project = db.get(Project, project_id)
    if not project or (project.owner_id != user.id and user.role != "admin"):
        raise HTTPException(404, "Projeto não encontrado")
    # Remove persisted object versions before deleting their relational records.
    file_rows = db.query(ProjectFile).filter(ProjectFile.project_id == project_id).all()
    for item in file_rows:
        versions = db.query(FileVersion).filter(FileVersion.file_id == item.id).all()
        for version in versions:
            storage.delete(version.object_key)
    from app.models import Backup
    backups = db.query(Backup).filter(Backup.project_id == project_id).all()
    import json
    for backup in backups:
        for entry in json.loads(backup.manifest).get("files", []):
            for version in entry.get("versions", []):
                storage.delete(version["key"])
    db.delete(project)
    db.commit()
    return Response(status_code=204)
