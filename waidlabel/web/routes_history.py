from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import PrintJob, Template
from ..schemas import LabelKind, PrintJobIn, PrintJobOut, PrintJobPage

router = APIRouter(prefix="/api/history", tags=["Historie"])


@router.get("", response_model=PrintJobPage)
def list_jobs(
    kind: LabelKind | None = None,
    q: str | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(PrintJob)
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


@router.get("/{job_id}", response_model=PrintJobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(PrintJob, job_id)
    if job is None:
        raise HTTPException(404, "Eintrag nicht gefunden")
    return job


def add_job(db: Session, body: PrintJobIn) -> PrintJob:
    """Historien-Eintrag anlegen (ohne Commit)"""
    template_name = ""
    if body.template_id is not None:
        tpl = db.get(Template, body.template_id)
        template_name = tpl.name if tpl else ""
    job = PrintJob(**body.model_dump(), template_name=template_name)
    db.add(job)
    return job


@router.post("", response_model=PrintJobOut, status_code=201)
def create_job(body: PrintJobIn, db: Session = Depends(get_db)):
    job = add_job(db, body)
    db.commit()
    return job


@router.delete("/{job_id}", status_code=204)
def delete_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(PrintJob, job_id)
    if job is None:
        raise HTTPException(404, "Eintrag nicht gefunden")
    db.delete(job)
    db.commit()
