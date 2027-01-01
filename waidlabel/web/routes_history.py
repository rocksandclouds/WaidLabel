from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..auth import Login
from ..db import get_db
from ..models import PrintJob, Template
from ..schemas import LabelKind, PrintJobIn, PrintJobOut, PrintJobPage
from .safejson import SafeRoute
from .security import current_login

router = APIRouter(route_class=SafeRoute, prefix="/api/history", tags=["Historie"])


@router.get("", response_model=PrintJobPage)
def list_jobs(
    kind: LabelKind | None = None,
    q: str | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    login: Login = Depends(current_login),
    db: Session = Depends(get_db),
):
    stmt = select(PrintJob).where(PrintJob.user_id == login.user_id)
    if kind:
        stmt = stmt.where(PrintJob.kind == kind)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(PrintJob.title.ilike(like), PrintJob.template_name.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(PrintJob.created_at.desc(), PrintJob.id.desc()).limit(limit).offset(offset)
    ).all()
    return PrintJobPage(items=items, total=total)


def _job(db: Session, job_id: int, login: Login) -> PrintJob:
    """nur eigene Aufträge"""
    job = db.get(PrintJob, job_id)
    if job is None or job.user_id != login.user_id:
        raise HTTPException(404, "Eintrag nicht gefunden")
    return job


@router.get("/{job_id}", response_model=PrintJobOut)
def get_job(job_id: int, login: Login = Depends(current_login), db: Session = Depends(get_db)):
    return _job(db, job_id, login)


def add_job(db: Session, body: PrintJobIn, login: Login) -> PrintJob:
    """Historien-Eintrag anlegen (ohne Commit)"""
    template_name = ""
    if body.template_id is not None:
        tpl = db.get(Template, body.template_id)
        template_name = tpl.name if tpl else ""
    job = PrintJob(**body.model_dump(), template_name=template_name, user_id=login.user_id)
    db.add(job)
    return job


@router.post("", response_model=PrintJobOut, status_code=201)
def create_job(body: PrintJobIn, login: Login = Depends(current_login), db: Session = Depends(get_db)):
    job = add_job(db, body, login)
    db.commit()
    return job


@router.delete("/{job_id}", status_code=204)
def delete_job(job_id: int, login: Login = Depends(current_login), db: Session = Depends(get_db)):
    db.delete(_job(db, job_id, login))
    db.commit()
