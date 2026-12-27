from __future__ import annotations

import re
from typing import Dict, List, Set, Tuple

CATEGORY_LABELS = {
    "medical_redline": "医疗养生红线",
    "superstition_redline": "封建迷信红线",
    "absolute_claim": "极限广告用语",
    "induce_anxiety": "焦虑贩卖/诱导互动",
}

# (word, category, severity, reason, suggestion)
RISK_RULES: List[Tuple[str, str, str, str, str]] = [
    # --- 1. 医疗养生红线 (HIGH - 硬拦截) ---
    ("根治", "medical_redline", "high", "图书不得承诺治愈或根除疾病，极易触发视频号封禁", "帮助更好了解身体规律 / 作为日常调养参考"),
    ("治愈", "medical_redline", "high", "图书属于文化科普商品，禁用临床疗效词", "陪伴日常养护 / 帮您理清调理思路"),
    ("治好", "medical_redline", "high", "涉及直接治疗承诺，违反广告法与视频号规范", "学会温和顺时的日常养护方法"),
    ("包治百病", "medical_redline", "high", "严重违规医疗夸大宣传", "系统了解四季起居饮食智慧"),
    ("包治", "medical_redline", "high", "涉及医疗承诺", "提供古籍里的居家养护思路"),
    ("降血压", "medical_redline", "high", "不得宣称图书或食疗方具有降压疗效", "关注起居作息与饮食清淡管理"),
    ("降血糖", "medical_redline", "high", "不得宣称具有降糖治疗作用", "学习平稳饮食搭配与生活习惯"),
    ("降血脂", "medical_redline", "high", "涉及医疗指标干预承诺", "日常饮食节制与身心舒畅参考"),
    ("降尿酸", "medical_redline", "high", "涉及医疗指标干预承诺", "留意日常饮水与饮食均衡"),
    ("抗癌", "medical_redline", "high", "视频号严禁非药品关联抗癌表达", "注重日常养护与良好作息"),
    ("防癌", "medical_redline", "high", "涉及疾病预防功效承诺", "守护日常精力与生活质量"),
    ("治癌", "medical_redline", "high", "严重违规医疗表述", "多了解健康生活常识"),
    ("不用吃药", "medical_redline", "high", "诱导患者停药或拒绝规范医疗属重大红线", "遵医嘱同时辅以良好生活习惯"),
    ("替代吃药", "medical_redline", "high", "诱导替代药物治疗", "作为居家日常科普读物参考"),
    ("停药", "medical_redline", "high", "严禁建议中老年受众自行停药", "身体不适请务必遵医嘱"),
    ("断药", "medical_redline", "high", "严禁建议断药", "配合专业医生建议做好起居"),
    ("特效药", "medical_redline", "high", "禁用药品功效类比", "实用居家养生指南"),
    ("神药", "medical_redline", "high", "严重夸大宣传", "传承千年的生活智慧"),
    ("药到病除", "medical_redline", "high", "违反医疗宣传规范", "循序渐进养出好习惯"),
    ("通血管", "medical_redline", "high", "属于典型的中老年违规医疗话术", "关注气血舒畅与温和锻炼"),
    ("清除血栓", "medical_redline", "high", "严禁非医疗产品宣称溶栓清栓", "日常饮食清淡、适度活动"),
    ("软化血管", "medical_redline", "high", "伪科普医疗红线词", "了解四季饮食与作息规律"),
    ("治失眠", "medical_redline", "high", "涉及病症治疗承诺", "睡前静心、顺应作息规律"),
    ("治痛风", "medical_redline", "high", "涉及疾病治疗承诺", "留意饮食节制与生活调养"),
    ("治糖尿病", "medical_redline", "high", "涉及重大慢性病治疗承诺", "日常饮食健康科普参考"),
    ("治高血压", "medical_redline", "high", "涉及重大慢性病治疗承诺", "规律作息与情绪平和"),
    ("消除结节", "medical_redline", "high", "严重违规医疗承诺", "情绪舒缓与定期体检意识"),
    ("去湿气排毒治病", "medical_redline", "high", "不得将日常饮食和治病绑定", "顺应时令温和食养"),
    ("神效", "medical_redline", "high", "夸大功效词", "实用可借鉴"),
    ("奇效", "medical_redline", "high", "夸大功效词", "值得细品与参考"),
    ("延长寿命", "medical_redline", "high", "不得承诺延长寿命", "让晚年日子更从容舒心"),
    ("多活二十年", "medical_redline", "high", "夸大长寿承诺", "把身心照顾得更踏实"),
    ("多活十年", "medical_redline", "high", "夸大长寿承诺", "晚年状态更安稳"),
    ("百病不生", "medical_redline", "high", "绝对化医疗承诺", "少走弯路、起居有节"),
    ("不生病", "medical_redline", "high", "绝对化健康承诺", "养成顺时养护的好习惯"),
    ("医治", "medical_redline", "high", "图书不具备医治功能", "学习与参考"),
    ("处方", "medical_redline", "high", "避免以医生处方口径推荐食养书", "居家食养参考"),
    # --- 2. 封建迷信红线 (HIGH - 硬拦截) ---
    ("改命", "superstition_redline", "high", "国学类目严禁宣传改命玄学", "转变心境与处世格局"),
    ("逆天改命", "superstition_redline", "high", "涉封建迷信/夸大", "通过读书与自省拓宽眼界"),
    ("转运", "superstition_redline", "high", "涉玄学迷信承诺", "调整心态、积蓄底气"),
    ("算命", "superstition_redline", "high", "视频号严禁宣扬算命占卜", "借助历史规律看懂人性"),
    ("测八字", "superstition_redline", "high", "涉封建迷信", "复盘过往经验与选择"),
    ("辟邪", "superstition_redline", "high", "涉封建迷信", "安顿内心、保持正念"),
    ("化煞", "superstition_redline", "high", "涉封建迷信", "化解人际矛盾与内耗"),
    ("招财进宝", "superstition_redline", "high", "避免以玄学招财卖国学书", "理清处世与持家智慧"),
    ("必发大财", "superstition_redline", "high", "涉夸大财富承诺", "守住本心与家风底线"),
    ("发横财", "superstition_redline", "high", "违背正向价值观", "踏实经营生活与家庭"),
    ("风水改运", "superstition_redline", "high", "涉封建迷信", "整理居室环境与起居心情"),
    ("克夫", "superstition_redline", "high", "宣扬迷信歧视表达", "家庭关系需要彼此体谅"),
    ("克妻", "superstition_redline", "high", "宣扬迷信歧视表达", "夫妻相处贵在包容"),
    ("天机泄露", "superstition_redline", "high", "玄学夸张标题党", "古人留下的通透提醒"),
    ("因果报应", "superstition_redline", "high", "避免以迷信恐吓受众", "言行举止皆有回响"),
    ("保佑全家", "superstition_redline", "high", "涉迷信功效暗示", "愿全家人心安顺遂"),
    ("消灾", "superstition_redline", "high", "涉迷信", "少走弯路、避免急躁"),
    ("开光", "superstition_redline", "high", "图书不得关联开光玄学", "典雅收藏版"),
    ("鬼神", "superstition_redline", "high", "避免宣扬迷信内容", "传统人文典故"),
    # --- 3. 极限广告用语 (MEDIUM) ---
    ("第一", "absolute_claim", "medium", "广告法限制无依据使用极限词", "备受欢迎 / 经典常读"),
    ("最好", "absolute_claim", "medium", "极限词建议柔化", "非常适合 / 值得一读"),
    ("最强", "absolute_claim", "medium", "极限词易触发限流", "通俗扎实 / 讲解透彻"),
    ("最全", "absolute_claim", "medium", "极限词易触发审稿驳回", "涵盖面广 / 图文并茂"),
    ("唯一", "absolute_claim", "medium", "绝对化表达", "不可多得 / 少见好读"),
    ("绝对", "absolute_claim", "medium", "绝对化语气", "往往 / 大概率"),
    ("100%", "absolute_claim", "medium", "绝对化百分比承诺", "很大程度上"),
    ("百分之百", "absolute_claim", "medium", "绝对化百分比承诺", "大多时候"),
    ("万能", "absolute_claim", "medium", "夸大适用性", "实用性强"),
    ("立竿见影", "absolute_claim", "medium", "夸大见效速度", "慢慢体会便有收获"),
    ("彻底解决", "absolute_claim", "medium", "绝对化效果承诺", "帮忙理清思路、少走弯路"),
    ("国家级", "absolute_claim", "medium", "广告法限制词", "经典权威版本"),
    ("顶级", "absolute_claim", "medium", "极限词建议更换", "精致耐读"),
    ("全网最低", "absolute_claim", "medium", "价格违规宣称风险", "精选福利价"),
    ("史无前例", "absolute_claim", "medium", "夸大表达", "难得一遇"),
    # --- 4. 焦虑贩卖 / 诱导互动 (MEDIUM) ---
    ("不转不是", "induce_anxiety", "medium", "视频号严厉打击道德绑架式诱导转发", "觉得实用不妨转给身边老友"),
    ("赶紧转发不然", "induce_anxiety", "medium", "恐吓式诱导转发", "建议留存，随时翻看"),
    ("再不看就晚了", "induce_anxiety", "medium", "制造紧迫焦虑", "趁早多了解一点总没坏处"),
    ("活不过", "induce_anxiety", "high", "极端恐吓中老年受众，严重违规", "把起居习惯慢慢养好"),
    ("不点赞就", "induce_anxiety", "medium", "诱导点赞风险", "觉得讲得在理，点个红心留个念"),
    ("不收藏后悔", "induce_anxiety", "medium", "制造后悔焦虑", "建议先收藏起来慢慢读"),
    ("千万别错过否则", "induce_anxiety", "medium", "强焦虑催单", "有需要的朋友可在左下角看看"),
    ("错过拍大腿", "induce_anxiety", "medium", "过度营销词", "喜欢的话趁早放床头常翻"),
    ("必看", "induce_anxiety", "medium", "轻微绝对化诱导", "推荐一读"),
    ("后悔一辈子", "induce_anxiety", "medium", "贩卖严重焦虑", "早点看懂更安心"),
]


def check_compliance(text: str) -> Dict:
    src = text or ""
    issues = []
    penalty = 0
    high_risk_count = 0

    for word, category, severity, reason, suggestion in RISK_RULES:
        count = src.count(word)
        if count > 0:
            # Avoid double counting e.g. "治高血压" vs "高血压" or "包治百病" vs "包治"
            if word == "包治" and "包治百病" in src and count == src.count("包治百病"):
                continue
            if word == "治愈" and "治愈系" in src and count == src.count("治愈系"):
                continue
            if severity == "high":
                high_risk_count += count
                penalty += min(30, 18 * count)
            else:
                penalty += min(16, 7 * count)
            issues.append({
                "word": word,
                "category": category,
                "category_label": CATEGORY_LABELS.get(category, category),
                "severity": severity,
                "reason": reason,
                "suggestion": suggestion,
                "count": count,
            })

    # Sort high severity first
    issues.sort(key=lambda x: (0 if x["severity"] == "high" else 1, -x["count"]))
    score = max(0, 100 - penalty)
    has_high_risk = high_risk_count > 0
    if has_high_risk:
        level = "danger"
    elif len(issues) > 0:
        level = "warning"
    else:
        level = "safe"

    return {
        "score": score,
        "level": level,
        "has_high_risk": has_high_risk,
        "high_risk_count": high_risk_count,
        "issues": issues,
    }


def sanitize_copy(text: str) -> Dict:
    updated = text or ""
    replacements = []
    # First sanitize compound verbs + chronic disease mentions cleanly (avoid dangling '根' in '根治高血压')
    compound_patterns = [
        (r"(?:根治|治愈|治好|医治)(?:高血压|糖尿病|痛风|失眠|结节|血栓|癌症|各种病)", "帮助您做好日常规律作息与情绪平和"),
        (r"(?:算命|测八字|风水)?(?:逆天)?改命", "转变心境与处世格局"),
    ]
    for pat, rep in compound_patterns:
        new_t, n = re.subn(pat, rep, updated)
        if n > 0:
            replacements.append({"from": pat, "to": rep, "count": n, "severity": "high"})
            updated = new_t

    # Apply longer phrases first to prevent partial replacements
    sorted_rules = sorted(RISK_RULES, key=lambda r: len(r[0]), reverse=True)
    for word, category, severity, _reason, suggestion in sorted_rules:
        if word == "治愈" and "治愈系" in updated:
            continue
        if word in updated:
            # Use the primary clean replacement phrase before '/'
            clean_rep = suggestion.split("/")[0].strip()
            count = updated.count(word)
            if word == "第一":
                # Careful context replacement for 第一 in safe contexts like "第一步/第一件事/第一条"
                pattern = re.compile(r"第一(?![步件条个章天次篇句点卷])")
                new_text, n = pattern.subn(clean_rep, updated)
                if n > 0:
                    updated = new_text
                    replacements.append({"from": word, "to": clean_rep, "count": n, "severity": severity})
                continue
            updated = updated.replace(word, clean_rep)
            replacements.append({"from": word, "to": clean_rep, "count": count, "severity": severity})

    report = check_compliance(updated)
    return {
        "sanitized_text": updated,
        "replacements": replacements,
        "compliance": report,
    }


def _clean_cn(text: str) -> str:
    return re.sub(r"[\s，。！？；：、“”‘’（）()《》【】\[\],.!?;:\"'·—…\-]+", "", text or "")


def _ngrams(s: str, n: int) -> Set[str]:
    if len(s) < n:
        return {s} if s else set()
    return {s[i : i + n] for i in range(len(s) - n + 1)}


def compute_similarity(source_text: str, new_text: str) -> Dict:
    a = _clean_cn(source_text)
    b = _clean_cn(new_text)
    if not a or not b:
        return {
            "similarity_score": 0.0,
            "level": "safe",
            "verdict": "无对比原稿，可视为原创",
            "overlap_phrases": [],
        }

    g3_a, g3_b = _ngrams(a, 3), _ngrams(b, 3)
    g5_a, g5_b = _ngrams(a, 5), _ngrams(b, 5)

    j3 = len(g3_a & g3_b) / max(1, len(g3_b))
    j5 = len(g5_a & g5_b) / max(1, len(g5_b))
    score = round(min(100.0, (j3 * 0.45 + j5 * 0.55) * 100.0), 1)

    # Extract meaningful overlapping contiguous phrases (>= 6 chars)
    overlaps: List[str] = []
    min_len = 6
    seen = set()
    i = 0
    while i <= len(b) - min_len:
        sub = b[i : i + min_len]
        if sub in a:
            end = i + min_len
            while end < len(b) and b[i : end + 1] in a:
                end += 1
            phrase = b[i:end]
            if phrase not in seen:
                seen.add(phrase)
                overlaps.append(phrase)
            i = end
        else:
            i += 1
    overlaps.sort(key=len, reverse=True)

    if score < 25:
        level, verdict = "safe", "安全原创（低重合，适合视频号首发）"
    elif score <= 45:
        level, verdict = "warning", "中度重合（建议替换开头与过渡句进一步降重）"
    else:
        level, verdict = "danger", "高风险搬运（重合度偏高，建议更换角度与原书案例）"

    return {
        "similarity_score": score,
        "level": level,
        "verdict": verdict,
        "overlap_phrases": overlaps[:12],
    }
