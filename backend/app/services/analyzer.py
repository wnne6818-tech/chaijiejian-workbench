from __future__ import annotations

import re
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from ..config import SENIOR_CHAR_PER_SEC
from ..models import BenchmarkVideo, CopyAnalysis, PhraseBrick
from .compliance import check_compliance
from .gateway import chat_json_sync

SYSTEM_PROMPT = """你是一位专注微信视频号「国学历史 / 中老年养生健康」图书带货的资深内容总监。
请从第一性原理出发拆解这条对标爆款逐字稿，严格输出合法 JSON（不要 Markdown 代码块外的多余说明）：
{
  "hook_type": "痛点直击|反常识认知|故事悬念|身份点名|权威典籍",
  "hook_text": "前1-2句黄金钩子原文",
  "hook_score": 88,
  "target_persona": "核心受众画像与生活处境",
  "social_currency": "视频号转发给老伴/子女/家族群的核心社交动机",
  "emotion_curve": [
    {"phase": "开篇", "emotion": "警觉/共鸣", "intensity": 82, "excerpt": "短句"}
  ],
  "structure_segments": [
    {"stage": "hook", "label": "黄金前3秒", "text": "段落原文", "word_count": 30, "est_sec": 8.6, "purpose": "抓注意力"}
  ],
  "reusable_formula": "一句话总结结构公式",
  "formula_template": "带[槽位]的二创模板",
  "winning_factors": ["因素1", "因素2", "因素3"],
  "overall_score": 86,
  "bricks": [
    {"brick_type": "hook|transition|proof|cta", "title": "短标题", "content": "可直接复用的合规话术"}
  ]
}"""


def _split_sentences(text: str) -> List[str]:
    raw = re.split(r"(?<=[。！？!?；;])", (text or "").strip())
    return [s.strip() for s in raw if s.strip()]


def _detect_hook_type(hook: str) -> str:
    if any(k in hook for k in ["为什么", "别再", "错了", "其实", "恰恰相反", "不是"]):
        return "反常识认知"
    if any(k in hook for k in ["人到", "过了", "退休", "五十", "六十", "中老年", "老友", "父母"]):
        return "身份点名"
    if any(k in hook for k in ["黄帝内经", "曾国藩", "司马光", "道德经", "资治通鉴", "本草纲目", "古人", "老祖宗"]):
        return "权威典籍"
    if any(k in hook for k in ["那天", "有一次", "邻居", "故事", "写过"]):
        return "故事悬念"
    return "痛点直击"


def _est_sec(text: str) -> float:
    chars = len(re.sub(r"[\s，。！？；：、“”‘’（）()《》]", "", text or ""))
    return round(max(2.0, chars / SENIOR_CHAR_PER_SEC), 1)


def _heuristic_analyze(video: BenchmarkVideo) -> Dict[str, Any]:
    sents = _split_sentences(video.transcript)
    if not sents:
        sents = [video.title]

    n = len(sents)
    hook_text = "".join(sents[: min(2, max(1, n // 5))])
    pain_text = "".join(sents[1 : max(2, n // 3)]) if n >= 3 else sents[0]
    story_text = "".join(sents[max(2, n // 3) : max(3, (n * 2) // 3)]) if n >= 4 else "".join(sents[1:])
    book_text = ""
    cta_text = ""

    # Locate book mention sentence & CTA sentence accurately
    book_idx = -1
    cta_idx = -1
    for i, s in enumerate(sents):
        if book_idx == -1 and any(k in s for k in ["《", "这本书", "这套书", "翻看", "精读本", "图典", "养命课"]):
            book_idx = i
        if any(k in s for k in ["小黄车", "左下角", "链接", "带回家", "收藏", "转给", "拍"]):
            cta_idx = i

    if book_idx != -1:
        book_text = sents[book_idx]
    else:
        book_text = sents[-2] if n >= 2 else sents[-1]
    if cta_idx != -1:
        cta_text = "".join(sents[cta_idx:])
    else:
        cta_text = sents[-1]

    hook_type = _detect_hook_type(hook_text)
    share_ratio = video.shares / max(1, video.likes)
    hook_score = round(min(96.0, 74.0 + min(15.0, share_ratio * 18.0) + (4.0 if len(hook_text) <= 46 else 0.0)), 1)

    segments = [
        {"stage": "hook", "label": "黄金前3秒钩子", "text": hook_text, "word_count": len(hook_text), "est_sec": _est_sec(hook_text), "purpose": f"使用「{hook_type}」迅速拦截45-70岁受众划屏"},
        {"stage": "pain", "label": "生活痛点共鸣", "text": pain_text, "word_count": len(pain_text), "est_sec": _est_sec(pain_text), "purpose": "描摹常见起居困扰或家庭相处焦虑，建立同频感"},
        {"stage": "story", "label": "古籍/典故破题", "text": story_text or pain_text, "word_count": len(story_text or pain_text), "est_sec": _est_sec(story_text or pain_text), "purpose": "借传统经典权威给出朴素解法，提升信任感"},
        {"stage": "book_intro", "label": "图书出场与卖点", "text": book_text, "word_count": len(book_text), "est_sec": _est_sec(book_text), "purpose": "强调大字护眼、图文白话、低门槛阅读体验"},
        {"stage": "proof", "label": "适老价值收束", "text": "内容通俗实在，不用戴老花镜也能轻松翻阅，全家都能受益。", "word_count": 26, "est_sec": _est_sec("内容通俗实在，不用戴老花镜也能轻松翻阅，全家都能受益。"), "purpose": "消除中老年买书看不懂、读不进去的顾虑"},
        {"stage": "cta", "label": "小黄车转化引导", "text": cta_text, "word_count": len(cta_text), "est_sec": _est_sec(cta_text), "purpose": "温和引导收藏转发，并指明左下角小黄车入口"},
    ]

    cat = video.category or "中医养生"
    if cat in ("中医养生", "食疗节气"):
        persona = "45-70岁关注自身与伴侣日常起居、偏爱温和顺时调养的中老年群体，及为父母选书的子女"
        currency = "「转发给老伴/家人群提醒添衣、好好吃饭睡觉」，体现关心与体贴，极易带来高转发"
    else:
        persona = "40-68岁注重家庭氛围、晚辈教育、退休后心境安顿与人生通透感的视频号核心用户"
        currency = "「转发给老友/子女共勉」，借古人智慧体面表达生活提醒，兼顾社交面子与共鸣"

    emotion_curve = [
        {"phase": "开篇留人", "emotion": "警觉共鸣", "intensity": 82, "excerpt": hook_text[:18]},
        {"phase": "痛点触达", "emotion": "认同感叹", "intensity": 74, "excerpt": pain_text[:18]},
        {"phase": "经典破局", "emotion": "恍然释怀", "intensity": 88, "excerpt": (story_text or pain_text)[:18]},
        {"phase": "图书承接", "emotion": "安心信任", "intensity": 79, "excerpt": book_text[:18]},
        {"phase": "结尾促单", "emotion": "温暖行动", "intensity": 86, "excerpt": cta_text[:18]},
    ]

    reusable_formula = f"【{hook_type}开篇】+【中老年日常痛点共鸣】+【典籍原文温和破题】+【大字白话适老卖点】+【温和收藏转发+小黄车】"
    formula_template = (
        "【钩子】很多[年龄段]的朋友，常遇到[具体日常困扰]，其实[经典名著]早就点明了。\n"
        "【共鸣】以前咱们总以为[常见误区]，结果越做越[负面体感]。\n"
        "【原文破题】原书里讲“[真实书摘金句]”，翻译成白话就是[可执行小习惯]。\n"
        "【图书承接】想系统翻看的话，这本《[书名]》[大字护眼/图文并茂/白话精解]。\n"
        "【结尾】觉得在理先收藏转给[老伴/老友]，需要的话点左下角小黄车即可。"
    )

    overall = round(min(97.0, hook_score * 0.45 + min(100.0, video.virality_score) * 0.55), 1)

    return {
        "hook_type": hook_type,
        "hook_text": hook_text,
        "hook_score": hook_score,
        "target_persona": persona,
        "social_currency": currency,
        "emotion_curve": emotion_curve,
        "structure_segments": segments,
        "reusable_formula": reusable_formula,
        "formula_template": formula_template,
        "winning_factors": [
            f"转发/点赞比达 {share_ratio:.2f}，精准踩中视频号「家人关心」社交裂变密码",
            "去说教、重白话与大字护眼，直击中老年「想学经典但怕啃不动」核心顾虑",
            "节奏控制在适老舒适区间，起承转合清晰，不制造恐慌焦虑也能温和促单",
        ],
        "overall_score": overall,
        "model_used": "local-guoxue-analyzer (Demo/启发式)",
        "bricks": [
            {"brick_type": "hook", "title": f"{video.category} · {hook_type}钩子", "content": hook_text},
            {"brick_type": "transition", "title": f"{video.category} · 经典承接过渡", "content": f"其实老祖宗早就把道理说透了，这本《{video.book_mentioned or '经典好书'}》里就用大白话讲得明明白白。"},
            {"brick_type": "cta", "title": f"{video.category} · 温和收藏转发CTA", "content": cta_text},
        ],
    }


def extract_phrase_bricks(
    db: Session,
    analysis: CopyAnalysis,
    video: BenchmarkVideo,
    raw_bricks: List[Dict[str, Any]],
) -> int:
    """Persist high-quality extracted hooks/transitions/CTAs into the reusable PhraseBrick library."""
    added = 0
    for b in raw_bricks:
        content = (b.get("content") or "").strip()
        if len(content) < 8:
            continue
        exists = db.query(PhraseBrick).filter(PhraseBrick.content == content).first()
        if exists:
            continue
        comp = check_compliance(content)
        brick = PhraseBrick(
            brick_type=b.get("brick_type", "hook"),
            category=video.category or "中医养生",
            title=(b.get("title") or f"{video.category}话术组件")[:120],
            content=content,
            source_video_id=video.id,
            source_analysis_id=analysis.id,
            tags=[analysis.hook_type, video.category or "国学"],
            score=analysis.hook_score if b.get("brick_type") == "hook" else analysis.overall_score,
            is_compliant=not comp["has_high_risk"],
        )
        db.add(brick)
        added += 1
    return added


def analyze_video(db: Session, video: BenchmarkVideo) -> Dict[str, Any]:
    user_prompt = (
        f"视频标题：{video.title}\n"
        f"垂类：{video.category}\n"
        f"关联图书：{video.book_mentioned}\n"
        f"互动数据：播放 {video.views} / 点赞 {video.likes} / 转发 {video.shares} / 收藏 {video.favorites} / 预估销量 {video.est_sales}\n"
        f"完整逐字稿：\n{video.transcript}"
    )
    llm_res = chat_json_sync(db, SYSTEM_PROMPT, user_prompt, temperature=0.4)
    if llm_res:
        data = llm_res
        model_used = llm_res.get("_model_used", "llm-live")
    else:
        data = _heuristic_analyze(video)
        model_used = data["model_used"]

    compliance = check_compliance(video.transcript)
    analysis = CopyAnalysis(
        video_id=video.id,
        hook_type=data.get("hook_type", "痛点直击"),
        hook_text=data.get("hook_text", ""),
        hook_score=float(data.get("hook_score", 82.0)),
        target_persona=data.get("target_persona", ""),
        social_currency=data.get("social_currency", ""),
        emotion_curve=data.get("emotion_curve", []),
        structure_segments=data.get("structure_segments", []),
        reusable_formula=data.get("reusable_formula", ""),
        formula_template=data.get("formula_template", ""),
        winning_factors=data.get("winning_factors", []),
        compliance_risks=compliance,
        overall_score=float(data.get("overall_score", 84.0)),
        model_used=model_used,
    )
    db.add(analysis)
    db.flush()

    bricks_added = extract_phrase_bricks(db, analysis, video, data.get("bricks", []))
    video.status = "analyzed"
    db.commit()
    db.refresh(analysis)
    return {
        "analysis": analysis,
        "bricks_added": bricks_added,
        "mode": "live" if llm_res else "demo",
    }
