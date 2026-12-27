from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import get_system_capabilities
from ..database import get_db
from ..models import (
    BenchmarkAccount,
    BenchmarkVideo,
    Book,
    CollectionRunLog,
    CopyAnalysis,
    PhraseBrick,
    PublishRecord,
    RenderJob,
    RewriteProject,
)
from ..services.gateway import has_live_llm

router = APIRouter(prefix="/api/v1", tags=["dashboard"])


@router.get("/health")
def health():
    return {"status": "ok", "service": "chaijiejian-workbench"}


@router.get("/dashboard/overview")
def dashboard_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    books_count = db.query(Book).count()
    accounts_count = db.query(BenchmarkAccount).count()
    videos_count = db.query(BenchmarkVideo).count()
    new_videos_count = db.query(BenchmarkVideo).filter(BenchmarkVideo.status == "new").count()
    analyses_count = db.query(CopyAnalysis).count()
    bricks_count = db.query(PhraseBrick).count()
    projects_count = db.query(RewriteProject).count()
    rendered_count = db.query(RenderJob).filter(RenderJob.output_type == "mp4", RenderJob.status == "completed").count()
    drafts_count = db.query(RenderJob).filter(RenderJob.output_type == "jianying_draft", RenderJob.status == "completed").count()

    pub_totals = db.query(
        func.coalesce(func.sum(PublishRecord.views), 0),
        func.coalesce(func.sum(PublishRecord.orders), 0),
        func.coalesce(func.sum(PublishRecord.gmv), 0.0),
        func.coalesce(func.sum(PublishRecord.commission_income), 0.0),
        func.coalesce(func.sum(PublishRecord.shares), 0),
    ).first()

    # Hook ROI summary
    hook_rows = (
        db.query(
            PublishRecord.hook_type,
            func.count(PublishRecord.id),
            func.coalesce(func.sum(PublishRecord.views), 0),
            func.coalesce(func.sum(PublishRecord.shares), 0),
            func.coalesce(func.sum(PublishRecord.gmv), 0.0),
            func.coalesce(func.sum(PublishRecord.commission_income), 0.0),
        )
        .group_by(PublishRecord.hook_type)
        .all()
    )
    top_hooks = [
        {
            "hook_type": r[0],
            "count": r[1],
            "views": r[2],
            "share_rate": round((r[3] / max(1, r[2])) * 100, 2),
            "gmv": round(float(r[4]), 2),
            "commission": round(float(r[5]), 2),
        }
        for r in sorted(hook_rows, key=lambda x: float(x[4]), reverse=True)
    ]

    top_videos = [
        {
            "id": v.id,
            "title": v.title,
            "author_name": v.author_name,
            "category": v.category,
            "shares": v.shares,
            "favorites": v.favorites,
            "likes": v.likes,
            "est_gmv": v.est_gmv,
            "virality_score": v.virality_score,
            "status": v.status,
            "book_mentioned": v.book_mentioned,
        }
        for v in db.query(BenchmarkVideo).order_by(BenchmarkVideo.virality_score.desc()).limit(5).all()
    ]

    recent_runs = [
        {
            "id": lg.id,
            "source": lg.source,
            "fetched_count": lg.fetched_count,
            "matched_count": lg.matched_count,
            "saved_count": lg.saved_count,
            "status": lg.status,
            "summary": lg.summary,
            "created_at": lg.created_at.isoformat() if lg.created_at else "",
        }
        for lg in db.query(CollectionRunLog).order_by(CollectionRunLog.id.desc()).limit(4).all()
    ]

    high_risk_projects = db.query(RewriteProject).filter(RewriteProject.has_high_risk.is_(True)).count()

    return {
        "mode": "live" if has_live_llm(db) else "demo",
        "capabilities": get_system_capabilities(),
        "funnel": [
            {"key": "books", "label": "选品知识库", "count": books_count, "hint": "含原书目录/书摘"},
            {"key": "videos", "label": "对标素材池", "count": videos_count, "hint": f"{new_videos_count} 条待人工拆解"},
            {"key": "analyses", "label": "已拆解爆款", "count": analyses_count, "hint": f"沉淀 {bricks_count} 个乐高组件"},
            {"key": "projects", "label": "二创脚本库", "count": projects_count, "hint": f"{high_risk_projects} 条高危待改写"},
            {"key": "renders", "label": "已出成片", "count": rendered_count, "hint": f"另有 {drafts_count} 份剪映草稿"},
        ],
        "kpis": {
            "accounts_count": accounts_count,
            "bricks_count": bricks_count,
            "total_views": int(pub_totals[0]),
            "total_orders": int(pub_totals[1]),
            "total_gmv": round(float(pub_totals[2]), 2),
            "total_commission": round(float(pub_totals[3]), 2),
            "avg_share_rate": round((int(pub_totals[4]) / max(1, int(pub_totals[0]))) * 100, 2),
        },
        "top_hooks": top_hooks,
        "top_videos": top_videos,
        "recent_runs": recent_runs,
    }
