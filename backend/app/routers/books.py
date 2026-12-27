from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import COVERS_DIR
from ..database import get_db
from ..models import BenchmarkVideo, Book

router = APIRouter(prefix="/api/v1/books", tags=["books"])


class BookPayload(BaseModel):
    title: str
    author: str = ""
    category: str = "中医养生"
    sub_tags: List[str] = []
    target_audience: str = "45-70岁注重健康与家庭修养的中老年群体"
    price: float = 39.8
    commission_rate: float = 0.40
    selling_points: List[str] = []
    golden_quotes: List[str] = []
    pain_points: List[str] = []
    toc_outline: str = ""
    source_excerpts: List[Dict[str, Any]] = []
    cover_url: str = ""
    product_link: str = ""
    owner_tag: str = "主理人"
    status: str = "active"
    notes: str = ""


class ExcerptParseRequest(BaseModel):
    chapter: str = "导入章节"
    raw_text: str


def _ser_book(b: Book) -> Dict[str, Any]:
    return {
        "id": b.id,
        "title": b.title,
        "author": b.author,
        "category": b.category,
        "sub_tags": b.sub_tags or [],
        "target_audience": b.target_audience,
        "price": b.price,
        "commission_rate": b.commission_rate,
        "est_commission": round((b.price or 0) * (b.commission_rate or 0), 2),
        "selling_points": b.selling_points or [],
        "golden_quotes": b.golden_quotes or [],
        "pain_points": b.pain_points or [],
        "toc_outline": b.toc_outline or "",
        "source_excerpts": b.source_excerpts or [],
        "cover_url": b.cover_url or "",
        "product_link": b.product_link or "",
        "owner_tag": b.owner_tag or "主理人",
        "status": b.status,
        "notes": b.notes or "",
        "created_at": b.created_at.isoformat() if b.created_at else "",
    }


@router.get("")
def list_books(category: Optional[str] = None, q: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(Book)
    if category:
        query = query.filter(Book.category == category)
    rows = query.order_by(Book.id.desc()).all()
    if q:
        ql = q.strip().lower()
        rows = [b for b in rows if ql in b.title.lower() or ql in (b.author or "").lower() or ql in (b.category or "").lower()]
    return [_ser_book(b) for b in rows]


@router.get("/{book_id}")
def get_book(book_id: int, db: Session = Depends(get_db)):
    b = db.query(Book).filter(Book.id == book_id).first()
    if not b:
        raise HTTPException(404, "未找到图书")
    return _ser_book(b)


@router.post("")
def create_book(payload: BookPayload, db: Session = Depends(get_db)):
    b = Book(**payload.model_dump())
    db.add(b)
    db.commit()
    db.refresh(b)
    return _ser_book(b)


@router.put("/{book_id}")
def update_book(book_id: int, payload: BookPayload, db: Session = Depends(get_db)):
    b = db.query(Book).filter(Book.id == book_id).first()
    if not b:
        raise HTTPException(404, "未找到图书")
    for k, v in payload.model_dump().items():
        setattr(b, k, v)
    db.commit()
    db.refresh(b)
    return _ser_book(b)


@router.delete("/{book_id}")
def delete_book(book_id: int, db: Session = Depends(get_db)):
    b = db.query(Book).filter(Book.id == book_id).first()
    if not b:
        raise HTTPException(404, "未找到图书")
    db.delete(b)
    db.commit()
    return {"ok": True}


def _chunk_excerpts(raw_text: str, chapter: str) -> List[Dict[str, Any]]:
    blocks = [blk.strip() for blk in re.split(r"\n{2,}", raw_text or "") if len(blk.strip()) >= 12]
    if not blocks and raw_text.strip():
        # Split long single block every ~180 chars on sentence boundary
        sents = re.split(r"(?<=[。！？])", raw_text.strip())
        cur = ""
        for s in sents:
            if len(cur) + len(s) > 180 and cur:
                blocks.append(cur.strip())
                cur = s
            else:
                cur += s
        if cur.strip():
            blocks.append(cur.strip())
    result = []
    for i, blk in enumerate(blocks[:30], start=1):
        title_hint = re.split(r"[，。！？：:\n]", blk)[0][:18]
        result.append({
            "id": f"ex_{uuid.uuid4().hex[:6]}",
            "chapter": chapter or f"片段 {i}",
            "title": title_hint or f"书摘片段 {i}",
            "content": blk,
            "tags": [chapter[:6]] if chapter else ["原文摘录"],
        })
    return result


@router.post("/{book_id}/excerpts/parse")
def parse_excerpts(book_id: int, req: ExcerptParseRequest, db: Session = Depends(get_db)):
    b = db.query(Book).filter(Book.id == book_id).first()
    if not b:
        raise HTTPException(404, "未找到图书")
    new_chunks = _chunk_excerpts(req.raw_text, req.chapter)
    existing = list(b.source_excerpts or [])
    existing.extend(new_chunks)
    b.source_excerpts = existing
    db.commit()
    db.refresh(b)
    return {"added": len(new_chunks), "book": _ser_book(b)}


@router.post("/{book_id}/excerpts/upload")
async def upload_excerpts_file(book_id: int, chapter: str = "上传原书TXT", file: UploadFile = File(...), db: Session = Depends(get_db)):
    b = db.query(Book).filter(Book.id == book_id).first()
    if not b:
        raise HTTPException(404, "未找到图书")
    content = await file.read()
    text = ""
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            text = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if not text:
        raise HTTPException(400, "无法解析文件编码，请上传 UTF-8 或 GBK .txt/.md 文件")
    chunks = _chunk_excerpts(text, chapter or Path(file.filename or "原书").stem)
    existing = list(b.source_excerpts or [])
    existing.extend(chunks)
    b.source_excerpts = existing
    db.commit()
    db.refresh(b)
    return {"added": len(chunks), "book": _ser_book(b)}


@router.post("/{book_id}/upload-cover")
async def upload_cover(book_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    b = db.query(Book).filter(Book.id == book_id).first()
    if not b:
        raise HTTPException(404, "未找到图书")
    ext = Path(file.filename or "cover.png").suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(400, "请上传 PNG/JPG/WEBP 格式的书封图片")
    filename = f"book_{book_id}_{uuid.uuid4().hex[:6]}{ext}"
    out = COVERS_DIR / filename
    out.write_bytes(await file.read())
    b.cover_url = f"/media/covers/{filename}"
    db.commit()
    db.refresh(b)
    return {"cover_url": b.cover_url, "book": _ser_book(b)}


@router.post("/from-video/{video_id}")
def create_book_from_video(video_id: int, db: Session = Depends(get_db)):
    v = db.query(BenchmarkVideo).filter(BenchmarkVideo.id == video_id).first()
    if not v:
        raise HTTPException(404, "未找到爆款视频")
    title = (v.book_mentioned or v.title[:16]).strip("《》 ")
    exists = db.query(Book).filter(Book.title == title).first()
    if exists:
        return {"created": False, "book": _ser_book(exists)}
    excerpt_content = (v.transcript or "")[:180]
    b = Book(
        title=title,
        author="待补充作者",
        category=v.category or "中医养生",
        price=v.book_price or 39.8,
        commission_rate=0.40,
        selling_points=["大字护眼排版", "白话精解通俗好懂", "对标爆款验证需求"],
        golden_quotes=[excerpt_content[:36]] if excerpt_content else [],
        pain_points=[v.title[:28]],
        source_excerpts=[{
            "id": f"ex_{uuid.uuid4().hex[:6]}",
            "chapter": "由爆款反建线索",
            "title": "请补充原书真实书摘",
            "content": excerpt_content or "待上传真实目录与原书书摘防AI幻觉",
            "tags": ["待核实"],
        }],
        notes=f"由对标视频 #{v.id}《{v.title}》一键反建，请补充真实目录与原书TXT书摘。",
    )
    db.add(b)
    db.commit()
    db.refresh(b)
    return {"created": True, "book": _ser_book(b)}
