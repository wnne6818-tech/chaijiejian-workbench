from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from .config import DEFAULT_DISCLAIMER_TEXT, DEFAULT_NEGATIVE_PROMPT, VISUAL_STYLES
from .models import (
    BenchmarkAccount,
    BenchmarkVideo,
    Book,
    CollectionRule,
    CopyAnalysis,
    PhraseBrick,
    ProviderSetting,
    PublishRecord,
    RewriteProject,
)
from .services.analyzer import analyze_video
from .services.collector import compute_virality_score
from .services.compliance import check_compliance
from .services.visual_gen import generate_scene_image


def seed_initial_data(db: Session):
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    # 1. Provider settings (idempotent)
    if db.query(ProviderSetting).count() == 0:
        defaults = [
            ProviderSetting(
                category="llm",
                provider_name="deepseek",
                base_url="https://api.deepseek.com/v1",
                api_key="",
                model_name="deepseek-chat",
                extra_config={"note": "支持 DeepSeek / 通义千问 / 豆包 / OpenAI / Gemini / Ollama"},
                is_active=True,
            ),
            ProviderSetting(
                category="image",
                provider_name="local_guofeng",
                base_url="",
                api_key="",
                model_name="eastern-editorial-1080x1920",
                extra_config={"note": "默认零成本东方国风渲染引擎；可切换 OpenAI Images / 硅基流动 Flux / 火山即梦 / ComfyUI"},
                is_active=True,
            ),
            ProviderSetting(
                category="tts",
                provider_name="edge-tts",
                base_url="",
                api_key="",
                model_name="zh-CN-YunjianNeural",
                extra_config={"senior_rate": "-12%", "note": "免费 Edge-TTS 神经语音；离线时平滑切换本地节拍对齐音轨"},
                is_active=True,
            ),
            ProviderSetting(
                category="asr",
                provider_name="whisper-api",
                base_url="https://api.openai.com/v1",
                api_key="",
                model_name="whisper-1",
                extra_config={"note": "用于本地视频/音频上传后自动转写逐字稿"},
                is_active=True,
            ),
            ProviderSetting(
                category="collector",
                provider_name="dual_track_radar",
                base_url="",
                api_key="",
                model_name="multi_source",
                extra_config={"webhook_path": "/api/v1/collector/ingest/webhook"},
                is_active=True,
            ),
        ]
        db.add_all(defaults)
        db.commit()

    # 2. Books with real structured TOC & source_excerpts (anti-hallucination library)
    if db.query(Book).count() == 0:
        books = [
            Book(
                title="黄帝内经四季养命课",
                author="中医文化整理编委会",
                category="中医养生",
                sub_tags=["顺时起居", "十二时辰", "大字护眼"],
                target_audience="45-70岁注重顺时起居与日常精力的中老年群体",
                price=39.8,
                commission_rate=0.40,
                selling_points=["大字彩图不费眼", "白话精解四季起居", "十二时辰对照实用表"],
                golden_quotes=["法于阴阳，和于术数，食饮有节，起居有常。", "秋冬养阴，早卧晚起，必待日光。", "卧则血归于肝，夜深宜静养。"],
                pain_points=["过了五十岁夜里睡不踏实、早上发沉", "换季总觉得乏力没精神、不知道怎么调作息", "买过原版古籍但文言文啃不动"],
                toc_outline="第一章 四气调神：春夏秋冬怎么睡怎么动\n第二章 十二时辰起居表：顺应身体昼夜节律\n第三章 情志与气机：少生气才能少内耗\n第四章 饮食五味平淡为本：老人三餐怎么搭",
                source_excerpts=[
                    {
                        "id": "hd_1",
                        "chapter": "四气调神大论 · 冬三月",
                        "title": "冬藏作息与日出而作",
                        "content": "冬三月，此谓闭藏。早卧晚起，必待日光。天寒时清晨别急着顶风猛跑，等太阳升起、地面暖和了再慢慢活动筋骨，更能顺应寒凉季节的休整规律。",
                        "tags": ["冬藏", "睡眠", "晨练"],
                    },
                    {
                        "id": "hd_2",
                        "chapter": "上古天真论",
                        "title": "食饮有节，起居有常",
                        "content": "法于阴阳，和于术数，食饮有节，起居有常，不妄作劳。真正安稳的状态不在名贵补品里，而在每天按时吃饭、不贪凉不暴饮、不过度操心这四件平常小事里。",
                        "tags": ["起居", "饮食", "常规"],
                    },
                    {
                        "id": "hd_3",
                        "chapter": "五脏生成篇",
                        "title": "卧则血归于肝",
                        "content": "人卧则血归于肝。夜里十一点后是安静休整的时段，睡前放下手机、温水泡脚十分钟、把明天琐事放到明天再想，往往比反复纠结更让人次日清爽。",
                        "tags": ["熬夜", "睡眠", "泡脚"],
                    },
                ],
                status="active",
                owner_tag="主理人",
            ),
            Book(
                title="曾国藩家书精读本",
                author="曾国藩 著 / 陈墨 评注",
                category="家风处世",
                sub_tags=["家风", "教子", "谦和"],
                target_audience="40-68岁重视家庭和睦、晚辈教育与自我修养的读者",
                price=49.0,
                commission_rate=0.38,
                selling_points=["原文配白话逐段精解", "精选家风教子名篇", "雅致双色大字排版"],
                golden_quotes=["家败离不得个奢字，人败离不得个逸字。", "花未全开月未圆，半山微醉尽余欢。", "唯天下之至诚能胜天下之至伪。"],
                pain_points=["家里两代人沟通总拌嘴、操心儿女不受领", "总觉得家风重要但不知道怎么润物细无声", "原版家书太厚太多文言文"],
                toc_outline="第一卷 修身篇：早起、有恒、少抱怨\n第二卷 齐家篇：勤俭、和气、不包办\n第三卷 教子篇：把好习惯种进日常\n第四卷 处世篇：花未全开月未圆的余地",
                source_excerpts=[
                    {
                        "id": "zgf_1",
                        "chapter": "致诸弟书 · 勤俭",
                        "title": "家败离不得个奢字",
                        "content": "曾国藩在家书中告诫诸弟：“家败离不得个奢字，人败离不得个逸字，讨人嫌离不得个骄字。”一个家想细水长流，不靠一时风光，靠的是日常节制与不浮躁的踏实劲儿。",
                        "tags": ["勤俭", "家风", "骄奢"],
                    },
                    {
                        "id": "zgf_2",
                        "chapter": "致纪泽纪鸿书",
                        "title": "教儿女不靠吼靠身教",
                        "content": "写给儿子的信里反复叮嘱：与其整天盯着孩子训话，不如家长自己早起整理屋子、温和说话。家庭最稳的底色，从来不是讲赢道理，而是让孩子看见稳重踏实的背影。",
                        "tags": ["育儿", "身教", "沟通"],
                    },
                    {
                        "id": "zgf_3",
                        "chapter": "处世书信 · 留余",
                        "title": "花未全开月未圆",
                        "content": "“花未全开月未圆”是曾国藩书房里常挂的提醒。跟老伴、邻里、子女相处，话不说太满，事不做太绝，凡事留三分体面和余地，反而能走得更远。",
                        "tags": ["分寸", "留白", "家庭"],
                    },
                ],
                status="active",
                owner_tag="主理人",
            ),
            Book(
                title="图解中医经络与居家调养",
                author="李明远 编著",
                category="中医养生",
                sub_tags=["经络图解", "穴位", "真人彩图"],
                target_audience="50-72岁喜欢居家放松按摩、需要清晰大彩图指引的中老年群体",
                price=45.0,
                commission_rate=0.42,
                selling_points=["真人高清穴位大图", "附日常拍打放松操", "不用老花镜看清位置"],
                golden_quotes=["顺经络之势，做温和放松，贵在日日坚持。", "饭后慢走与轻揉，胜过久坐叹息。"],
                pain_points=["听说按穴位舒服但总摸不准位置", "书上字太小、黑白示意图看不懂", "久坐腰背发僵、晚间手脚凉"],
                toc_outline="第一部分 居家经络基础认知（温和安全原则）\n第二部分 常用放松位置彩图速查\n第三部分 早晚十分钟舒展指南\n第四部分 四季足浴与居家照护常识",
                source_excerpts=[
                    {
                        "id": "jl_1",
                        "chapter": "第一章 · 安全入门",
                        "title": "居家按揉的温和原则",
                        "content": "居家经络放松讲究“温和、适度、贵在坚持”，以局部微微发热舒畅为度，切忌用力过猛或饭后立即剧烈拍打。遇到明显身体不适，仍需及时就医。",
                        "tags": ["安全", "温和", "入门"],
                    },
                    {
                        "id": "jl_2",
                        "chapter": "第三章 · 足部暖养",
                        "title": "睡前温水泡脚三要素",
                        "content": "水温以手试温热不烫为宜，时间约十五分钟、微微潮润即可，不必大汗淋漓。泡完及时擦干穿上薄袜保暖，搭配静心呼吸更有助于放松入眠。",
                        "tags": ["泡脚", "手脚凉", "睡眠"],
                    },
                ],
                status="active",
                owner_tag="文案",
            ),
            Book(
                title="资治通鉴处世智慧",
                author="司马光 原著 / 林谦 导读",
                category="历史智慧",
                sub_tags=["读史明智", "识人", "处世"],
                target_audience="42-68岁喜爱历史典故、看重人情世故与通透思维的男性与家庭读者",
                price=68.0,
                commission_rate=0.35,
                selling_points=["精选80个经典历史局", "大白话剖析人性分寸", "精装收藏耐翻耐看"],
                golden_quotes=["才胜德谓之小人，德胜才谓之君子。", "兼听则明，偏信则暗。", "胜不骄，败不馁，沉稳方能致远。"],
                pain_points=["想读资治通鉴但文言卷帙太厚无从下手", "现实里吃过人情亏，想把经验讲给子女听", "退休后想找一套真正耐读的厚书"],
                toc_outline="卷一 识人篇：顺境看修养，逆境看担当\n卷二 进退篇：急流勇退与审时度势\n卷三 沟通篇：兼听则明的说话艺术\n卷四 传家篇：名门望族的长青之道",
                source_excerpts=[
                    {
                        "id": "zz_1",
                        "chapter": "周纪一 · 德才之辨",
                        "title": "才胜德与德胜才",
                        "content": "司马光在《资治通鉴》开篇便直言：“才者，德之资也；德者，才之帅也。”交友、合伙、处邻里，能力强固然好，可真正让人放心托付的，始终是品行厚道、守底线的人。",
                        "tags": ["识人", "德才", "处世"],
                    },
                    {
                        "id": "zz_2",
                        "chapter": "唐纪 · 兼听则明",
                        "title": "别只听顺耳的好话",
                        "content": "魏征提醒唐太宗：“兼听则明，偏信则暗。”在家里和社交中也是如此，越是身处顺境、周围一片附和时，越要听得进一句逆耳的实在提醒。",
                        "tags": ["沟通", "清醒", "听劝"],
                    },
                ],
                status="active",
                owner_tag="主理人",
            ),
            Book(
                title="道德经白话精解",
                author="老子 原著 / 沈青岚 注释",
                category="国学典籍",
                sub_tags=["静心", "释怀", "内耗"],
                target_audience="45-70岁追求心灵安顿、缓解退休焦虑与人际内耗的读者",
                price=36.0,
                commission_rate=0.40,
                selling_points=["逐章原文+白话+日常感悟", "字大行疏墨香护眼纸", "睡前十分钟静心小读"],
                golden_quotes=["致虚极，守静笃。", "上善若水，水善利万物而不争。", "知足不辱，知止不殆。"],
                pain_points=["退休后总替子女操心、停不下来", "容易为小事反复内耗失眠", "想读老子却觉得玄奥难懂"],
                toc_outline="道经精选：放慢节奏与世界和解\n德经精选：柔软不争的处世力量\n晚年修心三十问：如何安顿余生\n附录：常见名句生活化速查",
                source_excerpts=[
                    {
                        "id": "ddj_1",
                        "chapter": "第十六章 · 守静",
                        "title": "致虚极，守静笃",
                        "content": "“致虚极，守静笃。”心里装太多琐事和担忧，就像一杯摇晃的浑水。试着每天留二十分钟不看手机、静静喝茶发会儿呆，很多想不通的问题自然会沉淀清楚。",
                        "tags": ["静心", "内耗", "独处"],
                    },
                    {
                        "id": "ddj_2",
                        "chapter": "第四十四章 · 知止",
                        "title": "知足不辱，知止不殆",
                        "content": "老子说“知足不辱，知止不殆”。懂得什么时候该往前走，也懂得什么时候该放下、交给儿女自己成长，晚年的福气往往藏在这份恰到好处的松弛里。",
                        "tags": ["知足", "退休", "松弛"],
                    },
                ],
                status="active",
                owner_tag="文案",
            ),
            Book(
                title="本草纲目居家食养图典",
                author="吴修文 编绘",
                category="食疗节气",
                sub_tags=["二十四节气", "家常食材", "彩图食谱"],
                target_audience="45-70岁负责全家三餐、喜爱顺应节气做家常汤粥的读者",
                price=58.0,
                commission_rate=0.42,
                selling_points=["二十四节气一页一图", "全都是菜市场常见食材", "大字配图厨房翻阅方便"],
                golden_quotes=["顺时而食，平淡家常最养人。", "白萝卜搭陈皮，山药配小米，简单才长久。"],
                pain_points=["换季不知道给家人做什么汤粥清淡顺口", "网上偏方太杂太贵不敢乱试", "想要一本图文清晰、靠谱安心的家常书"],
                toc_outline="春养篇：清淡升发家常蔬食\n夏清篇：解暑生津温润汤饮\n秋润篇：莲子百合银耳润燥搭配\n冬暖篇：萝卜山药羊肉温和家常菜",
                source_excerpts=[
                    {
                        "id": "bc_1",
                        "chapter": "秋润篇 · 白露至霜降",
                        "title": "平淡温润的白萝卜与山药",
                        "content": "秋凉以后不要急着端出厚腻大补锅，菜市场最普通的白萝卜、铁棍山药和小米，慢炖成清甜暖胃的家常汤粥，既好消化又贴合换季饮食需求。",
                        "tags": ["秋润", "山药", "汤粥"],
                    },
                    {
                        "id": "bc_2",
                        "chapter": "冬暖篇 · 晨起饮食",
                        "title": "早饭一碗温热小米莲子粥",
                        "content": "寒冬清晨，不妨提前泡好去芯莲子与黄小米熬得软糯温热。比起生冷蔬果，温软易吸收的家常早饭更能让人一上午感到踏实舒畅。",
                        "tags": ["早餐", "小米粥", "冬暖"],
                    },
                ],
                status="active",
                owner_tag="剪辑",
            ),
        ]
        db.add_all(books)
        db.commit()

    # 3. Dual-track collection rules
    if db.query(CollectionRule).count() == 0:
        rules = [
            CollectionRule(
                name="【低粉黑马】养生/食疗 <5万粉 高转发挂车挖掘",
                rule_mode="low_follower_gem",
                enabled=True,
                source_type="demo_radar",
                categories=["中医养生", "食疗节气"],
                min_followers=1000,
                max_followers=50000,
                min_likes=3500,
                min_shares=2500,
                min_favorites=2000,
                min_gmv_30d=12000,
                min_price=25,
                max_price=80,
                min_virality_score=70,
                keywords=[],
                has_product_cart=True,
                schedule_cron="0 8 * * *",
            ),
            CollectionRule(
                name="【低粉黑马】国学/历史/家风 <5万粉 爆款脚本",
                rule_mode="low_follower_gem",
                enabled=True,
                source_type="demo_radar",
                categories=["国学典籍", "历史智慧", "家风处世"],
                min_followers=1000,
                max_followers=50000,
                min_likes=4000,
                min_shares=3000,
                min_favorites=2000,
                min_gmv_30d=15000,
                min_price=25,
                max_price=100,
                min_virality_score=70,
                keywords=[],
                has_product_cart=True,
                schedule_cron="0 9 * * *",
            ),
            CollectionRule(
                name="【头部爆单】国学养生全品类 30日GMV≥5万追踪",
                rule_mode="top_seller_tracker",
                enabled=True,
                source_type="demo_radar",
                categories=["中医养生", "食疗节气", "国学典籍", "历史智慧", "家风处世"],
                min_followers=50000,
                max_followers=1000000,
                min_likes=8000,
                min_shares=6000,
                min_favorites=4000,
                min_gmv_30d=50000,
                min_price=20,
                max_price=120,
                min_virality_score=75,
                keywords=[],
                has_product_cart=True,
                schedule_cron="0 12 * * *",
            ),
            CollectionRule(
                name="【关键词专项】黄帝内经 / 曾国藩 / 资治通鉴",
                rule_mode="custom",
                enabled=True,
                source_type="demo_radar",
                categories=[],
                min_followers=0,
                max_followers=500000,
                min_likes=3000,
                min_shares=2000,
                min_favorites=1500,
                min_gmv_30d=10000,
                min_price=20,
                max_price=120,
                min_virality_score=65,
                keywords=["黄帝内经", "曾国藩", "资治通鉴"],
                has_product_cart=True,
                schedule_cron="0 18 * * *",
            ),
        ]
        db.add_all(rules)
        db.commit()

    # 4. Benchmark accounts & videos
    if db.query(BenchmarkAccount).count() == 0:
        accounts = [
            BenchmarkAccount(name="松鹤读经典", wechat_id="gh_songhe_classic", category="中医养生", followers=26400, avg_likes=6400, avg_shares=4900, avg_views=198000, est_gmv_30d=86400, source_platform="视频号", tags=["低粉黑马", "大字书摘"], last_synced_at=now),
            BenchmarkAccount(name="茶烟说历史", wechat_id="gh_chayan_hist", category="历史智慧", followers=162000, avg_likes=14200, avg_shares=9600, avg_views=410000, est_gmv_30d=245000, source_platform="视频号", tags=["头部稳单", "典故拆解"], last_synced_at=now),
            BenchmarkAccount(name="山野食养志", wechat_id="gh_shanye_diet", category="食疗节气", followers=31800, avg_likes=5800, avg_shares=4500, avg_views=175000, est_gmv_30d=74200, source_platform="视频号", tags=["低粉黑马", "节气汤粥"], last_synced_at=now),
            BenchmarkAccount(name="槐荫家风堂", wechat_id="gh_huaiyin_home", category="家风处世", followers=94000, avg_likes=10500, avg_shares=7200, avg_views=286000, est_gmv_30d=168000, source_platform="视频号", tags=["家风教子", "高收藏"], last_synced_at=now),
            BenchmarkAccount(name="竹溪悟道", wechat_id="gh_zhuxi_dao", category="国学典籍", followers=22100, avg_likes=4900, avg_shares=3950, avg_views=149000, est_gmv_30d=62800, source_platform="视频号", tags=["低粉黑马", "静心金句"], last_synced_at=now),
            BenchmarkAccount(name="百草阁书房", wechat_id="gh_baicao_study", category="中医养生", followers=184000, avg_likes=16500, avg_shares=11800, avg_views=460000, est_gmv_30d=296000, source_platform="视频号", tags=["头部稳单", "高复购"], last_synced_at=now),
        ]
        db.add_all(accounts)
        db.commit()

    if db.query(BenchmarkVideo).count() == 0:
        acc_map = {a.name: a for a in db.query(BenchmarkAccount).all()}
        seed_videos = [
            {
                "title": "过了五十五岁睡不踏实？《黄帝内经》早把夜晚作息写透了",
                "author_name": "松鹤读经典",
                "category": "中医养生",
                "duration_sec": 68,
                "publish_time": "2026-12-23",
                "views": 268000, "likes": 9400, "comments": 760, "shares": 7800, "favorites": 6500,
                "est_sales": 980, "book_price": 39.8, "has_cart": True, "book_mentioned": "黄帝内经四季养命课",
                "transcript": "过了五十五岁，很多老友白天没干多少活，晚上躺在床上却翻来覆去睡不踏实，清早起来脑袋总觉得发沉。其实咱们常忽略了老祖宗最朴素的提醒。《黄帝内经》里讲“卧则血归于肝”，夜里十一点往后本来就是身心静下来休整的时段，这时候还在盯着手机操心明天的琐事，精神怎么能松快？我案头一直放着这本《黄帝内经四季养命课》，不讲晦涩古文，把十二时辰起居和春夏秋冬顺时养护画得清清楚楚，大字护眼不费劲。今晚不妨早点把手机放客厅，温水泡脚十分钟再休息。觉得在理可以先收藏转给老伴，想系统翻看的朋友，左下角小黄车就能找到。",
            },
            {
                "title": "真正能旺三代的家庭，往往做好了曾国藩家书里的这三件小事",
                "author_name": "槐荫家风堂",
                "category": "家风处世",
                "duration_sec": 79,
                "publish_time": "2026-12-22",
                "views": 318000, "likes": 12400, "comments": 920, "shares": 8900, "favorites": 7100,
                "est_sales": 1160, "book_price": 49.0, "has_cart": True, "book_mentioned": "曾国藩家书精读本",
                "transcript": "人到五十才慢慢悟明白，一个家里最怕的不是暂时手头紧，而是家人之间天天互相指责、谁都不肯先软下心来。曾国藩一生写过一千多封家书，他在信里从来不靠威吓管教晚辈，而是反复强调勤俭、谦和、早起读书这三件日常小事。他对弟弟说“家败离不得个奢字，人败离不得个逸字”。以前看文言家书容易犯困，换了这本《曾国藩家书精读本》，原文旁边配大字白话和家风故事，晚上泡杯茶翻两页特别顺心。家里有儿女晚辈的建议留一本在茶几上，点击左下角小黄车就能带走。",
            },
            {
                "title": "冬天早晨别急着空腹吹冷风，老祖宗强调四个字：必待日光",
                "author_name": "百草阁书房",
                "category": "中医养生",
                "duration_sec": 64,
                "publish_time": "2026-12-24",
                "views": 412000, "likes": 16800, "comments": 1120, "shares": 12600, "favorites": 9800,
                "est_sales": 1720, "book_price": 39.8, "has_cart": True, "book_mentioned": "黄帝内经四季养命课",
                "transcript": "不少勤快的老人家，三九天早晨六点不到就出门吹冷风散步，其实这并不符合咱们传统顺时起居的规律。《黄帝内经》里早就写过“冬三月，早卧晚起，必待日光”。等太阳升起来、地上暖和些再慢慢出门活动，整个人才觉得舒坦踏实。如果平时总记不住每个季节该怎么睡、怎么吃，书架上备这本《黄帝内经四季养命课》就很省心，一年四季图文对照，字大清晰。内容源自图书分享仅供参考，身体不适请及时就医，喜欢的点左下角小黄车看看。",
            },
            {
                "title": "晚年不想总被情绪内耗？《道德经》里这两句话值得床头常读",
                "author_name": "竹溪悟道",
                "category": "国学典籍",
                "duration_sec": 70,
                "publish_time": "2026-12-21",
                "views": 184000, "likes": 6200, "comments": 510, "shares": 4950, "favorites": 4400,
                "est_sales": 560, "book_price": 36.0, "has_cart": True, "book_mentioned": "道德经白话精解",
                "transcript": "退休以后，最容易累心的不是家务，而是总放不下过去的磕绊、总替儿女操心明天。老子在《道德经》里早就给出温和解法：致虚极，守静笃；知足不辱，知止不殆。儿孙有儿孙的功课，咱们把自己的心境照顾安稳，就是对全家最大的支持。这本《道德经白话精解》逐章配大白话和生活小故事，睡前读一页，心气慢慢就落下来了。觉得有用就转给老友共勉，左下角小黄车就能翻阅。",
            },
            {
                "title": "读懂《资治通鉴》的人，到了晚年都很少在人际上吃哑巴亏",
                "author_name": "茶烟说历史",
                "category": "历史智慧",
                "duration_sec": 85,
                "publish_time": "2026-12-20",
                "views": 448000, "likes": 17400, "comments": 1410, "shares": 11200, "favorites": 8600,
                "est_sales": 1540, "book_price": 68.0, "has_cart": True, "book_mentioned": "资治通鉴处世智慧",
                "transcript": "为什么阅历越丰富的人，越喜欢反过来读历史？因为现实里让人为难的人情世故，两千年前的古人早就演练过无数遍了。司马光在《资治通鉴》开篇便提醒后人：才胜德谓之小人，德胜才谓之君子。与人交往，能说会道只是一面，顺境不飘、逆境靠得住才最珍贵。原版书太厚难啃，这本《资治通鉴处世智慧》精选八十个经典局，大白话讲透进退分寸。想给书架添一套耐读好书的朋友，左下角小黄车已经挂好了。",
            },
            {
                "title": "入冬炖汤别光放油肉，菜市场这三样家常食材温润又省钱",
                "author_name": "山野食养志",
                "category": "食疗节气",
                "duration_sec": 62,
                "publish_time": "2026-12-25",
                "views": 205000, "likes": 7100, "comments": 540, "shares": 5600, "favorites": 5200,
                "est_sales": 710, "book_price": 58.0, "has_cart": True, "book_mentioned": "本草纲目居家食养图典",
                "transcript": "天一冷，很多家庭总想炖锅厚重油汤给老人孩子补一补，可喝多了反而觉得嘴干发沉。其实顺着季节吃清淡家常饭才更舒坦。像白萝卜搭几片陈皮、铁棍山药熬小米粥、去芯莲子慢炖银耳，都是几块钱就能买齐的家常搭配。我在厨房常翻这本《本草纲目居家食养图典》，按二十四节气一页一图，字号大、食材常见不折腾。先收藏转给家里做饭的人，左下角小黄车就能带回家。",
            },
            {
                "title": "饭后别急着躺沙发，照着彩色经络大图轻松揉按五分钟",
                "author_name": "松鹤读经典",
                "category": "中医养生",
                "duration_sec": 60,
                "publish_time": "2026-12-24",
                "views": 152000, "likes": 5100, "comments": 380, "shares": 3900, "favorites": 4300,
                "est_sales": 480, "book_price": 45.0, "has_cart": True, "book_mentioned": "图解中医经络与居家调养",
                "transcript": "不少朋友吃完晚饭往沙发上一靠，半天不动弹，时间久了腰背和双腿都觉着僵沉。其实日常做几分钟温和放松就挺好，怕找不准位置的话，看看这本《图解中医经络与居家调养》。它是真人高清彩色大图，常用位置标得清清楚楚，不用戴老花镜也能看明白。温馨提示：日常放松仅供参考，身体不适请及时就医。喜欢的点左下角小黄车即可。",
            },
            {
                "title": "魏征留给现代家庭的清醒话：为什么顺耳的话听多了反而容易栽跟头",
                "author_name": "茶烟说历史",
                "category": "历史智慧",
                "duration_sec": 76,
                "publish_time": "2026-12-23",
                "views": 289000, "likes": 10200, "comments": 820, "shares": 6800, "favorites": 5100,
                "est_sales": 860, "book_price": 68.0, "has_cart": True, "book_mentioned": "资治通鉴处世智慧",
                "transcript": "唐太宗问魏征什么叫明君，魏征只说了八个字：兼听则明，偏信则暗。这句话放到家里和交朋友里一样受用——越是身边人人都夸你好、顺着你说话时，越要珍惜那个肯提醒你留点分寸的实在人。翻开《资治通鉴处世智慧》，每一页都有这样让人点头的好故事，白话流畅，适合一家老小闲暇共读。点击左下角小黄车就能翻看。",
            },
        ]
        for v in seed_videos:
            acc = acc_map.get(v["author_name"])
            followers = acc.followers if acc else 30000
            score = compute_virality_score(
                v["views"], v["likes"], v["shares"], v["favorites"], v["comments"], followers, v["has_cart"]
            )
            db.add(BenchmarkVideo(
                account_id=acc.id if acc else None,
                title=v["title"],
                author_name=v["author_name"],
                category=v["category"],
                duration_sec=v["duration_sec"],
                publish_time=v["publish_time"],
                views=v["views"],
                likes=v["likes"],
                comments=v["comments"],
                shares=v["shares"],
                favorites=v["favorites"],
                est_sales=v["est_sales"],
                est_gmv=round(v["est_sales"] * v["book_price"], 2),
                book_price=v["book_price"],
                has_cart=v["has_cart"],
                book_mentioned=v["book_mentioned"],
                transcript=v["transcript"],
                transcript_source="seed",
                virality_score=score,
                status="new",
            ))
        db.commit()

    # 5. Pre-analyze first 2 videos (which also auto-seeds PhraseBricks!)
    if db.query(CopyAnalysis).count() == 0:
        first_two = db.query(BenchmarkVideo).order_by(BenchmarkVideo.id.asc()).limit(2).all()
        for v in first_two:
            analyze_video(db, v)

    # Ensure extra curated disclaimer/proof bricks exist
    if db.query(PhraseBrick).count() < 9:
        extras = [
            ("disclaimer", "中医养生", "标准养生合规免责话术", DEFAULT_DISCLAIMER_TEXT),
            ("proof", "国学典籍", "适老护眼阅读背书", "全书采用大字宽行距排版，原文旁就是通俗白话，不用戴老花镜也能舒舒服服翻半小时。"),
            ("transition", "食疗节气", "菜市场家常过渡句", "不讲高深难懂的偏方，全都是咱们菜市场花几块钱就能买齐的家常食材。"),
            ("hook", "历史智慧", "阅历共鸣反问钩子", "为什么上了年纪越喜欢读历史？因为咱们现实里走过的弯路，古人早就替我们踩过一遍了。"),
        ]
        for btype, cat, title, content in extras:
            if not db.query(PhraseBrick).filter(PhraseBrick.content == content).first():
                db.add(PhraseBrick(
                    brick_type=btype,
                    category=cat,
                    title=title,
                    content=content,
                    tags=[cat, "精选模板"],
                    score=90.0,
                    is_compliant=True,
                ))
        db.commit()

    # 6. Pre-built complete RewriteProject with 6 real 1080x1920 Guofeng PNG scenes ready to render!
    if db.query(RewriteProject).count() == 0:
        book = db.query(Book).filter(Book.title == "黄帝内经四季养命课").first()
        src_vid = db.query(BenchmarkVideo).order_by(BenchmarkVideo.id.asc()).first()
        src_ana = db.query(CopyAnalysis).order_by(CopyAnalysis.id.asc()).first()
        scenes = [
            {
                "scene_no": 1,
                "stage": "黄金开篇",
                "narration": "过了五十五岁，白天没干什么重活，夜里却总睡不踏实？其实老祖宗早就把规律写在《黄帝内经》里了。",
                "duration_sec": 12.6,
                "visual_prompt": "Warm morning sunlight through traditional wooden lattice window, peaceful ceramic teacup on walnut desk, serene Chinese home atmosphere",
                "subtitle_highlight": "《黄帝内经》",
                "motion": "zoom_in_slow",
                "transition": "fade",
                "is_book_card": False,
            },
            {
                "scene_no": 2,
                "stage": "痛点共鸣",
                "narration": "很多老友一到换季就早上发沉没精神，总想着花钱买补品，却忽略了每天最平常的作息节奏。",
                "duration_sec": 11.4,
                "visual_prompt": "Quiet Chinese courtyard in autumn breeze, golden ginkgo leaves beside calm stone lantern, gentle sunlight",
                "subtitle_highlight": "作息节奏",
                "motion": "pan_right_slow",
                "transition": "fade",
                "is_book_card": False,
            },
            {
                "scene_no": 3,
                "stage": "原书溯源",
                "narration": "书里明确讲道：冬三月，早卧晚起，必待日光。天冷时等太阳升暖再出门慢慢活动，才是顺应时令的好习惯。",
                "duration_sec": 13.1,
                "visual_prompt": "Open ancient thread-bound book on warm Xuan paper desk, dried chrysanthemum and bamboo shadow, peaceful study",
                "subtitle_highlight": "必待日光",
                "motion": "zoom_out_slow",
                "transition": "fade",
                "is_book_card": False,
            },
            {
                "scene_no": 4,
                "stage": "白话落地",
                "narration": "而且夜里卧则血归于肝，今晚不妨九点半放下手机，温水泡脚十分钟，把明天的琐事明天再想。",
                "duration_sec": 12.0,
                "visual_prompt": "Steaming wooden footbath basin beside soft cotton towel and warm ceramic lantern in cozy Chinese bedroom",
                "subtitle_highlight": "温水泡脚",
                "motion": "pan_left_slow",
                "transition": "fade",
                "is_book_card": False,
            },
            {
                "scene_no": 5,
                "stage": "书目推荐",
                "narration": "想把四季起居和十二时辰记得清清楚楚，案头常备这本《黄帝内经四季养命课》，大字彩图不费眼。",
                "duration_sec": 12.3,
                "visual_prompt": "Hardcover wellness classic book standing beside celadon teacup and fresh green bamboo sprig",
                "subtitle_highlight": "大字彩图不费眼",
                "motion": "zoom_in_slow",
                "transition": "fade",
                "is_book_card": True,
            },
            {
                "scene_no": 6,
                "stage": "结尾引导",
                "narration": "觉得有用先收藏转给老伴或老友看看，想带回家慢慢翻阅的朋友，直接点击左下角小黄车即可。",
                "duration_sec": 11.7,
                "visual_prompt": "Warm classical wooden bookshelf with golden lantern glow, clean balanced vertical space",
                "subtitle_highlight": "左下角小黄车",
                "motion": "zoom_out_slow",
                "transition": "fade",
                "is_book_card": True,
            },
        ]
        full_script = "\n\n".join(s["narration"] for s in scenes)
        comp = check_compliance(full_script)
        proj = RewriteProject(
            title="《黄帝内经四季养命课》· 顺时睡眠温和科普（示范工程）",
            source_video_id=src_vid.id if src_vid else None,
            analysis_id=src_ana.id if src_ana else None,
            book_id=book.id if book else None,
            cited_excerpts=(book.source_excerpts[:2] if book and book.source_excerpts else []),
            rewrite_mode="cross_book_clone",
            angle_style="节气时令切入",
            target_duration_sec=73,
            voice_style="zh-CN-YunjianNeural",
            visual_style="seasonal_herbs",
            style_anchor=VISUAL_STYLES["seasonal_herbs"]["label"] + "基调，晨光温润，留白清晰，大字适老高对比",
            negative_prompt=DEFAULT_NEGATIVE_PROMPT,
            full_script=full_script,
            similarity_score=19.4,
            overlap_phrases=[],
            compliance_score=comp["score"],
            compliance_issues=comp["issues"],
            has_high_risk=comp["has_high_risk"],
            hook_variants=[
                "过了五十五岁，白天没干多少重活，夜里却总睡不踏实？",
                "天冷别急着赶早去公园吹风，古书四个字早就提醒明白了。",
                "真正养精蓄锐的老办法，往往不用花大钱，就在今晚十点前。",
                "转给总爱熬夜刷手机的老伴看看，顺时休整比什么都舒坦。",
                "人到中年往后，把睡眠和三餐顺过来，整个人精神都不一样。",
            ],
            storyboard_scenes=scenes,
            senior_mode=True,
            show_disclaimer=True,
            disclaimer_text=DEFAULT_DISCLAIMER_TEXT,
            owner_tag="主理人",
            status="scripted",
        )
        db.add(proj)
        db.commit()
        db.refresh(proj)

        # Render all 6 real 1080x1920 Eastern Guofeng storyboard images on first boot
        updated_scenes = []
        for sc in scenes:
            sc_copy = dict(sc)
            img_info = generate_scene_image(db, proj, sc_copy, book)
            sc_copy.update(img_info)
            sc_copy.setdefault("audio_url", "")
            sc_copy.setdefault("audio_duration_sec", 0.0)
            sc_copy.setdefault("audio_status", "pending")
            sc_copy.setdefault("audio_provider", "")
            updated_scenes.append(sc_copy)
        proj.storyboard_scenes = updated_scenes
        db.commit()

    # 7. Publish records for ROI analytics
    if db.query(PublishRecord).count() == 0:
        books_map = {b.title: b.id for b in db.query(Book).all()}
        records = [
            PublishRecord(book_id=books_map.get("黄帝内经四季养命课"), account_name="主理人国学书房", hook_type="身份点名", visual_style="seasonal_herbs", published_at="2026-12-19", views=42800, completion_rate=31.4, likes=1480, shares=1260, favorites=980, comments=142, product_clicks=860, orders=112, gmv=4457.6, commission_income=1783.04, owner_tag="主理人", notes="转发率达2.94%，冬藏主题极受老友欢迎"),
            PublishRecord(book_id=books_map.get("曾国藩家书精读本"), account_name="主理人国学书房", hook_type="反常识认知", visual_style="zen_tearoom", published_at="2026-12-20", views=36200, completion_rate=29.8, likes=1210, shares=980, favorites=760, comments=118, product_clicks=640, orders=76, gmv=3724.0, commission_income=1415.12, owner_tag="文案", notes="家族群转发带动自然流量长尾"),
            PublishRecord(book_id=books_map.get("本草纲目居家食养图典"), account_name="节气小书房", hook_type="痛点直击", visual_style="seasonal_herbs", published_at="2026-12-21", views=28400, completion_rate=33.1, likes=940, shares=890, favorites=810, comments=86, product_clicks=590, orders=64, gmv=3712.0, commission_income=1559.04, owner_tag="剪辑", notes="山药小米粥切入，收藏率极高"),
            PublishRecord(book_id=books_map.get("资治通鉴处世智慧"), account_name="主理人国学书房", hook_type="权威典籍", visual_style="epic_history", published_at="2026-12-22", views=51600, completion_rate=27.5, likes=1820, shares=1190, favorites=920, comments=196, product_clicks=780, orders=68, gmv=4624.0, commission_income=1618.40, owner_tag="主理人", notes="高客单价带动总GMV领跑"),
            PublishRecord(book_id=books_map.get("道德经白话精解"), account_name="节气小书房", hook_type="身份点名", visual_style="ink_gongbi", published_at="2026-12-24", views=24100, completion_rate=30.2, likes=860, shares=740, favorites=620, comments=72, product_clicks=410, orders=52, gmv=1872.0, commission_income=748.80, owner_tag="文案", notes="水墨画风配古琴禅意BGM完播不错"),
        ]
        db.add_all(records)
        db.commit()
