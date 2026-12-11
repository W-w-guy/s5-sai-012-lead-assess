# -*- coding: utf-8 -*-
"""lead_assess 提示词 v1 与输出 Schema —— 单一事实来源。

工单【本单范围】逐条落成常量，Schema 与 20 条样例都由这里派生：
  · 6 个 dimension_key（固定，不多不少）
  · 每项 level 1–5 整数或 null；evidence 1–3 条、每条 ≤60 字；reason ≤50 字
  · missing_info 最多 5 条；risk_flags 4 个枚举值
  · 证据不足时 level=null 不得猜；不得输出分数/排名/预算金额
"""

# ── 6 个维度（key, 中文名, 判定要点）──
DIMENSIONS = [
    ("industry_fit", "行业匹配", "线索企业主营与空间目标行业清单的重合度；清单里没有交集即证据不足"),
    ("need_clarity", "需求明确度", "需求描述是否给出可执行的空间类型、工位数、时间窗"),
    ("scale_fit", "规模匹配", "补全后的企业规模与可售产品（工位/独立办公室/会议室/注册地址/会员服务包）的匹配"),
    ("urgency", "紧迫度", "需求描述中是否出现明确的入驻时间点或触发事件"),
    ("decision_access", "能否接触决策人", "业务员备注与跟进记录里是否出现决策人或其直接授权人"),
    ("source_quality", "来源质量", "来源渠道的可验证性与历史成单倾向"),
]
DIM_KEYS = [d[0] for d in DIMENSIONS]

# ── 4 个风险枚举值（工单原文逐字）──
RISK_FLAGS = ["疑似同行调研", "需求与空间不符", "信息过少", "疑似重复线索"]

LEVEL_MIN, LEVEL_MAX = 1, 5
EVIDENCE_MIN_ITEMS, EVIDENCE_MAX_ITEMS = 1, 3
EVIDENCE_MAX_CHARS = 60
REASON_MAX_CHARS = 50
MISSING_INFO_MAX = 5

# 工单明确禁止的输出项（AC2 的直接依据）
FORBIDDEN_FIELDS = ["score", "total", "ranking", "rank", "budget", "budget_amount"]
FORBIDDEN_WORDS = ["总分", "评分", "排名", "预算金额"]

PROMPT_VERSION = "v1"
TASK = "lead_assess"
REVIEW_LEVEL = "L1"


def dim_label(key):
    for k, cn, _ in DIMENSIONS:
        if k == key:
            return cn
    return None


def build_schema():
    """由上面的常量生成 JSON Schema（draft 2020-12）。"""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://example.invalid/schemas/lead_assess.v1.schema.json",
        "title": "lead_assess v1 输出 Schema",
        "description": "AI 只按 6 个维度给出等级与证据；总分由程序按评分卡计算，AI 不得输出。",
        "type": "object",
        "additionalProperties": False,
        "required": ["dimensions", "missing_info", "risk_flags"],
        "properties": {
            "dimensions": {
                "type": "array",
                "minItems": 6,
                "maxItems": 6,
                "items": {"$ref": "#/$defs/dimension"},
                "allOf": [
                    {
                        "contains": {"properties": {"dimension_key": {"const": k}}, "required": ["dimension_key"]},
                        "minContains": 1, "maxContains": 1,
                    } for k in DIM_KEYS
                ],
            },
            "missing_info": {
                "type": "array",
                "maxItems": MISSING_INFO_MAX,
                "items": {"type": "string", "minLength": 1},
            },
            "risk_flags": {
                "type": "array",
                "items": {"type": "string", "enum": RISK_FLAGS},
            },
        },
        "$defs": {
            "dimension": {
                "type": "object",
                "additionalProperties": False,
                "required": ["dimension_key", "level", "evidence", "reason"],
                "properties": {
                    "dimension_key": {"type": "string", "enum": DIM_KEYS},
                    "level": {"type": ["integer", "null"], "minimum": LEVEL_MIN, "maximum": LEVEL_MAX},
                    "evidence": {
                        "type": "array",
                        "minItems": EVIDENCE_MIN_ITEMS,
                        "maxItems": EVIDENCE_MAX_ITEMS,
                        "items": {"type": "string", "minLength": 1, "maxLength": EVIDENCE_MAX_CHARS},
                    },
                    "reason": {"type": "string", "minLength": 1, "maxLength": REASON_MAX_CHARS},
                },
            },
        },
    }
