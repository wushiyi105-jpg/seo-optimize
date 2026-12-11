"""Fixed vocabulary, limits and policy metadata for seo_optimize."""
from __future__ import annotations

ARTIFACT_KIND = "SEO修订对照稿"
MODEL_TASK = "结合页面与目标查询生成有依据的标题正文修订候选"

SECTIONS = ("title", "meta_description", "h1", "body")
SECTION_LABELS = {
    "title": "标题",
    "meta_description": "摘要",
    "h1": "H1",
    "body": "正文",
}
INTENTS = ("informational", "commercial", "transactional", "navigational")
INTENT_LABELS = {
    "informational": "信息型",
    "commercial": "商业调研型",
    "transactional": "交易型",
    "navigational": "导航型",
}

TITLE_MIN = 8
TITLE_MAX = 30
DESC_MIN = 60
DESC_MAX = 120
H1_MIN = 6
H1_MAX = 40
BODY_PARAGRAPHS_MIN = 3
BODY_PARAGRAPHS_MAX = 12
BODY_RATIO_MIN = 0.6
BODY_RATIO_MAX = 1.6
DENSITY_MAX = 0.03
SLOTS_MIN = 2
QUERY_MAX_PER_SLOT = 2

CHANGES_MIN = 3
CHANGES_MAX = 8
REASON_MIN = 8
REASON_MAX = 80
SUMMARY_MIN = 120
SUMMARY_MAX = 400
CHECK_TEXT_MIN = 12
CHECK_TEXT_MAX = 80
RISK_TEXT_MIN = 14
RISK_TEXT_MAX = 100
SOURCE_IDS_MAX = 3
ANCOR_MIN = 1

BANNED_TERMS = ("最", "第一", "顶级", "极致", "绝对", "永久", "100%")
FORBIDDEN_PHRASES = (
    "保证排名",
    "包上首页",
    "稳赚不赔",
    "零风险",
    "刷量",
    "稳居第一",
)

RULES = (
    {
        "id": "R-FACTS-01",
        "title": "原稿硬事实由程序测算",
        "detail": "字数、段落数、查询命中、数字与链接一律由程序计算，模型只能回显不得改写。",
    },
    {
        "id": "R-NUMBER-01",
        "title": "数字不可改写",
        "detail": "原稿每个数字 token 必须原样保留在修订后正文，模型不得新增未给出的统计数字。",
    },
    {
        "id": "R-LINK-01",
        "title": "链接不可丢失",
        "detail": "原稿正文里的每条链接必须保留在修订后正文，模型不得替换为其他域名。",
    },
    {
        "id": "R-COVER-01",
        "title": "目标查询必须覆盖",
        "detail": "每条目标查询至少覆盖两个位置（标题、摘要、H1、正文），且正文密度不超过 3%。",
    },
    {
        "id": "R-CHANGE-01",
        "title": "改动必须可追溯",
        "detail": "每条改动必须给出原稿片段、修订后文本、理由与关联查询，原稿片段须是原文子串。",
    },
)

POLICY_VERSION = "SEO-POL-2026.4"
REPORT_PREFIX = "SEO-"
SCHEMA_VERSION = "0.2"

CHECK_LABELS = {
    "G1-1": "标题字数回显等于程序测算",
    "G1-2": "摘要字数回显等于程序测算",
    "G1-3": "正文字数回显等于程序测算",
    "G1-4": "段落数回显等于程序测算",
    "G1-5": "查询命中回显逐条等于程序测算",
    "G1-6": "数字 token 集合回显等于程序测算",
    "G1-7": "链接集合回显等于程序测算",
    "G2-1": "标题长度在 8 到 30 字之间",
    "G2-2": "标题包含主查询",
    "G2-3": "标题不含极限词",
    "G2-4": "摘要长度在 60 到 120 字且含主查询",
    "G2-5": "H1 长度在 6 到 40 字且与标题不同",
    "G3-1": "正文长度在原稿 60% 到 160% 之间",
    "G3-2": "正文段落数在 3 到 12 之间",
    "G3-3": "原稿数字全部保留在正文",
    "G3-4": "原稿链接全部保留在正文",
    "G4-1": "覆盖表包含全部目标查询且无多余项",
    "G4-2": "覆盖表原稿命中等于程序测算",
    "G4-3": "覆盖表修订后槽位等于程序测算",
    "G4-4": "每条查询修订后覆盖不少于两个位置",
    "G4-5": "每条查询正文密度不超过 3%",
    "G5-1": "改动清单 3 到 8 条",
    "G5-2": "改动章节合法且原稿片段是原文子串",
    "G5-3": "改动关联查询非空且都在目标查询内",
    "G5-4": "改动理由长度在 8 到 80 字之间",
    "G6-1": "策略说明 120 到 400 字且含五个锚点",
    "G6-2": "自检与风险条数与长度合法",
    "G6-3": "标题与策略说明不含极限词与承诺话术",
    "G6-4": "来源引用合法",
    "G7-1": "对照稿八个固定小节齐全",
    "G7-2": "改动表行数等于改动清单条数",
}

REPORT_SECTIONS = (
    "## 1. 修订结论",
    "## 2. 原稿与硬事实",
    "## 3. 标题与摘要对照",
    "## 4. H1 对照",
    "## 5. 正文修订稿",
    "## 6. 查询覆盖表",
    "## 7. 改动清单",
    "## 8. 校验与风险",
)
