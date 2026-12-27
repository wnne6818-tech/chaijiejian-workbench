from __future__ import annotations

import asyncio
import math
import re
import struct
import subprocess
import uuid
import wave
from pathlib import Path
from typing import Dict, Optional

import httpx
from sqlalchemy.orm import Session

from ..config import GENERATED_DIR, SENIOR_CHAR_PER_SEC, STANDARD_CHAR_PER_SEC, find_binary
from ..models import RewriteProject
from .gateway import get_active_provider


def probe_audio_duration(path: Path) -> float:
    ffprobe_bin = find_binary("ffprobe")
    if not ffprobe_bin or not path.exists():
        return 0.0
    try:
        r = subprocess.run(
            [
                ffprobe_bin,
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode == 0 and r.stdout.strip():
            return round(float(r.stdout.strip()), 2)
    except Exception:
        pass
    return 0.0


def estimate_narration_duration(text: str, senior_mode: bool = True) -> float:
    cps = SENIOR_CHAR_PER_SEC if senior_mode else STANDARD_CHAR_PER_SEC
    cleaned = re.sub(r"[\s，。！？；：、“”‘’（）()《》]", "", text or "")
    return round(max(2.6, len(cleaned) / cps), 2)


def _generate_fallback_paced_wav(text: str, out_path: Path, senior_mode: bool = True) -> float:
    """Offline fallback paced warm tonal cue WAV matching exact Chinese reading cadence."""
    dur = estimate_narration_duration(text, senior_mode)
    sr = 24000
    frames = int(dur * sr)
    # Soft warm cadence envelope (gentle breathing pulse ~2.2Hz, very unobtrusive)
    with wave.open(str(out_path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        buf = bytearray()
        two_pi = 2.0 * math.pi
        fade = int(min(frames // 4, 0.2 * sr))
        for i in range(frames):
            t = i / sr
            pulse = 0.55 + 0.45 * math.sin(two_pi * 2.1 * t)
            tone = (
                0.7 * math.sin(two_pi * 196.0 * t)
                + 0.3 * math.sin(two_pi * 293.66 * t)
            )
            env = 1.0
            if i < fade:
                env = i / max(1, fade)
            elif i > frames - fade:
                env = (frames - i) / max(1, fade)
            sample = tone * pulse * env * 0.05  # Soft placeholder cadence bed
            buf += struct.pack("<h", int(max(-32767, min(32767, sample * 32767))))
        wf.writeframes(buf)
    return dur


def _try_external_tts(db: Session, text: str, voice: str, out_path: Path) -> Optional[str]:
    p = get_active_provider(db, "tts")
    if not p:
        return None
    name = (p.get("provider_name") or "").lower()
    if name in ("edge-tts", "edge_tts", "local", ""):
        return None
    base_url = (p.get("base_url") or "").rstrip("/")
    api_key = (p.get("api_key") or "").strip()
    if not base_url or not api_key:
        return None
    try:
        with httpx.Client(timeout=30.0) as client:
            r = client.post(
                f"{base_url}/audio/speech",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": p.get("model_name") or "tts-1",
                    "input": text,
                    "voice": voice or "alloy",
                },
            )
            r.raise_for_status()
            out_path.write_bytes(r.content)
        return f"live:{p['provider_name']}"
    except Exception:
        return None


async def _edge_tts_save(text: str, voice: str, rate: str, out_path: Path):
    import edge_tts

    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await comm.save(str(out_path))


def _try_edge_tts(text: str, voice: str, senior_mode: bool, out_path: Path) -> bool:
    rate = "-12%" if senior_mode else "+0%"
    try:
        async def _run():
            await asyncio.wait_for(_edge_tts_save(text, voice, rate, out_path), timeout=8.0)

        try:
            asyncio.get_running_loop()
            # Run inside a dedicated thread if called from an async loop
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(asyncio.run, _run()).result(timeout=10.0)
        except RuntimeError:
            asyncio.run(_run())
        return out_path.exists() and out_path.stat().st_size > 800
    except Exception:
        if out_path.exists() and out_path.stat().st_size < 800:
            out_path.unlink(missing_ok=True)
        return False


def generate_scene_audio(db: Session, project: RewriteProject, scene: Dict) -> Dict:
    text = (scene.get("narration") or "").strip() or "感谢观看本期好书分享。"
    voice = project.voice_style or "zh-CN-YunjianNeural"
    senior = bool(project.senior_mode)
    uid = uuid.uuid4().hex[:6]

    mp3_path = GENERATED_DIR / f"p{project.id}_s{scene['scene_no']:02d}_{uid}.mp3"
    provider = _try_external_tts(db, text, voice, mp3_path)
    out_path = mp3_path

    if not provider:
        if _try_edge_tts(text, voice, senior, mp3_path):
            provider = f"edge-tts ({'-12%适老慢速' if senior else '标准语速'})"
        else:
            wav_path = GENERATED_DIR / f"p{project.id}_s{scene['scene_no']:02d}_{uid}.wav"
            _generate_fallback_paced_wav(text, wav_path, senior)
            out_path = wav_path
            provider = "local_paced_fallback (离线节拍对齐)"

    dur = probe_audio_duration(out_path) or estimate_narration_duration(text, senior)
    return {
        "audio_url": f"/media/generated/{out_path.name}",
        "audio_duration_sec": dur,
        "audio_status": "ready",
        "audio_provider": provider,
    }
