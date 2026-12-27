from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import BGM_DIR, DEFAULT_DISCLAIMER_TEXT
from ..database import get_db
from ..models import Book, PhraseBrick
from ..services.bgm_gen import list_bgm_tracks
from ..services.compliance import check_compliance

router = APIRouter(prefix="/api/v1/assets", tags=["assets"])


class BrickPayload(BaseModel):
    brick_type: str = "hook"  # hook / transition / proof / cta / disclaimer
    category: str = "中医养生"
    title: str
    content: str
    tags: List[str] = []
    score: float = 85.0
    owner_tag: str = "主理人"


def _ser_brick(b: PhraseBrick) -> Dict[str, Any]:
    return {
        "id": b.id,
        "brick_type": b.brick_type,
        "category": b.category,
        "title": b.title,
        "content": b.content,
        "source_video_id": b.source_video_id,
        "source_analysis_id": b.source_analysis_id,
        "tags": b.tags or [],
        "usage_count": b.usage_count or 0,
        "score": b.score,
        "is_compliant": b.is_compliant,
        "owner_tag": b.owner_tag or "主理人",
        "created_at": b.created_at.isoformat() if b.created_at else "",
    }


@router.get("/bricks")
def list_bricks(brick_type: Optional[str] = None, category: Optional[str] = None, q: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(PhraseBrick)
    if brick_type:
        query = query.filter(PhraseBrick.brick_type == brick_type)
    if category:
        query = query.filter(PhraseBrick.category == category)
    rows = query.order_by(PhraseBrick.score.desc(), PhraseBrick.id.desc()).all()
    if q:
        ql = q.strip().lower()
        rows = [b for b in rows if ql in b.title.lower() or ql in b.content.lower()]
    return [_ser_brick(b) for b in rows]


@router.post("/bricks")
def create_brick(payload: BrickPayload, db: Session = Depends(get_db)):
    comp = check_compliance(payload.content)
    b = PhraseBrick(**payload.model_dump(), is_compliant=not comp["has_high_risk"])
    db.add(b)
    db.commit()
    db.refresh(b)
    return _ser_brick(b)


@router.put("/bricks/{brick_id}")
def update_brick(brick_id: int, payload: BrickPayload, db: Session = Depends(get_db)):
    b = db.query(PhraseBrick).filter(PhraseBrick.id == brick_id).first()
    if not b:
        raise HTTPException(404, "未找到话术组件")
    for k, v in payload.model_dump().items():
        setattr(b, k, v)
    b.is_compliant = not check_compliance(payload.content)["has_high_risk"]
    db.commit()
    db.refresh(b)
    return _ser_brick(b)


@router.delete("/bricks/{brick_id}")
def delete_brick(brick_id: int, db: Session = Depends(get_db)):
    b = db.query(PhraseBrick).filter(PhraseBrick.id == brick_id).first()
    if not b:
        raise HTTPException(404, "未找到话术组件")
    db.delete(b)
    db.commit()
    return {"ok": True}


@router.get("/bgm")
def get_bgm_list():
    return list_bgm_tracks()


@router.post("/bgm/upload")
async def upload_bgm(file: UploadFile = File(...)):
    ext = Path(file.filename or "music.mp3").suffix.lower()
    if ext not in (".wav", ".mp3", ".m4a"):
        raise HTTPException(400, "请上传 MP3 / WAV / M4A 配乐文件")
    safe_stem = Path(file.filename or "custom").stem[:24].replace(" ", "_")
    fname = f"custom_{safe_stem}_{uuid.uuid4().hex[:4]}{ext}"
    (BGM_DIR / fname).write_bytes(await file.read())
    return {"filename": fname, "url": f"/media/bgm/{fname}", "tracks": list_bgm_tracks()}


@router.get("/covers")
def list_covers_and_disclaimers(db: Session = Depends(get_db)):
    books = db.query(Book).order_by(Book.id.asc()).all()
    return {
        "covers": [
            {"book_id": b.id, "title": b.title, "category": b.category, "cover_url": b.cover_url or ""}
            for b in books
        ],
        "disclaimers": [
            {"label": "养生图书通用免责（推荐）", "text": DEFAULT_DISCLAIMER_TEXT},
            {"label": "食疗节气温和提醒", "text": "食材搭配源自传统典籍分享，体质各异请按需参考"},
            {"label": "国学历史人文说明", "text": "内容系历史典籍阅读心得，仅供文化交流分享"},
        ],
    }
