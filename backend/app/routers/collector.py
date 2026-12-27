from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import BenchmarkAccount, BenchmarkVideo, CollectionRule, CollectionRunLog
import json

from ..services.collector import (
    compute_virality_score,
    filter_local_videos_by_rule,
    generate_csv_template,
    generate_xlsx_template,
    get_mobile_capture_info,
    import_structured_file,
    ingest_webhook_payload,
    preview_structured_file,
    process_uploaded_media,
    run_collection_rule,
    smart_parse_text,
)

router = APIRouter(prefix="/api/v1/collector", tags=["collector"])


class AccountPayload(BaseModel):
    name: str
    wechat_id: str = ""
    category: str = "中医养生"
    followers: int = 0
    avg_likes: int = 0
    avg_shares: int = 0
    avg_views: int = 0
    est_gmv_30d: float = 0.0
    source_platform: str = "视频号"
    tags: List[str] = []
    notes: str = ""


class RulePayload(BaseModel):
    name: str
    rule_mode: str = "low_follower_gem"
    enabled: bool = True
    source_type: str = "demo_radar"
    endpoint_url: str = ""
    request_headers: Dict[str, str] = {}
    categories: List[str] = []
    min_followers: int = 0
    max_followers: int = 500000
    min_likes: int = 0
    min_shares: int = 0
    min_favorites: int = 0
    min_gmv_30d: float = 0.0
    min_price: float = 0.0
    max_price: float = 300.0
    min_virality_score: float = 65.0
    keywords: List[str] = []
    has_product_cart: bool = True
    schedule_cron: str = "0 8 * * *"


class VideoCreatePayload(BaseModel):
    title: str
    author_name: str = ""
    category: str = "中医养生"
    video_url: str = ""
    duration_sec: float = 65.0
    views: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    favorites: int = 0
    est_sales: int = 0
    book_price: float = 39.8
    has_cart: bool = True
    book_mentioned: str = ""
    transcript: str
    followers: int = 20000


def _ser_account(a: BenchmarkAccount) -> Dict[str, Any]:
    return {
        "id": a.id,
        "name": a.name,
        "wechat_id": a.wechat_id,
        "category": a.category,
        "followers": a.followers,
        "avg_likes": a.avg_likes,
        "avg_shares": a.avg_shares,
        "avg_views": a.avg_views,
        "est_gmv_30d": a.est_gmv_30d,
        "source_platform": a.source_platform,
        "tags": a.tags or [],
        "status": a.status,
        "last_synced_at": a.last_synced_at.isoformat() if a.last_synced_at else "",
        "notes": a.notes or "",
    }


def _ser_rule(r: CollectionRule) -> Dict[str, Any]:
    return {
        "id": r.id,
        "name": r.name,
        "rule_mode": r.rule_mode,
        "enabled": r.enabled,
        "source_type": r.source_type,
        "endpoint_url": r.endpoint_url or "",
        "request_headers": r.request_headers or {},
        "categories": r.categories or [],
        "min_followers": r.min_followers,
        "max_followers": r.max_followers,
        "min_likes": r.min_likes,
        "min_shares": r.min_shares,
        "min_favorites": r.min_favorites,
        "min_gmv_30d": r.min_gmv_30d,
        "min_price": r.min_price,
        "max_price": r.max_price,
        "min_virality_score": r.min_virality_score,
        "keywords": r.keywords or [],
        "has_product_cart": r.has_product_cart,
        "schedule_cron": r.schedule_cron,
        "last_run_at": r.last_run_at.isoformat() if r.last_run_at else "",
        "last_matched_count": r.last_matched_count or 0,
    }


def _ser_video(v: BenchmarkVideo) -> Dict[str, Any]:
    return {
        "id": v.id,
        "account_id": v.account_id,
        "rule_id": v.rule_id,
        "title": v.title,
        "author_name": v.author_name,
        "category": v.category,
        "video_url": v.video_url or "",
        "cover_url": v.cover_url or "",
        "duration_sec": v.duration_sec,
        "publish_time": v.publish_time,
        "views": v.views,
        "likes": v.likes,
        "comments": v.comments,
        "shares": v.shares,
        "favorites": v.favorites,
        "est_sales": v.est_sales,
        "est_gmv": v.est_gmv,
        "book_price": v.book_price,
        "has_cart": v.has_cart,
        "book_mentioned": v.book_mentioned or "",
        "transcript": v.transcript or "",
        "transcript_source": v.transcript_source,
        "virality_score": v.virality_score,
        "status": v.status,
        "raw_meta": v.raw_meta or {},
        "created_at": v.created_at.isoformat() if v.created_at else "",
    }


# --- Accounts ---
@router.get("/accounts")
def list_accounts(db: Session = Depends(get_db)):
    return [_ser_account(a) for a in db.query(BenchmarkAccount).order_by(BenchmarkAccount.est_gmv_30d.desc()).all()]


@router.post("/accounts")
def create_account(payload: AccountPayload, db: Session = Depends(get_db)):
    acc = BenchmarkAccount(**payload.model_dump())
    db.add(acc)
    db.commit()
    db.refresh(acc)
    return _ser_account(acc)


@router.put("/accounts/{account_id}")
def update_account(account_id: int, payload: AccountPayload, db: Session = Depends(get_db)):
    acc = db.query(BenchmarkAccount).filter(BenchmarkAccount.id == account_id).first()
    if not acc:
        raise HTTPException(404, "未找到对标账号")
    for k, v in payload.model_dump().items():
        setattr(acc, k, v)
    db.commit()
    db.refresh(acc)
    return _ser_account(acc)


@router.delete("/accounts/{account_id}")
def delete_account(account_id: int, db: Session = Depends(get_db)):
    acc = db.query(BenchmarkAccount).filter(BenchmarkAccount.id == account_id).first()
    if not acc:
        raise HTTPException(404, "未找到对标账号")
    db.delete(acc)
    db.commit()
    return {"ok": True}


# --- Rules ---
@router.get("/rules")
def list_rules(db: Session = Depends(get_db)):
    return [_ser_rule(r) for r in db.query(CollectionRule).order_by(CollectionRule.id.asc()).all()]


@router.post("/rules")
def create_rule(payload: RulePayload, db: Session = Depends(get_db)):
    r = CollectionRule(**payload.model_dump())
    db.add(r)
    db.commit()
    db.refresh(r)
    return _ser_rule(r)


@router.put("/rules/{rule_id}")
def update_rule(rule_id: int, payload: RulePayload, db: Session = Depends(get_db)):
    r = db.query(CollectionRule).filter(CollectionRule.id == rule_id).first()
    if not r:
        raise HTTPException(404, "未找到采集规则")
    for k, v in payload.model_dump().items():
        setattr(r, k, v)
    db.commit()
    db.refresh(r)
    return _ser_rule(r)


@router.delete("/rules/{rule_id}")
def delete_rule(rule_id: int, db: Session = Depends(get_db)):
    r = db.query(CollectionRule).filter(CollectionRule.id == rule_id).first()
    if not r:
        raise HTTPException(404, "未找到采集规则")
    db.delete(r)
    db.commit()
    return {"ok": True}


@router.post("/rules/{rule_id}/run")
def execute_rule(rule_id: int, db: Session = Depends(get_db)):
    r = db.query(CollectionRule).filter(CollectionRule.id == rule_id).first()
    if not r:
        raise HTTPException(404, "未找到采集规则")
    return run_collection_rule(db, r)


@router.post("/rules/{rule_id}/filter-local")
def filter_local_by_rule(rule_id: int, db: Session = Depends(get_db)):
    r = db.query(CollectionRule).filter(CollectionRule.id == rule_id).first()
    if not r:
        raise HTTPException(404, "未找到采集规则")
    return filter_local_videos_by_rule(db, r)


@router.get("/runs")
def list_runs(db: Session = Depends(get_db)):
    rows = db.query(CollectionRunLog).order_by(CollectionRunLog.id.desc()).limit(30).all()
    return [
        {
            "id": lg.id,
            "rule_id": lg.rule_id,
            "source": lg.source,
            "fetched_count": lg.fetched_count,
            "matched_count": lg.matched_count,
            "saved_count": lg.saved_count,
            "status": lg.status,
            "summary": lg.summary,
            "created_at": lg.created_at.isoformat() if lg.created_at else "",
        }
        for lg in rows
    ]


# --- Videos ---
@router.get("/videos")
def list_videos(
    category: Optional[str] = None,
    status: Optional[str] = None,
    min_likes: int = 0,
    min_shares: int = 0,
    min_virality: float = 0.0,
    q: Optional[str] = None,
    sort_by: str = "virality_score",
    db: Session = Depends(get_db),
):
    query = db.query(BenchmarkVideo)
    if category:
        query = query.filter(BenchmarkVideo.category == category)
    if status:
        query = query.filter(BenchmarkVideo.status == status)
    if min_likes > 0:
        query = query.filter(BenchmarkVideo.likes >= min_likes)
    if min_shares > 0:
        query = query.filter(BenchmarkVideo.shares >= min_shares)
    if min_virality > 0:
        query = query.filter(BenchmarkVideo.virality_score >= min_virality)

    order_col = {
        "shares": BenchmarkVideo.shares.desc(),
        "favorites": BenchmarkVideo.favorites.desc(),
        "est_gmv": BenchmarkVideo.est_gmv.desc(),
        "latest": BenchmarkVideo.id.desc(),
    }.get(sort_by, BenchmarkVideo.virality_score.desc())

    rows = query.order_by(order_col).all()
    if q:
        ql = q.strip().lower()
        rows = [
            v for v in rows
            if ql in (v.title or "").lower()
            or ql in (v.transcript or "").lower()
            or ql in (v.author_name or "").lower()
            or ql in (v.book_mentioned or "").lower()
        ]
    return [_ser_video(v) for v in rows]


@router.post("/videos")
def create_video(payload: VideoCreatePayload, db: Session = Depends(get_db)):
    score = compute_virality_score(
        payload.views, payload.likes, payload.shares, payload.favorites, payload.comments, payload.followers, payload.has_cart
    )
    v = BenchmarkVideo(
        title=payload.title,
        author_name=payload.author_name,
        category=payload.category,
        video_url=payload.video_url,
        duration_sec=payload.duration_sec,
        views=payload.views,
        likes=payload.likes,
        comments=payload.comments,
        shares=payload.shares,
        favorites=payload.favorites,
        est_sales=payload.est_sales,
        est_gmv=round(payload.est_sales * payload.book_price, 2),
        book_price=payload.book_price,
        has_cart=payload.has_cart,
        book_mentioned=payload.book_mentioned,
        transcript=payload.transcript,
        transcript_source="manual",
        virality_score=score,
        status="new",
    )
    db.add(v)
    db.commit()
    db.refresh(v)
    return _ser_video(v)


@router.delete("/videos/{video_id}")
def delete_video(video_id: int, db: Session = Depends(get_db)):
    v = db.query(BenchmarkVideo).filter(BenchmarkVideo.id == video_id).first()
    if not v:
        raise HTTPException(404, "未找到对标素材")
    db.delete(v)
    db.commit()
    return {"ok": True}


# --- Import / Webhook / Media ASR ---
@router.get("/import/template")
def download_import_template():
    csv_text = generate_csv_template()
    return Response(
        content=csv_text.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="chaijiejian_import_template.csv"'},
    )


@router.get("/import/template-xlsx")
def download_import_template_xlsx():
    xlsx_bytes = generate_xlsx_template()
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="chaijiejian_import_template.xlsx"'},
    )


@router.post("/import/preview")
async def preview_import_file(file: UploadFile = File(...)):
    content = await file.read()
    if not content:
        raise HTTPException(400, "上传文件为空")
    try:
        return preview_structured_file(file.filename or "import.csv", content)
    except Exception as exc:
        raise HTTPException(400, str(exc))


@router.post("/import/file")
async def import_file(
    platform_hint: str = Form("通用模板"),
    column_mapping: str = Form(""),
    apply_rule_id: Optional[int] = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    content = await file.read()
    parsed_map: Optional[Dict[str, str]] = None
    if column_mapping and column_mapping.strip():
        try:
            loaded = json.loads(column_mapping)
            if isinstance(loaded, dict):
                parsed_map = {str(k): str(v) for k, v in loaded.items() if v}
        except Exception:
            raise HTTPException(400, "列映射 JSON 格式无效")
    try:
        return import_structured_file(
            db,
            file.filename or "import.csv",
            content,
            platform_hint=platform_hint,
            column_mapping=parsed_map,
            apply_rule_id=apply_rule_id,
        )
    except Exception as exc:
        raise HTTPException(400, str(exc))


@router.get("/mobile-info")
def mobile_info(frontend_port: int = 5173, custom_host: str = ""):
    return get_mobile_capture_info(frontend_port=frontend_port, custom_host=custom_host)


class SmartParsePayload(BaseModel):
    raw_text: str


@router.post("/smart-parse")
def smart_parse(payload: SmartParsePayload):
    return smart_parse_text(payload.raw_text)


@router.post("/ingest/webhook")
def ingest_webhook(payload: Dict[str, Any], db: Session = Depends(get_db)):
    return ingest_webhook_payload(db, payload)


@router.post("/upload-media")
async def upload_media(
    title: str = Form(""),
    author_name: str = Form("本地上传视频"),
    category: str = Form("中医养生"),
    book_mentioned: str = Form(""),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    content = await file.read()
    if not content:
        raise HTTPException(400, "上传文件为空")
    return process_uploaded_media(
        db=db,
        file_bytes=content,
        filename=file.filename or "upload.mp4",
        title=title,
        author_name=author_name,
        category=category,
        book_mentioned=book_mentioned,
    )
