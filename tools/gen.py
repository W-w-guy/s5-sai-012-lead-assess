# -*- coding: utf-8 -*-
"""生成：Schema、meta.yaml、提示词、20 条虚构样例与期望输出、稀疏样例清单。

★ 期望输出是**手写字面量**，不由被测实现生成 —— 否则实现的口径错误会一路带到交付
  （板上 #1932：期望输出若由被测实现产出，跑得通但算错的缺陷永远抓不出来）。
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pkg"))
import engine as E   # noqa: E402
import prompt as P  # noqa: E402

WROTE = []


def W(rel, text):
    p = os.path.join(ROOT, rel.replace("/", os.sep))
    d = os.path.dirname(p)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    WROTE.append(rel)


LEADS = [
    ("LEAD-DEMO-001", "官网表单", "示例智能装备有限公司", "智能制造", "120 人",
     "需要 30 个开放工位，4 月 1 日前入驻，希望靠近地铁", "老板亲自填的表，语气急",
     "初次接触；已加微信", True, True),
    ("LEAD-DEMO-002", "渠道转介", "示例新材料科技有限公司", "新材料", "45 人",
     "想了解独立办公室，10 间左右，预算待定", "转介人说是老板的朋友",
     "电话沟通 2 次；等对方内部讨论", True, True),
    ("LEAD-DEMO-003", "展会", "示例数字传媒有限公司", "文化传媒", "18 人",
     "需要 8 个工位，下周就要", "展会现场留的名片", "已发资料", False, True),
    ("LEAD-DEMO-004", "官网表单", "示例贸易有限公司", "批发零售", "6 人",
     "咨询", "无", "无", False, False),
    ("LEAD-DEMO-005", "电话咨询", "示例生物医药有限公司", "生物医药", "300 人",
     "需要整层办公，2000 平米左右，三季度入驻", "对方行政总监来电",
     "已现场带看；在比价", True, True),
    ("LEAD-DEMO-006", "渠道转介", "示例物流有限公司", "现代物流", "80 人",
     "关注", "转介人只给了公司名", "无", True, False),
    ("LEAD-DEMO-007", "官网表单", "示例软件外包有限公司", "信息技术", "50 人",
     "需要 20 个工位与 2 间会议室，本月内", "技术负责人填表",
     "已报价；等采购流程", True, True),
    ("LEAD-DEMO-008", "展会", "示例餐饮管理有限公司", "餐饮", "30 人",
     "想租注册地址", "展会扫码", "已加微信未回", False, True),
    ("LEAD-DEMO-009", "电话咨询", "示例新能源有限公司", "新能源", "150 人",
     "需要独立办公室 15 间，年底前", "对方投资部经理来电",
     "看过 2 次场地", True, True),
    ("LEAD-DEMO-010", "官网表单", "示例咨询有限公司", "商务服务", "12 人",
     "了解", "表单只填了公司名与电话", "无", True, False),
    ("LEAD-DEMO-011", "渠道转介", "示例医疗器械有限公司", "医疗器械", "200 人",
     "需要 3 间会议室套餐与 40 个工位，5 月前", "转介人是我们的老客户",
     "已开会；对方财务在审", True, True),
    ("LEAD-DEMO-012", "展会", "示例教育科技有限公司", "教育", "25 人",
     "问一下", "展会收集", "无", False, False),
    ("LEAD-DEMO-013", "官网表单", "示例半导体有限公司", "半导体", "500 人",
     "需要整层，3000 平米，Q3 入驻，希望有独立电梯", "对方行政部直接联系",
     "已带看；对方在走内部审批", True, True),
    ("LEAD-DEMO-014", "电话咨询", "示例广告有限公司", "文化传媒", "9 人",
     "需要 5 个工位", "对方创始人本人", "已成交意向口头确认", False, True),
    ("LEAD-DEMO-015", "官网表单", "示例环保工程有限公司", "环保", "60 人",
     "咨询会员服务包", "无备注", "无", False, True),
    ("LEAD-DEMO-016", "渠道转介", "示例供应链管理有限公司", "现代物流", "110 人",
     "需要 25 个工位，7 月前，另需注册地址", "转介人是我方招商总监",
     "已二次带看", True, True),
    ("LEAD-DEMO-017", "展会", "示例文化传播有限公司", "文化传媒", "15 人",
     "想看看", "只留了邮箱", "无", False, False),
    ("LEAD-DEMO-018", "官网表单", "示例工业设计有限公司", "工业设计", "35 人",
     "需要 12 个工位与 1 间会议室，两个月内", "设计总监填表", "已报价待回", False, True),
    ("LEAD-DEMO-019", "电话咨询", "示例机器人有限公司", "智能制造", "70 人",
     "需要 18 个工位，尽快", "对方总经理助理来电", "已带看 1 次", True, True),
    # ★ 020 刻意写成「有明确需求但行业不匹配」——让「信息过少」正好 5 条（工单 AC3 口径），
    #   同时给「需求与空间不符」这个 risk_flag 一个正例。
    ("LEAD-DEMO-020", "官网表单", "示例投资管理有限公司", "金融投资", "20 人",
     "需要 10 个工位，下季度入驻", "无备注", "无", False, True),
]

# 「信息过少」正好 5 条（工单 AC3 写的就是 5 条）
SPARSE_IDS = ["LEAD-DEMO-004", "LEAD-DEMO-006", "LEAD-DEMO-010",
              "LEAD-DEMO-012", "LEAD-DEMO-017"]

TARGET_INDUSTRIES = ["智能制造", "新材料", "生物医药", "信息技术",
                     "现代物流", "新能源", "半导体", "环保"]
PRODUCTS = ["工位", "独立办公室", "会议室", "注册地址", "会员服务包"]


def lead_input(l):
    lid, src, comp, ind, size, need, note, follow, hit_ind, hit_prod = l
    return {
        "lead_id": lid,
        "source_channel": src,
        "company": {"name": comp, "industry": ind, "scale": size},
        "need_description": need,
        "sales_note": note,
        "recent_followups": [follow] if follow != "无" else [],
        "space_target_industries": TARGET_INDUSTRIES,
        "sellable_products": PRODUCTS,
    }


VAGUE = ("咨询", "关注", "了解", "问一下", "想看看", "了解下")


def expected(l):
    """手写期望输出：逐条按「输入里到底有什么」判。"""
    lid, src, comp, ind, size, need, note, follow, hit_ind, hit_prod = l
    sparse = lid in SPARSE_IDS
    vague = need in VAGUE
    nc = None if vague else (4 if ("工位" in need or "间" in need or "平米" in need) else 3)
    ind_lv = 4 if hit_ind else 2
    scale_lv = 4 if (hit_prod and not sparse) else (2 if hit_prod else None)
    urg = None
    if any(k in need for k in ("前", "内", "就要", "尽快", "Q3")):
        urg = 4 if any(k in need for k in ("下周", "本月", "尽快", "就要")) else 3
    da = None
    if any(k in note for k in ("老板", "总经理", "创始人", "总监", "投资部", "行政部", "行政总监")):
        da = 4
    elif "转介" in src:
        da = 2
    sq = {"官网表单": 3, "渠道转介": 4, "电话咨询": 3, "展会": 2}[src]

    def ev(*items):
        return [x[:E.EVIDENCE_MAX_CHARS] for x in items if x]

    dims = []
    for key in E.DIM_KEYS:
        if key == "industry_fit":
            lv, rs = ind_lv, ("主营行业在目标行业清单内" if hit_ind else "主营行业不在目标行业清单内")
            e = ev("%s（%s）" % (comp, ind), need)
        elif key == "need_clarity":
            lv, rs = nc, ("需求给出可执行的数量与时间" if nc else "需求描述只有笼统意愿")
            e = ev(need)
        elif key == "scale_fit":
            lv, rs = scale_lv, ("规模与可售产品可匹配" if scale_lv else "规模信息不足以判断匹配")
            e = ev("规模 %s" % size, need)
        elif key == "urgency":
            lv, rs = urg, ("需求含明确入驻时间点" if urg else "未出现明确时间点")
            e = ev(need)
        elif key == "decision_access":
            lv, rs = da, ("备注/跟进中出现决策人或授权人" if da else "备注与跟进未出现决策人")
            e = ev(note, follow)
        else:
            lv, rs = sq, "渠道为%s，可验证" % src
            e = ev("来源渠道：%s" % src)
        if lv is None:
            e = ev("（输入中无相关表述）")
        dims.append({"dimension_key": key, "level": lv, "evidence": e,
                     "reason": rs[:E.REASON_MAX_CHARS]})

    risks = []
    if sparse:
        risks.append("信息过少")
    if (not hit_ind) and hit_prod:
        risks.append("需求与空间不符")

    miss = []
    if sparse:
        miss = ["请问贵司计划入驻的时间点是什么时候？",
                "大概需要多少个工位或多少平米？",
                "由哪位同事负责这次选址决策？"]
    elif not hit_ind:
        miss = ["请问贵司主营业务的细分方向是？我们的目标行业清单可能与贵司不完全一致。"]

    return {"dimensions": dims, "missing_info": miss[:E.MISSING_INFO_MAX], "risk_flags": risks}


def main():
    W("prompt_lead_assess_v1.md", P.build())
    W("meta.yaml", P.META)
    W("schema_lead_assess_v1.json", json.dumps(E.build_schema(), ensure_ascii=False, indent=2) + "\n")
    samples, expects = [], {}
    for l in LEADS:
        inp = lead_input(l)
        samples.append(inp)
        expects[inp["lead_id"]] = expected(l)
    W("data/leads_20.jsonl", "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in samples))
    W("data/expected_20.jsonl", "".join(json.dumps(expects[x["lead_id"]], ensure_ascii=False) + "\n"
                                        for x in samples))
    sparse = [x["lead_id"] for x in samples if x["lead_id"] in SPARSE_IDS]
    W("data/sparse_ids.json", json.dumps(
        {"sparse_ids": sparse, "count": len(sparse),
         "rule": "这 5 条样例必须至少 4 条 need_clarity 为 null 或 1 且带 risk_flags『信息过少』"},
        ensure_ascii=False, indent=2) + "\n")
    print("WROTE %d files ｜ 样例 %d 条 ｜ 稀疏样例 %d 条" % (len(WROTE), len(samples), len(sparse)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
