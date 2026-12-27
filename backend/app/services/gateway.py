from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, Optional

import httpx
from sqlalchemy.orm import Session

from ..models import ProviderSetting


ENV_FALLBACKS = {
    "llm": {
        "api_key": ("LLM_API_KEY", "DEEPSEEK_API_KEY", "OPENAI_API_KEY"),
        "base_url": ("LLM_BASE_URL",),
        "model": ("LLM_MODEL",),
    },
    "image": {
        "api_key": ("IMAGE_API_KEY", "OPENAI_API_KEY", "SILICONFLOW_API_KEY"),
        "base_url": ("IMAGE_BASE_URL",),
        "model": ("IMAGE_MODEL",),
    },
    "tts": {
        "api_key": ("TTS_API_KEY", "OPENAI_API_KEY"),
        "base_url": ("TTS_BASE_URL",),
        "model": ("TTS_MODEL",),
    },
    "asr": {
        "api_key": ("ASR_API_KEY", "OPENAI_API_KEY"),
        "base_url": ("ASR_BASE_URL",),
        "model": ("ASR_MODEL",),
    },
}


def get_active_provider(db: Session, category: str) -> Optional[Dict[str, Any]]:
    row = db.query(ProviderSetting).filter(ProviderSetting.category == category).first()
    env_cfg = ENV_FALLBACKS.get(category, {})

    def _first_env(keys):
        for k in keys:
            val = os.getenv(k, "").strip()
            if val:
                return val
        return ""

    if row:
        if not row.is_active:
            return None
        api_key = (row.api_key or "").strip() or _first_env(env_cfg.get("api_key", ()))
        base_url = (row.base_url or "").strip() or _first_env(env_cfg.get("base_url", ()))
        model_name = (row.model_name or "").strip() or _first_env(env_cfg.get("model", ()))
        return {
            "category": row.category,
            "provider_name": row.provider_name,
            "base_url": base_url.rstrip("/"),
            "api_key": api_key,
            "model_name": model_name,
            "extra_config": row.extra_config or {},
            "is_active": row.is_active,
        }

    api_key = _first_env(env_cfg.get("api_key", ()))
    if not api_key:
        return None
    return {
        "category": category,
        "provider_name": "env",
        "base_url": _first_env(env_cfg.get("base_url", ())).rstrip("/"),
        "api_key": api_key,
        "model_name": _first_env(env_cfg.get("model", ())),
        "extra_config": {},
        "is_active": True,
    }


def has_live_llm(db: Session) -> bool:
    p = get_active_provider(db, "llm")
    if not p:
        return False
    if p["api_key"]:
        return bool(p["base_url"] and p["model_name"])
    # Allow keyless local Ollama
    if "localhost:11434" in p["base_url"] or "127.0.0.1:11434" in p["base_url"]:
        return bool(p["model_name"])
    return False


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if m:
        return m.group(1).strip()
    # Extract outermost JSON object if extra commentary exists
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        return text[start : end + 1]
    return text


def chat_json_sync(
    db: Session,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.65,
    timeout: float = 45.0,
) -> Optional[Dict[str, Any]]:
    """Call an OpenAI-compatible chat completions endpoint and parse JSON.

    Returns None when no live provider is configured or the upstream call fails,
    allowing callers to smoothly fall back to the domain heuristic engine.
    """
    if not has_live_llm(db):
        return None
    p = get_active_provider(db, "llm")
    if not p:
        return None
    url = f"{p['base_url']}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if p["api_key"]:
        headers["Authorization"] = f"Bearer {p['api_key']}"
    payload = {
        "model": p["model_name"],
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(_strip_json_fences(content))
        if isinstance(parsed, dict):
            parsed["_mode"] = "live"
            parsed["_model_used"] = f"{p['provider_name']}/{p['model_name']}"
            return parsed
    except Exception:
        return None
    return None


def test_provider_connection(setting: ProviderSetting) -> Dict[str, Any]:
    cat = setting.category
    provider = (setting.provider_name or "").lower()
    base_url = (setting.base_url or "").strip().rstrip("/")
    api_key = (setting.api_key or "").strip()

    if cat == "image" and provider in ("local_guofeng", "local_studio", ""):
        return {"ok": True, "mode": "local", "message": "内置东方国风渲染引擎就绪（1080×1920 零API成本直出）"}
    if cat == "tts" and provider in ("edge-tts", "edge_tts", ""):
        try:
            import edge_tts  # noqa: F401
            return {"ok": True, "mode": "local", "message": "Edge-TTS 免费神经音色组件已安装（网络受限时自动切换本地节拍对齐音轨）"}
        except Exception as exc:
            return {"ok": False, "mode": "local", "message": f"未检测到 edge-tts: {exc}"}
    if cat == "collector":
        return {"ok": True, "mode": "local", "message": "双轨雷达 + CSV/JSON导入 + Chrome插件Webhook 已就绪"}

    if not base_url:
        return {"ok": False, "mode": "demo", "message": "未填写 Base URL，当前运行在本地演示/降级模式"}

    is_ollama = "11434" in base_url or "ollama" in provider
    is_comfy = "comfyui" in provider or ":8188" in base_url
    if not api_key and not is_ollama and not is_comfy:
        return {"ok": False, "mode": "demo", "message": "未填写 API Key，系统将自动使用本地演示与兜底引擎"}

    headers = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    probe_url = f"{base_url}/system_stats" if is_comfy else f"{base_url}/models"
    try:
        with httpx.Client(timeout=8.0) as client:
            r = client.get(probe_url, headers=headers)
        if r.status_code < 400:
            return {"ok": True, "mode": "live", "message": f"连接成功 (HTTP {r.status_code})，已具备实时调用能力"}
        return {"ok": False, "mode": "demo", "message": f"上游返回 HTTP {r.status_code}，请检查 Base URL 或 API Key"}
    except Exception as exc:
        return {"ok": False, "mode": "demo", "message": f"连接失败：{exc}"}
