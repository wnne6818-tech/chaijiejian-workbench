from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import DB_PATH, get_system_capabilities
from ..database import get_db
from ..models import Book, PhraseBrick, ProviderSetting
from ..services.gateway import has_live_llm, test_provider_connection

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


class ProviderUpdatePayload(BaseModel):
    category: str
    provider_name: str = ""
    base_url: str = ""
    api_key: str = ""
    model_name: str = ""
    extra_config: Dict[str, Any] = {}
    is_active: bool = True


def _mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "****"
    return f"{key[:4]}…{key[-4:]}"


def _ser_provider(p: ProviderSetting) -> Dict[str, Any]:
    return {
        "id": p.id,
        "category": p.category,
        "provider_name": p.provider_name,
        "base_url": p.base_url or "",
        "has_api_key": bool(p.api_key),
        "api_key_masked": _mask_key(p.api_key or ""),
        "model_name": p.model_name or "",
        "extra_config": p.extra_config or {},
        "is_active": bool(p.is_active),
        "updated_at": p.updated_at.isoformat() if p.updated_at else "",
    }


@router.get("/providers")
def list_providers(db: Session = Depends(get_db)):
    rows = db.query(ProviderSetting).order_by(ProviderSetting.id.asc()).all()
    return [_ser_provider(r) for r in rows]


@router.put("/providers")
def save_providers(items: List[ProviderUpdatePayload], db: Session = Depends(get_db)):
    saved = []
    for item in items:
        row = db.query(ProviderSetting).filter(ProviderSetting.category == item.category).first()
        if not row:
            row = ProviderSetting(category=item.category)
            db.add(row)
        row.provider_name = item.provider_name
        row.base_url = item.base_url
        row.model_name = item.model_name
        row.extra_config = item.extra_config
        row.is_active = item.is_active
        # Keep existing API key if UI sent empty string or masked placeholder
        if item.api_key and "…" not in item.api_key and item.api_key != "****":
            row.api_key = item.api_key.strip()
        elif item.api_key == "__CLEAR__":
            row.api_key = ""
        saved.append(row)
    db.commit()
    return [_ser_provider(r) for r in db.query(ProviderSetting).order_by(ProviderSetting.id.asc()).all()]


@router.post("/providers/{category}/test")
def test_provider(category: str, db: Session = Depends(get_db)):
    row = db.query(ProviderSetting).filter(ProviderSetting.category == category).first()
    if not row:
        raise HTTPException(404, "未找到该类别配置")
    return test_provider_connection(row)


@router.get("/system-info")
def system_info(db: Session = Depends(get_db)):
    caps = get_system_capabilities()
    return {
        "mode": "live" if has_live_llm(db) else "demo",
        "capabilities": caps,
        "db_size_bytes": DB_PATH.stat().st_size if DB_PATH.exists() else 0,
        "counts": {
            "books": db.query(Book).count(),
            "bricks": db.query(PhraseBrick).count(),
        },
        "llm_presets": [
            {"id": "deepseek", "label": "DeepSeek", "base_url": "https://api.deepseek.com/v1", "model": "deepseek-chat"},
            {"id": "qwen", "label": "通义千问 (百炼)", "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "model": "qwen-plus"},
            {"id": "doubao", "label": "豆包 (火山方舟)", "base_url": "https://ark.cn-beijing.volces.com/api/v3", "model": "doubao-1-5-pro-32k"},
            {"id": "openai", "label": "OpenAI", "base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
            {"id": "gemini", "label": "Gemini 兼容", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-2.0-flash"},
            {"id": "ollama", "label": "Ollama 本地", "base_url": "http://127.0.0.1:11434/v1", "model": "qwen2.5:7b"},
        ],
        "image_presets": [
            {"id": "local_guofeng", "label": "内置东方国风引擎 (零成本)", "base_url": "", "model": "eastern-editorial-1080x1920"},
            {"id": "siliconflow", "label": "硅基流动 Flux", "base_url": "https://api.siliconflow.cn/v1", "model": "black-forest-labs/FLUX.1-schnell"},
            {"id": "openai", "label": "OpenAI Images", "base_url": "https://api.openai.com/v1", "model": "dall-e-3"},
            {"id": "jimeng", "label": "火山即梦 (OpenAI兼容网关)", "base_url": "", "model": "jimeng-2.1"},
            {"id": "comfyui", "label": "本地 ComfyUI", "base_url": "http://127.0.0.1:8188", "model": "workflow_9x16"},
        ],
        "asr_presets": [
            {"id": "siliconflow-asr", "label": "硅基流动 SenseVoiceSmall (国内直连)", "base_url": "https://api.siliconflow.cn/v1", "model": "FunAudioLLM/SenseVoiceSmall"},
            {"id": "openai-whisper", "label": "OpenAI Whisper", "base_url": "https://api.openai.com/v1", "model": "whisper-1"},
            {"id": "local-whisper", "label": "本地 Faster-Whisper API", "base_url": "http://127.0.0.1:8001/v1", "model": "whisper-1"},
        ],
    }


@router.get("/backup")
def download_backup(db: Session = Depends(get_db)):
    """Create a local zip backup of the SQLite database & non-secret JSON snapshots."""
    buf = io.BytesIO()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if DB_PATH.exists():
            zf.write(DB_PATH, arcname="workbench.db")
        books_snap = [
            {
                "id": b.id, "title": b.title, "author": b.author, "category": b.category,
                "price": b.price, "commission_rate": b.commission_rate,
                "toc_outline": b.toc_outline, "source_excerpts": b.source_excerpts,
            }
            for b in db.query(Book).all()
        ]
        bricks_snap = [
            {"id": br.id, "type": br.brick_type, "category": br.category, "title": br.title, "content": br.content}
            for br in db.query(PhraseBrick).all()
        ]
        zf.writestr("books_knowledge_snapshot.json", json.dumps(books_snap, ensure_ascii=False, indent=2))
        zf.writestr("phrase_bricks_snapshot.json", json.dumps(bricks_snap, ensure_ascii=False, indent=2))
        zf.writestr("README_备份说明.txt", f"拆解剪工作台本地备份\n时间：{ts}\n说明：含完整 SQLite 数据库（不含明文导出外部文件）、图书书摘知识库与话术乐高组件快照。\n")
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="chaijiejian_backup_{ts}.zip"'},
    )
