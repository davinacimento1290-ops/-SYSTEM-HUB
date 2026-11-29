import re
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import current_user
from app.models import Project, User
from app.schemas import ProjectCreate, ProjectUpdate, ProjectPublic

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
    slug = base
    suffix = 2
    while db.query(Project).filter(Project.owner_id == user.id, Project.slug == slug).first():
        slug = f"{base[:130]}-{suffix}"
        suffix += 1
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
    values = data.model_dump(exclude_unset=True)
    for key, value in values.items():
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
    db.delete(project)
    db.commit()
