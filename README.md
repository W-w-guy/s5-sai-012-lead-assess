# lead_assess v1 提示词与输出 Schema（S5-SAI-012）

招商 AI 线索初判任务的提示词 v1 与输出 Schema：AI 只按 6 个维度给等级与证据，总分由程序按评分卡计算，AI 不得输出分数/排名/预算金额。

## 快速开始

```bash
python tools/gen.py            # 生成 Schema / 提示词 / meta / 20 条样例与期望输出
python tools/verify.py         # 44 条断言
python tools/test_endpoint.py  # 真起本地 HTTP 测试模型端点：读提示词 + 线索输入按规则作答 20 条
python tools/mutate.py         # 变异：改口径，必须全部变红
python tools/inject.py         # 注入：改交付物，必须全部变红
python -m pytest tests -v      # 162 个回归用例
```

依赖：Python 3.11+ 标准库即可；`jsonschema`（可选）用于第二条独立验证路径。

## 交付物

| 文件 | 说明 |
|---|---|
| `prompt_lead_assess_v1.md` | 提示词 v1（6 维、level 边界、禁输出分数、复核 L1） |
| `meta.yaml` | 任务元信息（task/version/review_level/limits/forbidden_outputs） |
| `schema_lead_assess_v1.json` | 输出 Schema（draft 2020-12） |
| `data/leads_20.jsonl` | 20 条虚构线索样例 |
| `data/expected_20.jsonl` | 20 条期望输出（手写字面量，不由被测实现生成） |
| `data/sparse_ids.json` | 5 条「信息过少」样例清单与判定口径 |
| `tools/test_endpoint.py` | 测试模型端点（本地 HTTP 服务；body 为线索输入，读提示词按规则作答；含 3 条换输入探针） |
| `pkg/standin.py` | 测试模型替身：只读提示词正文与线索输入逐维度作答，不读期望输出 |
| `tests/test_regression.py` | 回归测试 162 个用例（含端点隔离金标、替身读输入、`report/endpoint_win.log` 原始请求与返回） |

## 三条刻意的设计取舍

**期望输出是手写字面量，不由被测实现生成。** 若期望输出由实现产出，实现的口径错误会一路带到交付——跑得通但算错的缺陷永远抓不出来。

**AC3 真起了一个 HTTP 端点，而且端点读的是提示词与输入，不是期望输出。** 工单原话是「在测试模型端点上」。端点启动时解析 `prompt_lead_assess_v1.md` 里的 6 个维度 key、字数上限与风险枚举，收到 `POST /assess`（请求体是一条线索的完整输入）后由 `pkg/standin.py` 按规则逐维度判 level 并引用输入原文作 evidence；端点与替身都不打开 `data/expected_20.jsonl`（verify 有源码隔离断言）。20 条回放 + 3 条探针：同 lead_id 把需求改详细 → need_clarity 不再是 null/1；同 lead_id 把需求改成「了解」→ 变 null 且带「信息过少」；合成 lead_id 仍能作答。原始请求与原始返回逐行在 `report/endpoint_win.log`。

**金额拦截判「字段名 + 金额数字模式」，不判子串。** 第一版把「预算」「报价」当子串扫，误伤了 evidence 里合法引用输入原文（「预算待定」「已报价待回」）——工单禁的是「输出预算金额」，不是「提到预算这个词」。
