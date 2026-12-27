from __future__ import annotations

import io
import json
import subprocess
import time
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.config import EXPORTS_DIR, GENERATED_DIR
from app.main import app


def test_full_guoxue_workbench_pipeline():
    with TestClient(app) as client:
        # 1. Health, overview & seeded 6 books with authentic excerpts
        r = client.get("/api/v1/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        ov = client.get("/api/v1/dashboard/overview")
        assert ov.status_code == 200
        assert ov.json()["funnel"][0]["count"] >= 6

        books = client.get("/api/v1/books").json()
        assert len(books) >= 6
        first_book = books[0]
        assert len(first_book["source_excerpts"]) >= 2

        # 2. Excerpt chunking parse
        parse_res = client.post(
            f"/api/v1/books/{first_book['id']}/excerpts/parse",
            json={
                "chapter": "测试章节",
                "raw_text": "第一段：顺应四时起居有节，晚上九点半后宜减少用眼，静心准备入睡。\n\n第二段：饮食以温润清淡为本，家常小米粥与山药搭配即可。",
            },
        )
        assert parse_res.status_code == 200
        assert parse_res.json()["added"] == 2

        # 3. Dual-track collection rule execution
        rules = client.get("/api/v1/collector/rules").json()
        assert len(rules) >= 4
        run_res = client.post(f"/api/v1/collector/rules/{rules[0]['id']}/run")
        assert run_res.status_code == 200
        assert run_res.json()["fetched_count"] >= 10
        assert run_res.json()["matched_count"] >= 1

        # 4. CSV import & Webhook ingestion
        csv_bytes = (
            "视频标题,作者,类目,粉丝数,点赞数,转发数,收藏数,预估销量,图书价格,关联图书,口播文案\n"
            "立冬养心小习惯CSV测试,测试书房,中医养生,25000,4200,3100,2600,300,39.8,黄帝内经四季养命课,过了五十岁要学会顺时起居。\n"
        ).encode("utf-8-sig")
        imp = client.post(
            "/api/v1/collector/import/file",
            data={"platform_hint": "蝉妈妈导出"},
            files={"file": ("test.csv", csv_bytes, "text/csv")},
        )
        assert imp.status_code == 200
        assert imp.json()["saved_count"] >= 1

        wh = client.post(
            "/api/v1/collector/ingest/webhook",
            json={
                "title": "Webhook推送道德经测试",
                "author_name": "插件助手",
                "category": "国学典籍",
                "likes": 3600,
                "shares": 2800,
                "favorites": 2200,
                "book_mentioned": "道德经白话精解",
                "transcript": "退休后读懂致虚极守静笃，心气自然就安稳下来了。",
            },
        )
        assert wh.status_code == 200
        assert wh.json()["received"] == 1

        # 5. Reverse-create book from benchmark video
        videos = client.get("/api/v1/collector/videos").json()
        assert len(videos) >= 8
        new_vid = next(v for v in videos if v["status"] == "new")
        rev_book = client.post(f"/api/v1/books/from-video/{new_vid['id']}")
        assert rev_book.status_code == 200

        # 6. Copy deconstruction & auto PhraseBrick extraction
        bricks_before = len(client.get("/api/v1/assets/bricks").json())
        ana_res = client.post(f"/api/v1/analysis/video/{new_vid['id']}")
        assert ana_res.status_code == 200
        ana_data = ana_res.json()["analysis"]
        assert len(ana_data["structure_segments"]) >= 5
        assert len(ana_data["emotion_curve"]) >= 4
        assert ana_data["reusable_formula"]
        bricks_after = len(client.get("/api/v1/assets/bricks").json())
        assert bricks_after >= bricks_before

        # 7. Anti-hallucination book-grounded rewrite + 1-book-3-angle fission + hooks
        rw = client.post(
            "/api/v1/rewrite/generate",
            json={
                "book_id": first_book["id"],
                "analysis_id": ana_data["id"],
                "selected_excerpt_ids": [first_book["source_excerpts"][0]["id"]],
                "rewrite_mode": "cross_book_clone",
                "angle_style": "节气时令切入",
                "senior_mode": True,
            },
        )
        assert rw.status_code == 200
        proj = rw.json()
        assert len(proj["storyboard_scenes"]) >= 5
        assert len(proj["cited_excerpts"]) >= 1
        assert len(proj["hook_variants"]) == 5

        fission = client.post("/api/v1/rewrite/batch-fission", json={"book_id": first_book["id"]})
        assert fission.status_code == 200
        assert fission.json()["created_count"] == 3

        # 8. HARD COMPLIANCE REDLINE GATE TEST
        risky_scenes = [dict(s) for s in proj["storyboard_scenes"]]
        risky_scenes[0]["narration"] = "这本书能帮你根治高血压，还能算命改命不用吃药！"
        upd_risky = client.put(f"/api/v1/rewrite/projects/{proj['id']}", json={"storyboard_scenes": risky_scenes})
        assert upd_risky.status_code == 200
        assert upd_risky.json()["has_high_risk"] is True

        blocked = client.post(f"/api/v1/studio/render/{proj['id']}", json={"resolution": "720p"})
        assert blocked.status_code == 400
        assert blocked.json()["detail"]["code"] == "COMPLIANCE_REDLINE_BLOCKED"

        # Auto-sanitize clears the redline block
        san = client.post("/api/v1/analysis/sanitize", json={"text": risky_scenes[0]["narration"]}).json()
        assert san["compliance"]["has_high_risk"] is False
        risky_scenes[0]["narration"] = san["sanitized_text"]
        upd_clean = client.put(f"/api/v1/rewrite/projects/{proj['id']}", json={"storyboard_scenes": risky_scenes})
        assert upd_clean.json()["has_high_risk"] is False

        # 9. Generate 1080x1920 Eastern Guofeng images & paced audio for a clean 3-scene subset (fast test)
        short_scenes = [dict(s) for s in upd_clean.json()["storyboard_scenes"][:2]] + [dict(upd_clean.json()["storyboard_scenes"][-1])]
        for i, sc in enumerate(short_scenes, start=1):
            sc["scene_no"] = i
            sc["narration"] = sc["narration"][:36]
        client.put(f"/api/v1/rewrite/projects/{proj['id']}", json={"storyboard_scenes": short_scenes})

        all_assets = client.post(f"/api/v1/rewrite/projects/{proj['id']}/generate-all-assets?kind=both")
        assert all_assets.status_code == 200
        ready_proj = all_assets.json()
        for sc in ready_proj["storyboard_scenes"]:
            assert sc["image_url"].startswith("/media/generated/")
            assert sc["audio_url"].startswith("/media/generated/")
            img_disk = GENERATED_DIR / Path(sc["image_url"]).name
            assert img_disk.exists()
            with Image.open(img_disk) as im:
                assert im.size == (1080, 1920)

        # 10. Real FFmpeg 9:16 MP4 render verification via ffprobe
        rj = client.post(
            f"/api/v1/studio/render/{proj['id']}",
            json={
                "resolution": "720p",
                "bgm_filename": "guqin_zen.wav",
                "bgm_volume": 0.12,
                "highlight_color": "#FFD46F",
                "dedup_perturb": True,
                "show_disclaimer": True,
            },
        )
        assert rj.status_code == 200
        job_id = rj.json()["id"]
        # TestClient executes BackgroundTasks before returning, still poll safely
        final_job = client.get(f"/api/v1/studio/jobs/{job_id}").json()
        for _ in range(30):
            if final_job["status"] in ("completed", "failed"):
                break
            time.sleep(0.5)
            final_job = client.get(f"/api/v1/studio/jobs/{job_id}").json()
        assert final_job["status"] == "completed", f"Render failed: {final_job}"
        mp4_path = EXPORTS_DIR / Path(final_job["output_url"]).name
        assert mp4_path.exists() and mp4_path.stat().st_size > 50_000

        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(mp4_path)],
            capture_output=True, text=True, check=True,
        )
        meta = json.loads(probe.stdout)
        codecs = {s["codec_type"]: s["codec_name"] for s in meta["streams"]}
        assert codecs.get("video") == "h264"
        assert codecs.get("audio") == "aac"
        assert float(meta["format"]["duration"]) > 5.0
        v_stream = next(s for s in meta["streams"] if s["codec_type"] == "video")
        assert int(v_stream["width"]) == 720 and int(v_stream["height"]) == 1280

        # 11. Real Jianying draft zip export validation
        jy = client.post(f"/api/v1/studio/export-jianying/{proj['id']}", json={"bgm_filename": "guqin_zen.wav"})
        assert jy.status_code == 200
        zip_path = EXPORTS_DIR / Path(jy.json()["jianying_zip_url"]).name
        assert zip_path.exists()
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = zf.namelist()
            assert "draft_content.json" in names
            assert "draft_meta_info.json" in names
            assert "subtitles.srt" in names
            assert any(n.startswith("assets/images/") for n in names)
            assert any(n.startswith("assets/audio/") for n in names)
            dc = json.loads(zf.read("draft_content.json").decode("utf-8"))
            assert dc["canvas_config"]["width"] == 1080
            assert dc["canvas_config"]["height"] == 1920

        # 12. Analytics summary & Local zip backup
        an_sum = client.get("/api/v1/analytics/summary")
        assert an_sum.status_code == 200
        assert len(an_sum.json()["by_hook"]) >= 1

        bk = client.get("/api/v1/settings/backup")
        assert bk.status_code == 200
        with zipfile.ZipFile(io.BytesIO(bk.content), "r") as zf:
            assert "workbench.db" in zf.namelist()
            assert "books_knowledge_snapshot.json" in zf.namelist()

        # 13. Real Chanmama/Kaogujia/Daduoduo Excel (.xlsx) preview/import, local filter, mobile QR, smart parse & ASR presets
        import openpyxl

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["蝉妈妈视频号导表说明（顶部横幅测试行）"])
        ws.append(["视频描述", "视频号名称", "粉丝量", "获赞", "转发量", "收藏量", "近30天销量", "带货销售额", "商品单价", "带货商品", "ASR文案"])
        ws.append([
            "立冬后睡得稳的古籍小习惯XLSX测试",
            "清风读经堂",
            22000,
            "1.2万",
            "4500",
            3900,
            620,
            "24676",
            "39.8",
            "黄帝内经四季养命课",
            "天气转凉，晚上早点放下手机温水泡脚，读读《黄帝内经四季养命课》顺时起居。",
        ])
        xbuf = io.BytesIO()
        wb.save(xbuf)
        xlsx_bytes = xbuf.getvalue()

        prev = client.post(
            "/api/v1/collector/import/preview",
            files={"file": ("chanmama.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert prev.status_code == 200
        pjson = prev.json()
        assert pjson["total_rows"] == 1
        assert pjson["auto_mapping"].get("title") == "视频描述"
        assert pjson["auto_mapping"].get("author_name") == "视频号名称"
        assert pjson["auto_mapping"].get("shares") == "转发量"

        ximp = client.post(
            "/api/v1/collector/import/file",
            data={"platform_hint": "蝉妈妈导出", "column_mapping": json.dumps(pjson["auto_mapping"], ensure_ascii=False)},
            files={"file": ("chanmama.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert ximp.status_code == 200
        assert ximp.json()["saved_count"] == 1

        tpl_x = client.get("/api/v1/collector/import/template-xlsx")
        assert tpl_x.status_code == 200
        wb2 = openpyxl.load_workbook(io.BytesIO(tpl_x.content))
        assert wb2.active.max_row >= 2

        fl = client.post(f"/api/v1/collector/rules/{rules[0]['id']}/filter-local")
        assert fl.status_code == 200
        assert fl.json()["total_checked"] >= 8
        assert fl.json()["matched_count"] >= 1

        mi = client.get("/api/v1/collector/mobile-info?frontend_port=5173")
        assert mi.status_code == 200
        assert mi.json()["mobile_url"].endswith(":5173/?mobile=1")
        assert mi.json()["qr_data_url"].startswith("data:image/png;base64,")

        sp = client.post(
            "/api/v1/collector/smart-parse",
            json={"raw_text": "人到五十读懂《曾国藩家书精读本》太重要\n作者:松风读史\n点赞:1.2万\n转发:8600\n收藏:5300\nhttps://channels.weixin.qq.com/test\n这才是真正能传家的智慧。"},
        )
        assert sp.status_code == 200
        spj = sp.json()
        assert spj["book_mentioned"] == "曾国藩家书精读本"
        assert spj["likes"] == 12000
        assert spj["shares"] == 8600
        assert spj["favorites"] == 5300

        si = client.get("/api/v1/settings/system-info").json()
        assert any(p["id"] == "siliconflow-asr" for p in si.get("asr_presets", []))

