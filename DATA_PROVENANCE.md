# 数据来源与可复核性

- 20 条线索全部虚构：编号 `LEAD-DEMO-001~020`、企业名一律以「示例」开头、人名一律不出现（只写「老板」「总经理」「行政总监」等角色描述）。
- 数据由 `tools/gen.py` 手写常量生成；无随机数、无时间戳、不联网、不调用任何真实模型。
- 复现：`python tools/gen.py && sha256sum -c SHA256SUMS.txt`（重跑必须全 OK）。
- 期望输出是**手写字面量**，不由被测实现生成，可作为独立金标比对。
- 测试模型端点（`tools/test_endpoint.py`）与替身（`pkg/standin.py`）只读提示词正文与该条线索输入，不打开期望输出表；20 条样例的原始请求与原始返回逐行在 `report/endpoint_win.log`。
- PII 扫描：`python tools/pii_scan.py` → `scanned=29 hits=0`（判据 hits=0；文件数随产物增减，不作契约）。
