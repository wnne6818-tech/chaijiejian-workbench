from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import BenchmarkVideo, CopyAnalysis
from ..services.analyzer import analyze_video
from ..services.compliance import check_compliance, compute_similarity, sanitize_copy

router = APIRouter(prefix="/api/v1/analysis", tags=["analysis"])


class TextPayload(BaseModel):
    text: str
    source_text: str = ""


def _ser_analysis(a: CopyAnalysis) -> Dict[str, Any]:
    vid = a.video
    return {
        "id": a.id,
        "video_id": a.video_id,
        "video_title": vid.title if vid else "",
        "video_category": vid.category if vid else "",
        "video_author": vid.author_name if vid else "",
        "video_transcript": vid.transcript if vid else "",
        "video_book": vid.book_mentioned if vid else "",
        "video_shares": vid.shares if vid else 0,
        "video_favorites": vid.favorites if vid else 0,
        "video_likes": vid.likes if vid else 0,
        "video_virality": vid.virality_score if vid else 0,
        "hook_type": a.hook_type,
        "hook_text": a.hook_text,
        "hook_score": a.hook_score,
        "target_persona": a.target_persona,
        "social_currency": a.social_currency,
        "emotion_curve": a.emotion_curve or [],
        "structure_segments": a.structure_segments or [],
        "reusable_formula": a.reusable_formula,
        "formula_template": a.formula_template,
        "winning_factors": a.winning_factors or [],
        "compliance_risks": a.compliance_risks or {},
        "overall_score": a.overall_score,
        "model_used": a.model_used,
        "created_at": a.created_at.isoformat() if a.created_at else "",
    }


@router.get("")
def list_analyses(db: Session = Depends(get_db)):
    rows = db.query(CopyAnalysis).order_by(CopyAnalysis.id.desc()).all()
    return [_ser_analysis(a) for a in rows]


@router.get("/{analysis_id}")
def get_analysis(analysis_id: int, db: Session = Depends(get_db)):
    a = db.query(CopyAnalysis).filter(CopyAnalysis.id == analysis_id).first()
    if not a:
        raise HTTPException(404, "未找到拆解报告")
    return _ser_analysis(a)


@router.post("/video/{video_id}")
def run_analysis(video_id: int, db: Session = Depends(get_db)):
    v = db.query(BenchmarkVideo).filter(BenchmarkVideo.id == video_id).first()
    if not v:
        raise HTTPException(404, "未找到对标视频")
    res = analyze_video(db, v)
    return {
        "analysis": _ser_analysis(res["analysis"]),
        "bricks_added": res["bricks_added"],
        "mode": res["mode"],
    }


@router.post("/compliance-check")
def compliance_check(payload: TextPayload):
    res = check_compliance(payload.text)
    if payload.source_text:
        res["similarity"] = compute_similarity(payload.source_text, payload.text)
    return res


@router.post("/sanitize")
def sanitize(payload: TextPayload):
    return sanitize_copy(payload.text)
