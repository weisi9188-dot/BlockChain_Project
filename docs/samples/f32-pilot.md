# F1 · #32 五轮采样小样

本文件和同目录 JSONL 供 H（#40）、I（#45）对接，并给 A 一份仓库内路径。这是本机回环 `demo` 试跑，非正式四机实测，也不进入正式统计。

- 小样：[`f32-pilot-mixed-adaptive-101.jsonl`](f32-pilot-mixed-adaptive-101.jsonl)
- `run_id`：`b478c0680d314a63aacd67be661f7d40`
- 生成命令：

```powershell
python -m peerdas demo --scenario mixed --strategy adaptive --rounds 5 --seed 101 --out runs/pilot
python -m peerdas summary docs/samples/f32-pilot-mixed-adaptive-101.jsonl
```

## 核对结果

- 5 行，`run_id` 相同，`slot` 为 0–4。
- 每行 `targets` 为 8 个不同列且含 82：`[48, 113, 0, 18, 45, 102, 89, 82]`。
- 各轮 `requests` 等于 `events` 条数。第 0–2、4 轮为 8，第 3 轮为 9。
- `summary` 读回 5 轮，`success_rate` 为 0.8。第 3 轮缺列 48：主备请求均校验通过，但 `end_ms` 超过 180 ms，该轮计入失败。
- 小样不含 HTTP 地址、IPv4、密钥或本地配置。

## 字段说明

时间单位为毫秒，字节单位为 B。请 H 在 #40 确认。

| 字段 | 说明 |
|---|---|
| `run_id`, `slot` | 同一文件内 `run_id` 不变；轮次主键为 `(run_id, slot)`，`slot` 从 0 开始 |
| `targets`, `missing` | 前者保持生成顺序；后者为未按时通过的目标列，升序 |
| `success`, `valid_count` | 无缺失才成功；有效数等于目标数减去缺失数 |
| `elapsed_ms` | 成功取最后一个目标首次有效到达时刻，失败取截止值 |
| `requests`, `response_bytes`, `events` | 分别等于事件条数、事件 `bytes` 之和、全部请求明细 |
| `events[].column`, `peer`, `backup` | 列号、保管节点名、是否备用请求 |
| `events[].delay_ms` | 计划注入延时，不是实测耗时 |
| `events[].start_ms`, `end_ms` | 相对本轮起点的发起和结束时刻 |
| `events[].bytes` | 收到的列响应体字节；含迟到、重复和校验失败载荷 |
| `events[].verified`, `error` | 校验是否通过；通过时 `error` 为空串 |

`verified=true` 只说明校验通过。计入本轮有效列还要求 `end_ms <= deadline_ms`。回放按 `end_ms` 排序，对每列取按时且校验通过的最早一次。
