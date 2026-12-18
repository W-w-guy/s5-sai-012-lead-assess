# -*- coding: utf-8 -*-
"""测试模型替身：只读【提示词 v1 正文】与【一条线索输入】，按规则逐维度作答。

为什么要有这个替身（AC3 的退回意见）：上一版端点按 lead_id 从手写期望输出表
取期望输出原样返回，等于把金标回放一遍，与「提示词在端点上的表现」无关。
现在端点做的事是：解析提示词正文里写死的 6 个维度 key、字数上限与风险枚举，
再读请求里的线索字段（来源渠道、企业行业规模、需求描述、业务员备注、跟进记录、
目标行业清单），逐维度按字面证据判 level 并引用输入原文作 evidence。

本模块**不打开任何金标文件**（源码里没有期望输出表的路径）；
是否真的只读输入，由 verify 的两条行为探针 + AST 文本隔离断言 + 同 lead_id 换输入的反证来验收。
"""
import re

DEFAULT_KEYS = ["industry_fit", "need_clarity", "scale_fit", "urgency",
                "decision_access", "source_quality"]
DEFAULT_RISKS = ["疑似同行调研", "需求与空间不符", "信息过少", "疑似重复线索"]

# 「需求描述里出现了可执行的空间类型或数量」才不算信息过少
DEMAND_TERMS = ("工位", "独立办公室", "办公室", "会议室", "整层", "平米",
                "注册地址", "会员服务包")
NEAR_TERMS = ("下周", "本月", "尽快", "就要")
TIME_TERMS = ("前", "内", "季度", "年底", "Q3", "就要", "尽快", "下周", "本月")
DECIDER_TERMS = ("老板", "总经理", "创始人", "总监", "经理", "行政部", "行政总监",
                 "投资部", "负责人", "助理", "董事")
CHANNEL_LEVEL = {"官网表单": 3, "渠道转介": 4, "电话咨询": 3, "展会": 2}


def parse_prompt(text):
    """从提示词正文里读出规则参数（维度 key、字数上限、风险枚举）。"""
    # 只从「## 6 个维度」那一节里取 key，避免吃到「输出」节里的 `dimensions`（6 项）
    sec = (text or "")
    i = sec.find("个维度（固定")
    j = sec.find("## 每个维度的输出格式")
    sec = sec[i:j] if (i >= 0 and j > i) else sec
    dims = re.findall(r"^\d+\.\s+`([a-z_]+)`（", sec, flags=re.M)
    m = re.search(r"不超过\s*(\d+)\s*字", text or "")
    ev_max = int(m.group(1)) if m else 60
    m = re.search(r"`reason`：不超过\s*(\d+)\s*字", text or "")
    rs_max = int(m.group(1)) if m else 50
    m = re.search(r"最多\s*(\d+)\s*条", text or "")
    mi_max = int(m.group(1)) if m else 5
    m = re.search(r"填空数组：\s*\n\s*([^\n]+)", text or "")
    risks = [x.strip() for x in m.group(1).split("/")] if m else list(DEFAULT_RISKS)
    return {"keys": dims or list(DEFAULT_KEYS), "ev_max": ev_max, "rs_max": rs_max,
            "mi_max": mi_max, "risks": risks}


def _clip(s, n):
    s = (s or "").strip()
    return s if len(s) <= n else s[:n]


def _informative(need):
    """需求描述里有没有可执行的空间类型或数量；没有即视为「信息过少」。"""
    return bool(re.search(r"\d", need)) or any(k in need for k in DEMAND_TERMS)


def _seats(need):
    m = re.search(r"(\d+)\s*(?:个)?\s*(?:开放工位|工位)", need)
    return int(m.group(1)) if m else None


def assess(prompt_text, lead):
    """按提示词参数与线索输入逐维度作答，返回一个 Schema 合规的输出对象。"""
    P = parse_prompt(prompt_text)
    ev_max, rs_max, mi_max = P["ev_max"], P["rs_max"], P["mi_max"]
    risks_enum = P["risks"]

    need = (lead.get("need_description") or "").strip()
    note = (lead.get("sales_note") or "").strip()
    fus = lead.get("recent_followups") or []
    follow = "；".join(str(x) for x in fus if str(x).strip())
    src = (lead.get("source_channel") or "").strip()
    comp = lead.get("company") or {}
    ind = (comp.get("industry") or "").strip()
    size = (comp.get("scale") or "").strip()
    targets = lead.get("space_target_industries") or []

    informative = _informative(need)
    sparse = not informative
    hit_ind = ind in targets
    seats = _seats(need)

    def ev(*items):
        out = []
        for x in items:
            x = (x or "").strip()
            if x and x != "无":
                y = _clip(x, ev_max)
                if y not in out:
                    out.append(y)
        return out or ["（输入中无相关表述）"]

    dims = []
    for key in P["keys"]:
        if key == "industry_fit":
            lv = 4 if hit_ind else 2
            rs = "主营行业在目标行业清单内" if hit_ind else "主营行业不在目标行业清单内"
            e = ev("%s（%s）" % (comp.get("name", ""), ind), need)
        elif key == "need_clarity":
            if sparse:
                lv, rs = None, "需求描述只有笼统意愿，未给出空间类型与数量"
            elif seats or re.search(r"\d", need):
                lv, rs = 4, "需求给出可执行的数量或面积，可直接排房"
            else:
                lv, rs = 3, "需求点明空间类型，但缺少数量与时间窗"
            e = ev(need)
        elif key == "scale_fit":
            if sparse:
                lv, rs = None, "需求描述不足，无法判断规模与产品匹配"
            elif seats is not None or "平米" in need:
                lv, rs = 4, "规模与所提工位或面积量级可匹配"
            elif size:
                lv, rs = 3, "只提到产品类型，未给数量，无法核对规模"
            else:
                lv, rs = None, "企业规模字段缺失"
            e = ev("规模 %s" % size if size else "", need)
        elif key == "urgency":
            if any(k in need for k in NEAR_TERMS):
                lv, rs = 4, "需求含近期的明确入驻时间点"
            elif any(k in need for k in TIME_TERMS):
                lv, rs = 3, "需求含时间窗，但不算紧急"
            else:
                lv, rs = None, "需求描述未出现入驻时间点"
            e = ev(need)
        elif key == "decision_access":
            if any(k in (note + follow) for k in DECIDER_TERMS):
                lv, rs = 4, "备注或跟进记录里出现决策人或其授权人"
            elif "转介" in src or "转介" in note:
                lv, rs = 2, "仅经转介渠道，未直接接触决策人"
            else:
                lv, rs = None, "备注与跟进记录均未出现决策人"
            e = ev(note, follow)
        else:  # source_quality
            lv = CHANNEL_LEVEL.get(src, 2)
            rs = "来源渠道为%s" % (src or "未填写")
            e = ev("来源渠道：%s" % src if src else "")
        dims.append({"dimension_key": key, "level": lv, "evidence": e,
                     "reason": rs[:rs_max]})

    flags = []
    if sparse and "信息过少" in risks_enum:
        flags.append("信息过少")
    if (not sparse) and (not hit_ind) and "需求与空间不符" in risks_enum:
        flags.append("需求与空间不符")

    miss = []
    if sparse:
        miss = ["请问计划入驻的时间点是什么时候？",
                "大概需要多少个工位或多少平米？",
                "由哪位同事负责这次选址决策？"]
    elif not hit_ind:
        miss = ["请问贵司主营业务的细分方向是？"]
    return {"dimensions": dims, "missing_info": miss[:mi_max], "risk_flags": flags}
