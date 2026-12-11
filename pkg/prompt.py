# -*- coding: utf-8 -*-
"""lead_assess v1 提示词正文（由 engine 的常量拼装，保证与 Schema 同源）。"""
import engine as E


def build():
    dims = "\n".join("%d. `%s`（%s）— %s" % (i + 1, k, cn, note)
                      for i, (k, cn, note) in enumerate(E.DIMENSIONS))
    risks = " / ".join(E.RISK_FLAGS)
    return """# 任务：lead_assess v1

你是会员空间平台的招商线索初判助手。请只按下面 6 个维度给出**等级与证据**，
不要给总分、不要排名、不要估算预算金额——总分由程序按评分卡计算，你给分就等于越权。

## 输入（已脱敏）
1. 线索来源渠道
2. 补全后的企业字段
3. 需求描述
4. 业务员备注
5. 最近 3 条跟进记录摘要
6. 本空间目标行业清单 与 可售产品清单（工位 / 独立办公室 / 会议室 / 注册地址 / 会员服务包）

## 6 个维度（固定 6 项，缺一不可，顺序照此）
%s

## 每个维度的输出格式
- `dimension_key`：上面的英文 key，逐字照抄
- `level`：1–5 的整数，或 `null`
- `evidence`：1–3 条，**每条必须是输入里的原文片段**，不超过 %d 字；不得改写、不得编造
- `reason`：不超过 %d 字，说明你为什么给这个等级

## 硬性规则（违反即为错误输出）
1. **证据不足时必须把 `level` 填 `null`，并在 `reason` 里写清缺什么**。不得猜测、不得用常识补齐、
   不得因为「看起来像大公司」就给高分。
2. evidence 只能引用输入原文片段，不能写你的推断或总结；引用不到就给空数组之外的替代方案——
   如果某个维度一条可引用的原文都没有，`evidence` 仍要至少 1 条，写 `"（输入中无相关表述）"`，
   同时 `level` 必须是 `null`。
3. **不得输出任何分数、排名、预算金额**。输出里出现 `score`、`total`、`ranking`、`budget`
   这类字段即视为错误；也不要在 reason 里写「建议报价 XX 万」。
4. `missing_info`：建议业务员补问的问题，最多 %d 条，按重要性排序；没有就填空数组。
5. `risk_flags`：只能取以下 %d 个值之一或组合，没命中任何一项就填空数组：
   %s
6. 复核级别 %s：你的输出会由招商主管按维度抽查证据，证据与输入对不上会被退回。

## 输出
只输出一个 JSON 对象，字段严格为 `dimensions`（6 项）、`missing_info`、`risk_flags`。
不要输出 Markdown 代码围栏，不要输出解释性文字。

## 示例（节选一个维度的正确写法）
```json
{"dimension_key": "need_clarity", "level": 4,
 "evidence": ["需要 30 个开放工位，4 月 1 日前入驻"], "reason": "给出工位数与时间点，可直接排房"}
```
证据不足时的正确写法：
```json
{"dimension_key": "decision_access", "level": null,
 "evidence": ["（输入中无相关表述）"], "reason": "备注与跟进记录都未出现决策人或授权人"}
```
""" % (dims, E.EVIDENCE_MAX_CHARS, E.REASON_MAX_CHARS, E.MISSING_INFO_MAX,
       len(E.RISK_FLAGS), risks, E.REVIEW_LEVEL)


META = """task: lead_assess
version: v1
review_level: L1
dimensions:
%s
risk_flags: [%s]
limits:
  level: {min: 1, max: 5, nullable: true}
  evidence_per_dim: {min: 1, max: 3, max_chars: 60}
  reason_max_chars: 50
  missing_info_max: 5
forbidden_outputs: [score, total, ranking, budget]
score_computed_by: program
""" % ("\n".join("  - {key: %s, name: %s}" % (k, cn) for k, cn, _ in E.DIMENSIONS),
       ", ".join(E.RISK_FLAGS))
