# V2 正式实验数据离线复算与核验记录（成员 H → A、J）

- **核验人**：成员 H（宋博文）｜Issue `#64`
- **核验时间**：2026-12-26
- **数据版本**：GitHub Release `v2-field-data-1`（冻结代码提交 `a9fc5f668b706bdba6517bb057c4f8d41f342f56`）
- **本地运行环境**：Windows + Python 3.12.14（官方复算仅使用标准库；绘图使用 `matplotlib 3.11.2` + `pandas 3.0.1` + `numpy 2.3.5`）

---

## 一、压缩包完整性校验（SHA-256）

比对 `SHA256SUMS.txt` 与实际下载文件哈希，结果完全一致：

| 文件名 | 官方 SHA-256 | 本地实测 SHA-256 | 结论 |
|---|---|---|---|
| `PeerDAS-V2-complete.zip` | `fb39f561038bed9bde828a9e795641058be2cf5dea5f26d5d1e6d5de1ecc0ab2` | `fb39f561038bed9bde828a9e795641058be2cf5dea5f26d5d1e6d5de1ecc0ab2` | 通过 |
| `PeerDAS-V2-analysis.zip` | `b21b5ce829db2437e086c6d9d3a4ab4840feee777d6565d87ef33d6e7dbfac69` | `b21b5ce829db2437e086c6d9d3a4ab4840feee777d6565d87ef33d6e7dbfac69` | 通过 |

---

## 二、官方三条离线复算命令实测输出

在解压后的完整包根目录执行：

```powershell
python verify_files.py
python fabric/check.py runs/field-v2/report/evidence.json runs/field-v2/receipt.json
python runs/v2-analysis/recompute.py
```

实测返回码均为 `0`，关键输出摘录如下：

```text
=== 1. verify_files.py ===
Verified 463 files.
EXIT: 0

=== 2. fabric/check.py ===
Local report and receipt match 9b5b56164269d48d537d8da28f21f8d422a24a87559a49e254c601ebda98bd07 3a61a30d16c901300f438b377b7061ef98a60ea7ac4949e754856138a75dcbc6
EXIT: 0

=== 3. runs/v2-analysis/recompute.py ===
Evidence 3a61a30d16c901300f438b377b7061ef98a60ea7ac4949e754856138a75dcbc6
excluded [['logs/438ac5b92e224b95ac3173397f22d6e4.jsonl', 'invalid', 'FileNotFoundError'],
          ['logs/6b02f7173dee48cab364f23cdcf3533a.jsonl', 'invalid', 'FileNotFoundError']]
HTTP Counter({403: 16, 200: 8})
history observations 450
Valid columns [8, 8, 0, 8] initial decisions identical in all 15 pairs
All metrics checked. 18000 rounds 231951 requests
Recorded errors: Counter({'http_503': 14256, 'TimeoutError': 990})
EXIT: 0
```

---

## 三、关键元信息与异常批次追溯

- **实验参数锚点（`runs/field-v2/plan.json` & `report/coverage.json`）**：
  - `study`: `2`｜`kind`: `formal`｜`authority`: `fabric`｜`machines`: `4`
  - `commit`: `a9fc5f668b706bdba6517bb057c4f8d41f342f56`
  - `software`: `ab181351bc6e7dedfdd699007086e164665db90115468b3a4ff3fc682424564e`
  - `block_id`: `9b5b56164269d48d537d8da28f21f8d422a24a87559a49e254c601ebda98bd07`（1 Blob、`synthetic-v1`、`node_id=7594`、`deadline_ms=180`）
  - `model_id`: `507ba63d8efb23e79885f55727c45176c94e52723164ab1d9ceef17b8d57974f`
  - `bundle_id`: `8cb80679e3c5674f2cac27ec21dc5b9dd71a519f41fd1271fd1ebefaf333bd86`
  - `access_tx`: `9664405fbd83bbffb4bdac0bce9ba11b355b383de4611d043701898dfe4657d1`（历史查询耗时 49.39 ms）
  - `audit_tx`: `ddc4ab3746344b5cebfee22fec908facf4b316f3612e803c0d6d9f49f6395f61`（`same_receipt: true`）
- **异常与排除批次追溯（`runs/field-v2/index.jsonl` & `failures.txt`）**：
  - 索引总计 182 条，对应 182 份日志与 180 份健康快照；`missing=[]`，`unindexed=[]`，`included=180`。
  - 排除的 2 条无效记录（均因缺少健康快照触发 `FileNotFoundError`，标注 `status="invalid"`、`selected=false`）及其重跑替代关系：
    1. `iid / ledger / 303`：排除 `438ac5b92e224b95ac3173397f22d6e4` → 重跑纳入 `e8004e1d01954a51a3cc2f7dfa23c4eb`（`retry_of` 指向前者）
    2. `shock / 50 / 101`：排除 `6b02f7173dee48cab364f23cdcf3533a` → 重跑纳入 `046f18bae57844f292bb318cd0f7e3be`（`retry_of` 指向前者）
  - `failures.txt` 另记录 `markov shared 101 ValueError`、`iid ledger 303 ValueError`、`shock 50 101 ValueError` 三条运行异常提示，最终 180 个计划组合无缺失。

---

## 四、大纲数字与复算实测逐项比对（差异说明）

核对 `docs/final-report-outline.md`、`docs/defense-ppt-outline.md` 及成员 G（#63）交付物中的全部关键指标，**零数值冲突**，全部在四舍五入显示精度内完全一致：

| 核对项 | 大纲/目标口径 | 复算精确值 | 结论 |
|---|---|---|---|
| 纳入批次 / 轮数 / 请求数 | 180 批 / 18,000 轮 / 231,951 次 | 180 / 18,000 / 231,951 | 一致 |
| 主对照 `70` → `rank70` 取齐轮数与取齐率 | 1,095 → 1,203；73.00% → 80.20%（+7.20 pp） | 1,095 → 1,203；73.0000% → 80.2000%（+7.2000 pp） | 一致 |
| 主对照总补取数与降幅 | 6,996 → 5,347（−23.57%） | 6,996 → 5,347（−1,649 / 6,996 = −23.5706%） | 一致 |
| 主对照总请求数降幅 | −8.68% | 18,996 → 17,347（−1,649 / 18,996 = −8.6808%） | 一致 |
| 突变窗口异常节点首选数（`70` → `rank70`） | 400 → 40（−90%，共 1,200 次首选 / 150 轮） | 400 → 40（−90.0000%，150 轮 1,200 次） | 一致 |
| `joint` vs `mean` | +0.67 pp；6 胜 3 平 6 负 | +0.6667 pp（80.40% vs 79.73%）；6W / 3T / 6L | 一致 |
| `joint` vs `rank70` | 多成功 3 轮，多发 2,619 次请求 | 1,206 − 1,203 = +3 轮；19,966 − 17,347 = +2,619 次 | 一致 |
| 固定选源 `ml` vs `50` | 78% vs 79% | 78.00% vs 79.00%（−1.00 pp） | 一致 |
| 最高观测取齐率（`ledger`） | 82.13% | 1,232 / 1,500 = 82.1333% | 一致 |
| 冷启动前 10 轮（本地 / 普通 / 授权，n=150） | 74.00% / 77.33% / 76.67% | 111/150 (74.00%)、116/150 (77.33%)、115/150 (76.67%) | 一致 |
| 主对照 15 对胜平负与留一对范围 | 9 胜 4 平 2 负；+4.29 至 +7.93 pp | 9W / 4T / 2L；+4.2857 至 +7.9286 pp | 一致 |
| `markov/101` 贡献与自然网络结果 | 48 / 108 轮；`lan` 两组均 100% | `70` 30 轮 → `rank70` 78 轮（+48 轮）；`lan` 均 300/300 (100.00%) | 一致 |
| `P95` 口径注意项（提请 J/C 注意） | `strategies.csv` 与原始 `groups.csv` 区别 | `strategies.csv` 对合并后全部轮次求截断 P95，`groups.csv` 对单批 P95 取均值；报告第 6–7 章统一注明口径，不混用 | 已注明 |
