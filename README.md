# BlockChain_Project

## 当前研究版本 · 许可链历史共享与机器学习智能选源

**四机实验从 [V2 操作单](docs/study.md) 开始。** 本轮使用 [Tailscale 异地组网](docs/study.md#tailscale)。A、E、B、F 加入同一个 tailnet，用各自的 Tailscale IPv4 联调，无需连接同一 Wi-Fi。M1 发布并采集历史，Fabric 两组织执行授权、读取与撤销，P0–P2 执行导入的权限，M4 用两个决策树选择数据来源和补取时间。KZG 与纠删码只做[理论介绍](docs/study-theory.md)。

单机快速检查使用 Python 3.10+ 标准库。以下命令默认仅模拟授权，正式实验需要独立的 Fabric 授权导出。原版五策略数据与新版数据分开保留。

```powershell
python -m experiments.study run --out runs/study-demo --rounds 5 --limit 12
python -m experiments.study report --out runs/study-demo
```

## 旧版入口和原始分工

下文的物理局域网地址和旧版部署命令留作历史复现。V2 请按上方操作单启动三个带 `--guarded` 的服务。

**PeerDAS 数据可用性采样与自适应补取实验** ｜ 区块链导论课程项目

研究问题：对同一组 8 个目标列，节点应在何时向第二个保管方请求同一列？比较不同等待策略的按时取齐率、平均请求数和延迟。先用单机联调，再用 4 台笔记本测量实际 HTTP 取列过程。

[快速开始](#快速开始) · [四机部署](#四机部署) · [实验与指标](#实验与指标) · [开发规范](AGENTS.md) · [接口约定](docs/interfaces.md) · [分工与排期](docs/team.md)

## 成员与 AI 从这里开始

先在下表点开自己的**成员指令**，再选一个子 Issue。每人的四项按执行顺序排列，第 4 项通常跨第 4、5 天。[五天里程碑](https://github.com/weisi9188-dot/BlockChain_Project/milestone/1) 汇总全组进度。离线时个人文件内也能查看操作步骤、验收条件和接收人。

| 成员指令 | 父任务 | 四个子 Issue |
|---|---|---|
| [A · 集成与版本冻结](docs/ai/A.md) | [#2](https://github.com/weisi9188-dot/BlockChain_Project/issues/2) | [#12](https://github.com/weisi9188-dot/BlockChain_Project/issues/12) · [#13](https://github.com/weisi9188-dot/BlockChain_Project/issues/13) · [#14](https://github.com/weisi9188-dot/BlockChain_Project/issues/14) · [#15](https://github.com/weisi9188-dot/BlockChain_Project/issues/15) |
| [B · 分发与载荷对照](docs/ai/B.md) | [#3](https://github.com/weisi9188-dot/BlockChain_Project/issues/3) | [#16](https://github.com/weisi9188-dot/BlockChain_Project/issues/16) · [#17](https://github.com/weisi9188-dot/BlockChain_Project/issues/17) · [#18](https://github.com/weisi9188-dot/BlockChain_Project/issues/18) · [#19](https://github.com/weisi9188-dot/BlockChain_Project/issues/19) |
| [C · 编码与恢复](docs/ai/C.md) | [#4](https://github.com/weisi9188-dot/BlockChain_Project/issues/4) | [#20](https://github.com/weisi9188-dot/BlockChain_Project/issues/20) · [#21](https://github.com/weisi9188-dot/BlockChain_Project/issues/21) · [#22](https://github.com/weisi9188-dot/BlockChain_Project/issues/22) · [#23](https://github.com/weisi9188-dot/BlockChain_Project/issues/23) |
| [D · 校验与异常样本](docs/ai/D.md) | [#5](https://github.com/weisi9188-dot/BlockChain_Project/issues/5) | [#24](https://github.com/weisi9188-dot/BlockChain_Project/issues/24) · [#25](https://github.com/weisi9188-dot/BlockChain_Project/issues/25) · [#26](https://github.com/weisi9188-dot/BlockChain_Project/issues/26) · [#27](https://github.com/weisi9188-dot/BlockChain_Project/issues/27) |
| [E · 网络与故障演练](docs/ai/E.md) | [#6](https://github.com/weisi9188-dot/BlockChain_Project/issues/6) | [#28](https://github.com/weisi9188-dot/BlockChain_Project/issues/28) · [#29](https://github.com/weisi9188-dot/BlockChain_Project/issues/29) · [#30](https://github.com/weisi9188-dot/BlockChain_Project/issues/30) · [#31](https://github.com/weisi9188-dot/BlockChain_Project/issues/31) |
| [F · 采样与批处理](docs/ai/F.md) | [#7](https://github.com/weisi9188-dot/BlockChain_Project/issues/7) | [#32](https://github.com/weisi9188-dot/BlockChain_Project/issues/32) · [#33](https://github.com/weisi9188-dot/BlockChain_Project/issues/33) · [#34](https://github.com/weisi9188-dot/BlockChain_Project/issues/34) · [#35](https://github.com/weisi9188-dot/BlockChain_Project/issues/35) |
| [G · 等待策略与消融](docs/ai/G.md) | [#8](https://github.com/weisi9188-dot/BlockChain_Project/issues/8) | [#36](https://github.com/weisi9188-dot/BlockChain_Project/issues/36) · [#37](https://github.com/weisi9188-dot/BlockChain_Project/issues/37) · [#38](https://github.com/weisi9188-dot/BlockChain_Project/issues/38) · [#39](https://github.com/weisi9188-dot/BlockChain_Project/issues/39) |
| [H · 统计与绘图](docs/ai/H.md) | [#9](https://github.com/weisi9188-dot/BlockChain_Project/issues/9) | [#40](https://github.com/weisi9188-dot/BlockChain_Project/issues/40) · [#41](https://github.com/weisi9188-dot/BlockChain_Project/issues/41) · [#42](https://github.com/weisi9188-dot/BlockChain_Project/issues/42) · [#43](https://github.com/weisi9188-dot/BlockChain_Project/issues/43) |
| [I · 离线可视化](docs/ai/I.md) | [#10](https://github.com/weisi9188-dot/BlockChain_Project/issues/10) | [#44](https://github.com/weisi9188-dot/BlockChain_Project/issues/44) · [#45](https://github.com/weisi9188-dot/BlockChain_Project/issues/45) · [#46](https://github.com/weisi9188-dot/BlockChain_Project/issues/46) · [#47](https://github.com/weisi9188-dot/BlockChain_Project/issues/47) |
| [J · 独立复现与验收](docs/ai/J.md) | [#11](https://github.com/weisi9188-dot/BlockChain_Project/issues/11) | [#48](https://github.com/weisi9188-dot/BlockChain_Project/issues/48) · [#49](https://github.com/weisi9188-dot/BlockChain_Project/issues/49) · [#50](https://github.com/weisi9188-dot/BlockChain_Project/issues/50) · [#51](https://github.com/weisi9188-dot/BlockChain_Project/issues/51) |

在本地仓库打开编程助手，把下例中的成员字母、文件名和任务号换成自己的。若助手无法访问 GitHub，直接提供对应的个人文件和相关源码。

> 我是成员 F，本次只做 #32。请先读 AGENTS.md、docs/ai/F.md、docs/interfaces.md 的日志章节和 README。核对当前代码，完成该任务并实际运行测试。列出修改、结果、交付文件和还需他人配合的步骤。没有实测的数据标为未测。

- [AGENTS.md](AGENTS.md) 列出模块负责人、建议分支、提交范围和交接模板。新任务先检查本地改动，已有工作沿用原分支。
- [docs/interfaces.md](docs/interfaces.md) 区分已实现接口与待开发约定。A、E、F、I 先核对[健康快照](docs/interfaces.md#health)，F、G、H、I 核对[采样日志](docs/interfaces.md#rounds)，F、H、J 核对[批次索引](docs/interfaces.md#batch)。
- 实验 E1–E5 依次指载荷、概率、恢复、策略和停机实验。沟通任务时使用 GitHub 的 #编号，避免和成员 E 的任务编号混淆。

## 当前能力

- 已实现 128 列、每列跨两个服务存储、固定节点 ID 采样、列摘要校验、并发补取、延时注入、JSONL 记录和离线概率对照。
- 默认 `synthetic-v1` 为定长随机字节。每列包含每个模拟 Blob 的 2048 字节。清单包含按列号绑定的 SHA-256 摘要，假设提供清单的服务可信。区块标识是教学清单的摘要。
- **尚未实现** 真实 Reed–Solomon 编码和恢复、KZG、以太坊共识及 Gossip。64 列是目标编码下的恢复门槛。目前不能用随机字节演示真实恢复。双副本、等待时间、单一采样客户端均为实验设置。
- 目标列从节点 ID 得出，默认 7594 对应 `48,113,0,18,45,102,89,82`。更换数据来源时保持列号不变。采样通过表示本地目标按时全部通过校验，不能独立证明全网可重构。

## 智能补取四机实验

见 [四机操作、AI 训练与实验交接](docs/ai-four-machines.md)。原四策略可继续运行。指定冻结模型后，M4 增加决策树策略 `ml`，基于已结束轮次的主请求表现决定本轮补取等待时间。正式计划由 36 批扩展到 45 批，失败轮保留。实验报告可另做 [Fabric 审计验证](fabric/README.md)。

下面是本机五策略短跑，已有模型时跳过第一条。结果在 `runs/ai-pilot/pilot-report/replay.html`，不计入四机结果。

```powershell
python -m experiments.train_model --out runs/model.json
python -m experiments.batch --model runs/model.json --rounds 60 --limit 5 --out runs/ai-pilot
python -m experiments.aggregate runs/ai-pilot --pilot
```

## 快速开始

Python 3.10+，只用标准库。在仓库根目录执行。Windows 可将 `python` 换成 `py -3`。

```powershell
python -m unittest discover -v
python -m peerdas demo --rounds 20
python -m peerdas demo --scenario mixed --strategy adaptive --rounds 100 --seed 101
python -m experiments.probability --trials 100000
```

`demo` 在本机临时端口启动三个 HTTP 服务，发布一份区块，运行采样并退出。首条短实验在空闲机器上通常能取齐。查看最后的 `success_rate` 及 `last_missing`，实际耗时随机器负载变化。每次产生独立日志，使用输出的文件路径复算。

```powershell
$log = Get-ChildItem runs -Filter *.jsonl | Sort-Object LastWriteTime -Descending | Select-Object -First 1
python -m peerdas summary $log.FullName
```

## 四机部署

先查看 [A 的四机分工、联调时间和版本记录](docs/integration.md)。正式批次由 M4 使用 `sample --formal`，会先检查三台服务并保存与本次日志对应的健康快照。普通 `sample` 和 `demo` 继续用于联通、试跑和停机演练。

四台电脑使用同一提交版本，在可信且可相互访问的实验局域网内运行。端口只对本组设备开放，不向公网转发。HTTP 明文，写入密钥仅防止误发布，读取无认证。只使用合成数据和临时密钥。

| 机器 | 程序 | 地址示例 | 保管量 |
|---|---|---|---|
| M1 | 发布进程、控制与 P0 服务 | 192.168.1.11:8900 | 85 列 |
| M2 | P1 服务 | 192.168.1.12:8901 | 86 列 |
| M3 | P2 服务 | 192.168.1.13:8902 | 85 列 |
| M4 | 采样和计时 | 只发起请求 | 不预存列 |

列 c 的主份在 P(c mod 3)，备份在 P((c+1) mod 3)。发布进程将主备份推送到对应服务后退出。三个保管服务各自仅保存最新区块及自己负责的列。

### 1. 配置地址和临时密钥

在 M1、M4 将 `config.example.json` 复制为 `config.local.json`，编辑里面的三个地址，替换成现场 IPv4 地址。M1、M4 保持一致。不要提交本地配置和日志。

```json
{
  "P0": "http://192.168.1.11:8900",
  "P1": "http://192.168.1.12:8901",
  "P2": "http://192.168.1.13:8902"
}
```

在 M1 运行一次 `python -c "import secrets;print(secrets.token_hex(16))"` 生成随机字符串，私下给 M2、M3。**M1 的两个终端和 M2、M3 的服务终端**都先执行下面一行，将占位内容换成同一个字符串。M4 不需要密钥。

```powershell
$env:PEERDAS_KEY = '替换为本次实验随机字符串'
```

### 2. 分别启动服务

每台机器只运行自己对应的一行。替换为该机实际地址，保持终端打开。

```powershell
# M1
python -m peerdas serve P0 --host 192.168.1.11
# M2
python -m peerdas serve P1 --host 192.168.1.12
# M3
python -m peerdas serve P2 --host 192.168.1.13
```

只有一台电脑时可在三个终端分别执行 `python -m peerdas serve P0`、`python -m peerdas serve P1` 和 `python -m peerdas serve P2`，均使用默认回环地址。下面命令省略 `--config config.local.json` 即可。

### 3. M1 新终端发布，M4 校验并采样

```powershell
# M1，在已设置同一密钥的第二个终端执行
python -m peerdas publish --config config.local.json --blobs 1 --block-seed 7594
# M4
python -m peerdas health --config config.local.json
python -m peerdas sample --config config.local.json --scenario lan --rounds 20 --deadline 1200
```

确认三个 `block_id` 一致，列数按 P0/P1/P2 顺序为 85、86、85。采样期间不要重新发布。遇到连接失败先检查同一子网的可达性和端口，403 检查发布密钥，503 或清单不一致时重新向三台服务发布。任何保管机重启后都要重新发布。

### 4. 可复现的故障测试

发布后先在 M4 执行下面命令。随后在 M2 服务终端按 Ctrl+C，重跑同一命令。保持 M2 停止，再停止 M3 并重跑。结束后重启两台服务，重新发布并检查健康状态。

```powershell
python -m peerdas sample --config config.local.json --scenario lan --strategy 50 --rounds 1 --deadline 1200 --out runs/failure
```

| 在线服务 | 可取不同列 | 默认节点预期 |
|---|---:|---|
| P0、P1、P2 | 128 | 8 列均通过 |
| P0、P2 | 128 | 82 号列从 P2 补取 |
| P0 | 85 | 目标中只有 82 号无法直接取得 |

这里使用宽松截止时间以观察副本，不混入正式时延实验。没有自动重构。若真实网络抖动导致额外超时，检查事件日志。

## 实验与指标

### 对照批次

在 M4 运行。先执行一批并查看耗时，再安排全部 36 批共 3600 轮。每批独立冷启动，依次轮换四种策略的执行顺序。固定发布同一个 1 Blob 样本。重跑批次另存目录，每批保留运行时间、机器数、代码提交号和异常备注。

下面的手动循环每批都检查 P0/P1/P2 是否在线、身份相符、同一区块且列数为 85/86/85。预检失败时该批不会发起采样。通过后日志在 `runs/formal/logs/`，快照在 `runs/formal/health/`。若日志区块与预检不符，保留原日志排查，不生成通过快照。此循环不生成批次索引，也不负责断点续跑，相关工作见 [#34](https://github.com/weisi9188-dot/BlockChain_Project/issues/34)。

```powershell
$policies = @('50','70','100','adaptive')
$offset = 0
foreach ($scene in @('mixed','stable','jitter')) {
    foreach ($seed in @(101,202,303)) {
        foreach ($i in 0..3) {
            $policy = $policies[($i + $offset) % 4]
            python -m peerdas sample --formal --config config.local.json --scenario $scene --strategy $policy --rounds 100 --seed $seed --deadline 180 --out runs/formal
            if ($LASTEXITCODE -ne 0) { throw '检查服务和日志后再继续' }
        }
        $offset++
    }
}
```

- `lan` 不注入延时。其他场景首选源正常附加 20–70 ms，慢响应附加 220–320 ms，备用源附加 40–145 ms。平稳与抖动的慢响应概率分别为 1% 和 20%，交替组每 50 轮切换。实际耗时还包括系统调度和局域网耗时。
- 自适应策略初始等 100 ms。最近最多 20 轮中，主请求失败或从轮次开始到验证结束超过 100 ms 的比例大于 10% 时，改等 50 ms。每列最多两次请求。主请求已明确失败时可在所有首选请求结束后提前补取。每轮结束前收集迟到响应，只按截止前已验证的列计算成功。
- `runs/*.jsonl` 每行一轮。轮内 `events` 包含列号、服务、主备、附加时延、起止毫秒、字节、校验及错误。按 `run_id + slot` 标识轮次。通过率按全部轮次算。请求数含失败和备用请求。响应字节含迟到和重复的二进制载荷，排除 HTTP 头、错误页和清单。P95 使用按截止值截断的结束时长。
- 离线概率模块固定目标列，独立随机生成可得集合，理论通过率为 C(A,k)/C(128,k)。零次观测不代表概率为零。单机模拟与多机测量分别报告。

## 开发入口

| 文件 | 职责 |
|---|---|
| `peerdas/topology.py` | 主备分配、目标列、地址配置 |
| `peerdas/publisher.py`、`peerdas/coding.py`、`peerdas/verify.py` | 区块清单、模拟数据、校验 |
| `peerdas/network.py` | HTTP 保管服务和请求函数 |
| `peerdas/sampler.py`、`peerdas/strategy.py` | 并发采样与等待策略 |
| `peerdas/analysis.py`、`experiments/probability.py` | 单批统计和离线概率实验 |
| `tests/test_lab.py` | 分配、校验、策略、日志和 HTTP 回归测试 |

接口包括 `PUT /block`（带 X-Lab-Key 的批量发布）、`GET /health`、`GET /manifest`、`GET /column/{block_id}/{index}`。端点一次仅服务一个区块。采样机从可达的首个服务读取清单，正式实验前应先核对三台服务的区块标识。

协议参考：[EIP-7594](https://eips.ethereum.org/EIPS/eip-7594) · [Fulu DAS Core](https://github.com/ethereum/consensus-specs/blob/master/specs/fulu/das-core.md) · [Fulu Fork Choice](https://github.com/ethereum/consensus-specs/blob/master/specs/fulu/fork-choice.md) · [C-KZG](https://github.com/ethereum/c-kzg-4844)
