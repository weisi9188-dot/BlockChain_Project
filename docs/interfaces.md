# PeerDAS 模块接口与实验数据约定

## 新版智能选源接口

以 [实验操作单](study.md) 的 V2 计划为准。下文 36 批与早期五策略版只用于复现旧实验。旧入口没有受控授权，不能接收新版样本。

| 生产端 → 消费端 | 最小输入、产物与失败行为 |
|---|---|
| A → Fabric | `study prepare` 读取 1 Blob 三节点快照，以管理员身份采集 15 组各 10 轮历史。calibration.json 含组织、区块、读取凭据摘要、记录与校验值。记录为 [负轮号, 请求耗时毫秒, 校验通过]，缺节点、错轮号或未来记录拒收。 |
| Fabric → A → 保管服务 | `share.py` 导出两组织一致的历史与四个策略版本。`PUT /policy` 仅接受实验发布者导入，绑定区块、读取凭据摘要、历史摘要、组织、版本、提供方和交易号。旧版本拒绝。GET /policy 仅返回运行版本和策略指纹。 |
| A → F | ready.json 含普通历史、链上导出、策略、24 条 HTTP 探测和 4 轮授权轨迹。受控 GET 只允许发布者或已获授权的读取者访问对应服务，拒绝返回 403，非保管列 404，实验注入失败 503。 |
| F → H、I、J | V2 每轮增加 study=2、plan_id、routes、scores。routes 的键为列号字符串，值为授权候选的有序列表。backup 表示请求次序。scores 为各节点预测的按时有效响应概率，risk 为整轮出现慢主请求的概率。重放检查计划、文件、历史、决策和请求来源。损坏或残缺批次不得入选。 |
| H → A、J | study report 按计划自动区分试跑与正式，生成 9 个报表文件的摘要、离线回放与缺失清单。coverage.json 绑定原始日志摘要、模型、授权、代码及历史来源。 |

回归命令为 `python -m unittest tests.test_study -v`。真实合约复测按操作单执行。KZG 与纠删码仅作理论介绍。

[开发规范](../AGENTS.md) · [启动命令](../README.md) · [成员分工](team.md)

**现有** 表示已核对基线 `27082f3` 的实现。**待实现** 表示负责人与调用方应共同遵循的交付格式，不能据此声称功能已完成。示例只用于对接，不能作为实验结果。以下编号为 GitHub 子 Issue。

| 交接 | 对照章节 | 开始联调所需的最小样例 |
|---|---|---|
| B、C、D → E、F | [区块和列](#block)、[HTTP](#http) | 一份清单、一列正确数据、一列错误数据 |
| A、E → F、I | [检查与快照](#health) | 相同区块的三份状态、一份 P1 停机快照 |
| G → F → H、I | [采样与策略](#sampling)、[逐轮日志](#rounds) | 固定延时表、5 轮 JSONL |
| F → H、J | [批次索引](#batch) | 一批完整数据和一批中断数据，各有索引 |
| B、C、G、H → J | [表格与统计](#reports) | 每表一份带表头样例、复算命令 |

**通用规则**　文本用 UTF-8，JSON 键区分大小写，JSONL 每个非空行一个完整对象。CSV 首行为字段名，逗号分隔。字段名用下划线，时间用毫秒，字节数用 B，比例用 0–1。未测数值在允许缺值的 JSON 字段中用 `null`，在 CSV 中用 `NA`，真实的零保留 `0`。必填字段遗漏、类型错误、未知版本要指出文件、行号和字段。可忽略不认识的附加字段。修改必填项、单位或语义前先更新样例和读写两侧测试。

<a name="block"></a>
## 1. 区块和列

**现有** · [拓扑](../peerdas/topology.py) · [编码](../peerdas/coding.py) · [发布](../peerdas/publisher.py) · [校验](../peerdas/verify.py)

| Python 调用 | 返回与约束 |
|---|---|
| `topology.holders(column)` | 列号整数 0–127，返回有序元组 (主份, 备份)。主份编号为列号模 3，备份为下一编号模 3。列 82 对应 P1、P2。越界报 `ValueError`。 |
| `topology.targets(node_id=7594, count=8)` | 有序、不重复的整数列表。默认 `[48,113,0,18,45,102,89,82]`。补取只切来源，目标不变。 |
| `coding.encode(blobs, seed)` | 1–6 个 Blob，返回按列号排列的 128 个 `bytes`。当前 `synthetic-v1` 每列长度为 `2048 * blobs`，没有恢复能力。 |
| `publisher.make_block(blobs=1, seed=7594)` | 返回 `(manifest, data)`，`data[i]` 为第 i 列。`publisher.publish(peers, blobs=1, seed=7594)` 分发后返回清单，回执不符中止。 |
| `verify.valid_column(manifest, column, payload)` | 在结构正确且可信的清单下，依次检查列号、长度和摘要，返回布尔值。调用方先验证清单和区块标识。 |
| `coding.recover(columns)` | 参数为 `dict[int, bytes]`。当前直接抛 `NotImplementedError`。 |

清单是 JSON 对象，`codec` 为模式字符串，`blobs` 为整数，`digests` 为按列号排列的 128 个摘要字符串，`block_id` 为清单摘要。现有摘要为 64 位小写十六进制字符串。使用 `verify.digest(i, payload)` 绑定列号，`verify.block_id(manifest)` 排除自身字段后计算。不同实现不要自行改变序列化方式。清单自洽不证明来源可信。现有校验不含 KZG。

**待实现** · C #20–23、D #24–27。保留旧调用形式和默认模拟演示。真实模式使用独立 `codec` 名称，B 从该模式取得真实原文字节作为全量基准。C 先给 B、D 同一组原文、列、模式说明和预期错误。传入恢复函数前按编号去重并排除无效列，冲突副本不得重复计数。真实模式不足 64 个不同有效列时抛 `ValueError`。达到门槛后仅靠分片恢复 `bytes`，原文和生成种子只供外部测试。63 列加一个重复仍不足，64 个乱序有效列按原文字节逐一比对。未接通库时保留 `NotImplementedError`，标明门槛模拟。

<a name="http"></a>
## 2. HTTP

**现有** · [服务与请求](../peerdas/network.py) · [配置模板](../config.example.json)

`topology.load_peers(filename)` 返回键恰为 `P0`、`P1`、`P2` 的字典。值为三个不同的 `http://host:port`，不带路径或结尾斜杠。`network.request(url, data=None, timeout=2, delay=0)` 返回原始字节。`timeout` 的单位是**秒**，`delay` 的单位是毫秒。传入 data 时发 PUT。非 200 响应抛 `HTTPError`，连接失败按 `OSError` 处理。

| 请求 | 成功响应 | 异常与处理 |
|---|---|---|
| `PUT /block` | JSON 请求含 `manifest` 和 `columns`。后者将十进制列号字符串映射到 Base64，恰好包含本服务的全部分配列。回执为 `peer`、`block_id`、`count`。 | `X-Lab-Key` 不匹配为 403，非法发布包为 400。失败时停止当次正式实验，核对配置后重新向三台发布。 |
| `GET /health` | JSON 含 `peer`、`count`、`block_id`。尚未发布时为 0 和 `null`。 | 连接失败与在线但未发布分别记录。 |
| `GET /manifest` | 当前清单 JSON。 | 尚未发布为 503。 |
| `GET /column/{block_id}/{index}` | 二进制列，`X-Lab-Delay` 附加延时限制在 0–350 ms。 | 未发布为 503，旧区块或未持有的列为 404，参数解析失败为 400。 |

服务重启后内存内容清空。M1 重新发布，M4 复查健康状态。写入密钥只由发布端和保管服务使用，不能放入采样日志。

<a name="health"></a>
## 3. 正式检查与快照

**现有** · `python -m peerdas health --config config.local.json` 逐个打印服务对象或不可达提示。`sampler.run` 读取首个可达清单。正式采样使用 `sample --formal`，由 CLI 在调用 `run` 前执行检查。直接调用 `run` 时须在正式批处理入口显式检查。

**已实现 · A #13**　[命令入口](../peerdas/__main__.py) 提供可导入的 `check_ready(peers) -> dict`，接收地址字典。成功返回下例中的 `peers` 对象，以节点名为键，不包含地址。检查三者均可达、回报身份与键一致、`block_id` 非空且相同、列数按 P0/P1/P2 为 85/86/85。失败抛 `ValueError`，指出节点和原因，不打印密钥或实际地址。原 `health`、故障演练和单机 demo 不变。

F 的单批调用示例如下。传入 `logs/` 下的日志路径，`save_health` 核对每行区块与运行编号后在同级的 `health/` 写入 `all_up` 快照。检查失败须停止当前批次，不能以旧快照代替。此命令本身不证明四台物理机到齐。

```python
from peerdas.__main__ import check_ready, save_health
from peerdas.sampler import run
from peerdas.topology import load_peers

peers = load_peers("config.local.json")
states = check_ready(peers)
log = run(peers, out="runs/formal/logs", scenario="mixed", strategy="adaptive",
          seed=101, node_id=7594, rounds=100, deadline=180)
health_file = save_health(log, states)
```

**待联调 · E #29–31、F #34、I #46–47**　故障阶段单独采集，不调用要求全部在线的正式入口。

E 记录采样前状态，F 从该批 JSONL 的第一条记录取完整 `run_id`，合成对应的 `health/<run_id>.json`。下例为格式示意，区块标识仅为占位值。

```json
{
  "schema_version": 1,
  "run_id": "1234567890ab4def8123456789abcdef",
  "stage": "p1_down",
  "peers": {
    "P0": {"online": true, "count": 85, "block_id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},
    "P1": {"online": false, "count": null, "block_id": null},
    "P2": {"online": true, "count": 85, "block_id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}
  }
}
```

`stage` 取 `all_up`、`p1_down`、`p1_p2_down`、`restored`。离线时列数未知，不记作零。E 记录每个阶段，F 各启动一次采样，每阶段独立编号。I 按 `run_id` 匹配快照，核对在线服务的区块、列数和分配规则。快照缺失、冲突或未确认分配时显示“覆盖未知”。信息齐全时枚举 0–127，对至少一个保管方在线的列计一次。禁止把节点列数相加或从 8 个目标列反推覆盖。

| 阶段 | 在线服务 | 按分配规则预期覆盖 | 节点 7594 在 1200 ms 下的演练预期 |
|---|---|---|---|
| `all_up` | P0、P1、P2 | 128 | 8/8 |
| `p1_down` | P0、P2 | 128 | 8/8，82 从 P2 取回 |
| `p1_p2_down` | P0 | 85 | 7/8，缺 82 |
| `restored` | P0、P1、P2，已重新发布 | 128 | 8/8 |

<a name="sampling"></a>
## 4. 采样与策略

**可选 AI 扩展** · M4 在 `run(..., strategy="ml", model=RiskModel(path))` 或 CLI `--strategy ml --model FILE` 中使用冻结树。未配对或复用训练、验证种子时拒绝。首轮等 100 ms，后续只读已结束轮次。各策略均记录 `decision_ms`，ML 增加 `model_id`（模型文件 SHA-256）、`risk`（首轮 null）、`risk_threshold`、`inference_ms`。原四种策略和默认值保留。F 采集，H、J 用同目录模型复算，I 查看回放。见[操作单](ai-four-machines.md)和[回归测试](../tests/test_ai_batch.py)。

**现有** · [采样](../peerdas/sampler.py) · [策略](../peerdas/strategy.py)

```python
from peerdas.sampler import run
from peerdas.strategy import delay_ms, wait_ms

# peers 为已发布区块的服务地址字典，返回值为 pathlib.Path
path = run(peers, out="runs", strategy="adaptive", scenario="lan",
           rounds=1, deadline=180, node_id=7594, seed=101)
```

- `strategy` 是字符串 `"50"`、`"70"`、`"100"`、`"adaptive"`。`scenario` 为 `lan/stable/jitter/mixed` 之一。`rounds >= 1`，整数截止时间 101–2500 ms。`seed` 控制延时，发布时的 `--block-seed` 控制数据，二者独立。
- `wait_ms(strategy, history)` 只看已完成轮次的 `slow_fraction`。冷启动等 100 ms，最近最多 20 轮的均值严格大于 0.10 时等 50 ms，等于 0.10 时仍等 100 ms。固定策略忽略历史。一个 run 新建一份历史。
- `delay_ms(seed, scenario, slot, col, backup)` 返回计划注入的整数毫秒。对同一输入重复调用结果一致，策略不能改变输入。`lan` 为 0，`mixed` 每 50 轮切换。不得把注入值当作实测耗时。
- 补取使用同一列的第二来源，每列最多两次请求。首选全部结束时可以提前补取失败列。截止前通过校验的首次有效响应才能贡献一列，迟到与重复响应仍计成本。

<a name="rounds"></a>
## 5. 逐轮日志

**现有** · F #32 → H #40、I #45、J #49。运行以下命令生成真实的本机对接样例。第二条命令选取本次生成的文件，第三条复算。

```powershell
python -m peerdas demo --scenario mixed --strategy adaptive --rounds 5 --seed 101 --out runs/pilot
$log = Get-ChildItem runs/pilot -Filter 'mixed-adaptive-101-*.jsonl' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
python -m peerdas summary $log.FullName
```

一个文件只对应一个运行。首行到末行 `run_id` 相同，取完整 32 位十六进制字符串，文件名中的 8 位前缀仅供阅读。每一行的主键为 `(run_id, slot)`。以下字段均必填。

| 顶层字段 | 类型和解释 |
|---|---|
| `run_id`, `block_id`, `codec`, `strategy`, `scenario` | 字符串，同批不变 |
| `rounds_planned`, `blobs`, `node_id`, `seed`, `deadline_ms` | 整数，同批不变 |
| `slot`, `wait_ms` | 整数，轮号从 0 开始，等待值为该轮策略选择 |
| `targets`, `missing` | 不重复整数数组，前者保持生成顺序，后者为未按时通过的目标列，升序 |
| `valid_count`, `success` | 整数与布尔值。有效数等于目标数减去缺失数，无缺失才成功 |
| `elapsed_ms`, `slow_fraction` | 数值。成功取最后一个目标首次有效到达时刻，失败取截止值。首选未通过或完成时刻大于 100 ms 的比例为慢响应比例 |
| `requests`, `response_bytes`, `events` | 整数、整数、对象数组。分别等于事件数量、事件 bytes 之和、全部请求明细 |

下例仅展示一个 `events` 元素，时间为相对本轮起点的毫秒数。

```json
{"column":82,"peer":"P2","backup":true,"delay_ms":0,"start_ms":51.2,"end_ms":56.8,"bytes":2048,"verified":true,"error":""}
```

`column`、`delay_ms`、`bytes` 为整数，`peer` 为节点名，`backup` 和 `verified` 为布尔值，`start_ms` 和 `end_ms` 为数值。`error` 为空串表示验证通过，其他值包括 `invalid`、`http_404` 或异常类名。`verified` 与按时到达分别判断。事件数组按发起分组，回放按时间排序。对每列取 `verified` 为真且 `end_ms <= deadline_ms` 的最早一次。字节只累计收到的列响应体，含迟到、重复和校验失败的列载荷，排除清单、HTTP 头与错误页。

<a name="batch"></a>
## 6. 批次索引与断点续跑

**集成版** · F #34–35 运行 [batch](../experiments/batch.py)，H #42 用 [aggregate](../experiments/aggregate.py) 读取，J #50–51 独立复核。每个目录的 `plan.json` 固定配置，`index.jsonl` 每次运行一行，`logs/` 放逐轮文件，`health/` 放对应快照。可选 `--model FILE` 增加第五种策略和 9 批，合计 45 批。索引增加 `model_id`，基线为 null，ML 必须与包内 `model.json` 的摘要一致。相对路径从索引所在目录解析，使用斜杠，拒绝绝对路径和跳出目录的引用。现有 `demo` 或普通 `sample` 只生成日志，`sample --formal` 另存快照。三者都不自动生成索引。

下面为与第 3 节快照配套的**故障样例**。版本和标识符为占位值。这行不能纳入正式统计。

```json
{"schema_version":1,"run_id":"1234567890ab4def8123456789abcdef","file":"logs/lan-50-101-12345678.jsonl","health_file":"health/1234567890ab4def8123456789abcdef.json","kind":"failure","machines":4,"commit":"0000000000000000000000000000000000000000","scenario":"lan","strategy":"50","seed":101,"node_id":7594,"blobs":1,"block_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","codec":"synthetic-v1","deadline_ms":1200,"rounds_planned":1,"rounds_written":1,"status":"complete","selected":false,"retry_of":null,"note":"示例，P1 停机"}
```

| 必填字段 | 约定 |
|---|---|
| `schema_version`, `kind`, `machines`, `commit` | 版本整数 1，类别字符串 `pilot/formal/failure/ablation`，实际物理机数，实验提交的完整 SHA 字符串 |
| `run_id`, `file`, `health_file` | 完整编号和两个相对路径。尚无快照时 `health_file` 可为 `null`，不能据此通过正式验收 |
| `scenario`, `strategy`, `seed`, `node_id`, `blobs`, `block_id`, `codec`, `deadline_ms`, `rounds_planned` | 类型和值与逐轮日志完全一致 |
| `rounds_written`, `status`, `selected` | 成功解析的轮数整数，状态 `complete/partial/invalid`，是否选入正式统计的布尔值。采样失败的一轮仍是完整记录 |
| `retry_of`, `note` | 首跑为 `null`，重跑指向被替代批次的原始 run_id（含残缺批次）。说明为字符串，可为空，异常须写原因 |

**写入与重启**

1. F 先用 A 的检查函数核对正式部署，再运行一批。独立保存每次尝试的日志。遇到中断，从已经写出的记录恢复 run_id，残缺行另记原因。若首行尚未写出，将失败写入运行备注，不能伪造 run_id 或补行。
2. 顺序检查 `slot == 0..rounds_planned-1`、字段一致性、目标及事件数，核对区块与健康快照。已完成的批次可包含超时轮。少轮记 `partial`，重复轮、混入其他编号、字段冲突记 `invalid`。两者均不可选中。
3. 索引按 run_id 一行，更新时先写临时文件再替换。续跑时扫描日志并与索引核对，跳过已验证的完整组合。残缺批次从第 0 轮重新冷启动，换新编号、保留旧文件。禁止拼接两次运行或按成功率挑选。
4. H 独立复查。只聚合 `kind=formal`、`machines=4`、`status=complete` 且 `selected=true` 的有效记录。固定版本、区块、编码、目标和截止时间后，组合键为 `(scenario, strategy, seed)`。同一编号重复入索引、同一组合多次选中、索引与日志不符均报错。列出未选、缺失及残缺项，不得默默丢弃。

**正式设置**　固定 1 Blob、节点 7594、8 个目标列、180 ms 截止、每轮最多 16 次请求，每批 100 轮。`stable/jitter/mixed` × `"50"/"70"/"100"/"adaptive"` × `101/202/303`，共 36 批 3600 轮。每组轮换策略顺序。窗口不足优先保留 mixed 的 12 批，报告实际覆盖量。试跑、故障和窗口消融各用独立目录和各自的 `index.jsonl`，不写入正式目录的索引。

<a name="reports"></a>
## 7. 表格与统计

下列文件名指交付包内的相对文件名。表头顺序用于写出，读取按字段名。除特别标明外均为**待实现**。每次交接附生成命令、提交号、来源模式和未测项说明。

### B → H · 载荷对照 #18–19

```csv
blobs,mode,trial,payload_bytes,proof_bytes,duplicate_bytes,response_bytes
```

`payload.csv` 每个 `(blobs, mode, trial)` 一行。`blobs` 为 1、3、6，`mode` 为 `full` 或 `sample8`，`trial` 为 1–20，共 120 行。原始数据全量对照独立运行，采样端不得从该路径补列。`payload_bytes` 为去重的有效纯载荷，`proof_bytes` 为实际测得的校验材料，`duplicate_bytes` 为同目标额外收到的重复载荷，`response_bytes` 为本次数据响应体实收字节总数。分项可能包含于总量，不要再次求和。校验材料未单独采集时填 `NA`。采样模式的响应体沿用第 5 节定义。1 Blob 全量 131072 B、8 列纯载荷 16384 B 仅作理论核对，模拟基准和实测流量分别标明。

### C → B、J · 恢复边界 #23

```csv
codec,seed,trial,distinct_columns,mode,recovered,bytes_equal,elapsed_ms,reason
```

`recovery.csv` 中 `mode` 为 `decode` 或 `threshold_only`，63 和 64 个不同有效列各抽 10 组。`seed` 为抽样种子，附列号或可复跑的取样命令。`recovered`、`bytes_equal` 用 `true/false/NA`。未产生解码结果时比对值为 `NA`，只测门槛时恢复、比对和解码耗时均为 `NA`。`reason` 记录失败或未测原因。

### G → E、F、H · 延时与消融 #37–39

```csv
scenario,seed,slot,column,backup,delay_ms
```

`delays.csv` 使用 `true/false` 表示主备中的备用标志。按前五列匹配计划值。`windows.csv` 另存 10 轮和 20 轮窗口对照，基于同样的计划延时独立运行。记录 `window,scenario,seed,run_id,rounds,switches,success_rate,requests_per_round`。离线决策模拟若缺少响应观测，不能据此推断取齐率与请求成本。

### H → I、J · 概率、批次与复算 #40–43

**现有** · `python -m experiments.probability --trials 100000 --seed 7594` 输出 `available,samples,theory,observed`，4 种可取列数乘 2 种目标数。理论值为 `C(available,samples) / C(128,samples)`。零次命中不等于理论概率为零。

**现有** · `analysis.summarize(path)` 返回 `file, rounds, success_rate, requests_per_round, p95_capped_ms, bytes_per_round, last_missing`。`last_missing` 只指最后一轮。单文件函数检查轮号、编号与计划轮数，不能代替多文件复核。

**集成版** · H 为每个入选的运行输出一行 `summary.csv`。试跑明确加 `--pilot`，与正式汇总使用不同目录。缺组合写入 `coverage.json`，不补零。

```csv
run_id,scenario,strategy,seed,rounds,success_rate,requests_per_round,p95_capped_ms,bytes_per_round
```

- `success_rate` 为成功轮数除以全部轮数，含超时。请求数和响应字节数分别按全部轮次取均值。P95 将 `elapsed_ms` 升序排列，取第 `ceil(0.95 * rounds)` 个值，从 1 开始计数。失败已按截止值截断。
- 保留每个种子的明细。每个场景与策略按种子等权报告均值、样本标准差及有效种子数，只有一次观测时标准差填 `NA`。用原始值计算，最后按展示需要舍入。
- 输出载荷、理论与观测概率、策略取齐率与平均请求数三张图及源表。J 从一份完整日志独立统计轮数、成功数和请求总数，再对照 `summary.csv`。缺测单列说明，不补零。
