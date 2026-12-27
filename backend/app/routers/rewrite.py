from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import GENERATED_DIR
from ..database import get_db
from ..models import BenchmarkVideo, Book, RewriteProject
from ..services.compliance import check_compliance, compute_similarity
from ..services.rewriter import batch_fission_for_book, generate_hook_variants, generate_rewrite
from ..services.tts_service import generate_scene_audio, probe_audio_duration
from ..services.visual_gen import generate_scene_image

router = APIRouter(prefix="/api/v1/rewrite", tags=["rewrite"])


class RewriteGenerateRequest(BaseModel):
    book_id: Optional[int] = None
    analysis_id: Optional[int] = None
    source_video_id: Optional[int] = None
    selected_excerpt_ids: List[str] = []
    brick_ids: List[int] = []
    rewrite_mode: str = "cross_book_clone"
    angle_style: str = "温和节气科普"
    visual_style: Optional[str] = None
    voice_style: str = "zh-CN-YunjianNeural"
    senior_mode: bool = True
    show_disclaimer: Optional[bool] = None
    owner_tag: str = "主理人"


class BatchFissionRequest(BaseModel):
    book_id: int
    analysis_id: Optional[int] = None
    visual_style: Optional[str] = None
    voice_style: str = "zh-CN-YunjianNeural"
    senior_mode: bool = True
    owner_tag: str = "主理人"


class HooksRequest(BaseModel):
    book_id: Optional[int] = None
    topic: str = ""


class ProjectUpdateRequest(BaseModel):
    title: Optional[str] = None
    visual_style: Optional[str] = None
    voice_style: Optional[str] = None
    style_anchor: Optional[str] = None
    negative_prompt: Optional[str] = None
    full_script: Optional[str] = None
    storyboard_scenes: Optional[List[Dict[str, Any]]] = None
    senior_mode: Optional[bool] = None
    show_disclaimer: Optional[bool] = None
    disclaimer_text: Optional[str] = None
    owner_tag: Optional[str] = None
    status: Optional[str] = None


def _ser_project(p: RewriteProject) -> Dict[str, Any]:
    return {
        "id": p.id,
        "title": p.title,
        "source_video_id": p.source_video_id,
        "analysis_id": p.analysis_id,
        "book_id": p.book_id,
        "book_title": p.book.title if p.book else "",
        "book_category": p.book.category if p.book else "",
        "book_price": p.book.price if p.book else 0.0,
        "book_cover_url": p.book.cover_url if p.book else "",
        "cited_excerpts": p.cited_excerpts or [],
        "rewrite_mode": p.rewrite_mode,
        "angle_style": p.angle_style,
        "target_duration_sec": p.target_duration_sec,
        "voice_style": p.voice_style,
        "visual_style": p.visual_style,
        "style_anchor": p.style_anchor or "",
        "negative_prompt": p.negative_prompt or "",
        "full_script": p.full_script or "",
        "similarity_score": p.similarity_score,
        "overlap_phrases": p.overlap_phrases or [],
        "compliance_score": p.compliance_score,
        "compliance_issues": p.compliance_issues or [],
        "has_high_risk": bool(p.has_high_risk),
        "hook_variants": p.hook_variants or [],
        "storyboard_scenes": p.storyboard_scenes or [],
        "senior_mode": bool(p.senior_mode),
        "show_disclaimer": bool(p.show_disclaimer),
        "disclaimer_text": p.disclaimer_text or "",
        "owner_tag": p.owner_tag or "主理人",
        "status": p.status,
        "created_at": p.created_at.isoformat() if p.created_at else "",
        "updated_at": p.updated_at.isoformat() if p.updated_at else "",
    }


def _recompute_checks(db: Session, p: RewriteProject):
    text = p.full_script or ""
    if p.storyboard_scenes:
        text = "\n\n".join(s.get("narration", "") for s in p.storyboard_scenes)
        p.full_script = text
        p.target_duration_sec = int(round(sum(float(s.get("duration_sec") or 4.0) for s in p.storyboard_scenes)))
    comp = check_compliance(text)
    p.compliance_score = comp["score"]
    p.compliance_issues = comp["issues"]
    p.has_high_risk = comp["has_high_risk"]
    if p.source_video_id:
        src = db.query(BenchmarkVideo).filter(BenchmarkVideo.id == p.source_video_id).first()
        if src:
            sim = compute_similarity(src.transcript, text)
            p.similarity_score = sim["similarity_score"]
            p.overlap_phrases = sim["overlap_phrases"]


@router.get("/projects")
def list_projects(db: Session = Depends(get_db)):
    rows = db.query(RewriteProject).order_by(RewriteProject.updated_at.desc(), RewriteProject.id.desc()).all()
    return [_ser_project(p) for p in rows]


@router.get("/projects/{project_id}")
def get_project(project_id: int, db: Session = Depends(get_db)):
    p = db.query(RewriteProject).filter(RewriteProject.id == project_id).first()
    if not p:
        raise HTTPException(404, "未找到二创项目")
    return _ser_project(p)


@router.post("/generate")
def generate_project(req: RewriteGenerateRequest, db: Session = Depends(get_db)):
    p = generate_rewrite(
        db=db,
        book_id=req.book_id,
        analysis_id=req.analysis_id,
        source_video_id=req.source_video_id,
        selected_excerpt_ids=req.selected_excerpt_ids,
        brick_ids=req.brick_ids,
        rewrite_mode=req.rewrite_mode,
        angle_style=req.angle_style,
        visual_style=req.visual_style,
        voice_style=req.voice_style,
        senior_mode=req.senior_mode,
        show_disclaimer=req.show_disclaimer,
        owner_tag=req.owner_tag,
    )
    return _ser_project(p)


@router.post("/batch-fission")
def batch_fission(req: BatchFissionRequest, db: Session = Depends(get_db)):
    book = db.query(Book).filter(Book.id == req.book_id).first()
    if not book:
        raise HTTPException(404, "未找到目标图书")
    projs = batch_fission_for_book(
        db=db,
        book_id=req.book_id,
        analysis_id=req.analysis_id,
        visual_style=req.visual_style,
        voice_style=req.voice_style,
        senior_mode=req.senior_mode,
        owner_tag=req.owner_tag,
    )
    return {"created_count": len(projs), "projects": [_ser_project(p) for p in projs]}


@router.post("/hooks")
def hooks(req: HooksRequest, db: Session = Depends(get_db)):
    return {"hooks": generate_hook_variants(db, req.book_id, req.topic)}


@router.put("/projects/{project_id}")
def update_project(project_id: int, req: ProjectUpdateRequest, db: Session = Depends(get_db)):
    p = db.query(RewriteProject).filter(RewriteProject.id == project_id).first()
    if not p:
        raise HTTPException(404, "未找到二创项目")
    data = req.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(p, k, v)
    if "storyboard_scenes" in data or "full_script" in data:
        if "full_script" in data and "storyboard_scenes" not in data:
            # Update compliance directly against full_script without overwriting scenes
            comp = check_compliance(p.full_script)
            p.compliance_score = comp["score"]
            p.compliance_issues = comp["issues"]
            p.has_high_risk = comp["has_high_risk"]
            if p.source_video_id:
                src = db.query(BenchmarkVideo).filter(BenchmarkVideo.id == p.source_video_id).first()
                if src:
                    sim = compute_similarity(src.transcript, p.full_script)
                    p.similarity_score = sim["similarity_score"]
                    p.overlap_phrases = sim["overlap_phrases"]
        else:
            _recompute_checks(db, p)
    db.commit()
    db.refresh(p)
    return _ser_project(p)


@router.delete("/projects/{project_id}")
def delete_project(project_id: int, db: Session = Depends(get_db)):
    p = db.query(RewriteProject).filter(RewriteProject.id == project_id).first()
    if not p:
        raise HTTPException(404, "未找到二创项目")
    db.delete(p)
    db.commit()
    return {"ok": True}


@router.post("/projects/{project_id}/scenes/{scene_no}/generate-image")
def gen_scene_image(project_id: int, scene_no: int, db: Session = Depends(get_db)):
    p = db.query(RewriteProject).filter(RewriteProject.id == project_id).first()
    if not p:
        raise HTTPException(404, "未找到项目")
    book = db.query(Book).filter(Book.id == p.book_id).first() if p.book_id else None
    scenes = [dict(s) for s in (p.storyboard_scenes or [])]
    target = next((s for s in scenes if int(s.get("scene_no", 0)) == scene_no), None)
    if not target:
        raise HTTPException(404, "未找到分镜")
    target.update(generate_scene_image(db, p, target, book))
    p.storyboard_scenes = scenes
    db.commit()
    db.refresh(p)
    return {"scene": target, "project": _ser_project(p)}


@router.post("/projects/{project_id}/scenes/{scene_no}/upload-image")
async def upload_scene_image(project_id: int, scene_no: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    p = db.query(RewriteProject).filter(RewriteProject.id == project_id).first()
    if not p:
        raise HTTPException(404, "未找到项目")
    ext = Path(file.filename or "scene.png").suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(400, "请上传 PNG/JPG/WEBP 图片")
    fname = f"p{p.id}_s{scene_no:02d}_up_{uuid.uuid4().hex[:5]}{ext}"
    (GENERATED_DIR / fname).write_bytes(await file.read())
    scenes = [dict(s) for s in (p.storyboard_scenes or [])]
    target = next((s for s in scenes if int(s.get("scene_no", 0)) == scene_no), None)
    if not target:
        raise HTTPException(404, "未找到分镜")
    target["image_url"] = f"/media/generated/{fname}"
    target["image_status"] = "ready"
    target["image_provider"] = "manual_upload"
    p.storyboard_scenes = scenes
    db.commit()
    db.refresh(p)
    return {"scene": target, "project": _ser_project(p)}


@router.post("/projects/{project_id}/scenes/{scene_no}/generate-audio")
def gen_scene_audio(project_id: int, scene_no: int, db: Session = Depends(get_db)):
    p = db.query(RewriteProject).filter(RewriteProject.id == project_id).first()
    if not p:
        raise HTTPException(404, "未找到项目")
    scenes = [dict(s) for s in (p.storyboard_scenes or [])]
    target = next((s for s in scenes if int(s.get("scene_no", 0)) == scene_no), None)
    if not target:
        raise HTTPException(404, "未找到分镜")
    target.update(generate_scene_audio(db, p, target))
    p.storyboard_scenes = scenes
    db.commit()
    db.refresh(p)
    return {"scene": target, "project": _ser_project(p)}


@router.post("/projects/{project_id}/scenes/{scene_no}/upload-audio")
async def upload_scene_audio(project_id: int, scene_no: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    p = db.query(RewriteProject).filter(RewriteProject.id == project_id).first()
    if not p:
        raise HTTPException(404, "未找到项目")
    ext = Path(file.filename or "voice.mp3").suffix.lower()
    if ext not in (".mp3", ".wav", ".m4a"):
        raise HTTPException(400, "请上传 MP3/WAV/M4A 音频文件")
    fname = f"p{p.id}_s{scene_no:02d}_up_{uuid.uuid4().hex[:5]}{ext}"
    out = GENERATED_DIR / fname
    out.write_bytes(await file.read())
    dur = probe_audio_duration(out)
    scenes = [dict(s) for s in (p.storyboard_scenes or [])]
    target = next((s for s in scenes if int(s.get("scene_no", 0)) == scene_no), None)
    if not target:
        raise HTTPException(404, "未找到分镜")
    target["audio_url"] = f"/media/generated/{fname}"
    target["audio_duration_sec"] = dur or float(target.get("duration_sec", 4.0))
    target["audio_status"] = "ready"
    target["audio_provider"] = "manual_upload (真人/剪映配音)"
    p.storyboard_scenes = scenes
    db.commit()
    db.refresh(p)
    return {"scene": target, "project": _ser_project(p)}


@router.post("/projects/{project_id}/generate-all-assets")
def gen_all_assets(project_id: int, kind: str = "both", db: Session = Depends(get_db)):
    p = db.query(RewriteProject).filter(RewriteProject.id == project_id).first()
    if not p:
        raise HTTPException(404, "未找到项目")
    book = db.query(Book).filter(Book.id == p.book_id).first() if p.book_id else None
    scenes = [dict(s) for s in (p.storyboard_scenes or [])]
    for sc in scenes:
        if kind in ("both", "image"):
            sc.update(generate_scene_image(db, p, sc, book))
        if kind in ("both", "audio"):
            sc.update(generate_scene_audio(db, p, sc))
    p.storyboard_scenes = scenes
    all_ready = all(sc.get("image_url") and sc.get("audio_url") for sc in scenes)
    if all_ready:
        p.status = "assets_ready"
    db.commit()
    db.refresh(p)
    return _ser_project(p)
