# A 组四机联调记录

[父任务 #2](https://github.com/weisi9188-dot/BlockChain_Project/issues/2) · [部署步骤](../README.md#四机部署) · [健康快照](interfaces.md#health) · [批次索引](interfaces.md#batch)

**当前状态**　已完成单机基线和正式采样前检查。四台机器尚未共同报到，实验版本待冻结。这里的单机结果不得并入正式统计。验收人是 J。

## 1. 机器与联调窗口 · [#12](https://github.com/weisi9188-dot/BlockChain_Project/issues/12)

| 机器 | 操作员及开发分支 | 启动与操作 | 交接 |
|---|---|---|---|
| M1 | A · `codex/member-a-integration` | P0，8900，负责发布。发布后保留 P0 | 85 列，给全组候选提交号和版本表 |
| M2 | E · `codex/member-e-network` | P1，8901，记录状态，按阶段停启 | 86 列，交 A、F、I 脱敏状态与阶段 |
| M3 | B · `codex/member-b-payload` | P2，8902，按 E 的通知停启 | 85 列，交 A 区块清单和发布回执 |
| M4 | F · `codex/member-f-sampler` | 只取列和计时，不持有发布密钥 | 交 A、H、I 带完整运行编号的 5 轮 JSONL |

分支名表示开发归属。联调时四机切到同一份通过测试的集成提交，不能各跑各的开发分支。第 1 天若缺 M3，可在 M1 临时运行 P2 做连通测试，按实际台数登记。

下表按北京时间提议，B、E、F 尚未确认。第 1 天由组内确定起始日期。

| 时间 | 分段安排 | 离场前核对 |
|---|---|---|
| 第 2 天 19:00–20:00 | 15 分钟部署，15 分钟发布与核对，20 分钟停 P1 补取，10 分钟恢复 | 同区块、85/86/85，20 轮日志，82 列由 P2 补取 |
| 第 3 天 19:00–20:00 | 10 分钟核对环境，30 分钟四策略试跑，20 分钟记录异常和版本 | C 的编码说明、G 的参数、E 的状态、F 的索引样例一致 |
| 第 4 天 19:00–20:30 | 10 分钟预检，45 分钟正式批次，20 分钟载荷实验，15 分钟停机与恢复 | 优先 mixed，登记不足批次。换负载或停机前结束当前批次，最后重发 1 Blob |

按现场耗时调整。正式实验中途不要换区块。留存缺测原因和异常，不把第二天的试跑混入第四天。

### 本机基线

在 `ee4d606` 上记录，Python 3.12.4，标准库，单台电脑的三个回环 HTTP 服务，`synthetic-v1`，1 Blob。命令从仓库根目录执行。

```powershell
python --version
git rev-parse --short HEAD
python -m unittest discover -v
python -m peerdas demo --rounds 5
```

| 本机基线记录 | 实测值 |
|---|---|
| 测试 | 6/6 通过 |
| run_id | `754ffaf6df244c6289ee62faa172ef05` |
| 区块 | `9b5b56164269d48d537d8da28f21f8d422a24a87559a49e254c601ebda98bd07` |
| 5 轮 | 5/5 取齐，每轮平均 8 次请求、16384 B，截止截断 P95 为 23.91 ms |
| 本地留存 | `runs/lan-adaptive-101-754ffaf6.jsonl`，原始日志不入库 |

复跑时运行编号和实测耗时会变化。B、E、F 的四机样例待收，收到后先核对区块标识和运行编号再分发。

## 2. 正式入口 · [#13](https://github.com/weisi9188-dot/BlockChain_Project/issues/13)

先按 [README](../README.md#四机部署) 部署并发布。M4 用以下命令做一次带检查的短试跑。`--formal` 控制检查行为，目录和实际设备情况决定该次数据的用途。

```powershell
python -m peerdas health --config config.local.json
python -m peerdas sample --formal --config config.local.json --scenario mixed --strategy adaptive --seed 101 --node-id 7594 --rounds 5 --deadline 180 --out runs/pilot
if ($LASTEXITCODE -ne 0) { throw '先排查健康检查和区块发布，再重跑' }
```

- **F** 在 [#34](https://github.com/weisi9188-dot/BlockChain_Project/issues/34) 直接调用 Python 时，按 [可复制的示例](interfaces.md#health) 先 `check_ready(peers)`，再 `run(...)` 和 `save_health(log, states)`。三台服务身份、区块和列数需全部通过。预检异常时不进入采样，运行后区块变化则隔离该批日志。
- **E、I** 使用 `health/<run_id>.json`。`peers` 以 P0/P1/P2 为键，每项只有 `online`、`count`、`block_id`。快照不含地址，按完整编号关联 `logs/` 下对应日志。停机演练用普通 `sample`，由 E、F 另记离线阶段，缺快照显示覆盖未知。
- **J** 执行 `python -m unittest tests.test_integration -v`。验证正常返回、节点不可达、身份错配、空区块、区块不一致、列数错误、无效日志和停机绕开正式检查。

通过检查只能证明采样前服务自报状态相符。双副本实际分布由 B、E 验证，四台机器版本由下表核对。

## 3. 候选代码与冻结条件 · [#14](https://github.com/weisi9188-dot/BlockChain_Project/issues/14)

**候选代码**　`91b21796f0023ef930d04c5994e0edae15a1f447`。这是 A 的集成检查版本，正式实验提交号仍为空。后续文档提交不改变这次试跑的来源。

| 项目 | 本机已核实 | 正式开跑前由谁确认 |
|---|---|---|
| 运行环境 | Python 3.12.4，标准库，无第三方依赖 | A、E、B、F 各报完整提交号、干净工作区、Python 和依赖版本 |
| 编码与验证 | `synthetic-v1`，按列 SHA-256，未实现真实恢复及 KZG | C、D 确认编码和校验范围，A 据实登记 |
| 发布与采样 | 1 Blob，发布种子 7594，节点 7594，目标 48、113、0、18、45、102、89、82 | E 交三机健康检查结果，B 确认双副本 |
| 等待与截止 | 50、70、100 ms、adaptive，按此前最多 20 轮，慢响应均值严格大于 10% 时切到 50 ms，截止 180 ms | G 确认参数和延时表，F 确认每轮至多 16 次请求 |
| 正式计划 | mixed 优先，其次 stable、jitter。种子 101、202、303，4 种策略，每批 100 轮，共 36 批 | F 确认 `runs/formal/`、批次索引、换序和续跑；不足时登记实测批数 |

四机分别在同一候选版本运行以下命令。各自记录实际输出，不带用户名、设备名或地址。若提交号不同、存在未记录代码改动或测试失败，先解决差异再重跑。

```powershell
git rev-parse HEAD
git status --porcelain
python --version
python -c "from peerdas.coding import CODEC; print(CODEC)"
python -m unittest discover -v
python -m peerdas demo --rounds 5
```

| 机器 | 实验提交号 | 环境和依赖 | 测试与演示 | 确认 |
|---|---|---|---|---|
| M1 / A | 待填 | 待填 | 待填 | 未冻结 |
| M2 / E | 待填 | 待填 | 待填 | 未冻结 |
| M3 / B | 待填 | 待填 | 待填 | 未冻结 |
| M4 / F | 待填 | 待填 | 待填 | 未冻结 |

上述证据齐备后，A 在 #14 记录最终提交号、编码和异常，通知 E、F。下列为冻结后的单批命令，完整换序见 [实验与指标](../README.md#实验与指标)。

```powershell
python -m peerdas sample --formal --config config.local.json --scenario mixed --strategy adaptive --rounds 100 --seed 101 --node-id 7594 --deadline 180 --out runs/formal
```

### 从干净目录复核候选代码

用 `git archive` 导出上述候选提交，解压到新目录。12 项测试全部通过。5 轮 `demo` 全部取齐，平均 8 次请求，截止截断 P95 为 17.23 ms。另用三个本机临时端口服务发布同一个区块，按第 2 节的正式检查入口分别启动四种策略。以下是 `mixed`、种子 101、每批 5 轮的单机对接数据。

| 等待策略 | 完整 run_id | 按时取齐 | 请求数合计 | 平均请求数 |
|---|---|---|---|---|
| 50 | `f95158b708ba4e308a02ceec7b1a7207` | 4/5 | 59 | 11.8 |
| 70 | `4b1b3b9de4b34b8dab1547704c8455b2` | 4/5 | 46 | 9.2 |
| 100 | `590c0408117f4d2ab63f7280926a1ba2` | 4/5 | 41 | 8.2 |
| adaptive | `e854d238de52453bb5cfaeb5c930573e` | 4/5 | 41 | 8.2 |

每批都保留一次未按时取齐的记录，分母包含全部 5 轮。短试跑仅覆盖 mixed 的开头，尚未到第 50 轮的场景切换，不能据此比较策略优劣。正式批处理和断点续跑、真实四机测量、H 的汇总程序与图表、J 的独立验收仍待交付。

## 4. 交付与独立复算 · [#15](https://github.com/weisi9188-dot/BlockChain_Project/issues/15)

当前仅有单机试交付包。以下清单用于收到正式数据后逐项核对。

1. **收件与备份**　从 F 收 `index.jsonl`、逐轮日志和运行备注，从 E 收快照。登记提交号、机器角色、缺失组合和重跑关系。原件分别保留在实验机和另一台受控设备，按文件大小及 SHA-256 核对。原件不进仓库。
2. **工作副本**　每条索引仅使用包内相对路径。按完整 run_id、区块、连续 slot、目标和轮数核对日志与快照。清除实际设备地址、密钥、个人路径。给 H、I 同一版本的副本，保留失败与残缺标记。试跑和故障记录单独存放，正式汇总只取入选批次。
3. **打包**　从已冻结提交导出源码、配置模板、测试、说明。附脱敏工作副本、版本清单、H 的源表和图、I 的离线入口及复算命令。排除本机配置、虚拟环境、临时文件、未脱敏原件和密钥。分别记录实验提交与交付文档版本。
4. **验收**　J 在新目录运行测试和 demo，独立抽一批，复算成功轮数除以全部轮数、请求总数除以全部轮数。按 [#51](https://github.com/weisi9188-dot/BlockChain_Project/issues/51) 用 H 的命令重建一张表，写明差异。A 依据反馈修订 README，最终截止前两小时再锁定交付清单。试跑包自查不能替代 J 的结论。
