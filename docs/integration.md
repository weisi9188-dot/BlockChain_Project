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
