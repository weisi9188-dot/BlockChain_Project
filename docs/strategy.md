# 等待策略与延时参数（G，#38）

**状态：参数冻结版 v1。** 本文件记录 `peerdas/strategy.py` 当前实现的等待规则、慢响应定义、延时公式与请求上限。冻结后，正式实验结束前不再根据结果修改这些参数。计划注入延时 `delay_ms` 只是计划值，不是实测耗时；实测耗时另列（见第 3 节）。

冻结记录：分支 `member-g-strategy`；提交号与日期以 Issue #38 的交接评论为准。

## 1. 等待策略 `wait_ms(strategy, history)`

| strategy | 规则 | 冷启动 |
|---|---|---|
| `"50"` / `"70"` / `"100"` | 固定返回 `int(strategy)`，完全忽略历史 | 同左 |
| `"adaptive"` | 取 `history[-20:]`（已结束的最近最多 20 轮 `slow_fraction`）；均值**严格大于 0.10** 返回 50 ms，否则返回 100 ms | 历史为空，或窗口不足 20 轮时按已有的全部历史求均值；空历史返回 100 ms |

- 等于 0.10 时仍等 100 ms（实现是 `> .10`，不是 `>=`）。例如 20 轮中 2 轮为 1.0、18 轮为 0.0，均值恰好 0.10，返回 100 ms；把其中一个 0 换成 0.125，均值 0.10625，返回 50 ms。
- 历史窗口只包含**已经结束**的轮次。`sampler.run` 每轮先调用 `wait_ms(strategy, history)` 决定本轮等待值，轮次结束后才把本轮的 `slow_fraction` 追加到 `history`；所以本轮结果不进入本轮决策。一个 run 新建一份空历史，不继承上一批或上一策略的历史。
- 等待函数只接收 `strategy` 和已完成轮次的 `slow_fraction` 历史，不读取 `scenario`、`seed`、未来轮次或未来事件；固定策略完全忽略历史。自适应策略只影响等待时机，不改变 `delay_ms` 的计划注入值。

## 2. 参数摘要

| 参数 | 值 | 说明 |
|---|---|---|
| 自适应历史窗口 | 最近最多 20 个已完成轮次 | 超出部分不参与均值 |
| 自适应切换阈值 | 均值严格大于 0.10 | 等于 0.10 不切换 |
| 自适应等待值 | 50 ms / 100 ms | 超过阈值等 50 ms，否则等 100 ms |
| 固定策略等待值 | 50 / 70 / 100 ms | 分别对应 `"50"`、`"70"`、`"100"` |
| 慢响应阈值 | 100 ms | 见第 3 节 |
| 截止时间 `deadline_ms` | 180 ms（正式设置） | 决定“按时取齐”，与 100 ms 慢响应阈值不同 |
| 每列请求上限 | 2 次（首选 + 备用） | 首选未完成或未通过且未过截止时间才补发 |
| 每轮请求上限 | 16 次 | 8 个目标列 × 2 次 |
| 目标列数 | 8 | `topology.targets(node_id=7594)` |
| 正式批次 | 100 轮/批，共 36 批 3600 轮 | `stable/jitter/mixed` × 4 策略 × 种子 101/202/303 |

## 3. 慢响应定义、阈值与实测/注入分列

`slow_fraction` 只统计**首选请求**（`events` 中 `backup == false`，即 `not ev["backup"]`）：

```text
slow_fraction = (首选事件中 verified 为假，或 end_ms > 100 的事件数) / len(targets)
```

- `verified` 与是否按时到达分开判断：完成时刻 `end_ms > 100` 或未通过校验都算慢响应；未发出的备用请求不进入 `slow_fraction`。
- 正式设置 8 个目标列，因此分母为 8；备用请求（`backup == true`）不进入 `slow_fraction`，但迟到、重复、校验失败的响应仍按接口计入 `requests` 和响应字节成本。
- **实测字段**：轮级 `elapsed_ms`、事件级 `start_ms` / `end_ms`、`requests`、`response_bytes`。
- **计划注入字段**：事件级 `delay_ms`（以及由此确定的等待值 `wait_ms`）。`delay_ms` 不是实测耗时，二者分列，不能把计划值当实测结果。
- `deadline_ms`（正式 180 ms）决定“按时取齐”的边界：轮次成功要求每个目标列都有 `verified` 且 `end_ms <= deadline_ms` 的首次有效响应；这与 100 ms 的慢响应阈值不同。

## 4. 延时注入 `delay_ms(seed, scenario, slot, col, backup)`

| 条件 | 计划延时 |
|---|---|
| `scenario == "lan"` | 0 |
| `backup == true`（非 lan） | `Random(f"{seed}/{slot}/{col}/{int(backup)}")` 后 `randint(40, 145)` |
| `backup == false`，噪声轮 | 先抽一次随机数，小于 0.20 时 `randint(220, 320)`，否则 `randint(20, 70)` |
| `backup == false`，非噪声轮 | 先抽一次随机数，小于 0.01 时 `randint(220, 320)`，否则 `randint(20, 70)` |

- 非 lan 的噪声轮条件：`scenario == "jitter"`，或 `scenario == "mixed" and (slot // 50) % 2 == 1`。因此 `mixed` 每 50 轮切换：slot 0–49 走非噪声分支，slot 50–99 走噪声分支。
- 随机数种子只包含 `seed/slot/col/backup`，不包含 `scenario` 和 `strategy`；同一 `(seed, slot, col, backup)` 的随机流在各场景间一致，只有噪声分支判断随场景变化；备用延时在所有非 lan 场景相同。
- 同一输入（场景、种子、轮号 `slot`、列号、主备身份）重复调用结果一致，与并发顺序无关。`delay_ms` 的函数签名不接收 `strategy`，因此四种等待策略对相同输入的计划延时完全相同；策略只影响等待决策与是否补发请求。

## 5. 请求上限与正式设置

- **请求上限**：每轮先对 8 个目标列发首选请求；等待后，首选未完成或未通过且未过 `deadline_ms` 时，才用同列第二来源补发一次。每列最多 2 次请求，每轮最多 16 次。未发出的备用请求在核对表中只按 `delay_ms` 公式列**计划值**，不写成实测。
- **正式设置**：1 Blob；节点 `node_id = 7594`；目标列 `[48, 113, 0, 18, 45, 102, 89, 82]`；`deadline_ms = 180`；每批 100 轮；`stable/jitter/mixed` × `50/70/100/adaptive` × 种子 `101/202/303`，共 36 批 3600 轮。完整批次索引由 F 的 #34–35 维护，本文件不代替索引。

## 6. G2 固定种子表与四策略计划值核对（#37、#38）

固定条件：`scenario = mixed`、`seed = 101`、`column = 82`；重复生成两次结果一致，对应仓库根目录 `delays.csv`（表头 `scenario,seed,slot,column,backup,delay_ms`，`backup` 使用 `true/false`）。

| scenario | seed | slot | column | backup | delay_ms |
|---|---|---|---|---|---|
| mixed | 101 | 49 | 82 | false | 62 |
| mixed | 101 | 49 | 82 | true | 71 |
| mixed | 101 | 50 | 82 | false | 43 |
| mixed | 101 | 50 | 82 | true | 66 |

四策略对同一输入的计划延时核对：

| strategy | slot 49 首选 | slot 49 备用 | slot 50 首选 | slot 50 备用 |
|---|---|---|---|---|
| `50` | 62 | 71 | 43 | 66 |
| `70` | 62 | 71 | 43 | 66 |
| `100` | 62 | 71 | 43 | 66 |
| `adaptive` | 62 | 71 | 43 | 66 |

生成命令：

```powershell
py -3 -m experiments.delays --g2 --out delays.csv
py -3 -m experiments.delays --formal --out delays.csv
```

其中 `--formal` 生成正式全表：`stable/jitter/mixed` × 种子 `101/202/303` × slot `0–99` × 8 个目标列 × 主备，共 14400 行数据（另加 1 行表头）。`delays.csv` 按前五列匹配计划值。

## 7. F #34 四策略试跑核对记录（#38）

核对对象：F #34 的四策略短试跑 JSONL 日志（需包含每行 `run_id`、`strategy`、`scenario`、`seed`、`slot`、`events[]`；每个事件含 `column`、`backup`、`delay_ms`、`start_ms`、`end_ms`、`verified` 等）。

核对方法：

```powershell
# 日志可以是单个 .jsonl 文件，也可以是把日志放在里面的目录
py -3 -m experiments.delays --audit <F 的日志目录或 .jsonl 文件>
```

命令会按 `events[]` 逐项比较 `delay_ms` 与公式值，统计策略覆盖、四策略同输入一致性、未发出的备用请求（仅 `planned-only` 计划值）和事件 `delay_ms` 不一致数；`result=OK` 表示快照核对通过。核对记录如下（执行后填写，不要预填实测结果）：

- 日志来源 / 提交号：待核对（缺 F #34 四策略试跑日志）
- 核对日期：待核对
- 核对摘要：待核对（收到日志后粘贴 `--audit` 输出的 `files=...` 到 `result=...` 各字段）
- 结论：待核对

若 F 的日志暂时未到：先完成第 1–5 节的参数说明与 `experiments/delays.py` 本地核对；缺少 `events[].delay_ms` 等字段或日志时，保留本节“待核对”，向 F 列出所需字段，不把未核对写成通过。

## 8. 冻结声明与 #39 边界

- 本版冻结参数包括：等待策略与冷启动、20 轮历史窗口、0.10 阈值、100 ms 慢响应阈值、`delay_ms` 公式、每列/每轮请求上限、正式设置。正式实验结束前不根据结果修改这些参数；任何修改都要记录新版本和影响范围。
- 交付给 A（#14 冻结代码版本与参数）和 F（#35 正式采样数据索引）：以 Issue #38 评论中的提交号、本文件和 `delays.csv` 为准。
- #39（G4）只在相同计划延时下分别试跑 10 轮与 20 轮窗口，另存独立日志与 `windows.csv`，不修改 `wait_ms` 的默认 20 轮窗口和本文件冻结参数。离线决策模拟若缺少响应观测，不能据此推断取齐率与请求成本。