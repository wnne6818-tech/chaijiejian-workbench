from __future__ import annotations

import json
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from ..config import BGM_DIR, DEFAULT_DISCLAIMER_TEXT, EXPORTS_DIR, GENERATED_DIR
from ..models import Book, RenderJob, RewriteProject
from .tts_service import generate_scene_audio, probe_audio_duration
from .visual_gen import generate_scene_image


def _fmt_srt_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int(round((sec - int(sec)) * 1000))
    if ms >= 1000:
        ms = 999
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _disk_path(url: str) -> Optional[Path]:
    if not url:
        return None
    if url.startswith("/media/generated/"):
        p = GENERATED_DIR / Path(url).name
        return p if p.exists() else None
    if url.startswith("/media/bgm/"):
        p = BGM_DIR / Path(url).name
        return p if p.exists() else None
    return None


def export_jianying_draft(db: Session, project: RewriteProject, bgm_filename: str = "guqin_zen.wav") -> RenderJob:
    """Export a standards-compliant Jianying Pro (剪映专业版) draft zip package."""
    book = db.query(Book).filter(Book.id == project.book_id).first() if project.book_id else None
    scenes = [dict(s) for s in (project.storyboard_scenes or [])]
    if not scenes:
        raise ValueError("该项目没有分镜脚本，无法导出剪映草稿")

    updated = False
    for sc in scenes:
        if not _disk_path(sc.get("image_url", "")):
            sc.update(generate_scene_image(db, project, sc, book))
            updated = True
        if not _disk_path(sc.get("audio_url", "")):
            sc.update(generate_scene_audio(db, project, sc))
            updated = True
    if updated:
        project.storyboard_scenes = scenes
        db.commit()

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_name = f"jianying_project_{project.id}_{ts}.zip"
    zip_path = EXPORTS_DIR / zip_name

    videos_mat = []
    audios_mat = []
    texts_mat = []
    video_segs = []
    audio_segs = []
    text_segs = []
    srt_lines: List[str] = []

    cursor_us = 0
    cursor_sec = 0.0
    file_entries = []  # (disk_path, arcname)

    for idx, sc in enumerate(scenes, start=1):
        img_p = _disk_path(sc.get("image_url", ""))
        aud_p = _disk_path(sc.get("audio_url", ""))
        if not img_p or not aud_p:
            continue
        dur_s = round(max(2.4, (probe_audio_duration(aud_p) or float(sc.get("duration_sec", 4.0))) + 0.25), 2)
        dur_us = int(dur_s * 1_000_000)

        img_arc = f"assets/images/scene_{idx:02d}{img_p.suffix}"
        aud_arc = f"assets/audio/scene_{idx:02d}{aud_p.suffix}"
        file_entries.append((img_p, img_arc))
        file_entries.append((aud_p, aud_arc))

        v_id = uuid.uuid4().hex
        a_id = uuid.uuid4().hex
        t_id = uuid.uuid4().hex

        videos_mat.append({
            "id": v_id,
            "type": "photo",
            "path": img_arc,
            "width": 1080,
            "height": 1920,
            "duration": dur_us,
            "material_name": f"scene_{idx:02d}",
        })
        audios_mat.append({
            "id": a_id,
            "type": "extract_music",
            "path": aud_arc,
            "duration": dur_us,
            "name": f"配音_{idx:02d}",
        })
        texts_mat.append({
            "id": t_id,
            "type": "subtitle",
            "content": json.dumps({
                "text": sc.get("narration", ""),
                "styles": [{"fill": {"content": {"solid": {"color": [1.0, 1.0, 1.0]}}}, "size": 9.0}],
            }, ensure_ascii=False),
            "highlight_keyword": sc.get("subtitle_highlight", ""),
        })

        video_segs.append({
            "id": uuid.uuid4().hex,
            "material_id": v_id,
            "target_timerange": {"start": cursor_us, "duration": dur_us},
            "source_timerange": {"start": 0, "duration": dur_us},
            "clip": {"scale": {"x": 1.0, "y": 1.0}},
            "extra_motion_hint": sc.get("motion", "zoom_in_slow"),
        })
        audio_segs.append({
            "id": uuid.uuid4().hex,
            "material_id": a_id,
            "target_timerange": {"start": cursor_us, "duration": dur_us},
            "source_timerange": {"start": 0, "duration": dur_us},
            "volume": 1.0,
        })
        text_segs.append({
            "id": uuid.uuid4().hex,
            "material_id": t_id,
            "target_timerange": {"start": cursor_us, "duration": dur_us},
            "clip": {"transform": {"x": 0.0, "y": -0.44}},
        })

        srt_lines.append(
            f"{idx}\n{_fmt_srt_time(cursor_sec)} --> {_fmt_srt_time(cursor_sec + dur_s - 0.05)}\n{sc.get('narration', '')}\n\n"
        )
        cursor_us += dur_us
        cursor_sec += dur_s

    bgm_segs = []
    bgm_p = BGM_DIR / Path(bgm_filename).name if bgm_filename else None
    if bgm_p and bgm_p.exists():
        bgm_arc = f"assets/bgm/{bgm_p.name}"
        file_entries.append((bgm_p, bgm_arc))
        b_id = uuid.uuid4().hex
        audios_mat.append({"id": b_id, "type": "music", "path": bgm_arc, "duration": cursor_us, "name": bgm_p.stem})
        bgm_segs.append({
            "id": uuid.uuid4().hex,
            "material_id": b_id,
            "target_timerange": {"start": 0, "duration": cursor_us},
            "source_timerange": {"start": 0, "duration": cursor_us},
            "volume": 0.14,
        })

    if project.show_disclaimer:
        d_id = uuid.uuid4().hex
        texts_mat.append({
            "id": d_id,
            "type": "text",
            "content": json.dumps({"text": project.disclaimer_text or DEFAULT_DISCLAIMER_TEXT}, ensure_ascii=False),
        })
        text_segs.append({
            "id": uuid.uuid4().hex,
            "material_id": d_id,
            "target_timerange": {"start": 0, "duration": cursor_us},
            "clip": {"transform": {"x": 0.0, "y": -0.58}},
        })

    draft_content = {
        "id": uuid.uuid4().hex,
        "name": project.title,
        "canvas_config": {"width": 1080, "height": 1920, "ratio": "9:16"},
        "duration": cursor_us,
        "fps": 25.0,
        "materials": {"videos": videos_mat, "audios": audios_mat, "texts": texts_mat},
        "tracks": [
            {"id": uuid.uuid4().hex, "type": "video", "segments": video_segs},
            {"id": uuid.uuid4().hex, "type": "audio", "segments": audio_segs},
            {"id": uuid.uuid4().hex, "type": "audio", "segments": bgm_segs},
            {"id": uuid.uuid4().hex, "type": "text", "segments": text_segs},
        ],
    }

    draft_meta = {
        "draft_name": project.title,
        "draft_fold_path": "",
        "tm_duration": cursor_us,
        "draft_timeline_materials_size_": len(file_entries),
        "created_by": "拆解剪 · 视频号国学养生图书工作台",
        "senior_mode": bool(project.senior_mode),
        "disclaimer_enabled": bool(project.show_disclaimer),
    }

    readme = (
        f"《{project.title}》剪映专业版草稿导入说明\n"
        "========================================\n"
        "1. 解压本压缩包到剪映专业版草稿根目录（例如 JianyingPro Drafts/<项目名>/）。\n"
        "2. 如因不同剪映版本路径差异提示素材丢失，可点击“重新链接”指向解压后的 assets/ 目录。\n"
        "3. 亦可直接新建 9:16 工程，依次拖入 assets/images/、assets/audio/、assets/bgm/ 与 subtitles.srt。\n"
        f"4. 总时长：{cursor_sec:.1f} 秒 | 分镜数：{len(scenes)} | 适老慢速大字幕规范已预设。\n"
    )

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("draft_content.json", json.dumps(draft_content, ensure_ascii=False, indent=2))
        zf.writestr("draft_meta_info.json", json.dumps(draft_meta, ensure_ascii=False, indent=2))
        zf.writestr("subtitles.srt", "".join(srt_lines))
        zf.writestr("README_剪映导入指南.txt", readme)
        for disk_p, arc in file_entries:
            if disk_p.exists():
                zf.write(disk_p, arcname=arc)

    job = RenderJob(
        project_id=project.id,
        output_type="jianying_draft",
        status="completed",
        progress=100,
        config={"bgm_filename": bgm_filename},
        jianying_zip_url=f"/exports/{zip_name}",
        duration_sec=round(cursor_sec, 2),
        file_size_bytes=zip_path.stat().st_size,
        logs=f"剪映草稿包生成成功：{len(scenes)} 个分镜，总时长 {cursor_sec:.1f}s",
        completed_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job
