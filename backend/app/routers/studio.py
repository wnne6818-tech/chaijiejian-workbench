from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import DEFAULT_DISCLAIMER_TEXT, VISUAL_STYLES, VOICE_PRESETS
from ..database import SessionLocal, get_db
from ..models import RenderJob, RewriteProject
from ..services.bgm_gen import list_bgm_tracks
from ..services.jianying_exporter import export_jianying_draft
from ..services.video_renderer import run_render_job, validate_project_before_render

router = APIRouter(prefix="/api/v1/studio", tags=["studio"])


class RenderRequest(BaseModel):
    resolution: str = "720p"  # 720p / 1080p
    bgm_filename: str = "guqin_zen.wav"
    bgm_volume: float = 0.12
    highlight_color: str = "#FFD46F"
    dedup_perturb: bool = True
    show_disclaimer: Optional[bool] = None
    disclaimer_text: Optional[str] = None


class JianyingExportRequest(BaseModel):
    bgm_filename: str = "guqin_zen.wav"


def _ser_job(j: RenderJob) -> Dict[str, Any]:
    return {
        "id": j.id,
        "project_id": j.project_id,
        "project_title": j.project.title if j.project else "",
        "output_type": j.output_type,
        "status": j.status,
        "progress": j.progress,
        "config": j.config or {},
        "output_url": j.output_url or "",
        "jianying_zip_url": j.jianying_zip_url or "",
        "duration_sec": j.duration_sec or 0.0,
        "file_size_bytes": j.file_size_bytes or 0,
        "error_message": j.error_message or "",
        "logs": j.logs or "",
        "created_at": j.created_at.isoformat() if j.created_at else "",
        "completed_at": j.completed_at.isoformat() if j.completed_at else "",
    }


def _bg_render(job_id: int):
    db = SessionLocal()
    try:
        run_render_job(db, job_id)
    finally:
        db.close()


@router.get("/presets")
def get_presets():
    return {
        "visual_styles": [
            {"id": k, "label": v["label"], "desc": v["desc"], "palette": v["palette"]}
            for k, v in VISUAL_STYLES.items()
        ],
        "voice_presets": VOICE_PRESETS,
        "bgm_tracks": list_bgm_tracks(),
        "default_disclaimer": DEFAULT_DISCLAIMER_TEXT,
    }


@router.get("/bgm-tracks")
def get_bgm_tracks():
    return list_bgm_tracks()


@router.post("/render/{project_id}")
def start_render(project_id: int, req: RenderRequest, bg: BackgroundTasks, db: Session = Depends(get_db)):
    p = db.query(RewriteProject).filter(RewriteProject.id == project_id).first()
    if not p:
        raise HTTPException(404, "未找到二创项目")

    # HARD COMPLIANCE GATE: block high-risk medical/superstition claims before rendering!
    comp = validate_project_before_render(p)
    p.compliance_score = comp["score"]
    p.compliance_issues = comp["issues"]
    p.has_high_risk = comp["has_high_risk"]
    db.commit()
    if comp["has_high_risk"]:
        high_words = [f"{i['word']}({i['category_label']})" for i in comp["issues"] if i["severity"] == "high"]
        raise HTTPException(
            status_code=400,
            detail={
                "code": "COMPLIANCE_REDLINE_BLOCKED",
                "message": f"触发视频号合规红线硬拦截，检测到高危词：{'、'.join(high_words)}。请先在二创工坊一键合规改写清零后再渲染！",
                "issues": comp["issues"],
            },
        )

    cfg = req.model_dump()
    if cfg["show_disclaimer"] is None:
        cfg["show_disclaimer"] = bool(p.show_disclaimer)
    if cfg["disclaimer_text"] is None:
        cfg["disclaimer_text"] = p.disclaimer_text or DEFAULT_DISCLAIMER_TEXT

    job = RenderJob(
        project_id=p.id,
        output_type="mp4",
        status="pending",
        progress=0,
        config=cfg,
        logs="任务已入队，准备渲染…",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    bg.add_task(_bg_render, job.id)
    return _ser_job(job)


@router.post("/export-jianying/{project_id}")
def export_jianying(project_id: int, req: JianyingExportRequest = JianyingExportRequest(), db: Session = Depends(get_db)):
    p = db.query(RewriteProject).filter(RewriteProject.id == project_id).first()
    if not p:
        raise HTTPException(404, "未找到二创项目")
    try:
        job = export_jianying_draft(db, p, bgm_filename=req.bgm_filename)
        return _ser_job(job)
    except Exception as exc:
        raise HTTPException(400, str(exc))


@router.get("/jobs")
def list_jobs(project_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(RenderJob)
    if project_id:
        query = query.filter(RenderJob.project_id == project_id)
    return [_ser_job(j) for j in query.order_by(RenderJob.id.desc()).limit(40).all()]


@router.get("/jobs/{job_id}")
def get_job(job_id: int, db: Session = Depends(get_db)):
    j = db.query(RenderJob).filter(RenderJob.id == job_id).first()
    if not j:
        raise HTTPException(404, "未找到渲染任务")
    return _ser_job(j)
