# BlockChain_Project

**PeerDAS 数据可用性采样与自适应补取实验** ｜ 区块链导论课程项目

研究问题：对同一组 8 个目标列，节点应在何时向第二个保管方请求同一列？比较不同等待策略的按时取齐率、平均请求数和延迟。先用单机联调，再用 4 台笔记本测量实际 HTTP 取列过程。

[十人开发分工](docs/team.md) · [四机部署](#四机部署) · [实验与指标](#实验与指标)

## 当前能力

- 已实现 128 列、每列跨两个服务存储、固定节点 ID 采样、列摘要校验、并发补取、延时注入、JSONL 记录和离线概率对照。
- 默认 `synthetic-v1` 为定长随机字节。每列包含每个模拟 Blob 的 2048 字节。清单包含按列号绑定的 SHA-256 摘要，假设提供清单的服务可信。区块标识是教学清单的摘要。
- **尚未实现** 真实 Reed–Solomon 编码和恢复、KZG、以太坊共识及 Gossip。64 列是目标编码下的恢复门槛。目前不能用随机字节演示真实恢复。双副本、等待时间、单一采样客户端均为实验设置。
- 目标列从节点 ID 得出，默认 7594 对应 `48,113,0,18,45,102,89,82`。更换数据来源时保持列号不变。采样通过表示本地目标按时全部通过校验，不能独立证明全网可重构。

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

```powershell
$policies = @('50','70','100','adaptive')
$offset = 0
foreach ($scene in @('stable','jitter','mixed')) {
    foreach ($seed in @(101,202,303)) {
        foreach ($i in 0..3) {
            $policy = $policies[($i + $offset) % 4]
            python -m peerdas sample --config config.local.json --scenario $scene --strategy $policy --rounds 100 --seed $seed --deadline 180 --out runs/formal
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
