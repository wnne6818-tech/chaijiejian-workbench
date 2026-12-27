from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MEDIA_DIR = DATA_DIR / "media"
GENERATED_DIR = MEDIA_DIR / "generated"
COVERS_DIR = MEDIA_DIR / "covers"
UPLOADS_DIR = DATA_DIR / "uploads"
EXPORTS_DIR = DATA_DIR / "exports"
BGM_DIR = DATA_DIR / "bgm"
DB_PATH = DATA_DIR / "workbench.db"

for _d in (DATA_DIR, MEDIA_DIR, GENERATED_DIR, COVERS_DIR, UPLOADS_DIR, EXPORTS_DIR, BGM_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Senior-friendly defaults tailored for WeChat Channels Guoxue/History/Health books
SENIOR_CHAR_PER_SEC = 3.5
STANDARD_CHAR_PER_SEC = 4.4
DEFAULT_DISCLAIMER_TEXT = "内容源自图书分享，仅供参考，身体不适请及时就医"

FONT_CANDIDATES = {
    "serif_bold": [
        ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 2),
        ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc", 2),
        ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
        ("/System/Library/Fonts/Songti.ttc", 1),
        ("C:/Windows/Fonts/simsun.ttc", 0),
    ],
    "serif_regular": [
        ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc", 2),
        ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 2),
        ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
        ("/System/Library/Fonts/Songti.ttc", 0),
        ("C:/Windows/Fonts/simsun.ttc", 0),
    ],
    "sans_bold": [
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 2),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 2),
        ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
        ("/System/Library/Fonts/PingFang.ttc", 0),
        ("C:/Windows/Fonts/msyhbd.ttc", 0),
    ],
    "sans_regular": [
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 2),
        ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
        ("/System/Library/Fonts/PingFang.ttc", 0),
        ("C:/Windows/Fonts/msyh.ttc", 0),
    ],
}

ASS_FONT_NAME = os.getenv("ASS_FONT_NAME", "Noto Sans CJK SC")

BOOK_CATEGORIES = ["中医养生", "食疗节气", "国学典籍", "历史智慧", "家风处世"]

VISUAL_STYLES = {
    "ink_gongbi": {
        "label": "工笔水墨",
        "desc": "留白远山、工笔花鸟与淡墨意境，适合道德经与修身国学",
        "prefix": "Traditional Chinese Gongbi ink wash painting, refined brushwork, soft rice paper texture, poetic negative space, muted ink and vermilion seal accent, calm scholarly atmosphere",
        "palette": {
            "bg_top": (244, 240, 231),
            "bg_mid": (231, 224, 210),
            "bg_bot": (209, 200, 184),
            "ink": (34, 31, 28),
            "muted": (102, 95, 86),
            "accent": (176, 58, 46),
            "gold": (166, 124, 52),
            "card": (252, 249, 242),
            "line": (168, 157, 141),
        },
    },
    "ancient_parchment": {
        "label": "古籍宣纸",
        "desc": "暖黄线装典籍质感、竖排朱栏边框，最适合原文书摘与金句卡",
        "prefix": "Vintage Chinese ancient woodblock book aesthetic, warm aged Xuan paper texture, subtle vermilion frame lines, classical scholar study lighting, refined editorial composition",
        "palette": {
            "bg_top": (246, 236, 214),
            "bg_mid": (234, 217, 184),
            "bg_bot": (214, 192, 153),
            "ink": (44, 30, 19),
            "muted": (112, 86, 58),
            "accent": (168, 50, 38),
            "gold": (154, 108, 30),
            "card": (252, 246, 232),
            "line": (162, 134, 96),
        },
    },
    "epic_history": {
        "label": "史诗山河",
        "desc": "苍茫青黛山水、厚重暮金光影，适合资治通鉴与历史智慧",
        "prefix": "Epic Chinese historical landscape painting, misty blue-green mountains, golden dusk sunlight, dramatic depth, dignified classical cinema mood, rich painterly detail",
        "palette": {
            "bg_top": (32, 42, 49),
            "bg_mid": (48, 63, 71),
            "bg_bot": (24, 30, 35),
            "ink": (246, 239, 224),
            "muted": (196, 186, 168),
            "accent": (212, 92, 62),
            "gold": (218, 174, 96),
            "card": (42, 53, 60),
            "line": (112, 128, 136),
        },
    },
    "seasonal_herbs": {
        "label": "节气草本",
        "desc": "本草青碧、晨露暖阳与月窗构图，适合黄帝内经与四季食养",
        "prefix": "Serene Chinese botanical watercolor illustration, medicinal herbs tea cup bamboo window light, seasonal solar terms mood, warm herbal green and ivory tones, high legibility calm aesthetic",
        "palette": {
            "bg_top": (235, 240, 231),
            "bg_mid": (216, 226, 211),
            "bg_bot": (187, 203, 182),
            "ink": (31, 43, 35),
            "muted": (82, 101, 86),
            "accent": (178, 68, 48),
            "gold": (170, 124, 42),
            "card": (248, 250, 244),
            "line": (132, 152, 132),
        },
    },
    "zen_tearoom": {
        "label": "雅致茶室",
        "desc": "胡桃木茶案、斜阳窗棂与暖香氤氲，适合曾国藩家书与处世哲学",
        "prefix": "Cozy traditional Chinese tea room interior, warm afternoon sunlight through wooden lattice window, ceramic teapot and open thread-bound book on walnut desk, calm editorial photography",
        "palette": {
            "bg_top": (56, 44, 36),
            "bg_mid": (78, 61, 49),
            "bg_bot": (38, 30, 25),
            "ink": (249, 242, 228),
            "muted": (210, 194, 172),
            "accent": (208, 88, 56),
            "gold": (222, 180, 104),
            "card": (68, 53, 43),
            "line": (146, 122, 98),
        },
    },
}

DEFAULT_NEGATIVE_PROMPT = (
    "blurry, distorted text, garbled Chinese characters, watermark, logo, modern neon, "
    "purple cyberpunk, extra fingers, deformed hands, ugly face, low resolution, cluttered frame"
)

VOICE_PRESETS = [
    {
        "id": "zh-CN-YunjianNeural",
        "label": "磁性书评大叔（国学/历史）",
        "gender": "male",
        "desc": "厚重沉稳，最受45-70岁视频号受众信赖",
    },
    {
        "id": "zh-CN-YunxiNeural",
        "label": "沉稳叙事男声（故事/处世）",
        "gender": "male",
        "desc": "娓娓道来，适合家风故事与古籍典故",
    },
    {
        "id": "zh-CN-XiaoxiaoNeural",
        "label": "温润知性女声（养生/食疗）",
        "gender": "female",
        "desc": "亲切安心，适合节气食养与居家调理",
    },
    {
        "id": "zh-CN-YunyangNeural",
        "label": "儒雅播音男声（典籍/精读）",
        "gender": "male",
        "desc": "咬字端正清晰，适合中老年听书场景",
    },
    {
        "id": "zh-CN-XiaoyiNeural",
        "label": "亲和讲解女声（日常/家庭）",
        "gender": "female",
        "desc": "自然口语感强，拉近家庭关怀距离",
    },
]

DEFAULT_BGM_META = [
    {
        "id": "guqin_zen",
        "filename": "guqin_zen.wav",
        "label": "古琴禅意",
        "mood": "静心留白 · 道德经/修身/冥想养生",
    },
    {
        "id": "guofeng_flute",
        "filename": "guofeng_flute.wav",
        "label": "雅致竹韵",
        "mood": "温润清朗 · 黄帝内经/节气食养/历史",
    },
    {
        "id": "warm_study",
        "filename": "warm_study.wav",
        "label": "静谧书房",
        "mood": "沉稳大气 · 曾国藩/资治通鉴/家风",
    },
]


def resolve_font(kind: str = "serif_bold") -> Tuple[str, int]:
    for path, idx in FONT_CANDIDATES.get(kind, FONT_CANDIDATES["sans_regular"]):
        if os.path.exists(path):
            return path, idx
    for fallback_list in FONT_CANDIDATES.values():
        for path, idx in fallback_list:
            if os.path.exists(path):
                return path, idx
    return "", 0


def find_binary(name: str) -> str:
    return shutil.which(name) or ""


def get_system_capabilities() -> dict:
    serif_path, serif_idx = resolve_font("serif_bold")
    sans_path, sans_idx = resolve_font("sans_bold")
    ffmpeg_bin = find_binary("ffmpeg")
    ffprobe_bin = find_binary("ffprobe")
    try:
        import edge_tts  # noqa: F401
        edge_tts_ok = True
    except Exception:
        edge_tts_ok = False
    return {
        "ffmpeg": bool(ffmpeg_bin),
        "ffmpeg_path": ffmpeg_bin,
        "ffprobe": bool(ffprobe_bin),
        "serif_font": serif_path,
        "serif_font_index": serif_idx,
        "sans_font": sans_path,
        "sans_font_index": sans_idx,
        "ass_font_name": ASS_FONT_NAME,
        "edge_tts": edge_tts_ok,
        "db_path": str(DB_PATH),
    }
