from __future__ import annotations

import hashlib
import math
import random
import textwrap
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from sqlalchemy.orm import Session

from ..config import (
    COVERS_DIR,
    DEFAULT_NEGATIVE_PROMPT,
    GENERATED_DIR,
    VISUAL_STYLES,
    resolve_font,
)
from ..models import Book, RewriteProject
from .gateway import get_active_provider

CANVAS_W = 1080
CANVAS_H = 1920


def _load_font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    path, idx = resolve_font(kind)
    if path:
        try:
            return ImageFont.truetype(path, size=size, index=idx)
        except Exception:
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _lerp_color(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _draw_gradient_bg(w: int, h: int, top: Tuple[int, int, int], mid: Tuple[int, int, int], bot: Tuple[int, int, int]) -> Image.Image:
    base = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(base)
    half = h * 0.56
    for y in range(h):
        if y < half:
            c = _lerp_color(top, mid, y / half)
        else:
            c = _lerp_color(mid, bot, (y - half) / (h - half))
        draw.line([(0, y), (w, y)], fill=c)
    return base


def _apply_paper_grain(img: Image.Image, rng: random.Random, strength: int = 8) -> Image.Image:
    overlay = Image.new("RGBA", (img.width // 2, img.height // 2), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    # Soft organic flecks & fibers resembling rice paper / woodblock print
    for _ in range(950):
        x = rng.randint(0, overlay.width - 1)
        y = rng.randint(0, overlay.height - 1)
        tone = 255 if rng.random() > 0.5 else 40
        alpha = rng.randint(4, strength + 8)
        r = rng.randint(1, 2)
        od.ellipse((x, y, x + r, y + r), fill=(tone, tone, tone, alpha))
    for _ in range(28):
        x = rng.randint(0, overlay.width)
        y = rng.randint(0, overlay.height)
        ln = rng.randint(25, 90)
        ang = rng.uniform(0, math.pi)
        x2 = int(x + math.cos(ang) * ln)
        y2 = int(y + math.sin(ang) * ln)
        od.line([(x, y), (x2, y2)], fill=(120, 100, 75, 16), width=1)
    overlay = overlay.resize(img.size, Image.Resampling.BILINEAR)
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def _draw_mountains(draw: ImageDraw.ImageDraw, base_y: int, w: int, h: int, color: Tuple[int, int, int], alpha: int, seed: int, amp: int = 120):
    rng = random.Random(seed)
    pts = [(0, h)]
    steps = 16
    phases = [rng.uniform(0, 6.28) for _ in range(3)]
    for i in range(steps + 1):
        x = int(i * w / steps)
        val = (
            math.sin(i * 0.52 + phases[0]) * amp * 0.6
            + math.cos(i * 1.15 + phases[1]) * amp * 0.28
            + math.sin(i * 2.1 + phases[2]) * amp * 0.14
        )
        pts.append((x, int(base_y - abs(val) - rng.randint(-14, 14))))
    pts.append((w, h))
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(layer).polygon(pts, fill=(*color, alpha))
    return layer


def _draw_seal(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, color: Tuple[int, int, int], size: int = 62):
    """Draw a traditional square vermilion seal stamp."""
    draw.rounded_rectangle((x, y, x + size, y + size), radius=8, fill=color)
    draw.rounded_rectangle((x + 4, y + 4, x + size - 4, y + size - 4), radius=5, outline=(250, 244, 234), width=2)
    f = _load_font("serif_bold", 26 if len(text) <= 2 else 20)
    bbox = draw.textbbox((0, 0), text[:2], font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((x + (size - tw) / 2, y + (size - th) / 2 - 4), text[:2], font=f, fill=(252, 246, 236))


def _wrap_cjk(text: str, max_chars: int = 12) -> List[str]:
    clean = (text or "").replace("\r", "").strip()
    lines: List[str] = []
    for para in clean.split("\n"):
        para = para.strip()
        if not para:
            continue
        lines.extend(textwrap.wrap(para, width=max_chars))
    return lines


def _decorate_style_art(base: Image.Image, style_key: str, palette: Dict, seed: int, is_book_card: bool) -> Image.Image:
    rng = random.Random(seed)
    rgba = base.convert("RGBA")

    # Soft radiant light glow behind focal area
    glow = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    glow_color = palette["gold"] if style_key in ("epic_history", "zen_tearoom") else (255, 252, 242)
    gd.ellipse((140, 210, 940, 1020), fill=(*glow_color, 55))
    glow = glow.filter(ImageFilter.GaussianBlur(70))
    rgba = Image.alpha_composite(rgba, glow)

    if style_key in ("ink_gongbi", "epic_history"):
        # Layered ink / misty mountains in bottom and mid background
        m_color = (72, 74, 70) if style_key == "ink_gongbi" else (18, 28, 34)
        l1 = _draw_mountains(None, 1280, CANVAS_W, CANVAS_H, m_color, 60, seed + 1, 180)
        l2 = _draw_mountains(None, 1410, CANVAS_W, CANVAS_H, m_color, 95, seed + 2, 130)
        rgba = Image.alpha_composite(rgba, l1)
        rgba = Image.alpha_composite(rgba, l2)
        # Rising sun / moon disk
        sun = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sun)
        sun_col = (*palette["accent"], 160) if style_key == "ink_gongbi" else (*palette["gold"], 120)
        cx = 760 if seed % 2 == 0 else 320
        sd.ellipse((cx - 120, 320, cx + 120, 560), fill=sun_col)
        rgba = Image.alpha_composite(rgba, sun)
        # Graceful ink plum/bamboo branch
        bd = ImageDraw.Draw(rgba)
        if not is_book_card:
            bd.line([(0, 420), (290, 520), (510, 460)], fill=(*palette["ink"], 65), width=7)
            for bx, by in [(160, 480), (290, 520), (410, 485), (490, 462)]:
                bd.ellipse((bx - 12, by - 12, bx + 12, by + 12), fill=(*palette["accent"], 150))

    elif style_key == "seasonal_herbs":
        # Classical moon window framing botanical leaves
        mw = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
        md = ImageDraw.Draw(mw)
        md.ellipse((190, 260, 890, 960), fill=(250, 252, 246, 118), outline=(*palette["line"], 190), width=5)
        md.ellipse((212, 282, 868, 938), outline=(*palette["line"], 110), width=2)
        # Stylized botanical sprig silhouettes
        stem_col = (84, 112, 86, 145)
        md.line([(240, 860), (420, 620), (540, 390)], fill=stem_col, width=5)
        for lx, ly, rx, ry in [(330, 740, 58, 22), (400, 650, 52, 20), (470, 540, 46, 18), (520, 440, 38, 16)]:
            md.ellipse((lx - rx, ly - ry, lx + rx, ly + ry), fill=(104, 134, 98, 105))
            md.ellipse((lx + 10, ly - ry - 18, lx + rx + 40, ly + 4), fill=(128, 152, 112, 85))
        rgba = Image.alpha_composite(rgba, mw)

    elif style_key == "ancient_parchment":
        # Traditional double vermilion book-leaf frame lines
        fd = ImageDraw.Draw(rgba)
        fd.rectangle((66, 90, CANVAS_W - 66, CANVAS_H - 90), outline=(*palette["accent"], 115), width=4)
        fd.rectangle((82, 106, CANVAS_W - 82, CANVAS_H - 106), outline=(*palette["line"], 130), width=2)
        # Vertical subtle woodblock guide columns
        for gx in range(220, CANVAS_W - 180, 160):
            fd.line([(gx, 140), (gx, 1140)], fill=(*palette["line"], 45), width=1)

    elif style_key == "zen_tearoom":
        # Wooden lattice window & warm lantern circle
        td = ImageDraw.Draw(rgba)
        td.rounded_rectangle((110, 180, CANVAS_W - 110, 1080), radius=14, outline=(*palette["gold"], 70), width=3)
        for lx in (320, 540, 760):
            td.line([(lx, 180), (lx, 1080)], fill=(*palette["gold"], 32), width=2)
        for ly in (380, 620, 860):
            td.line([(110, ly), (CANVAS_W - 110, ly)], fill=(*palette["gold"], 32), width=2)
        # Subtle warm walnut tabletop plane
        table_layer = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
        ImageDraw.Draw(table_layer).rectangle((0, 1160, CANVAS_W, CANVAS_H), fill=(26, 19, 15, 115))
        rgba = Image.alpha_composite(rgba, table_layer)

    # Subtle vignette for high-contrast cinema focus
    vig = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    vd.rectangle((0, CANVAS_H - 640, CANVAS_W, CANVAS_H), fill=(18, 16, 14, 105))
    vig = vig.filter(ImageFilter.GaussianBlur(42))
    rgba = Image.alpha_composite(rgba, vig)
    return rgba.convert("RGB")


def _draw_3d_book_cover(base: Image.Image, book: Optional[Book], palette: Dict, subtitle_hint: str = "") -> Image.Image:
    """Composite a 3D hardcover book mockup using the real uploaded cover or an elegant classical cover."""
    rgba = base.convert("RGBA")
    book_w, book_h = 440, 610
    bx, by = (CANVAS_W - book_w) // 2 - 18, 360

    # Soft cast shadow
    shadow = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((bx + 26, by + 32, bx + book_w + 58, by + book_h + 36), radius=16, fill=(18, 14, 10, 120))
    shadow = shadow.filter(ImageFilter.GaussianBlur(24))
    rgba = Image.alpha_composite(rgba, shadow)

    # 3D page stack on the right edge
    draw = ImageDraw.Draw(rgba)
    page_edges = [
        (bx + book_w, by + 10),
        (bx + book_w + 30, by + 22),
        (bx + book_w + 30, by + book_h + 10),
        (bx + book_w, by + book_h),
    ]
    draw.polygon(page_edges, fill=(242, 235, 220, 255), outline=(186, 174, 152, 255))
    for lx in range(bx + book_w + 6, bx + book_w + 27, 5):
        draw.line([(lx, by + 14), (lx, by + book_h + 2)], fill=(208, 196, 174, 180), width=1)

    # Bottom bevel edge
    bot_edge = [
        (bx + 8, by + book_h),
        (bx + book_w, by + book_h),
        (bx + book_w + 30, by + book_h + 10),
        (bx + 32, by + book_h + 12),
    ]
    draw.polygon(bot_edge, fill=(214, 204, 186, 255))

    # Front cover face (real uploaded image if present!)
    cover_img = None
    if book and book.cover_url and book.cover_url.startswith("/media/covers/"):
        candidate = COVERS_DIR / Path(book.cover_url).name
        if candidate.exists():
            try:
                raw_cov = Image.open(candidate).convert("RGB")
                # Center-crop to book aspect ratio
                src_ratio = raw_cov.width / raw_cov.height
                dst_ratio = book_w / book_h
                if src_ratio > dst_ratio:
                    nw = int(raw_cov.height * dst_ratio)
                    ox = (raw_cov.width - nw) // 2
                    raw_cov = raw_cov.crop((ox, 0, ox + nw, raw_cov.height))
                else:
                    nh = int(raw_cov.width / dst_ratio)
                    oy = (raw_cov.height - nh) // 2
                    raw_cov = raw_cov.crop((0, oy, raw_cov.width, oy + nh))
                cover_img = raw_cov.resize((book_w, book_h), Image.Resampling.LANCZOS)
            except Exception:
                cover_img = None

    if cover_img is None:
        # Elegant thread-bound classical book cover
        cover_img = Image.new("RGB", (book_w, book_h), (247, 240, 224))
        cd = ImageDraw.Draw(cover_img)
        cd.rectangle((0, 0, book_w, book_h), fill=(244, 236, 218))
        # Classical blue-indigo or vermilion left binding strip
        spine_color = (42, 62, 74) if (book and book.category in ("国学典籍", "历史智慧")) else (138, 48, 38)
        cd.rectangle((0, 0, 48, book_h), fill=spine_color)
        for sy in (90, 230, 380, 520):
            cd.line([(0, sy), (48, sy)], fill=(235, 222, 198), width=2)
        cd.rectangle((72, 46, book_w - 30, book_h - 46), outline=(146, 120, 88), width=3)
        cd.rectangle((82, 56, book_w - 40, book_h - 56), outline=(176, 152, 118), width=1)
        # Inner title plaque
        cd.rectangle((112, 110, book_w - 70, 430), fill=(252, 248, 240), outline=(42, 36, 30), width=2)
        title_text = (book.title if book else "经典好书")[:12]
        f_title = _load_font("serif_bold", 42)
        lines = _wrap_cjk(title_text, max_chars=4)
        total_h = len(lines) * 58
        ty = 110 + (320 - total_h) // 2
        for ln in lines:
            bb = cd.textbbox((0, 0), ln, font=f_title)
            tw = bb[2] - bb[0]
            cd.text((112 + (book_w - 182 - tw) // 2, ty), ln, font=f_title, fill=(32, 26, 22))
            ty += 58
        author_text = (book.author if book else "典藏精解版")[:14]
        f_auth = _load_font("sans_regular", 22)
        bb = cd.textbbox((0, 0), author_text, font=f_auth)
        cd.text((112 + (book_w - 182 - (bb[2] - bb[0])) // 2, 456), author_text, font=f_auth, fill=(110, 92, 72))
        _draw_seal(cd, book_w - 118, book_h - 118, "典藏", (174, 52, 40), size=54)

    rgba.paste(cover_img, (bx, by))
    draw.rectangle((bx, by, bx + book_w, by + book_h), outline=(255, 248, 232, 140), width=2)

    # Selling points ribbon pills below the book (well above bottom cart safe zone!)
    sells = (book.selling_points if book and book.selling_points else ["大字护眼", "白话精解", "图文并茂"])[:3]
    f_pill = _load_font("sans_bold", 22)
    pill_y = by + book_h + 52
    pill_gap = 14
    widths = []
    for sp in sells:
        txt = sp if len(sp) <= 10 else sp[:10]
        bb = draw.textbbox((0, 0), txt, font=f_pill)
        widths.append((txt, bb[2] - bb[0] + 32))
    total_pw = sum(w for _, w in widths) + pill_gap * (len(widths) - 1)
    px = (CANVAS_W - total_pw) // 2
    for txt, pw in widths:
        draw.rounded_rectangle((px, pill_y, px + pw, pill_y + 48), radius=24, fill=(*palette["accent"], 235))
        draw.text((px + 16, pill_y + 11), txt, font=f_pill, fill=(252, 247, 238))
        px += pw + pill_gap

    # Gentle cart callout chip (sits neatly inside safe zone above bottom overlay)
    if book and book.price:
        cta_y = pill_y + 78
        cta_txt = f"参考价 ¥{book.price:.1f}  ·  点击左下角小黄车翻阅"
        f_cta = _load_font("sans_bold", 28)
        bb = draw.textbbox((0, 0), cta_txt, font=f_cta)
        cw = bb[2] - bb[0] + 64
        cx = (CANVAS_W - cw) // 2
        draw.rounded_rectangle((cx, cta_y, cx + cw, cta_y + 62), radius=31, fill=(28, 24, 21, 215), outline=(224, 178, 96, 220), width=2)
        draw.text((cx + 32, cta_y + 13), cta_txt, font=f_cta, fill=(248, 216, 138))

    return rgba.convert("RGB")


def _render_local_guofeng_card(
    scene: Dict,
    book: Optional[Book],
    style_key: str,
    total_scenes: int,
    out_path: Path,
):
    meta = VISUAL_STYLES.get(style_key, VISUAL_STYLES["seasonal_herbs"])
    pal = meta["palette"]
    seed_bytes = f"{scene.get('scene_no', 1)}-{scene.get('narration', '')}-{style_key}".encode("utf-8")
    seed = int(hashlib.md5(seed_bytes).hexdigest()[:8], 16)
    rng = random.Random(seed)

    base = _draw_gradient_bg(CANVAS_W, CANVAS_H, pal["bg_top"], pal["bg_mid"], pal["bg_bot"])
    base = _apply_paper_grain(base, rng, strength=7)
    is_book_card = bool(scene.get("is_book_card")) or scene.get("scene_no", 0) >= max(5, total_scenes - 1)
    base = _decorate_style_art(base, style_key, pal, seed, is_book_card)

    draw = ImageDraw.Draw(base)

    # Top eyebrow bar: stage + book name
    stage = str(scene.get("stage") or f"第{scene.get('scene_no', 1)}镜")
    eyebrow = f"{stage}  ·  {meta['label']}"
    f_eye = _load_font("sans_bold", 28)
    bb = draw.textbbox((0, 0), eyebrow, font=f_eye)
    ew = bb[2] - bb[0] + 52
    draw.rounded_rectangle((96, 142, 96 + ew, 198), radius=28, fill=pal["accent"])
    draw.text((122, 154), eyebrow, font=f_eye, fill=(252, 246, 236))

    # Top-right subtle vermilion seal
    _draw_seal(draw, CANVAS_W - 168, 134, (book.category[:2] if book else "书房"), pal["accent"], size=70)

    # Scene progress rule
    sc_no = int(scene.get("scene_no", 1))
    draw.line([(96, 224), (CANVAS_W - 96, 224)], fill=pal["line"], width=2)
    prog_x = 96 + int((CANVAS_W - 192) * (sc_no / max(1, total_scenes)))
    draw.line([(96, 224), (prog_x, 224)], fill=pal["accent"], width=5)

    if is_book_card:
        # Elegant title above the 3D book
        hl = (scene.get("subtitle_highlight") or (book.title if book else "典籍精选"))[:12]
        f_hd = _load_font("serif_bold", 54)
        bb = draw.textbbox((0, 0), hl, font=f_hd)
        draw.text(((CANVAS_W - (bb[2] - bb[0])) // 2, 260), hl, font=f_hd, fill=pal["ink"])
        base = _draw_3d_book_cover(base, book, pal)
        draw = ImageDraw.Draw(base)
    else:
        # Editorial vertical-first large quote card tailored for senior readability
        hl = str(scene.get("subtitle_highlight") or "").strip()
        narration = str(scene.get("narration") or "").strip()

        # Soft floating card backdrop inside the safe visual zone
        card_layer = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card_layer)
        cd.rounded_rectangle((96, 400, CANVAS_W - 96, 1140), radius=24, fill=(*pal["card"], 195), outline=(*pal["line"], 160), width=2)
        base = Image.alpha_composite(base.convert("RGBA"), card_layer).convert("RGB")
        draw = ImageDraw.Draw(base)

        if hl:
            f_hl = _load_font("serif_bold", 64)
            hl_lines = _wrap_cjk(hl, max_chars=9)[:2]
            hy = 470
            for line in hl_lines:
                bb = draw.textbbox((0, 0), line, font=f_hl)
                tw = bb[2] - bb[0]
                hx = (CANVAS_W - tw) // 2
                # Warm brush highlight underline beneath key headline
                draw.rounded_rectangle((hx - 16, hy + 62, hx + tw + 16, hy + 82), radius=8, fill=pal["gold"])
                draw.text((hx, hy), line, font=f_hl, fill=pal["ink"])
                hy += 96

        # Supporting readable quote snippet
        excerpt = narration if len(narration) <= 68 else narration[:66] + "…"
        f_body = _load_font("sans_regular", 40)
        body_lines = _wrap_cjk(excerpt, max_chars=15)[:5]
        by = 710 if hl else 520
        for line in body_lines:
            bb = draw.textbbox((0, 0), line, font=f_body)
            draw.text(((CANVAS_W - (bb[2] - bb[0])) // 2, by), line, font=f_body, fill=pal["muted"])
            by += 64

        if book:
            foot = f"—— 选自《{book.title}》"
            f_foot = _load_font("serif_regular", 30)
            bb = draw.textbbox((0, 0), foot, font=f_foot)
            draw.text((CANVAS_W - 140 - (bb[2] - bb[0]), 1068), foot, font=f_foot, fill=pal["accent"])

    # Gentle bottom vignette metadata badge (very subtle, stays clear of WeChat UI)
    f_idx = _load_font("sans_regular", 24)
    draw.text((96, 1210), f"{sc_no:02d} / {total_scenes:02d}", font=f_idx, fill=(242, 236, 224))
    base.save(out_path, "PNG", optimize=True)


def _crop_to_9x16(img_bytes: bytes, out_path: Path):
    import io
    raw = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    target_ratio = CANVAS_W / CANVAS_H
    src_ratio = raw.width / raw.height
    if src_ratio > target_ratio:
        nw = int(raw.height * target_ratio)
        ox = (raw.width - nw) // 2
        raw = raw.crop((ox, 0, ox + nw, raw.height))
    else:
        nh = int(raw.width / target_ratio)
        oy = (raw.height - nh) // 2
        raw = raw.crop((0, oy, raw.width, oy + nh))
    raw.resize((CANVAS_W, CANVAS_H), Image.Resampling.LANCZOS).save(out_path, "PNG", optimize=True)


def _try_external_image_api(db: Session, full_prompt: str, neg_prompt: str, out_path: Path) -> Optional[str]:
    p = get_active_provider(db, "image")
    if not p:
        return None
    name = (p.get("provider_name") or "").lower()
    if name in ("local_guofeng", "local_studio", ""):
        return None
    base_url = (p.get("base_url") or "").rstrip("/")
    api_key = (p.get("api_key") or "").strip()
    model = (p.get("model_name") or "").strip()
    if not base_url or (not api_key and "comfyui" not in name):
        return None

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    try:
        # OpenAI Images / SiliconFlow Flux / Volcengine Jimeng compatible endpoint
        payload = {
            "model": model or "dall-e-3",
            "prompt": full_prompt,
            "size": "1024x1792" if "dall-e" in model.lower() else "720x1280",
            "n": 1,
        }
        if "siliconflow" in base_url or "flux" in model.lower():
            payload["negative_prompt"] = neg_prompt or DEFAULT_NEGATIVE_PROMPT
        with httpx.Client(timeout=60.0) as client:
            r = client.post(f"{base_url}/images/generations", headers=headers, json=payload)
            r.raise_for_status()
            data = r.json().get("data", [])
            if not data:
                return None
            first = data[0]
            if first.get("b64_json"):
                import base64
                _crop_to_9x16(base64.b64decode(first["b64_json"]), out_path)
                return f"live:{p['provider_name']}"
            if first.get("url"):
                img_resp = client.get(first["url"], timeout=30.0)
                img_resp.raise_for_status()
                _crop_to_9x16(img_resp.content, out_path)
                return f"live:{p['provider_name']}"
    except Exception:
        return None
    return None


def generate_scene_image(
    db: Session,
    project: RewriteProject,
    scene: Dict,
    book: Optional[Book] = None,
) -> Dict:
    style_key = project.visual_style or "seasonal_herbs"
    meta = VISUAL_STYLES.get(style_key, VISUAL_STYLES["seasonal_herbs"])
    total = len(project.storyboard_scenes or []) or 6

    filename = f"p{project.id}_s{scene['scene_no']:02d}_{uuid.uuid4().hex[:6]}.png"
    out_path = GENERATED_DIR / filename

    full_prompt = (
        f"{meta['prefix']}, {project.style_anchor or ''}, "
        f"{scene.get('visual_prompt', '')}, vertical 9:16 composition, no text"
    )
    neg_prompt = project.negative_prompt or DEFAULT_NEGATIVE_PROMPT

    provider = _try_external_image_api(db, full_prompt, neg_prompt, out_path)
    if not provider:
        _render_local_guofeng_card(scene, book, style_key, total, out_path)
        provider = "local_guofeng"

    return {
        "image_url": f"/media/generated/{filename}",
        "image_status": "ready",
        "image_provider": provider,
        "width": CANVAS_W,
        "height": CANVAS_H,
    }
