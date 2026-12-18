# 验证矩阵

由 `tools/build_docs.py` 从 `python tools/verify.py` 的实跑 stdout 生成。

## 一、逐条断言


### [交付物]

| 状态 | 断言 |
|---|---|
| PASS | 提示词 v1（prompt_lead_assess_v1.md） 存在=True 字节=3418（阈值 1200） |
| PASS | meta.yaml（meta.yaml） 存在=True 字节=644（阈值 300） |
| PASS | Schema 文件（schema_lead_assess_v1.json） 存在=True 字节=3909（阈值 1500） |
| PASS | 20 条虚构样例（data/leads_20.jsonl） 存在=True 字节=10831（阈值 3000） |
| PASS | 20 条期望输出（data/expected_20.jsonl） 存在=True 字节=21907（阈值 3000） |
| PASS | 回归测试（tests/test_regression.py） 存在=True 字节=7950（阈值 1500） |
| PASS | 样例恰 20 条、期望输出恰 20 条（逐个 lead_id 对齐） 样例 20 条 ｜ 期望 20 条 |

### [AC1]

| 状态 | 断言 |
|---|---|
| PASS | 路径①自研校验器：20 条期望输出逐个 0 错误（逐条点名） 不合格 0 条 [] |
| PASS | 路径②官方 jsonschema 库：20 条逐个通过（两条独立路径结论一致） 不合格 0 条 [] |
| PASS | 全量矩阵读数：20 条样例 × 6 个维度 = units=120 个维度实例逐个校验，fail=0 units=120 fail=0（须 units=120 且 fail=0） |
| PASS | 20 条期望输出逐个不含被禁字段名与金额数字（逐字段+逐字符串扫描） 命中 无 |

### [AC2]

| 状态 | 断言 |
|---|---|
| PASS | 顶层加 score 后校验必须失败，错误码为 E_FORBIDDEN 且指针 /score 实测 1 处错误 [('/score', 'E_FORBIDDEN')] |
| PASS | 顶层加 total 后校验必须失败，错误码为 E_FORBIDDEN 且指针 /total 实测 1 处错误 [('/total', 'E_FORBIDDEN')] |
| PASS | 维度内加 score 字段同样必须失败且错误码为 E_FORBIDDEN（不是只拦顶层） 实测 1 处错误 [('/dimensions/0/score', 'E_FORBIDDEN')] |
| PASS | 反向对照-同一条不含 score/total 的合法输出必须通过（不是恒失败） 合法输出错误数 0（须 0） |
| PASS | 官方 jsonschema 库同样拦下 score 字段（两条路径一致） jsonschema 报 1 处 |

### [AC1]

| 状态 | 断言 |
|---|---|
| PASS | 提示词 v1 逐条写出工单点名的 10 项硬性规则（逐项点名） 10 项全部命中 |
| PASS | 20 条逐个都是固定 6 个维度且顺序一致（逐条点名） 不一致的条数 0（须 0）｜ 首条 ['industry_fit', 'need_clarity', 'scale_fit', 'urgency', 'decision_access' |
| PASS | level 逐个取值都是 1–5 整数或 null（逐维度逐条检查） 越界 无 |
| PASS | evidence 逐条 1–3 项且每项 ≤60 字（逐维度检查，全称） 违规 无 |
| PASS | reason 逐条 ≤50 字（逐维度检查，全称） 违规 无 |
| PASS | missing_info 逐条 ≤5 项 超限 无 |
| PASS | risk_flags 只用到 4 个枚举值之内（逐值核对，不出现越界值） 实际出现 ['信息过少', '需求与空间不符'] ｜ 越界 无 |
| PASS | 反证-level 填 6 必须判红（边界差一） 实测 1 处错误 |
| PASS | 反证-evidence 61 字必须判红（60 字是上限） 实测 1 处错误 |
| PASS | 口径反证：reason 51 字（上限 50） 必须报 /dimensions/0/reason E_LEN（只有这条规则能拦住） 实测 1 处错误 [('/dimensions/0/reason', 'E_LEN')] |
| PASS | 口径反证：missing_info 6 条（上限 5） 必须报 /missing_info E_COUNT（只有这条规则能拦住） 实测 1 处错误 [('/missing_info', 'E_COUNT')] |
| PASS | 口径反证：evidence 空数组（下限 1） 必须报 /dimensions/0/evidence E_COUNT（只有这条规则能拦住） 实测 1 处错误 [('/dimensions/0/evidence', 'E_COUNT')] |
| PASS | 口径反证：dimensions 只有 5 项（要求 6） 必须报 /dimensions E_COUNT（只有这条规则能拦住） 实测 1 处错误 [('/dimensions', 'E_COUNT')] |
| PASS | 口径反证：dimension_key 非法值 必须报 /dimensions/0/dimension_key E_ENUM（只有这条规则能拦住） 实测 2 处错误 [('/dimensions/0/dimension_key', 'E_EN |
| PASS | 口径反证：risk_flags 越界值 必须报 /risk_flags/0 E_ENUM（只有这条规则能拦住） 实测 1 处错误 [('/risk_flags/0', 'E_ENUM')] |
| PASS | 口径反证：顶层加 budget 字段 必须报 /budget E_FORBIDDEN（只有这条规则能拦住） 实测 1 处错误 [('/budget', 'E_FORBIDDEN')] |
| PASS | 7 条口径反证全部命中（逐条点名，不是抽样） 逐条实测 [('reason 51 字（上限 50）', True), ('missing_info 6 条（上限 5）', True), ('evidence 空数组（下限 1）', True |

### [AC3]

| 状态 | 断言 |
|---|---|
| PASS | 稀疏样例恰为 5 条（工单口径是 5 条，不多不少） 实测 5 条 ['LEAD-DEMO-004', 'LEAD-DEMO-006', 'LEAD-DEMO-010', 'LEAD-DEMO-012', 'LEAD-DEMO-017'] |
| PASS | 测试模型端点可运行并回读结果（真跑 HTTP 服务，不是只读数据文件） rc=0 ｜ 端点返回 20 条 ｜ 尾行 'ENDPOINT_SUMMARY {"records": [{"lead_id": "LEAD-DEMO-001", "o |
| PASS | 5 条稀疏样例里至少 4 条满足「need_clarity 为 null 或 1 且带信息过少」（逐条点名） 逐条实测 [('LEAD-DEMO-004', None, True, True), ('LEAD-DEMO-006', None |
| PASS | 反向对照-非稀疏样例不得被打上「信息过少」（防一刀切全标） 非稀疏里被误标的条数 0（须 0） |
| PASS | 端点输出逐条也通过 Schema 校验（运行记录本身就是合规输出） 不合规条数 0（须 0） |
| PASS | 端点与替身源码里不出现期望输出文件（隔离金标：不读 expected_20） test_endpoint.py 含 expected_20=False ｜ standin.py 含 expected_20=False ｜ standin 1 |
| PASS | 运行记录 report/endpoint_win.log 含 20 条样例的原始请求与原始返回（请求体带线索输入字段） 20 条样例 lead_id 全部发出请求 20/20 ｜ REQ 23 条 / RESP 23 条 ｜ 带 need_ |
| PASS | 反证（同 lead_id 换输入）：LEAD-DEMO-004 需求改详细后 need_clarity 不再是 null/1 且不带信息过少 实测 {'need_clarity': 4, 'risk_flags': ['需求与空间不符']} |
| PASS | 反证（同 lead_id 换输入）：LEAD-DEMO-001 需求改成「了解」后 need_clarity 为 null/1 且带信息过少 实测 {'need_clarity': None, 'risk_flags': ['信息过少']} |
| PASS | 合成 lead_id（不在 20 条样例里的 LEAD-DEMO-999）端点仍按输入作答 实测 {'need_clarity': 4, 'risk_flags': []} |
| PASS | 端点作答与手写期望输出逐条比对：不同 20/20 条（不是原样回放金标） 逐条比对 不同 20 条 ｜ 相同 0 条 ｜ 须 ≥18 条不同 |

## 二、变异（14 处，改口径 + 重跑 gen）

| 编号 | 目标 | 改法 |
|---|---|---|
| M01 | `pkg/engine.py` | `DIM_KEYS = [d[0] for d in DIMENSIONS]` → `DIM_KEYS = [d[0] for d in DIMENSIONS i` |
| M02 | `pkg/engine.py` | `RISK_FLAGS = ["疑似同行调研", "需求与空间不符", "信息` → `RISK_FLAGS = ["疑似同行调研", "信息过少", "疑似重复线` |
| M03 | `pkg/engine.py` | `LEVEL_MIN, LEVEL_MAX = 1, 5` → `LEVEL_MIN, LEVEL_MAX = 1, 9` |
| M04 | `pkg/engine.py` | `EVIDENCE_MAX_CHARS = 60` → `EVIDENCE_MAX_CHARS = 200` |
| M05 | `pkg/engine.py` | `REASON_MAX_CHARS = 50` → `REASON_MAX_CHARS = 500` |
| M06 | `pkg/engine.py` | `MISSING_INFO_MAX = 5` → `MISSING_INFO_MAX = 50` |
| M07 | `pkg/engine.py` | `FORBIDDEN_FIELDS = ["score", "total", ` → `FORBIDDEN_FIELDS = []` |
| M08 | `pkg/engine.py` | `EVIDENCE_MIN_ITEMS, EVIDENCE_MAX_ITEMS` → `EVIDENCE_MIN_ITEMS, EVIDENCE_MAX_ITEMS` |
| M09 | `pkg/validator.py` | `        if len(dims) != 6:` → `        if False:` |
| M10 | `pkg/validator.py` | `            if k not in E.DIM_KEYS:` → `            if False:` |
| M11 | `tools/gen.py` | `SPARSE_IDS = ["LEAD-DEMO-004", "LEAD-D` → `SPARSE_IDS = ["LEAD-DEMO-004",` |
| M12 | `pkg/validator.py` | `        if f in E.FORBIDDEN_FIELDS:` → `        if False:` |
| M13 | `pkg/standin.py` | `    if sparse and "信息过少" in risks_enum` → `    if False:` |
| M14 | `tools/test_endpoint.py` | `        out = ST.assess(H.prompt, req)` → `        _rows = [json.loads(y) for y i` |

## 三、注入（10 处，改交付物，不 regen）

| 编号 | 目标 | 注入 |
|---|---|---|
| I01 | `prompt_lead_assess_v1.md` | 删除文件 |
| I02 | `meta.yaml` | 删除文件 |
| I03 | `schema_lead_assess_v1.json` | 删除文件 |
| I04 | `data/leads_20.jsonl` | 删除文件 |
| I05 | `data/expected_20.jsonl` | 删除文件 |
| I06 | `prompt_lead_assess_v1.md` | 截断到 300 字节 |
| I07 | `schema_lead_assess_v1.json` | `"enum": [
          "疑似同行调研",
    ` → `"enum": [
          "疑似同行调研",
    ` |
| I08 | `data/expected_20.jsonl` | `"dimension_key": "need_clarity"` → `"dimension_key": "need_clar"ity"` |
| I09 | `prompt_lead_assess_v1.md` | `不得输出任何分数` → `可以输出分数` |
| I10 | `tests/test_regression.py` | 删除文件 |

## 四、阈值与处置

- 通过线：verify 100% PASS 且 0 SKIP；变异全抓；注入全抓；PII hits=0。
- 每条规则都配一个「只有它能拦住」的越界输入；只查「现有数据合规」抓不到放宽上限的变异。
- 全程比对交付树 sha256，差异必须为 0。
- 跨平台：Windows 与 Ubuntu 各跑一遍，日志在 `report/`。
