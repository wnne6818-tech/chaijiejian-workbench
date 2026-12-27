from __future__ import annotations

import csv
import io
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import VISUAL_STYLES
from ..database import get_db
from ..models import Book, PublishRecord

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


class RecordPayload(BaseModel):
    project_id: Optional[int] = None
    book_id: Optional[int] = None
    render_job_id: Optional[int] = None
    account_name: str = "主理人国学书房"
    hook_type: str = "痛点直击"
    visual_style: str = "seasonal_herbs"
    published_at: str = ""
    views: int = 0
    completion_rate: float = 0.0
    likes: int = 0
    shares: int = 0
    favorites: int = 0
    comments: int = 0
    product_clicks: int = 0
    orders: int = 0
    gmv: float = 0.0
    commission_income: float = 0.0
    owner_tag: str = "主理人"
    notes: str = ""


def _ser_record(r: PublishRecord, book_map: Dict[int, str]) -> Dict[str, Any]:
    share_rate = round((r.shares / max(1, r.views)) * 100, 2) if r.views else 0.0
    ctr = round((r.product_clicks / max(1, r.views)) * 100, 2) if r.views else 0.0
    cvr = round((r.orders / max(1, r.product_clicks)) * 100, 2) if r.product_clicks else 0.0
    return {
        "id": r.id,
        "project_id": r.project_id,
        "book_id": r.book_id,
        "book_title": book_map.get(r.book_id, "未关联图书"),
        "account_name": r.account_name,
        "hook_type": r.hook_type,
        "visual_style": r.visual_style,
        "visual_style_label": VISUAL_STYLES.get(r.visual_style, {}).get("label", r.visual_style),
        "published_at": r.published_at,
        "views": r.views,
        "completion_rate": r.completion_rate,
        "likes": r.likes,
        "shares": r.shares,
        "favorites": r.favorites,
        "comments": r.comments,
        "product_clicks": r.product_clicks,
        "orders": r.orders,
        "gmv": r.gmv,
        "commission_income": r.commission_income,
        "share_rate": share_rate,
        "ctr": ctr,
        "cvr": cvr,
        "owner_tag": r.owner_tag or "主理人",
        "notes": r.notes or "",
    }


@router.get("/records")
def list_records(db: Session = Depends(get_db)):
    book_map = {b.id: b.title for b in db.query(Book).all()}
    rows = db.query(PublishRecord).order_by(PublishRecord.id.desc()).all()
    return [_ser_record(r, book_map) for r in rows]


@router.post("/records")
def create_record(payload: RecordPayload, db: Session = Depends(get_db)):
    data = payload.model_dump()
    if data["commission_income"] == 0 and data["gmv"] > 0 and data["book_id"]:
        b = db.query(Book).filter(Book.id == data["book_id"]).first()
        if b:
            data["commission_income"] = round(data["gmv"] * (b.commission_rate or 0.4), 2)
    r = PublishRecord(**data)
    db.add(r)
    db.commit()
    db.refresh(r)
    book_map = {b.id: b.title for b in db.query(Book).all()}
    return _ser_record(r, book_map)


@router.delete("/records/{record_id}")
def delete_record(record_id: int, db: Session = Depends(get_db)):
    r = db.query(PublishRecord).filter(PublishRecord.id == record_id).first()
    if not r:
        raise HTTPException(404, "未找到复盘记录")
    db.delete(r)
    db.commit()
    return {"ok": True}


@router.post("/import-csv")
async def import_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    raw = await file.read()
    text = ""
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if not text:
        raise HTTPException(400, "无法识别文件编码")
    reader = csv.DictReader(io.StringIO(text))
    books_by_title = {b.title: b.id for b in db.query(Book).all()}
    added = 0
    for row in reader:
        bt = (row.get("图书") or row.get("book_title") or "").strip()
        rec = PublishRecord(
            book_id=books_by_title.get(bt),
            account_name=(row.get("账号") or row.get("account_name") or "主理人国学书房").strip(),
            hook_type=(row.get("钩子类型") or row.get("hook_type") or "痛点直击").strip(),
            visual_style=(row.get("画风") or row.get("visual_style") or "seasonal_herbs").strip(),
            published_at=(row.get("发布日期") or row.get("published_at") or "").strip(),
            views=int(float(row.get("播放量") or row.get("views") or 0)),
            completion_rate=float(row.get("完播率") or row.get("completion_rate") or 0),
            shares=int(float(row.get("转发") or row.get("shares") or 0)),
            favorites=int(float(row.get("收藏") or row.get("favorites") or 0)),
            likes=int(float(row.get("点赞") or row.get("likes") or 0)),
            product_clicks=int(float(row.get("点击") or row.get("product_clicks") or 0)),
            orders=int(float(row.get("成交单数") or row.get("orders") or 0)),
            gmv=float(row.get("GMV") or row.get("gmv") or 0),
            commission_income=float(row.get("佣金") or row.get("commission_income") or 0),
            notes=(row.get("备注") or row.get("notes") or "").strip(),
        )
        db.add(rec)
        added += 1
    db.commit()
    return {"added": added}


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    rows = db.query(PublishRecord).all()
    book_map = {b.id: b.title for b in db.query(Book).all()}

    def _agg(key_fn):
        bucket: Dict[str, Dict[str, float]] = {}
        for r in rows:
            k = key_fn(r)
            item = bucket.setdefault(k, {"key": k, "count": 0, "views": 0, "shares": 0, "orders": 0, "gmv": 0.0, "commission": 0.0, "comp_sum": 0.0})
            item["count"] += 1
            item["views"] += r.views or 0
            item["shares"] += r.shares or 0
            item["orders"] += r.orders or 0
            item["gmv"] += float(r.gmv or 0)
            item["commission"] += float(r.commission_income or 0)
            item["comp_sum"] += float(r.completion_rate or 0)
        out = []
        for item in bucket.values():
            v = max(1, item["views"])
            out.append({
                "key": item["key"],
                "count": int(item["count"]),
                "views": int(item["views"]),
                "share_rate": round(item["shares"] / v * 100, 2),
                "avg_completion": round(item["comp_sum"] / max(1, item["count"]), 1),
                "orders": int(item["orders"]),
                "gmv": round(item["gmv"], 2),
                "commission": round(item["commission"], 2),
                "epv": round(item["gmv"] / v * 1000, 1),  # GMV per 1000 views
            })
        out.sort(key=lambda x: x["gmv"], reverse=True)
        return out

    by_hook = _agg(lambda r: r.hook_type or "未分类")
    by_book = _agg(lambda r: book_map.get(r.book_id, "未关联图书"))
    by_style = _agg(lambda r: VISUAL_STYLES.get(r.visual_style, {}).get("label", r.visual_style))

    total_views = sum(r.views or 0 for r in rows)
    total_gmv = round(sum(float(r.gmv or 0) for r in rows), 2)
    total_comm = round(sum(float(r.commission_income or 0) for r in rows), 2)
    total_orders = sum(r.orders or 0 for r in rows)
    insights: List[str] = []
    if by_hook:
        insights.append(f"当前 GMV 贡献最高钩子为「{by_hook[0]['key']}」（¥{by_hook[0]['gmv']:.0f}，平均转发率 {by_hook[0]['share_rate']}%）。")
    if by_style:
        insights.append(f"表现最佳视觉画风为「{by_style[0]['key']}」（千次播放产值 ¥{by_style[0]['epv']:.1f}）。")
    if by_book:
        insights.append(f"建议优先围绕《{by_book[0]['key']}》做「一书三视角裂变」并复用高转发话术组件。")

    return {
        "totals": {
            "count": len(rows),
            "views": total_views,
            "orders": total_orders,
            "gmv": total_gmv,
            "commission": total_comm,
        },
        "by_hook": by_hook,
        "by_book": by_book,
        "by_style": by_style,
        "insights": insights,
    }
