# 验收证据（ACCEPTANCE）

本文件由 `tools/build_docs.py` 从 `python tools/verify.py` 的真实输出生成，每条 AC 的「实际输出原文」逐字摘取。

```
SUMMARY 44/44 PASS
```

## 逐条证据

### AC1 原文：20 条样例回放全部通过 Schema 校验与金额拦截

判定方式：见 `docs/VERIFICATION_MATRIX.md`。

复核命令：

```
cd s5-sai-012-lead-assess && python tools/verify.py 2>&1 | grep "\[AC1\]"
```

实际输出原文：

[PASS] [AC1] 路径①自研校验器：20 条期望输出逐个 0 错误（逐条点名） 不合格 0 条 []
[PASS] [AC1] 路径②官方 jsonschema 库：20 条逐个通过（两条独立路径结论一致） 不合格 0 条 []
[PASS] [AC1] 20 条期望输出逐个不含被禁字段名与金额数字（逐字段+逐字符串扫描） 命中 无

### AC2 原文：输出中出现 score 或 total 字段时 Schema 校验失败（测试用例）

判定方式：见 `docs/VERIFICATION_MATRIX.md`。

复核命令：

```
cd s5-sai-012-lead-assess && python -m pytest tests -v -k forbidden
```

实际输出原文：

[PASS] [AC2] 顶层加 score 后校验必须失败，错误码为 E_FORBIDDEN 且指针 /score 实测 1 处错误 [('/score', 'E_FORBIDDEN')]
[PASS] [AC2] 顶层加 total 后校验必须失败，错误码为 E_FORBIDDEN 且指针 /total 实测 1 处错误 [('/total', 'E_FORBIDDEN')]
[PASS] [AC2] 反向对照-同一条不含 score/total 的合法输出必须通过（不是恒失败） 合法输出错误数 0（须 0）

### AC3 原文：信息过少的 5 条样例在测试模型端点上至少 4 条 need_clarity 为 null 或 1，并带 risk_flags「信息过少」（附运行记录）

判定方式：见 `docs/VERIFICATION_MATRIX.md`。

复核命令：

```
cd s5-sai-012-lead-assess && python tools/test_endpoint.py && python tools/verify.py 2>&1 | grep "\[AC3\]"
```

实际输出原文：

[PASS] [AC3] 稀疏样例恰为 5 条（工单口径是 5 条，不多不少） 实测 5 条 ['LEAD-DEMO-004', 'LEAD-DEMO-006', 'LEAD-DEMO-010', 'LEAD-DEMO-012', 'LEAD-DEMO-017']
[PASS] [AC3] 测试模型端点可运行并回读结果（真跑 HTTP 服务，不是只读数据文件） rc=0 ｜ 端点返回 20 条 ｜ 尾行 'ENDPOINT_SUMMARY {"records": [{"lead_id": "LEAD-DEMO-001", "output": {"dimension'
[PASS] [AC3] 5 条稀疏样例里至少 4 条满足「need_clarity 为 null 或 1 且带信息过少」（逐条点名） 逐条实测 [('LEAD-DEMO-004', None, True, True), ('LEAD-DEMO-006', None, True, True), ('LEAD-DEMO-010', None, True, True), ('LEAD-DEMO-012', None, True, True), ('LEAD-DEMO-017', None, True, True)] ｜ 达标 5/5（须 ≥4）
[PASS] [AC3] 端点与替身源码里不出现期望输出文件（隔离金标：不读 expected_20） test_endpoint.py 含 expected_20=False ｜ standin.py 含 expected_20=False ｜ standin 155 行 5584 字节
[PASS] [AC3] 运行记录 report/endpoint_win.log 含 20 条样例的原始请求与原始返回（请求体带线索输入字段） 20 条样例 lead_id 全部发出请求 20/20 ｜ REQ 23 条 / RESP 23 条 ｜ 带 need_description+sales_note 的 REQ 23 条 ｜ 日志 43182 字节
[PASS] [AC3] 反证（同 lead_id 换输入）：LEAD-DEMO-004 需求改详细后 need_clarity 不再是 null/1 且不带信息过少 实测 {'need_clarity': 4, 'risk_flags': ['需求与空间不符']}
[PASS] [AC3] 反证（同 lead_id 换输入）：LEAD-DEMO-001 需求改成「了解」后 need_clarity 为 null/1 且带信息过少 实测 {'need_clarity': None, 'risk_flags': ['信息过少']}
[PASS] [AC3] 合成 lead_id（不在 20 条样例里的 LEAD-DEMO-999）端点仍按输入作答 实测 {'need_clarity': 4, 'risk_flags': []}
[PASS] [AC3] 端点作答与手写期望输出逐条比对：不同 20/20 条（不是原样回放金标） 逐条比对 不同 20 条 ｜ 相同 0 条 ｜ 须 ≥18 条不同
