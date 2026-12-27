from __future__ import annotations

import csv
import io
import json
import math
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from ..config import COVERS_DIR, UPLOADS_DIR, find_binary
from ..models import BenchmarkAccount, BenchmarkVideo, CollectionRule, CollectionRunLog
from .gateway import get_active_provider

# Curated candidate radar pool strictly focused on WeChat Channels Guoxue / History / Senior Health books
RADAR_CANDIDATE_POOL: List[Dict[str, Any]] = [
    {
        "title": "霜降前后别急着乱补，古人早就把饮食顺序写在《黄帝内经》里",
        "author_name": "节气老书房",
        "wechat_id": "gh_jieqi_shufang",
        "category": "食疗节气",
        "followers": 28600,
        "duration_sec": 74,
        "publish_time": "2026-12-24",
        "views": 186000,
        "likes": 6200,
        "comments": 480,
        "shares": 4300,
        "favorites": 3850,
        "est_sales": 640,
        "book_price": 58.0,
        "has_cart": True,
        "book_mentioned": "本草纲目居家食养图典",
        "transcript": "霜降一过，天气渐凉，很多中老年朋友一早起来就爱吃大鱼大肉想补身子，结果越吃越觉得浑身发沉。其实老祖宗早就把换季吃什么写明白了。就像《黄帝内经》里讲的“秋冬养阴”，重在温和润燥，而不是猛塞油腻。我把这本《本草纲目居家食养图典》放床头翻了三年，它不讲晦涩药理，而是按二十四节气一页一食材画得清清楚楚，大字彩图不费眼。比如白萝卜搭陈皮、山药配小米，都是菜市场花几块钱就能买齐的家常方子。觉得有用不妨先收藏，转给家里掌勺的老伴看看，需要的话点左下角小黄车就能带回家。",
    },
    {
        "title": "人到五十才读懂曾国藩：真正拖垮一个家的，往往不是穷",
        "author_name": "松风读史",
        "wechat_id": "gh_songfeng_dushi",
        "category": "家风处世",
        "followers": 19200,
        "duration_sec": 82,
        "publish_time": "2026-12-23",
        "views": 245000,
        "likes": 8900,
        "comments": 720,
        "shares": 6100,
        "favorites": 4200,
        "est_sales": 920,
        "book_price": 49.0,
        "has_cart": True,
        "book_mentioned": "曾国藩家书精读本",
        "transcript": "人到五十才慢慢看明白，真正让人疲惫的，往往不是兜里钱少，而是家里人天天互相指责、谁也不肯先退一步。曾国藩一生写过一千多封家书，他管教儿女从不用大嗓门吼，只抓三件小事：勤俭、谦和、早起读书。他在信里跟弟弟说“家败离不得个奢字，人败离不得个逸字”。以前啃文言文总觉得吃力，后来换成这本《曾国藩家书精读本》，原文旁配大字白话和家风故事，晚上泡杯清茶翻两页，心气自然就顺了。家里有晚辈的建议留一本放在茶几上，想看的朋友直接点左下角小黄车。",
    },
    {
        "title": "老祖宗的睡眠智慧：子时躺下为什么比补品更养人？",
        "author_name": "本草拾光",
        "wechat_id": "gh_bencao_shiguang",
        "category": "中医养生",
        "followers": 34500,
        "duration_sec": 68,
        "publish_time": "2026-12-25",
        "views": 312000,
        "likes": 11200,
        "comments": 950,
        "shares": 8400,
        "favorites": 6900,
        "est_sales": 1180,
        "book_price": 39.8,
        "has_cart": True,
        "book_mentioned": "黄帝内经四季养命课",
        "transcript": "很多老友过了五十五岁，白天没干重活，夜里却翻来覆去睡不踏实，一早起来脑袋发沉。其实问题常出在晚上的作息节奏上。古书《黄帝内经》讲“卧则血归于肝”，夜里十一点到凌晨三点，本来就是身体安静休整的时候，这时候还在刷手机操心明天的琐事，第二天哪能有精神？我常翻这本《黄帝内经四季养命课》，它把十二时辰起居和春夏秋冬顺时养护拆成老百姓听得懂的大白话，配图清晰字号也大。今晚不妨九点半把手机放客厅，泡脚温热再歇息。想要系统了解顺时起居的朋友，左下角小黄车已经挂好了。",
    },
    {
        "title": "司马光用十九年写成《资治通鉴》，只为告诉后人这三条识人底线",
        "author_name": "青灯话历史",
        "wechat_id": "gh_qingdeng_hist",
        "category": "历史智慧",
        "followers": 148000,
        "duration_sec": 88,
        "publish_time": "2026-12-22",
        "views": 420000,
        "likes": 15600,
        "comments": 1340,
        "shares": 9800,
        "favorites": 7400,
        "est_sales": 1420,
        "book_price": 68.0,
        "has_cart": True,
        "book_mentioned": "资治通鉴处世智慧",
        "transcript": "为什么上了年纪的人越来越爱读历史？因为现实里走过的弯路，几百年前的古人早就替我们踩过一遍了。司马光耗费十九年编成《资治通鉴》，里面有句话读完令人警醒：才胜德谓之小人，德胜才谓之君子。交朋友、处邻里、选晚辈伴侣，看的可不只是嘴皮子利索，而是顺境守不守本分、逆境靠不靠得住。原书太厚太深，怕枯燥的话就看看这套《资治通鉴处世智慧》，精选八十多个经典历史局，白话拆解人情与分寸。喜欢读史明智的老友，点左下角小黄车就能翻阅。",
    },
    {
        "title": "脾胃怕冷的人，早上喝粥记着加一样家常食材",
        "author_name": "青竹堂笔记",
        "wechat_id": "gh_qingzhu_biji",
        "category": "食疗节气",
        "followers": 42100,
        "duration_sec": 62,
        "publish_time": "2026-12-24",
        "views": 168000,
        "likes": 5400,
        "comments": 390,
        "shares": 3920,
        "favorites": 3600,
        "est_sales": 510,
        "book_price": 58.0,
        "has_cart": True,
        "book_mentioned": "本草纲目居家食养图典",
        "transcript": "一到天冷，不少人早起空腹端起凉白开或者只喝一碗白稀饭，没过多久就觉得肚子里凉丝丝、没力气。在《本草纲目》的饮食观里，清晨阳气刚升起来，脾胃最喜欢温润好消化的热乎饭。试着在小米粥里搭几片去芯莲子或蒸熟的铁棍山药，煮得软糯香甜，喝完整个人都暖融融的。这些实用又省钱的家常搭配，全都在这本《本草纲目居家食养图典》里整理好了，彩色大图按体质和季节分类，爸妈一看就懂。家里的饮食参考书，左下角小黄车就可以看看。",
    },
    {
        "title": "老子《道德经》里最解内耗的8个字，退休后越读越舒坦",
        "author_name": "南山听松",
        "wechat_id": "gh_nanshan_song",
        "category": "国学典籍",
        "followers": 215000,
        "duration_sec": 71,
        "publish_time": "2026-12-21",
        "views": 540000,
        "likes": 21800,
        "comments": 1820,
        "shares": 14600,
        "favorites": 11200,
        "est_sales": 2150,
        "book_price": 36.0,
        "has_cart": True,
        "book_mentioned": "道德经白话精解",
        "transcript": "退休以后，最折磨人的往往不是没时间，而是总替儿女操心、总跟过去较劲。其实《道德经》早就点破了：致虚极，守静笃。万物各归其根，儿孙自有儿孙的福气和功课，我们把自己的晚年过安稳，就是对子女最大的托举。读懂老子不用死记硬背，这本《道德经白话精解》逐章配上生活化注解，字大行疏不费眼睛，每天睡前读一章，心里的焦虑慢慢就放下了。觉得说得在理，不妨转给老友共勉，左下角小黄车就能带走。",
    },
    {
        "title": "家里气血循行慢，每天饭后拍打这三个位置五分钟",
        "author_name": "杏林慢生活",
        "wechat_id": "gh_xinglin_slow",
        "category": "中医养生",
        "followers": 18400,
        "duration_sec": 65,
        "publish_time": "2026-12-25",
        "views": 142000,
        "likes": 4900,
        "comments": 360,
        "shares": 3480,
        "favorites": 4120,
        "est_sales": 460,
        "book_price": 45.0,
        "has_cart": True,
        "book_mentioned": "图解中医经络与居家调养",
        "transcript": "吃完晚饭别急着坐沙发看电视，顺手给双腿和小臂做几分钟温和放松，是很多老辈人坚持几十年的日常习惯。不过不少朋友摸不准经络位置，力道也拿捏不好。这本《图解中医经络与居家调养》特别贴心，直接用真人高清彩色图把常用穴位标得一目了然，字特别大，不用戴老花镜也能看清。每天照着书上练十分钟柔和拍打，身体轻松舒畅，睡觉也安稳些。建议先收藏下来，左下角小黄车就能找到这本图解好书。",
    },
    {
        "title": "韩非子说穿了人情世故：为什么老实人最容易吃哑巴亏？",
        "author_name": "古籍今读",
        "wechat_id": "gh_guji_jindu",
        "category": "历史智慧",
        "followers": 38900,
        "duration_sec": 79,
        "publish_time": "2026-12-23",
        "views": 195000,
        "likes": 7100,
        "comments": 610,
        "shares": 4820,
        "favorites": 3950,
        "est_sales": 680,
        "book_price": 68.0,
        "has_cart": True,
        "book_mentioned": "资治通鉴处世智慧",
        "transcript": "一辈子待人真诚没问题，可如果一点边界和分寸都没有，很容易让人觉得你的善意廉价。两千年前的历史典籍早就总结过人情冷暖：善良要带锋芒，厚道要有底线。翻开《资治通鉴处世智慧》，你会发现古人在朝堂、家族和邻里间的博弈智慧，放到今天依然透亮。它没有一句大道理说教，全是一个个有血有肉的历史故事，帮我们和下一代少走人际弯路。值得全家人放在书架上细读，点左下角小黄车即可。",
    },
    {
        "title": "立冬后别整天闷屋里，顺应古书这三条起居小规矩",
        "author_name": "四时康养馆",
        "wechat_id": "gh_sishi_kangyang",
        "category": "中医养生",
        "followers": 196000,
        "duration_sec": 70,
        "publish_time": "2026-12-20",
        "views": 388000,
        "likes": 14100,
        "comments": 1020,
        "shares": 10500,
        "favorites": 8300,
        "est_sales": 1650,
        "book_price": 39.8,
        "has_cart": True,
        "book_mentioned": "黄帝内经四季养命课",
        "transcript": "老话常说“冬不藏精，春必困顿”。天一冷，咱们起居得顺着日头走——早卧晚起，必待日光。早上太阳还没透暖就急着去公园吹冷风锻炼，反而不如等太阳高些再慢慢活动。这都是《黄帝内经》里传了两千多年的朴素生活经验。怕记不住四季怎么吃、怎么动、怎么睡，书架上备一本《黄帝内经四季养命课》就够了，一年四季照着翻，图文并茂看得清。想给爸妈或者自己留一本的，左下角小黄车直接拍。",
    },
    {
        "title": "王阳明留给普通人的心学四句：事上磨炼才是最好的修行",
        "author_name": "静观书舍",
        "wechat_id": "gh_jingguan_shushe",
        "category": "国学典籍",
        "followers": 27400,
        "duration_sec": 76,
        "publish_time": "2026-12-24",
        "views": 156000,
        "likes": 5800,
        "comments": 470,
        "shares": 4120,
        "favorites": 3290,
        "est_sales": 530,
        "book_price": 36.0,
        "has_cart": True,
        "book_mentioned": "道德经白话精解",
        "transcript": "很多人以为修身养性得躲进深山安静的地方，其实王阳明早就说过：人须在事上磨，方立得住。无论是面对难缠的邻里关系，还是儿女的唠叨，不急不躁、稳住心神，本身就是极好的修行。就像《道德经》里说的上善若水，柔软却有力量。这套白话精解版国学经典，大字护眼排版，每天读十分钟，遇事心里就不容易起火。喜欢读国学静心的朋友，左下角小黄车里已经准备好了。",
    },
    {
        "title": "为什么老一辈越懂得“留白”，家族反而越兴旺？",
        "author_name": "墨香家风",
        "wechat_id": "gh_moxiang_jiafeng",
        "category": "家风处世",
        "followers": 112000,
        "duration_sec": 84,
        "publish_time": "2026-12-22",
        "views": 298000,
        "likes": 11400,
        "comments": 880,
        "shares": 7650,
        "favorites": 5980,
        "est_sales": 1120,
        "book_price": 49.0,
        "has_cart": True,
        "book_mentioned": "曾国藩家书精读本",
        "transcript": "看看那些三代和睦、日子红火的家庭，都有一个共同习惯：话不说满，事不做绝，懂得给彼此留三分体面。曾国藩当年位高权重，却反复在家书里叮嘱兄弟和子侄“花未全开月未圆”，做人留余地，家里才能细水长流。读《曾国藩家书精读本》，不是为了学大道理，而是把这些温暖踏实的处世经验悄悄种进家风里。送给自己也适合留给孩子翻看，点击左下角小黄车即可。",
    },
    {
        "title": "手脚冰凉别硬扛，老中医常提的温和温养三件小事",
        "author_name": "温雅草堂",
        "wechat_id": "gh_wenya_caotang",
        "category": "中医养生",
        "followers": 46200,
        "duration_sec": 66,
        "publish_time": "2026-12-26",
        "views": 134000,
        "likes": 4600,
        "comments": 310,
        "shares": 3350,
        "favorites": 3890,
        "est_sales": 420,
        "book_price": 45.0,
        "has_cart": True,
        "book_mentioned": "图解中医经络与居家调养",
        "transcript": "一到降温季，很多中老年朋友晚上钻进被窝半天脚都是凉的。其实日常可以试试这三件温和不花钱的小事：睡前用温热艾草水泡泡脚到微微出汗、出门护好后颈和脚踝、平时按揉几下足三里附近的位置。如果怕自己找不准地方，翻开《图解中医经络与居家调养》，彩色真人插画配大字说明，一学就会。内容源自图书分享，仅供参考，身体不适记得及时就医。需要的朋友点左下角小黄车看看。",
    },
]


def compute_virality_score(
    views: int,
    likes: int,
    shares: int,
    favorites: int,
    comments: int,
    followers: int,
    has_cart: bool = True,
) -> float:
    """WeChat Channels social-recommendation weighted virality index (0-100).

    Explicitly weights shares & favorites higher than likes because WeChat Channels
    heavily rewards family-group sharing and senior bookmarking behavior.
    """
    weighted_eng = shares * 3.8 + favorites * 2.6 + comments * 2.0 + likes * 1.0
    base = math.log10(max(10.0, weighted_eng)) * 18.5
    # Low-follower breakout multiplier
    eff_followers = max(2000, followers or 10000)
    engagement_rate = (shares + favorites + likes) / eff_followers
    breakout_bonus = min(18.0, math.log1p(engagement_rate * 25.0) * 5.2)
    cart_bonus = 4.0 if has_cart else 0.0
    # Slight views scaling
    view_bonus = min(6.0, math.log10(max(100, views or 1000)) * 0.9)
    score = base + breakout_bonus + cart_bonus + view_bonus - 28.0
    return round(max(18.0, min(99.5, score)), 1)


def _upsert_account(db: Session, payload: Dict[str, Any]) -> Optional[BenchmarkAccount]:
    name = (payload.get("author_name") or payload.get("name") or "").strip()
    if not name:
        return None
    acc = db.query(BenchmarkAccount).filter(BenchmarkAccount.name == name).first()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    est_gmv = float(payload.get("est_gmv") or (payload.get("est_sales", 0) * payload.get("book_price", 39.8)))
    if not acc:
        acc = BenchmarkAccount(
            name=name,
            wechat_id=payload.get("wechat_id", ""),
            category=payload.get("category", "中医养生"),
            followers=int(payload.get("followers", 0) or 0),
            avg_likes=int(payload.get("likes", 0) or 0),
            avg_shares=int(payload.get("shares", 0) or 0),
            avg_views=int(payload.get("views", 0) or 0),
            est_gmv_30d=est_gmv,
            source_platform=payload.get("source_platform", "视频号"),
            tags=payload.get("tags", []),
            last_synced_at=now,
        )
        db.add(acc)
        db.flush()
    else:
        acc.followers = max(acc.followers, int(payload.get("followers", 0) or 0))
        acc.est_gmv_30d = max(acc.est_gmv_30d, est_gmv)
        acc.last_synced_at = now
    return acc


def _save_candidate_video(
    db: Session,
    item: Dict[str, Any],
    source: str,
    rule_id: Optional[int] = None,
) -> Tuple[Optional[BenchmarkVideo], bool]:
    title = (item.get("title") or "").strip()
    if not title:
        return None, False
    existing = db.query(BenchmarkVideo).filter(BenchmarkVideo.title == title).first()
    if existing:
        return existing, False

    acc = _upsert_account(db, item)
    views = int(item.get("views", 0) or 0)
    likes = int(item.get("likes", 0) or 0)
    shares = int(item.get("shares", 0) or 0)
    favorites = int(item.get("favorites", 0) or 0)
    comments = int(item.get("comments", 0) or 0)
    est_sales = int(item.get("est_sales", 0) or 0)
    book_price = float(item.get("book_price", 39.8) or 39.8)
    est_gmv = float(item.get("est_gmv") or round(est_sales * book_price, 2))
    followers = int(item.get("followers", acc.followers if acc else 20000) or 20000)
    has_cart = bool(item.get("has_cart", True))

    virality = item.get("virality_score")
    if virality is None:
        virality = compute_virality_score(views, likes, shares, favorites, comments, followers, has_cart)

    video = BenchmarkVideo(
        account_id=acc.id if acc else None,
        rule_id=rule_id,
        title=title,
        author_name=item.get("author_name", acc.name if acc else ""),
        category=item.get("category", "中医养生"),
        video_url=item.get("video_url", ""),
        cover_url=item.get("cover_url", ""),
        duration_sec=float(item.get("duration_sec", 65) or 65),
        publish_time=str(item.get("publish_time", datetime.now().strftime("%Y-%m-%d"))),
        views=views,
        likes=likes,
        comments=comments,
        shares=shares,
        favorites=favorites,
        est_sales=est_sales,
        est_gmv=est_gmv,
        book_price=book_price,
        has_cart=has_cart,
        book_mentioned=item.get("book_mentioned", ""),
        transcript=item.get("transcript", ""),
        transcript_source=source,
        virality_score=float(virality),
        status="new",  # Semi-auto cost-saving gate: never auto-burn LLM tokens on ingest
        raw_meta=item.get("raw_meta", {}),
    )
    db.add(video)
    db.flush()
    return video, True


def _matches_rule(item: Dict[str, Any], rule: CollectionRule) -> bool:
    categories = rule.categories or []
    if categories and item.get("category") not in categories:
        return False
    followers = int(item.get("followers", 0) or 0)
    if rule.min_followers and followers < rule.min_followers:
        return False
    if rule.max_followers and followers > rule.max_followers:
        return False
    if rule.min_likes and int(item.get("likes", 0) or 0) < rule.min_likes:
        return False
    if rule.min_shares and int(item.get("shares", 0) or 0) < rule.min_shares:
        return False
    if rule.min_favorites and int(item.get("favorites", 0) or 0) < rule.min_favorites:
        return False
    price = float(item.get("book_price", 0) or 0)
    if rule.min_price and price < rule.min_price:
        return False
    if rule.max_price and price > rule.max_price:
        return False
    est_gmv = float(item.get("est_gmv") or (int(item.get("est_sales", 0) or 0) * price))
    if rule.min_gmv_30d and est_gmv < rule.min_gmv_30d:
        return False
    if rule.has_product_cart and not bool(item.get("has_cart", True)):
        return False

    score = compute_virality_score(
        int(item.get("views", 0) or 0),
        int(item.get("likes", 0) or 0),
        int(item.get("shares", 0) or 0),
        int(item.get("favorites", 0) or 0),
        int(item.get("comments", 0) or 0),
        followers,
        bool(item.get("has_cart", True)),
    )
    if rule.min_virality_score and score < rule.min_virality_score:
        return False

    keywords = [k.strip() for k in (rule.keywords or []) if k and k.strip()]
    if keywords:
        haystack = f"{item.get('title', '')} {item.get('transcript', '')} {item.get('book_mentioned', '')}"
        if not any(kw in haystack for kw in keywords):
            return False
    return True


def run_collection_rule(db: Session, rule: CollectionRule) -> Dict[str, Any]:
    source = rule.source_type or "demo_radar"
    candidates: List[Dict[str, Any]] = []
    status = "completed"
    note = ""

    if source == "external_api" and rule.endpoint_url:
        try:
            headers = rule.request_headers if isinstance(rule.request_headers, dict) else {}
            with httpx.Client(timeout=15.0) as client:
                resp = client.get(rule.endpoint_url, headers=headers)
                resp.raise_for_status()
                body = resp.json()
            if isinstance(body, list):
                candidates = body
            elif isinstance(body, dict):
                candidates = body.get("items") or body.get("data") or body.get("list") or []
        except Exception as exc:
            status = "failed"
            note = f"外部接口拉取失败: {exc}"
    else:
        candidates = list(RADAR_CANDIDATE_POOL)
        source = "radar"

    matched = [c for c in candidates if _matches_rule(c, rule)]
    saved_count = 0
    for c in matched:
        _, created = _save_candidate_video(db, c, source=source, rule_id=rule.id)
        if created:
            saved_count += 1

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    rule.last_run_at = now
    rule.last_matched_count = len(matched)

    summary = note or f"扫描 {len(candidates)} 条候选素材，命中规则 {len(matched)} 条，新增去重入库 {saved_count} 条（待人工勾选拆解）"
    log = CollectionRunLog(
        rule_id=rule.id,
        source=source,
        fetched_count=len(candidates),
        matched_count=len(matched),
        saved_count=saved_count,
        status=status,
        summary=summary,
    )
    db.add(log)
    db.commit()
    return {
        "rule_id": rule.id,
        "rule_name": rule.name,
        "source": source,
        "fetched_count": len(candidates),
        "matched_count": len(matched),
        "saved_count": saved_count,
        "status": status,
        "summary": summary,
    }


FIELD_ALIASES = {
    "title": [
        "title", "视频标题", "文案标题", "标题", "作品标题", "内容标题",
        "视频描述", "作品描述", "带货视频标题", "视频名称", "内容描述",
    ],
    "author_name": [
        "author_name", "author", "作者", "达人昵称", "账号名称", "视频号", "博主",
        "视频号名称", "达人名称", "博主名称", "达人", "账号", "昵称", "主播名称",
    ],
    "category": ["category", "类目", "垂类", "分类", "图书分类", "行业", "赛道", "一级类目", "带货类目"],
    "publish_time": ["publish_time", "发布时间", "发布日期", "日期", "时间"],
    "duration_sec": ["duration_sec", "duration", "视频时长", "时长"],
    "views": ["views", "播放量", "浏览量", "曝光", "预估播放量", "观看数", "播放"],
    "likes": ["likes", "点赞数", "赞", "点赞", "推荐", "获赞", "点赞量", "爱心", "红心"],
    "shares": ["shares", "转发数", "分享数", "转发", "分享", "转发量", "分享量"],
    "favorites": ["favorites", "收藏数", "收藏", "在看", "收藏量"],
    "comments": ["comments", "评论数", "评论", "评论量", "留言"],
    "followers": ["followers", "粉丝数", "粉丝", "达人粉丝", "粉丝量", "账号粉丝"],
    "est_sales": [
        "est_sales", "预估销量", "销量", "出单数", "近30天销量", "带货销量",
        "预估单量", "视频销量", "关联商品销量", "总销量",
    ],
    "est_gmv": [
        "est_gmv", "预估销售额", "gmv", "销售额", "预估gmv", "带货销售额",
        "视频销售额", "近30天销售额", "销售金额",
    ],
    "book_price": ["book_price", "price", "价格", "客单价", "图书价格", "商品单价", "售价", "单价", "商品价格"],
    "book_mentioned": [
        "book_mentioned", "book", "挂车商品", "关联图书", "带货商品", "商品名称",
        "商品标题", "商品", "书籍名称", "书名",
    ],
    "transcript": [
        "transcript", "copy", "口播文案", "逐字稿", "文案", "脚本", "内容文案",
        "视频文案", "asr文案", "台词", "语音转文字", "口播稿",
    ],
    "video_url": ["video_url", "url", "视频链接", "链接", "作品链接", "分享链接"],
    "has_cart": ["has_cart", "是否挂车", "挂车", "带货", "有无商品", "小黄车"],
}

TARGET_FIELD_LABELS = {
    "title": "视频标题",
    "author_name": "作者/账号",
    "category": "垂类",
    "followers": "粉丝数",
    "views": "播放量",
    "likes": "点赞数",
    "shares": "转发数",
    "favorites": "收藏数",
    "comments": "评论数",
    "est_sales": "预估销量",
    "est_gmv": "预估GMV",
    "book_price": "图书价格",
    "book_mentioned": "关联图书",
    "transcript": "口播文案/逐字稿",
    "video_url": "视频链接",
    "has_cart": "是否挂车",
    "publish_time": "发布日期",
}


def _parse_cn_number(val: Any) -> float:
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).replace("¥", "").replace("￥", "").replace(",", "").replace("+", "").replace(" ", "").strip()
    if not s or s in ("-", "--", "暂无", "未知"):
        return 0.0
    # Range strings like "1000-5000" take the midpoint/lower realistic bound
    if "-" in s and not s.startswith("-"):
        parts = [p for p in s.split("-") if p.strip()]
        if len(parts) == 2:
            try:
                return (_parse_cn_number(parts[0]) + _parse_cn_number(parts[1])) / 2.0
            except Exception:
                return _parse_cn_number(parts[0])
    mult = 1.0
    if s.endswith(("亿",)):
        mult = 100_000_000.0
        s = s[:-1]
    elif s.endswith(("万", "w", "W")):
        mult = 10_000.0
        s = s[:-1]
    elif s.endswith(("k", "K", "千")):
        mult = 1_000.0
        s = s[:-1]
    try:
        return float(s) * mult
    except ValueError:
        return 0.0


def _auto_detect_mapping(headers: List[str]) -> Dict[str, str]:
    mapping: Dict[str, str] = {}
    used_headers = set()
    clean_headers = [(h, str(h).strip().lower()) for h in headers if str(h).strip()]
    # Pass 1: exact alias match
    for target, aliases in FIELD_ALIASES.items():
        alias_low = {a.lower() for a in aliases}
        for orig, low in clean_headers:
            if orig in used_headers:
                continue
            if low in alias_low:
                mapping[target] = orig
                used_headers.add(orig)
                break
    # Pass 2: fuzzy substring match for remaining fields
    for target, aliases in FIELD_ALIASES.items():
        if target in mapping:
            continue
        for alias in aliases:
            al = alias.lower()
            if len(al) < 2:
                continue
            matched = None
            for orig, low in clean_headers:
                if orig in used_headers:
                    continue
                if al in low:
                    matched = orig
                    break
            if matched:
                mapping[target] = matched
                used_headers.add(matched)
                break
    return mapping


def _normalize_row(raw: Dict[str, Any], column_mapping: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    norm: Dict[str, Any] = {}
    if column_mapping:
        for target, src_col in column_mapping.items():
            if src_col and src_col in raw and raw[src_col] not in (None, ""):
                norm[target] = raw[src_col]
    else:
        lower_map = {str(k).strip().lower(): v for k, v in raw.items() if k is not None}
        for target, aliases in FIELD_ALIASES.items():
            for alias in aliases:
                if alias.lower() in lower_map and lower_map[alias.lower()] not in (None, ""):
                    norm[target] = lower_map[alias.lower()]
                    break
    for num_field in ("views", "likes", "shares", "favorites", "comments", "followers", "est_sales"):
        if num_field in norm:
            norm[num_field] = int(round(_parse_cn_number(norm[num_field])))
    for f_field in ("est_gmv", "book_price", "duration_sec"):
        if f_field in norm:
            norm[f_field] = round(_parse_cn_number(norm[f_field]), 2)
    if "has_cart" in norm:
        v = str(norm["has_cart"]).strip().lower()
        norm["has_cart"] = v in ("1", "true", "yes", "是", "有", "挂车", "带货")
    for text_field in ("title", "author_name", "category", "book_mentioned", "transcript", "video_url", "publish_time"):
        if text_field in norm and norm[text_field] is not None:
            norm[text_field] = str(norm[text_field]).strip()
    return norm


def _read_table_rows(filename: str, content_bytes: bytes) -> Tuple[List[str], List[Dict[str, Any]]]:
    lower_name = (filename or "").lower()
    if lower_name.endswith((".xlsx", ".xlsm")):
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(content_bytes), read_only=True, data_only=True)
        ws = wb.active
        all_rows = [list(r) for r in ws.iter_rows(values_only=True)]
        wb.close()
        # Filter out completely empty rows
        non_empty = [r for r in all_rows if any(c is not None and str(c).strip() != "" for c in r)]
        if not non_empty:
            return [], []
        # Detect real header row within first 5 rows (skip merged export banners)
        known_tokens = {a.lower() for al in FIELD_ALIASES.values() for a in al}
        header_idx = 0
        best_score = -1
        for i, row in enumerate(non_empty[:5]):
            vals = [str(c).strip() for c in row if c is not None and str(c).strip()]
            score = sum(1 for v in vals if v.lower() in known_tokens or any(k in v.lower() for k in ("标题", "达人", "赞", "转发", "销量", "商品", "文案", "粉丝")))
            if score > best_score and len(vals) >= 2:
                best_score = score
                header_idx = i
        raw_headers = non_empty[header_idx]
        headers = [
            str(h).strip() if h is not None and str(h).strip() else f"列{idx + 1}"
            for idx, h in enumerate(raw_headers)
        ]
        rows: List[Dict[str, Any]] = []
        for r in non_empty[header_idx + 1 :]:
            obj: Dict[str, Any] = {}
            for idx, h in enumerate(headers):
                val = r[idx] if idx < len(r) else ""
                obj[h] = "" if val is None else (val.strftime("%Y-%m-%d") if hasattr(val, "strftime") else val)
            if any(str(v).strip() for v in obj.values()):
                rows.append(obj)
        return headers, rows

    if lower_name.endswith(".xls"):
        raise ValueError("旧版 .xls 格式暂不支持，请在 Excel/WPS 中另存为 .xlsx 或 .csv 后上传")

    text = ""
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            text = content_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if not text:
        raise ValueError("无法识别文件编码，请上传 .xlsx 或 UTF-8/GBK .csv/.json 文件")

    if lower_name.endswith(".json"):
        data = json.loads(text)
        rows = data if isinstance(data, list) else data.get("items", data.get("data", [data]))
        headers = list(rows[0].keys()) if rows and isinstance(rows[0], dict) else []
        return headers, [r for r in rows if isinstance(r, dict)]

    reader = csv.DictReader(io.StringIO(text))
    headers = [h for h in (reader.fieldnames or []) if h is not None]
    rows = [r for r in reader if any(str(v or "").strip() for v in r.values())]
    return headers, rows


def preview_structured_file(filename: str, content_bytes: bytes) -> Dict[str, Any]:
    headers, rows = _read_table_rows(filename, content_bytes)
    auto_map = _auto_detect_mapping(headers)
    sample_rows = [{k: str(v)[:80] for k, v in r.items()} for r in rows[:5]]
    return {
        "filename": filename,
        "headers": headers,
        "auto_mapping": auto_map,
        "target_fields": [{"key": k, "label": v} for k, v in TARGET_FIELD_LABELS.items()],
        "sample_rows": sample_rows,
        "total_rows": len(rows),
    }


def import_structured_file(
    db: Session,
    filename: str,
    content_bytes: bytes,
    platform_hint: str = "通用模板",
    column_mapping: Optional[Dict[str, str]] = None,
    apply_rule_id: Optional[int] = None,
) -> Dict[str, Any]:
    headers, rows = _read_table_rows(filename, content_bytes)
    effective_map = column_mapping or _auto_detect_mapping(headers)
    rule = db.query(CollectionRule).filter(CollectionRule.id == apply_rule_id).first() if apply_rule_id else None

    saved_count = 0
    skipped_count = 0
    filtered_out = 0
    for r in rows:
        item = _normalize_row(r, column_mapping=effective_map)
        item["source_platform"] = platform_hint
        if not item.get("category"):
            item["category"] = _infer_category_from_text(
                f"{item.get('title', '')} {item.get('book_mentioned', '')} {item.get('transcript', '')}"
            )
        if not item.get("title") and item.get("transcript"):
            item["title"] = item["transcript"][:28]
        elif not item.get("title") and item.get("book_mentioned"):
            item["title"] = f"《{item['book_mentioned']}》带货视频"
        if rule and not _matches_rule(item, rule):
            filtered_out += 1
            continue
        v, created = _save_candidate_video(db, item, source="csv_import", rule_id=rule.id if rule else None)
        if v and created:
            saved_count += 1
        else:
            skipped_count += 1

    rule_note = f"，规则过滤剔除 {filtered_out} 条" if rule else ""
    log = CollectionRunLog(
        rule_id=rule.id if rule else None,
        source=f"table_import:{platform_hint}",
        fetched_count=len(rows),
        matched_count=len(rows) - filtered_out,
        saved_count=saved_count,
        status="completed",
        summary=f"从「{filename}」({platform_hint}) 读取 {len(rows)} 行{rule_note}，新增入库 {saved_count} 条，跳过重复/空行 {skipped_count} 条",
    )
    db.add(log)
    db.commit()
    return {
        "fetched_count": len(rows),
        "filtered_out": filtered_out,
        "saved_count": saved_count,
        "skipped_count": skipped_count,
        "mapping_used": effective_map,
        "summary": log.summary,
    }


def _infer_category_from_text(text: str) -> str:
    if any(k in text for k in ("食疗", "节气", "小米", "山药", "汤", "粥", "本草", "霜降", "立冬")):
        return "食疗节气"
    if any(k in text for k in ("经络", "穴位", "黄帝内经", "养生", "泡脚", "脾胃", "睡眠", "中医", "气血")):
        return "中医养生"
    if any(k in text for k in ("资治通鉴", "历史", "司马光", "魏征", "韩非子", "朝堂", "皇帝")):
        return "历史智慧"
    if any(k in text for k in ("曾国藩", "家风", "教子", "家庭", "处世", "儿女")):
        return "家风处世"
    return "国学典籍"


def filter_local_videos_by_rule(db: Session, rule: CollectionRule) -> Dict[str, Any]:
    all_videos = db.query(BenchmarkVideo).order_by(BenchmarkVideo.virality_score.desc()).all()
    acc_map = {a.id: a for a in db.query(BenchmarkAccount).all()}
    matched_ids: List[int] = []
    for v in all_videos:
        acc = acc_map.get(v.account_id) if v.account_id else None
        item = {
            "title": v.title,
            "transcript": v.transcript,
            "book_mentioned": v.book_mentioned,
            "category": v.category,
            "followers": acc.followers if acc else 0,
            "views": v.views,
            "likes": v.likes,
            "shares": v.shares,
            "favorites": v.favorites,
            "comments": v.comments,
            "est_sales": v.est_sales,
            "est_gmv": v.est_gmv,
            "book_price": v.book_price,
            "has_cart": v.has_cart,
        }
        if _matches_rule(item, rule):
            matched_ids.append(v.id)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    rule.last_run_at = now
    rule.last_matched_count = len(matched_ids)
    db.add(CollectionRunLog(
        rule_id=rule.id,
        source="local_filter",
        fetched_count=len(all_videos),
        matched_count=len(matched_ids),
        saved_count=0,
        status="completed",
        summary=f"使用规则「{rule.name}」筛查本地素材池 {len(all_videos)} 条，命中 {len(matched_ids)} 条",
    ))
    db.commit()
    return {
        "rule_id": rule.id,
        "rule_name": rule.name,
        "total_checked": len(all_videos),
        "matched_count": len(matched_ids),
        "matched_ids": matched_ids,
    }


def generate_csv_template() -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "视频标题", "作者", "类目", "粉丝数", "播放量", "点赞数", "转发数", "收藏数",
        "评论数", "预估销量", "图书价格", "预估销售额", "是否挂车", "关联图书", "口播文案", "视频链接"
    ])
    writer.writerow([
        "立冬后睡不好，先翻翻古人的作息智慧",
        "松鹤读经典",
        "中医养生",
        "32000",
        "128000",
        "4800",
        "3600",
        "3100",
        "290",
        "420",
        "39.8",
        "16716",
        "是",
        "黄帝内经四季养命课",
        "过了五十五岁，夜里睡不踏实先别急着瞎补，古人早就把顺时作息写在《黄帝内经》里了……",
        "https://channels.weixin.qq.com/example",
    ])
    return "\ufeff" + output.getvalue()


def generate_xlsx_template() -> bytes:
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "视频号爆款导入模板"
    headers = [
        "视频标题", "达人昵称", "类目", "粉丝数", "播放量", "点赞数", "转发数", "收藏数",
        "评论数", "预估销量", "商品单价", "带货销售额", "是否挂车", "挂车商品", "口播文案", "视频链接",
    ]
    ws.append(headers)
    ws.append([
        "霜降后别乱补，老祖宗把吃饭顺序写在古书里",
        "节气小书房",
        "食疗节气",
        28600,
        156000,
        5400,
        4200,
        3600,
        310,
        510,
        58.0,
        29580,
        "是",
        "本草纲目居家食养图典",
        "天气转凉，很多中老年朋友一早起来爱喝大补油汤，其实顺时温润的萝卜山药更适合日常。",
        "https://channels.weixin.qq.com/example",
    ])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _detect_lan_ip() -> str:
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except Exception:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    return "127.0.0.1"


def get_mobile_capture_info(frontend_port: int = 5173, custom_host: str = "") -> Dict[str, Any]:
    import base64
    import qrcode

    lan_ip = (custom_host or "").strip() or _detect_lan_ip()
    mobile_url = f"http://{lan_ip}:{frontend_port}/?mobile=1"
    qr = qrcode.QRCode(box_size=8, border=2)
    qr.add_data(mobile_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1B1917", back_color="#FFFFFF")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return {
        "lan_ip": lan_ip,
        "frontend_port": frontend_port,
        "mobile_url": mobile_url,
        "qr_data_url": f"data:image/png;base64,{b64}",
    }


def smart_parse_text(raw_text: str) -> Dict[str, Any]:
    import re

    text = (raw_text or "").strip()
    url_m = re.search(r"https?://[^\s\u4e00-\u9fa5]+", text)
    video_url = url_m.group(0) if url_m else ""

    book_m = re.search(r"《([^》]{2,26})》", text)
    book_mentioned = book_m.group(1).strip() if book_m else ""

    author_m = re.search(r"(?:作者|账号|视频号|博主|达人)[：:\s]*([^\n,，|｜]{2,24})", text)
    author_name = author_m.group(1).strip() if author_m else ""

    def _find_metric(labels: str) -> int:
        m = re.search(rf"(?:{labels})[：:\s]*([0-9]+(?:\.[0-9]+)?\s*[万wWkK千]?)", text)
        return int(round(_parse_cn_number(m.group(1)))) if m else 0

    likes = _find_metric("点赞数|获赞|点赞|推荐|红心|赞")
    shares = _find_metric("转发数|分享数|转发|分享")
    favorites = _find_metric("收藏数|收藏|在看")
    est_sales = _find_metric("预估销量|销量|出单")

    # Strip pure URL / metric lines when building clean transcript
    clean_lines = []
    for line in text.splitlines():
        ln = line.strip()
        if not ln:
            continue
        if ln == video_url:
            continue
        if re.match(r"^(?:点赞|获赞|推荐|转发|分享|收藏|销量|作者|账号|视频号|链接)[：:]", ln):
            continue
        clean_lines.append(ln)
    transcript = "\n".join(clean_lines).strip() or text

    first_line = clean_lines[0] if clean_lines else text
    title = re.sub(r"^(?:标题|视频标题)[：:\s]*", "", first_line)[:36]
    category = _infer_category_from_text(text)

    return {
        "title": title,
        "author_name": author_name,
        "category": category,
        "book_mentioned": book_mentioned,
        "video_url": video_url,
        "likes": likes,
        "shares": shares,
        "favorites": favorites,
        "est_sales": est_sales,
        "transcript": transcript,
    }


def ingest_webhook_payload(db: Session, payload: Dict[str, Any]) -> Dict[str, Any]:
    items = payload.get("items") if isinstance(payload.get("items"), list) else [payload]
    saved = 0
    videos = []
    for raw in items:
        item = _normalize_row(raw)
        if not item.get("category"):
            item["category"] = _infer_category_from_text(f"{item.get('title', '')} {item.get('transcript', '')}")
        if not item.get("title") and item.get("transcript"):
            item["title"] = item["transcript"][:30]
        v, created = _save_candidate_video(db, item, source=str(payload.get("source") or "webhook"))
        if v:
            videos.append({"id": v.id, "title": v.title, "created": created, "virality_score": v.virality_score})
            if created:
                saved += 1
    db.add(CollectionRunLog(
        source=str(payload.get("source") or "webhook"),
        fetched_count=len(items),
        matched_count=len(items),
        saved_count=saved,
        status="completed",
        summary=f"手机快采/插件/Webhook 推送 {len(items)} 条，新增入库 {saved} 条",
    ))
    db.commit()
    return {"received": len(items), "saved": saved, "videos": videos}


def process_uploaded_media(
    db: Session,
    file_bytes: bytes,
    filename: str,
    title: str = "",
    author_name: str = "本地上传视频",
    category: str = "中医养生",
    book_mentioned: str = "",
) -> Dict[str, Any]:
    ext = Path(filename).suffix.lower() or ".mp4"
    uid = uuid.uuid4().hex[:10]
    media_path = UPLOADS_DIR / f"upload_{uid}{ext}"
    media_path.write_bytes(file_bytes)

    ffmpeg_bin = find_binary("ffmpeg")
    ffprobe_bin = find_binary("ffprobe")
    duration_sec = 0.0
    cover_url = ""
    wav_path = UPLOADS_DIR / f"audio_{uid}.wav"

    if ffprobe_bin:
        try:
            r = subprocess.run(
                [ffprobe_bin, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(media_path)],
                capture_output=True, text=True, timeout=15,
            )
            if r.returncode == 0 and r.stdout.strip():
                duration_sec = round(float(r.stdout.strip()), 1)
        except Exception:
            pass

    if ffmpeg_bin:
        # Extract 16kHz mono wav for ASR
        try:
            subprocess.run(
                [ffmpeg_bin, "-y", "-i", str(media_path), "-vn", "-ac", "1", "-ar", "16000", str(wav_path)],
                capture_output=True, timeout=60,
            )
        except Exception:
            pass
        # Extract cover frame if video
        if ext in (".mp4", ".mov", ".mkv", ".webm", ".avi"):
            cover_file = COVERS_DIR / f"cover_{uid}.jpg"
            try:
                seek = "1.5" if duration_sec > 2 else "0"
                subprocess.run(
                    [ffmpeg_bin, "-y", "-ss", seek, "-i", str(media_path), "-frames:v", "1", "-q:v", "3", str(cover_file)],
                    capture_output=True, timeout=20,
                )
                if cover_file.exists() and cover_file.stat().st_size > 1000:
                    cover_url = f"/media/covers/{cover_file.name}"
            except Exception:
                pass

    transcript = ""
    transcript_source = "asr"
    asr_provider = get_active_provider(db, "asr")
    asr_note = ""
    if asr_provider and asr_provider.get("api_key") and asr_provider.get("base_url") and wav_path.exists():
        try:
            with open(wav_path, "rb") as af:
                with httpx.Client(timeout=90.0) as client:
                    resp = client.post(
                        f"{asr_provider['base_url']}/audio/transcriptions",
                        headers={"Authorization": f"Bearer {asr_provider['api_key']}"},
                        files={"file": (wav_path.name, af, "audio/wav")},
                        data={"model": asr_provider.get("model_name") or "whisper-1", "language": "zh"},
                    )
                    resp.raise_for_status()
                    transcript = resp.json().get("text", "").strip()
            asr_note = "已通过 ASR 自动完成语音转写"
        except Exception as exc:
            asr_note = f"ASR 接口调用失败（{exc}），已保留音轨文件"
    else:
        asr_note = "已完成 FFmpeg 抽音与封面抽取；当前未配置 Whisper ASR API Key，请在文案框手动补全或配置后重转"

    if not transcript:
        transcript = f"【待转写/编辑】已提取音轨（时长 {duration_sec:.1f} 秒）。{asr_note}"

    item = {
        "title": title or Path(filename).stem,
        "author_name": author_name,
        "category": category,
        "duration_sec": duration_sec or 60.0,
        "cover_url": cover_url,
        "book_mentioned": book_mentioned,
        "transcript": transcript,
        "views": 0,
        "likes": 0,
        "shares": 0,
        "favorites": 0,
        "comments": 0,
        "has_cart": True,
        "raw_meta": {"uploaded_file": str(media_path.name), "wav_file": str(wav_path.name) if wav_path.exists() else "", "asr_note": asr_note},
    }
    video, _ = _save_candidate_video(db, item, source=transcript_source)
    db.commit()
    return {
        "video_id": video.id if video else None,
        "title": item["title"],
        "duration_sec": duration_sec,
        "cover_url": cover_url,
        "transcript": transcript,
        "asr_note": asr_note,
    }
