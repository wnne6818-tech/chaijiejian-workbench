from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import textwrap
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from ..config import (
    ASS_FONT_NAME,
    BGM_DIR,
    DEFAULT_DISCLAIMER_TEXT,
    EXPORTS_DIR,
    GENERATED_DIR,
    find_binary,
)
from ..models import Book, RenderJob, RewriteProject
from .compliance import check_compliance
from .tts_service import generate_scene_audio, probe_audio_duration
from .visual_gen import generate_scene_image


def _hex_to_ass_bgr(hex_color: str, default: str = "&H00D4FF&") -> str:
    h = (hex_color or "").lstrip("#")
    if len(h) != 6:
        return default
    try:
        r, g, b = h[0:2], h[2:4], h[4:6]
        return f"&H00{b}{g}{r}&".upper()
    except Exception:
        return default


def _fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _split_subtitle_chunks(text: str, max_chars: int = 12) -> List[str]:
    text = (text or "").strip()
    if not text:
        return []
    # Prefer breaking on punctuation first
    clauses = re.split(r"([，。！？；：、])", text)
    merged: List[str] = []
    cur = ""
    for part in clauses:
        if not part:
            continue
        if part in "，。！？；：、":
            cur += part
            if len(cur) >= 7:
                merged.append(cur.rstrip("，、；："))
                cur = ""
        elif len(cur) + len(part) <= max_chars:
            cur += part
        else:
            if cur:
                merged.append(cur.rstrip("，、；："))
            for chunk in textwrap.wrap(part, width=max_chars):
                merged.append(chunk)
            cur = ""
    if cur:
        merged.append(cur.rstrip("，、；："))
    return [m for m in merged if m.strip()]


def _escape_ass(text: str) -> str:
    return text.replace("{", "（").replace("}", "）").replace("\n", "\\N")


def _build_ass(
    timeline: List[Tuple[Dict, float, float]],
    width: int,
    height: int,
    highlight_hex: str,
    senior_mode: bool,
    show_disclaimer: bool,
    disclaimer_text: str,
    total_duration: float,
) -> str:
    hl_bgr = _hex_to_ass_bgr(highlight_hex, "&H006FD4FF&")
    # Senior-friendly extra-large crisp captions well above WeChat Channels cart overlay
    font_size = int(width * (0.074 if senior_mode else 0.062))
    margin_v = int(height * 0.285)
    disc_size = int(width * 0.030)
    disc_margin_v = int(height * 0.215)
    margin_lr = int(width * 0.08)

    header = f"""[Script Info]
Title: ChaiJieJian Book Studio
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{ASS_FONT_NAME},{font_size},&H00FFFFFF,&H0000FFFF,&H00141210,&H80000000,-1,0,0,0,100,100,2,0,1,4,2,2,{margin_lr},{margin_lr},{margin_v},1
Style: Disclaimer,{ASS_FONT_NAME},{disc_size},&H30F2EAE0,&H00FFFFFF,&H50141210,&H60000000,0,0,0,0,100,100,1,0,1,2,1,2,{margin_lr},{margin_lr},{disc_margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    max_chars = 11 if senior_mode else 13
    for scene, start_s, end_s in timeline:
        narr = scene.get("narration", "")
        hl_kw = (scene.get("subtitle_highlight") or "").strip().strip("《》")
        chunks = _split_subtitle_chunks(narr, max_chars=max_chars)
        if not chunks:
            continue
        total_chars = max(1, sum(len(c) for c in chunks))
        dur = max(0.5, end_s - start_s - 0.1)
        cursor = start_s
        for idx, ch in enumerate(chunks):
            seg_d = dur * (len(ch) / total_chars)
            c_end = end_s - 0.05 if idx == len(chunks) - 1 else min(end_s, cursor + seg_d)
            esc = _escape_ass(ch)
            if hl_kw and hl_kw in esc:
                esc = esc.replace(hl_kw, f"{{\\c{hl_bgr}\\b1}}{hl_kw}{{\\r}}")
            lines.append(
                f"Dialogue: 1,{_fmt_ass_time(cursor)},{_fmt_ass_time(c_end)},Main,,0,0,0,,{esc}\n"
            )
            cursor = c_end

    if show_disclaimer and disclaimer_text:
        d_txt = _escape_ass(disclaimer_text)
        lines.append(
            f"Dialogue: 0,0:00:00.00,{_fmt_ass_time(total_duration)},Disclaimer,,0,0,0,,{d_txt}\n"
        )
    return "".join(lines)


def _motion_expr(motion: str, frames: int) -> Tuple[str, str, str]:
    f = max(25, frames)
    if motion == "zoom_out_slow":
        return f"if(eq(on,1),1.16,max(1.0,zoom-0.16/{f}))", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if motion == "pan_left_slow":
        return "1.12", f"(iw-iw/zoom)*(1-on/{f})", "ih/2-(ih/zoom/2)"
    if motion == "pan_right_slow":
        return "1.12", f"(iw-iw/zoom)*(on/{f})", "ih/2-(ih/zoom/2)"
    # Default gentle slow zoom in (senior-friendly, no dizziness)
    return f"min(zoom+0.12/{f},1.14)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"


def _media_disk_path(url: str) -> Optional[Path]:
    if not url:
        return None
    if url.startswith("/media/generated/"):
        p = GENERATED_DIR / Path(url).name
        return p if p.exists() else None
    if url.startswith("/media/bgm/"):
        p = BGM_DIR / Path(url).name
        return p if p.exists() else None
    return None


def _run_cmd(cmd: List[str], cwd: Optional[Path] = None, timeout: int = 180):
    res = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, timeout=timeout)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg 失败: {res.stderr[-600:]}")
    return res


def validate_project_before_render(project: RewriteProject) -> Dict:
    full_text = "\n".join(s.get("narration", "") for s in (project.storyboard_scenes or [])) or project.full_script
    comp = check_compliance(full_text)
    return comp


def run_render_job(db: Session, job_id: int):
    job = db.query(RenderJob).filter(RenderJob.id == job_id).first()
    if not job:
        return
    project = db.query(RewriteProject).filter(RewriteProject.id == job.project_id).first()
    if not project:
        job.status = "failed"
        job.error_message = "关联的二创项目不存在"
        db.commit()
        return

    ffmpeg_bin = find_binary("ffmpeg")
    if not ffmpeg_bin:
        job.status = "failed"
        job.error_message = "系统未检测到 FFmpeg，请先安装 FFmpeg"
        db.commit()
        return

    job_dir = EXPORTS_DIR / f"tmp_job_{job.id}_{uuid.uuid4().hex[:6]}"
    job_dir.mkdir(parents=True, exist_ok=True)
    log_lines: List[str] = []

    def _update(status: str, progress: int, msg: str = ""):
        if msg:
            log_lines.append(f"[{progress}%] {msg}")
        job.status = status
        job.progress = progress
        job.logs = "\n".join(log_lines[-40:])
        db.commit()

    try:
        cfg = job.config or {}
        res_mode = cfg.get("resolution", "720p")
        width, height = (1080, 1920) if res_mode == "1080p" else (720, 1280)
        fps = 25
        bgm_name = cfg.get("bgm_filename", "guqin_zen.wav")
        bgm_volume = float(cfg.get("bgm_volume", 0.12))
        highlight_color = cfg.get("highlight_color", "#FFD46F")
        dedup_perturb = bool(cfg.get("dedup_perturb", True))
        show_disclaimer = bool(cfg.get("show_disclaimer", project.show_disclaimer))
        disclaimer_text = cfg.get("disclaimer_text") or project.disclaimer_text or DEFAULT_DISCLAIMER_TEXT

        _update("running", 5, "执行渲染前合规红线复检与素材准备")
        comp = validate_project_before_render(project)
        if comp["has_high_risk"]:
            words = ", ".join(i["word"] for i in comp["issues"] if i["severity"] == "high")
            raise RuntimeError(f"触发合规红线拦截（高危词：{words}），请先在二创工坊改写后再渲染")

        book = db.query(Book).filter(Book.id == project.book_id).first() if project.book_id else None
        scenes = [dict(s) for s in (project.storyboard_scenes or [])]
        if not scenes:
            raise RuntimeError("项目没有任何分镜，请先生成分镜脚本")

        # 1. Auto-complete missing scene images & audio
        updated_assets = False
        for i, sc in enumerate(scenes):
            if not _media_disk_path(sc.get("image_url", "")):
                res = generate_scene_image(db, project, sc, book)
                sc.update(res)
                updated_assets = True
            if not _media_disk_path(sc.get("audio_url", "")):
                res = generate_scene_audio(db, project, sc)
                sc.update(res)
                updated_assets = True
            _update("running", 8 + int(22 * (i + 1) / len(scenes)), f"分镜 {i+1}/{len(scenes)} 素材就绪")

        if updated_assets:
            project.storyboard_scenes = scenes
            project.status = "assets_ready"
            db.commit()

        # 2. Build individual Ken Burns segments matched strictly to audio duration
        segment_files: List[Path] = []
        timeline: List[Tuple[Dict, float, float]] = []
        cursor = 0.0
        scale_w, scale_h = int(width * 1.45), int(height * 1.45)

        for i, sc in enumerate(scenes):
            img_p = _media_disk_path(sc.get("image_url", ""))
            aud_p = _media_disk_path(sc.get("audio_url", ""))
            if not img_p or not aud_p:
                raise RuntimeError(f"分镜 {i+1} 缺少有效图片或音频文件")

            audio_dur = probe_audio_duration(aud_p) or float(sc.get("audio_duration_sec") or sc.get("duration_sec") or 4.0)
            seg_dur = round(max(2.4, audio_dur + 0.25), 2)
            frames = int(math.ceil(seg_dur * fps))
            z_expr, x_expr, y_expr = _motion_expr(sc.get("motion", "zoom_in_slow"), frames)

            eq_filter = ",eq=contrast=1.02:saturation=1.03:brightness=0.008" if dedup_perturb else ""
            vf = (
                f"scale={scale_w}:{scale_h}:force_original_aspect_ratio=increase,"
                f"crop={scale_w}:{scale_h},"
                f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={width}x{height}:fps={fps}"
                f"{eq_filter},format=yuv420p"
            )
            seg_out = job_dir / f"seg_{i+1:02d}.mp4"
            cmd = [
                ffmpeg_bin, "-y",
                "-loop", "1", "-i", str(img_p),
                "-i", str(aud_p),
                "-vf", vf,
                "-af", f"apad=pad_dur=0.25,atrim=0:{seg_dur:.2f}",
                "-t", f"{seg_dur:.2f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
                "-shortest",
                str(seg_out),
            ]
            _run_cmd(cmd, timeout=120)
            segment_files.append(seg_out)
            timeline.append((sc, cursor, cursor + seg_dur))
            cursor += seg_dur
            _update("running", 32 + int(38 * (i + 1) / len(scenes)), f"已渲染运镜分镜 {i+1}/{len(scenes)}（{seg_dur:.1f}s）")

        # 3. Concat segments
        concat_txt = job_dir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{f.name}'" for f in segment_files) + "\n", encoding="utf-8")
        joined_mp4 = job_dir / "joined.mp4"
        _run_cmd(
            [ffmpeg_bin, "-y", "-f", "concat", "-safe", "0", "-i", "concat.txt", "-c", "copy", "joined.mp4"],
            cwd=job_dir,
            timeout=120,
        )
        _update("running", 74, "分镜拼接完成，正在生成中老年适老高亮字幕")

        # 4. Write ASS subtitles (relative path in job_dir avoids FFmpeg filter escaping pitfalls)
        ass_content = _build_ass(
            timeline=timeline,
            width=width,
            height=height,
            highlight_hex=highlight_color,
            senior_mode=bool(project.senior_mode),
            show_disclaimer=show_disclaimer,
            disclaimer_text=disclaimer_text,
            total_duration=cursor,
        )
        (job_dir / "subtitles.ass").write_text(ass_content, encoding="utf-8")

        # 5. Burn subtitles + mix BGM + strip metadata if dedup enabled
        final_name = f"render_{job.id}_{uuid.uuid4().hex[:6]}.mp4"
        final_out = EXPORTS_DIR / final_name
        bgm_path = BGM_DIR / Path(bgm_name).name if bgm_name else None

        meta_args = ["-map_metadata", "-1"] if dedup_perturb else []
        if bgm_path and bgm_path.exists() and bgm_volume > 0.005:
            cmd = [
                ffmpeg_bin, "-y",
                "-i", "joined.mp4",
                "-stream_loop", "-1", "-i", str(bgm_path),
                "-filter_complex",
                f"[0:v]ass=subtitles.ass[v];[1:a]volume={bgm_volume:.3f},atrim=0:{cursor:.2f}[bg];[0:a][bg]amix=inputs=2:duration=first:dropout_transition=2[a]",
                "-map", "[v]", "-map", "[a]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart",
                *meta_args,
                str(final_out),
            ]
        else:
            cmd = [
                ffmpeg_bin, "-y",
                "-i", "joined.mp4",
                "-vf", "ass=subtitles.ass",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart",
                *meta_args,
                str(final_out),
            ]

        _update("running", 84, "正在合成国风 BGM 混音并烧录字幕")
        _run_cmd(cmd, cwd=job_dir, timeout=180)

        if not final_out.exists() or final_out.stat().st_size < 10000:
            raise RuntimeError("成片输出异常或体积过小")

        real_dur = probe_audio_duration(final_out) or round(cursor, 2)
        job.output_url = f"/exports/{final_name}"
        job.duration_sec = real_dur
        job.file_size_bytes = final_out.stat().st_size
        job.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        project.status = "rendered"
        _update("completed", 100, f"渲染完成！总时长 {real_dur:.1f}s，体积 {job.file_size_bytes / 1024:.0f} KB")
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        job.logs = "\n".join(log_lines[-40:] + [f"[ERROR] {exc}"])
        db.commit()
    finally:
        shutil.rmtree(job_dir, ignore_errors=True)
