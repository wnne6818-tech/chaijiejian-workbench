from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from ..config import (
    DEFAULT_DISCLAIMER_TEXT,
    DEFAULT_NEGATIVE_PROMPT,
    SENIOR_CHAR_PER_SEC,
    STANDARD_CHAR_PER_SEC,
    VISUAL_STYLES,
)
from ..models import BenchmarkVideo, Book, CopyAnalysis, PhraseBrick, RewriteProject
from .compliance import check_compliance, compute_similarity
from .gateway import chat_json_sync

REWRITE_SYSTEM_PROMPT = """你是微信视频号「国学历史 / 中老年养生健康」头部图书带货编剧。
必须严格遵守三条铁律：
1. 【防幻觉】必须且只能引用用户提供的「原书真实目录/书摘片段」中的典故、句子与章节，严禁编造假原文或假药方。
2. 【合规红线】严禁出现治病/根治/降压/降糖/抗癌/停药/改命/算命/转运/辟邪/不转不是等违规词。养生只能讲“顺时起居、温和食养、日常参考”。
3. 【适老口语】面向45-70岁受众，句短好懂、不端着、不贩卖焦虑，按约3.5字/秒估算每镜秒数。

严格返回 JSON：
{
  "title": "项目标题",
  "angle_style": "本篇切入视角",
  "hook_variants": ["钩子1", "钩子2", "钩子3", "钩子4", "钩子5"],
  "storyboard_scenes": [
    {
      "scene_no": 1,
      "stage": "黄金开篇",
      "narration": "这一镜的口播文案",
      "duration_sec": 7.5,
      "visual_prompt": "英文画面提示词（纯景物/意境/静物，不要画面内文字）",
      "subtitle_highlight": "2-6字高亮关键词",
      "motion": "zoom_in_slow|zoom_out_slow|pan_left_slow|pan_right_slow",
      "transition": "fade"
    }
  ]
}"""


def _est_duration(text: str, senior_mode: bool = True) -> float:
    cps = SENIOR_CHAR_PER_SEC if senior_mode else STANDARD_CHAR_PER_SEC
    cleaned = re.sub(r"[\s，。！？；：、“”‘’（）()《》]", "", text or "")
    return round(max(3.2, len(cleaned) / cps), 1)


def _select_excerpts(book: Optional[Book], selected_ids: Optional[List[str]]) -> List[Dict[str, Any]]:
    if not book or not book.source_excerpts:
        return []
    excerpts = list(book.source_excerpts)
    if selected_ids:
        picked = [e for e in excerpts if str(e.get("id")) in {str(x) for x in selected_ids}]
        if picked:
            return picked
    return excerpts[:2]


def _pick_default_style(category: str) -> str:
    return {
        "中医养生": "seasonal_herbs",
        "食疗节气": "seasonal_herbs",
        "国学典籍": "ink_gongbi",
        "历史智慧": "epic_history",
        "家风处世": "zen_tearoom",
    }.get(category or "", "ancient_parchment")


def _extract_highlight(text: str, fallback: str = "") -> str:
    m = re.search(r"《([^》]{2,10})》", text)
    if m:
        return f"《{m.group(1)}》"
    m2 = re.search(r"“([^”]{2,8})”", text)
    if m2:
        return m2.group(1)
    if fallback:
        return fallback[:8]
    clean = re.sub(r"[，。！？；：、“”《》]", "", text)
    return clean[:6] if len(clean) >= 6 else clean


def _build_hook_variants(book_title: str, category: str, pain: str, excerpt_quote: str, angle: str) -> List[str]:
    short_book = f"《{book_title}》"
    if category in ("中医养生", "食疗节气"):
        return [
            f"过了五十五岁，别再一味靠大补硬扛了！{short_book}里的老办法既省钱又安心。",
            f"同样是换季，为什么有的老友神清气爽，有的却总觉着乏力？答案常在日常起居里。",
            f"老祖宗留下这句“{excerpt_quote[:12]}”，可惜很多人过了半辈子才真正读懂。",
            f"如果你晚上也容易{pain[:10]}，今晚不妨试试古书里这件温和不费力的小事。",
            f"家里掌勺的老伴注意了：天凉后的早晚三餐，顺序对了整个人都舒坦很多。",
        ]
    return [
        f"人到五十才慢慢悟透，真正滋养一个家的，从来不是大道理，而是{short_book}里的分寸感。",
        f"为什么越是有阅历的人，晚年反而越喜欢翻一翻老祖宗留下的经典？",
        f"古人早就讲过“{excerpt_quote[:12]}”，放到今天的家庭和人际里依然通透得很。",
        f"遇事总容易{pain[:10]}？读懂古人的这两句劝告，心里一下就松快了。",
        f"留给晚辈最好的底气，不是存折上的数字，而是书架上这本能传家的通俗经典。",
    ]


def _heuristic_generate(
    book: Optional[Book],
    cited_excerpts: List[Dict[str, Any]],
    analysis: Optional[CopyAnalysis],
    bricks: List[PhraseBrick],
    rewrite_mode: str,
    angle_style: str,
    visual_style: str,
    senior_mode: bool,
) -> Dict[str, Any]:
    title_str = book.title if book else "黄帝内经四季养命课"
    author_str = book.author if book else "传统经典编委会"
    cat = book.category if book else "中医养生"
    pains = (book.pain_points if book else None) or ["换季睡不踏实、容易疲乏", "想读经典却怕文言文晦涩"]
    sells = (book.selling_points if book else None) or ["大字护眼排版", "白话图解一看就懂", "顺时起居实用参考"]
    quotes = (book.golden_quotes if book else None) or ["顺其自然，起居有常"]

    primary_excerpt = cited_excerpts[0] if cited_excerpts else {
        "chapter": "精选篇目",
        "title": "经典选段",
        "content": quotes[0],
    }
    second_excerpt = cited_excerpts[1] if len(cited_excerpts) > 1 else None
    excerpt_snippet = primary_excerpt["content"].strip()[:58]
    second_snippet = (second_excerpt["content"].strip()[:46] if second_excerpt else sells[0])

    # Incorporate user-selected PhraseBricks when provided
    brick_hook = next((b.content for b in bricks if b.brick_type == "hook"), "")
    brick_trans = next((b.content for b in bricks if b.brick_type == "transition"), "")
    brick_cta = next((b.content for b in bricks if b.brick_type == "cta"), "")

    is_health = cat in ("中医养生", "食疗节气")

    angle_hooks = {
        "节气时令切入": f"一到换季降温，不少老友觉得{pains[0]}，其实问题往往藏在平时没注意的起居小细节里。",
        "常见误区反转": f"很多人都以为保养必须靠昂贵补品，翻开《{title_str}》才发现，咱们恰恰忽略了最朴素的日常规律。",
        "古人真实典故切入": f"两千年前的先贤就在{primary_excerpt.get('chapter', '典籍')}里写透了一句话，放到今天的日子里依然让人佩服。",
        "家人温情关怀": f"人到中年往后，最值得花心思照顾的，其实就是自己和老伴每天的饮食起居与心境安稳。",
        "温和节气科普": f"过了五十岁才越来越明白，照顾身心其实不用折腾，照着《{title_str}》里的顺时经验做就挺踏实。",
    }
    hook_narration = brick_hook or angle_hooks.get(angle_style, angle_hooks["温和节气科普"])

    pain_narration = (
        f"就像身边很多朋友常遇到的困扰：{pains[0]}，加上平时又忙着操心家里琐事，越想歇好反而越觉得精力跟不上。"
        if is_health
        else f"咱们这一代人，年轻时忙着打拼，到了稳重年纪却常因为{pains[0]}，心里攒了不少无处说的话。"
    )

    excerpt_narration = (
        brick_trans + " " if brick_trans else ""
    ) + f"在《{title_str}》的「{primary_excerpt.get('chapter', '核心章节')}」中，原文特别提到：{excerpt_snippet}。换成大白话来理解，就是把步子放慢、把细节理顺。"

    story_narration = (
        f"书中还贴心结合日常场景拆解道：{second_snippet}。"
        + ("不用去记那些复杂晦涩的古方，早睡半小时、顺应时令吃碗温热家常饭，心里也踏实很多。" if is_health else "不需要背诵厚厚文言文，遇事留三分余地、先稳住心气，家庭关系自然顺畅不少。")
    )

    book_narration = (
        f"这也是我案头常备这本《{title_str}》的原因，由{author_str}用心整理，"
        f"主打{'、'.join(sells[:3])}，字体清朗宽行距，不用戴老花镜也能舒舒服服翻半小时。"
    )

    cta_narration = brick_cta or (
        f"觉得今天这段分享对您或家里人有帮助，不妨先点赞收藏，顺手转给老伴或老友看看。"
        f"想把这本《{title_str}》带回书房慢慢翻阅的朋友，直接点击左下角小黄车就能了解。"
    )

    scene_visuals = (
        [
            "Warm morning sunlight through wooden lattice window, elderly peaceful tea table with ceramic cup, bamboo shadow, serene Chinese home",
            "Close up of steaming ginger pear herbal tea in celadon bowl, dried jujube and chrysanthemum on linen cloth, gentle vapor",
            "Open classical Chinese thread-bound book on aged Xuan paper desk, soft brush holder and inkstone, peaceful golden hour light",
            "Traditional Chinese courtyard in autumn breeze, golden ginkgo leaves and calm stone path, poetic healing mood",
            "Hardcover classical wellness book standing beside porcelain teacup and fresh green bamboo sprig, warm studio lighting",
            "Warm minimalist wooden bookshelf with classical books and soft lantern glow, generous clean space for book showcase",
        ]
        if is_health
        else [
            "Misty ancient Chinese mountain landscape at dawn, lone pavilion overlooking calm river, poetic classical ink mood",
            "Warm candlelit scholar study room, walnut desk with scroll and ceramic teapot, quiet contemplative atmosphere",
            "Open ancient history book pages illuminated by soft afternoon window light, bamboo shadows drifting across desk",
            "Classical Chinese garden courtyard with pine tree and stone bridge, calm reflection in koi pond, harmonious mood",
            "Dignified hardcover Chinese classic book placed on dark wood stand beside ink brush and seal, soft dramatic lighting",
            "Peaceful library shelf with warm lantern light and golden autumn leaves outside window, balanced vertical composition",
        ]
    )

    motions = ["zoom_in_slow", "pan_right_slow", "zoom_out_slow", "pan_left_slow", "zoom_in_slow", "zoom_out_slow"]
    raw_scenes = [
        ("黄金开篇", hook_narration, scene_visuals[0], _extract_highlight(hook_narration, title_str)),
        ("痛点共鸣", pain_narration, scene_visuals[1], _extract_highlight(pains[0])),
        ("原书溯源", excerpt_narration, scene_visuals[2], primary_excerpt.get("chapter", "原书精选")[:8]),
        ("白话落地", story_narration, scene_visuals[3], "温和顺时" if is_health else "稳住心气"),
        ("书目推荐", book_narration, scene_visuals[4], f"《{title_str[:8]}》"),
        ("结尾引导", cta_narration, scene_visuals[5], "左下角小黄车"),
    ]

    storyboard = []
    for idx, (stage, narr, vis, hl) in enumerate(raw_scenes, start=1):
        storyboard.append({
            "scene_no": idx,
            "stage": stage,
            "narration": narr.strip(),
            "duration_sec": _est_duration(narr, senior_mode),
            "visual_prompt": vis,
            "subtitle_highlight": hl,
            "motion": motions[(idx - 1) % len(motions)],
            "transition": "fade",
            "image_url": "",
            "audio_url": "",
            "audio_duration_sec": 0.0,
            "image_status": "pending",
            "audio_status": "pending",
            "audio_provider": "",
            "is_book_card": stage in ("书目推荐", "结尾引导"),
        })

    hooks = _build_hook_variants(title_str, cat, pains[0], excerpt_snippet, angle_style)
    mode_label = {
        "cross_book_clone": "跨书复刻",
        "multi_angle": "多视角二创",
        "story_drama": "典故叙事",
        "dry_goods": "书摘干货",
        "hook_ab": "钩子裂变",
    }.get(rewrite_mode, "原书二创")

    return {
        "title": f"《{title_str}》· {angle_style}（{mode_label}）",
        "angle_style": angle_style,
        "hook_variants": hooks,
        "storyboard_scenes": storyboard,
    }


def generate_rewrite(
    db: Session,
    book_id: Optional[int],
    analysis_id: Optional[int] = None,
    source_video_id: Optional[int] = None,
    selected_excerpt_ids: Optional[List[str]] = None,
    brick_ids: Optional[List[int]] = None,
    rewrite_mode: str = "cross_book_clone",
    angle_style: str = "温和节气科普",
    visual_style: Optional[str] = None,
    voice_style: str = "zh-CN-YunjianNeural",
    senior_mode: bool = True,
    show_disclaimer: Optional[bool] = None,
    owner_tag: str = "主理人",
) -> RewriteProject:
    book = db.query(Book).filter(Book.id == book_id).first() if book_id else None
    analysis = db.query(CopyAnalysis).filter(CopyAnalysis.id == analysis_id).first() if analysis_id else None
    source_video = None
    if source_video_id:
        source_video = db.query(BenchmarkVideo).filter(BenchmarkVideo.id == source_video_id).first()
    elif analysis:
        source_video = db.query(BenchmarkVideo).filter(BenchmarkVideo.id == analysis.video_id).first()

    cited = _select_excerpts(book, selected_excerpt_ids)
    bricks = db.query(PhraseBrick).filter(PhraseBrick.id.in_(brick_ids)).all() if brick_ids else []
    for br in bricks:
        br.usage_count = (br.usage_count or 0) + 1

    cat = book.category if book else (source_video.category if source_video else "中医养生")
    chosen_visual = visual_style or _pick_default_style(cat)
    disclaimer_on = (cat in ("中医养生", "食疗节气")) if show_disclaimer is None else bool(show_disclaimer)

    # Try live LLM first if configured
    excerpt_text = "\n".join(
        [f"- 【{e.get('chapter', '')} | {e.get('title', '')}】{e.get('content', '')}" for e in cited]
    ) or "（请严格围绕图书基本信息撰写，不编造古籍原文）"
    brick_text = "\n".join([f"- ({b.brick_type}) {b.content}" for b in bricks]) or "无"
    user_prompt = (
        f"目标图书：《{book.title if book else '经典好书'}》 / 作者：{book.author if book else ''}\n"
        f"垂类：{cat} | 价格：¥{book.price if book else 39.8}\n"
        f"核心痛点：{', '.join(book.pain_points or []) if book else ''}\n"
        f"核心卖点：{', '.join(book.selling_points or []) if book else ''}\n"
        f"【必须引用的原书真实书摘片段（防幻觉）】：\n{excerpt_text}\n"
        f"参考爆款公式：{analysis.reusable_formula if analysis else '经典结构'}\n"
        f"指定融入的话术乐高组件：\n{brick_text}\n"
        f"二创模式：{rewrite_mode} | 切入视角：{angle_style}\n"
        f"适老慢语速模式：{'开启（3.5字/秒）' if senior_mode else '标准'}\n"
        f"请输出6个分镜（第5、6镜推荐图书并引导小黄车）及5条A/B测试钩子。"
    )
    llm_data = chat_json_sync(db, REWRITE_SYSTEM_PROMPT, user_prompt, temperature=0.72)

    if llm_data and isinstance(llm_data.get("storyboard_scenes"), list) and len(llm_data["storyboard_scenes"]) >= 3:
        scenes = []
        for idx, sc in enumerate(llm_data["storyboard_scenes"], start=1):
            narr = str(sc.get("narration", "")).strip()
            scenes.append({
                "scene_no": idx,
                "stage": sc.get("stage", f"第{idx}镜"),
                "narration": narr,
                "duration_sec": float(sc.get("duration_sec") or _est_duration(narr, senior_mode)),
                "visual_prompt": sc.get("visual_prompt", "calm traditional Chinese scholar study"),
                "subtitle_highlight": sc.get("subtitle_highlight", _extract_highlight(narr)),
                "motion": sc.get("motion", "zoom_in_slow"),
                "transition": sc.get("transition", "fade"),
                "image_url": "",
                "audio_url": "",
                "audio_duration_sec": 0.0,
                "image_status": "pending",
                "audio_status": "pending",
                "audio_provider": "",
                "is_book_card": idx >= len(llm_data["storyboard_scenes"]) - 1,
            })
        data = {
            "title": llm_data.get("title") or f"《{book.title if book else '新项目'}》· {angle_style}",
            "angle_style": llm_data.get("angle_style") or angle_style,
            "hook_variants": llm_data.get("hook_variants") or [],
            "storyboard_scenes": scenes,
        }
    else:
        data = _heuristic_generate(book, cited, analysis, bricks, rewrite_mode, angle_style, chosen_visual, senior_mode)

    full_script = "\n\n".join(s["narration"] for s in data["storyboard_scenes"])
    comp = check_compliance(full_script)
    sim = compute_similarity(source_video.transcript if source_video else "", full_script)
    total_dur = int(round(sum(float(s["duration_sec"]) for s in data["storyboard_scenes"])))

    style_meta = VISUAL_STYLES.get(chosen_visual, VISUAL_STYLES["seasonal_herbs"])
    proj = RewriteProject(
        title=data["title"],
        source_video_id=source_video.id if source_video else None,
        analysis_id=analysis.id if analysis else None,
        book_id=book.id if book else None,
        cited_excerpts=cited,
        rewrite_mode=rewrite_mode,
        angle_style=data["angle_style"],
        target_duration_sec=total_dur,
        voice_style=voice_style,
        visual_style=chosen_visual,
        style_anchor=f"{style_meta['label']}基调，温暖自然光线，留白透气，人物与道具色调全片统一",
        negative_prompt=DEFAULT_NEGATIVE_PROMPT,
        full_script=full_script,
        similarity_score=sim["similarity_score"],
        overlap_phrases=sim["overlap_phrases"],
        compliance_score=comp["score"],
        compliance_issues=comp["issues"],
        has_high_risk=comp["has_high_risk"],
        hook_variants=data["hook_variants"],
        storyboard_scenes=data["storyboard_scenes"],
        senior_mode=senior_mode,
        show_disclaimer=disclaimer_on,
        disclaimer_text=DEFAULT_DISCLAIMER_TEXT,
        owner_tag=owner_tag,
        status="scripted",
    )
    db.add(proj)
    if source_video:
        source_video.status = "rewritten"
    db.commit()
    db.refresh(proj)
    return proj


def batch_fission_for_book(
    db: Session,
    book_id: int,
    analysis_id: Optional[int] = None,
    visual_style: Optional[str] = None,
    voice_style: str = "zh-CN-YunjianNeural",
    senior_mode: bool = True,
    owner_tag: str = "主理人",
) -> List[RewriteProject]:
    """Generate 3 differentiated angle projects for a single book ('一书多裂变')."""
    angles = ["节气时令切入", "常见误区反转", "古人真实典故切入"]
    book = db.query(Book).filter(Book.id == book_id).first()
    excerpts = list(book.source_excerpts or []) if book else []
    created: List[RewriteProject] = []
    for i, angle in enumerate(angles):
        # Rotate cited excerpts across variants so each project has genuinely distinct content
        selected = [str(excerpts[i % len(excerpts)]["id"])] if excerpts else None
        proj = generate_rewrite(
            db=db,
            book_id=book_id,
            analysis_id=analysis_id,
            selected_excerpt_ids=selected,
            rewrite_mode="multi_angle",
            angle_style=angle,
            visual_style=visual_style,
            voice_style=voice_style,
            senior_mode=senior_mode,
            owner_tag=owner_tag,
        )
        created.append(proj)
    return created


def generate_hook_variants(db: Session, book_id: Optional[int], topic: str = "") -> List[str]:
    book = db.query(Book).filter(Book.id == book_id).first() if book_id else None
    title_str = book.title if book else (topic or "国学经典")
    cat = book.category if book else "国学典籍"
    pain = (book.pain_points[0] if book and book.pain_points else "心神浮躁、睡不踏实")
    quote = (book.golden_quotes[0] if book and book.golden_quotes else "起居有常，不妄作劳")
    return _build_hook_variants(title_str, cat, pain, quote, "钩子裂变")
