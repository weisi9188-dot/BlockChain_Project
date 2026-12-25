# 四机操作单 · Tailscale 组网与 V2 智能补取

**操作顺序**　四人统一版本 → [加入同一网络并启动三个服务](#tailscale) → A 发布区块、采集历史并验证 Fabric 授权 → F 取得模型和 ready.json → 四人演练停机与恢复 → F 试跑后正式采集。四台电脑可以在不同地点，实验期间保持联网、接通电源并避免休眠。

研究对象是固定 8 列在相同请求预算下的取齐率和成本。第一优先级是完成授权演练与 markov 三个种子的 36 批。全计划 180 批，每批 100 轮。先用短跑计时，按实际完成数交接。旧 36 批和 45 批脚本不要用于本版。KZG 与纠删码只做[理论介绍](study-theory.md)。

## 0　分工与准备

| 成员 | 立即执行 | 完成标志 |
|---|---|---|
| A / M1 | 发布数据、启动 P0、采集 Org1 历史、运行 Fabric、下发权限 | 把 ready.json 私下交 F，把版本表、access.json 与正式回执交 J |
| E / M2 | 运行 P1，记录联通及停启时间 | 把四阶段状态和异常记录交 I |
| B / M3 | 运行 P2，核对双副本 | 给 A、D 分布表与发布回执，配合 E 停启 |
| F / M4 | 使用 Org2 读取凭据独立采样和计时 | 首批先交 H、J 核数，最终交完整目录 |
| C | 查看模拟参数、分场景分析相邻轮相关性 | 给 G、H 相关性表和模拟局限说明 |
| D | 核对授权、撤销、异常数据与信任边界 | 给 A、J 24 条探测和四条采样轨迹说明 |
| G | 比较选源、等待、联合、无记忆和共享历史 | 给 H 提交同场景同种子对照、错误预测和切换实例 |
| H | 离线复算、绘图 | 按种子保留源表，画成功率与请求成本、冷启动、选源效果图 |
| I | 断网回放、截取首选变化和失败案例 | 交演示页、截图和停机演练说明 |
| J | 用新目录复算，核对实际设备、软件版本、模型与摘要 | 给 A 独立核算表、缺测项及待处理问题 |

以下 PowerShell 命令均在 Windows 项目根目录运行。推荐 Python 3.12，支持 3.10+，采样只依赖标准库。四人统一选择一种方式。

- **Git 版**　在干净的实验副本运行 `git switch main`、`git pull --ff-only origin main`、`git rev-parse HEAD`。四人核对同一提交。A 在没有 model.json 的目录运行一次 `python -m experiments.train_sources --out model.json`，把这份模型私下交 F 放到项目根目录。已有冻结模型时直接复用，双方用 `Get-FileHash .\model.json -Algorithm SHA256` 核对。
- **解压版**　各自解压同一份含 model.json 和 RELEASE-ID.txt 的冻结包到新目录。无需重训。旧包内的手册可能仍用物理局域网地址，网络配置按本页执行。

```powershell
python --version
python -m unittest discover -v
python -m peerdas demo --rounds 5
python -c "from peerdas.governance import software; print(software())"
```

四人报相同软件指纹、各自的机器编号、Python 版本、测试结果和实际联通时间。软件指纹覆盖 Python、回放模板和合约源文件。封包还固定模型。程序无法证明实际物理机数。

A 提前在 M1 安装或确认 WSL Ubuntu、PyYAML、curl 和 tar。进入 WSL 的项目根目录执行下面两条。依赖说明见 [Fabric 环境](../fabric/README.md)。上次旧合约需要重新编译。本次开发机已编译 V2，其他机器首次使用需要下载。不要在计时窗口安装。

```bash
python3 -c "import yaml; print(yaml.__version__)"
bash fabric/setup.sh ~/.cache/peerdas-fabric-2517
```

<a id="tailscale"></a>
## 1　通过 Tailscale 连接四台电脑

### 1.1　A 邀请，四人确认设备上线

1. A 在实验用 tailnet 的 [Users 页面](https://console.tailscale.com/admin/users) 选择 **Invite external users**，分别邀请 E、B、F，分配普通成员权限即可。已在同一网络的成员跳过邀请。使用邀请链接时每人单独生成一条并私发。无需共用账号。详见[官方邀请说明](https://tailscale.com/docs/features/sharing/how-to/invite-any-user)。
2. 四人都在 **Windows 宿主机**安装并登录 [Tailscale 客户端](https://tailscale.com/download/windows)，接受邀请后切到同一实验 tailnet。A 在 [Machines 页面](https://console.tailscale.com/admin/machines) 核对四台实验设备在线。如启用了审批，请管理员核对并批准本组用户和设备。无需在 WSL 另建一个节点。
3. 四人各自运行以下命令，把自己的机器编号和 `tailscale ip -4` 输出私发给 A。A 核对四个地址不同，整理后私下发给本组。不要公开包含账号、设备名、地址或邀请链接的截图。

```powershell
tailscale version
tailscale status
tailscale ip -4
```

### 1.2　配置服务地址和访问范围

以下均为**虚构示例**。用上一步实际取得的 [Tailscale IPv4](https://tailscale.com/docs/reference/reserved-ip-addresses) 替换全部示例。正式代码解析数字 IP，请勿填 MagicDNS 名称、WSL 地址、Wi-Fi 地址、127.0.0.1 或 0.0.0.0。

| 机器 | Tailscale IPv4 示例 | 服务 | 需要发起连接的机器 |
|---|---|---|---|
| M1 / A | 100.101.10.11 | P0，TCP 8900 | M1 本机、M4 |
| M2 / E | 100.101.10.12 | P1，TCP 8901 | M1、M4 |
| M3 / B | 100.101.10.13 | P2，TCP 8902 | M1、M4 |
| M4 / F | 100.101.10.14 | 只发起请求 | 无需开放入站端口 |

A 核对 [Tailscale 访问策略](https://tailscale.com/docs/features/access-control/grants) 与上表方向一致。M1 也要访问 P1、P2，不能只放行 M4。M1–M3 检查客户端的 [Allow incoming connections](https://tailscale.com/docs/features/client/manage-preferences) 和 Windows 入站防火墙。需要新增例外时，限定到本机 Tailscale 地址、对应 TCP 端口和上表的来源地址。保留防火墙，不做公网端口映射，不需要子网路由、出口节点或 Funnel。Fabric 仅在 M1 的 WSL 回环网络运行，不开放 Fabric 内部端口。

**只有 A 和 F** 在项目根目录配置 `config.local.json`。首次可执行 `Copy-Item config.example.json config.local.json`，已有文件直接编辑。两人采用相同内容，只有三个服务地址，保留 `http://` 和端口，末尾不加斜杠。M4 的地址只用于核对访问范围。

```json
{
  "P0": "http://100.101.10.11:8900",
  "P1": "http://100.101.10.12:8901",
  "P2": "http://100.101.10.13:8902"
}
```

### 1.3　验证 Tailscale 路径

F 在 M4 执行以下命令。A 在 M1 只测 P1 和 P2。命令从配置中读地址，无需再抄示例 IP。

```powershell
$peers = Get-Content .\config.local.json -Raw -Encoding UTF8 | ConvertFrom-Json
# F 使用下行。A 改为 $targets = @('P1','P2')
$targets = @('P0','P1','P2')
foreach ($peer in $targets) {
    $endpoint = [uri]$peers.$peer
    tailscale ping $endpoint.Host
}
tailscale status
```

按[官方连接类型说明](https://tailscale.com/docs/reference/connection-types)记录最终路径。初次探测可能先经 DERP 再转直连。持续中继也可试跑，注明 `relay` / `peer-relay`、时间与延迟。收到 pong 后仍需在服务启动后检查 TCP。测量前后各核对一次路径，避免在计时窗口内反复探测。

### 1.4　启动三个保管服务

Tailscale 负责设备之间的加密连接。应用仍使用 HTTP 和独立的实验凭据，仅传合成数据。A 在私密终端运行两次 `python -c "import secrets;print(secrets.token_hex(24))"`。第一串发布密钥只给 A、B、E，第二串读取凭据只给 A、F。不要使用 Tailscale 登录凭据代替。密钥、本地配置和原始网络输出均不入库。

A、E、B 各开一个服务终端，整段复制执行。提示输入节点编号时，**A 输入 P0、E 输入 P1、B 输入 P2**。服务只绑定本机 Tailscale 地址，保持终端运行。

```powershell
$tsIP = tailscale ip -4
if ($LASTEXITCODE -ne 0 -or -not $tsIP) { throw '请先连接 Tailscale' }
$tsIP = $tsIP.Trim()
$env:PEERDAS_KEY = Read-Host '发布密钥'
$node = (Read-Host '节点编号 A=P0 / E=P1 / B=P2').Trim().ToUpperInvariant()
if ($node -notin @('P0','P1','P2')) { throw '节点编号必须是 P0、P1 或 P2' }
python -m peerdas serve $node --host $tsIP --guarded
```

### 1.5　先测 TCP，再发布区块

A 另开 PowerShell 控制终端。A 和 F 都在各自项目目录执行，三行均为 True 后再继续。若 M1 访问自己失败，也要检查 P0 的实际监听地址。

```powershell
$peers = Get-Content .\config.local.json -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($peer in @('P0','P1','P2')) {
    $endpoint = [uri]$peers.$peer
    $ok = Test-NetConnection -ComputerName $endpoint.Host -Port $endpoint.Port -InformationLevel Quiet
    Write-Output "$peer TCP $($endpoint.Port) = $ok"
}
```

**仅 A** 在控制终端执行下列命令。环境变量按终端生效，这里重新输入与 P0 服务相同的发布密钥。

```powershell
$env:PEERDAS_KEY = Read-Host '发布密钥'
$env:PEERDAS_READER = Read-Host '读取凭据'
python -m peerdas publish --config config.local.json --blobs 1 --block-seed 7594
python -m peerdas health --config config.local.json
```

**仅 F** 在 M4 采样终端执行下列命令。读取凭据须为至少 24 位 ASCII 字母数字。

```powershell
$env:PEERDAS_READER = Read-Host '读取凭据'
python -m peerdas health --config config.local.json
```

A、F 都检查 health，必须同一非空 block_id，列数 85、86、85。后续命令任何一步失败先停下核对，版本错误就重新解压。重发、停机、采集及 Fabric 操作错开。

### 1.6　卡在哪一步就先查哪一层

| 现象 | 最先检查 |
|---|---|
| 找不到 tailscale 命令或没有 IPv4 | 启动并登录 Windows 客户端，重新打开 PowerShell。可用 `& "$env:ProgramFiles\Tailscale\tailscale.exe" ip -4` 检查默认安装路径 |
| 看不到对方设备 | 确认双方选中了同一个 tailnet，查看邀请、用户和设备审批状态，再核对访问策略 |
| 绑定失败或地址不可用 | 在运行服务的那台机器重新执行 `tailscale ip -4`，核实没有误填对方地址，检查端口占用 |
| ping 可达，TCP 为 False | 确认窗口仍在监听，在对应服务机运行 `Get-NetTCPConnection -State Listen -LocalPort 8901`（P1 示例）。再查端口、入站权限和防火墙 |
| TCP 通过，发布或读取返回 403 | 核对当前终端的密钥类型和授权阶段。未授权读取应被拒绝，正式采集需第 2 节最后一次授权成功 |
| 能连通但延迟较高 | 记录直连或中继、网络切换及丢失轮次。暂停其他大流量任务，先跑短批次，不更改截止时间 |

## 2　A 采集历史并验证授权

以下在 A 的控制终端运行。WSL 命令假定默认发行版已配置，右侧路径相对项目根目录。固定的 1 Blob 区块不变。

```powershell
python -m experiments.study prepare --config config.local.json --out runs/owner
wsl.exe -- bash -lc 'python3 fabric/share.py ~/.cache/peerdas-fabric-2517 runs/owner/calibration.json runs/owner/shared.json'
python -m experiments.study activate --config config.local.json --out runs/owner --bundle runs/owner/shared.json
```

- prepare 使用发布者权限，对每个场景和种子的三个节点各采集第 −10 至 −1 轮的 10 个观测，共 450 条。只记录耗时和校验结果。模拟时间由轮次确定，早于测试的第 0 轮。LAN 组为更早的自然网络观测，不能假设跨时间段负载不变。
- share.py 在 M1 的临时两组织测试网内登记 Org1 的历史，核对双组织查询和背书。Org2 在授权前与撤销后的合约读取均须被拒绝。查询耗时单独记录。
- activate 由可信发布者依次导入四份策略快照。允许全部、排除 P1、全部撤销、重新允许全部。检查 24 个 HTTP 返回码和四轮授权后采样。排除 P1 时 82 列只能向 P2 请求，全部撤销时客户端应发零次取列请求。发布者有独立的校准权限。
- 最终看到 24 项通过后，将 **runs/owner/ready.json** 单独交 F，F 放到项目根目录。不要把读取凭据写进文件。若第一次导入过程中断，三台服务均重启、重新发布，再用已有 shared.json 在新目录重新 activate。不要用旧版本策略覆盖正在运行的服务。

## 3　单独的停机实测

F 在 M4 确认已设置 PEERDAS_READER。E、B 只对相应的 Python 服务按 Ctrl+C，四台电脑始终保持 Tailscale 在线。若实际断网，另记网络故障，不能当作计划停机。F 每次运行一条，等待 E、B 确认阶段。不要同时跑正式批次。

```powershell
python -m experiments.faults online --bundle ready.json
# E 停 P1，B 保持 P2 在线
python -m experiments.faults p1 --bundle ready.json
# P1 继续离线，B 再停 P2
python -m experiments.faults both --bundle ready.json
```

B、E 使用原命令、原密钥重启。A 在控制终端执行以下两行，重新发布并导入最后一版策略。

```powershell
python -m peerdas publish --config config.local.json --blobs 1 --block-seed 7594
python -m experiments.faults restore --bundle runs/owner/ready.json
```

F 执行 `python -m experiments.faults restored --bundle ready.json`。预期全在线 8/8，停 P1 时 20 轮通过 P2 补 82，双停时 7/8 缺 82，恢复后 8/8。实际结果按 runs/faults 日志登记。这里使用 1200 ms 截止，独立于正式对照。覆盖量按服务快照和拓扑推导。

## 4　F 在 M4 试跑和正式采集

```powershell
$common = @('--config','config.local.json','--machines','4','--bundle','ready.json','--model','model.json')
python -m experiments.study run @common --out runs/pilot-v2 --rounds 5 --limit 12
python -m experiments.study report --out runs/pilot-v2
```

确认 pilot-report 下的 coverage.json 标注 pilot、fabric，12 批试跑完整。A 记录版本和模型后决定开跑。以下命令在刚才定义 `$common` 的同一终端运行。解压版还需把 RELEASE-ID.txt 的值与 A 单独通知的标识核对。

```powershell
if (Test-Path .git) {
    $freeze = @()
} else {
    $freeze = @('--release-id',(Get-Content RELEASE-ID.txt -Raw -ErrorAction Stop).Trim())
}
# 先跑 markov 三个种子共 36 批
python -m experiments.study run @common @freeze --formal --priority --out runs/field-v2
python -m experiments.study report --out runs/field-v2
# 继续补齐其他场景。中断后重复同一命令，已有完整批次会跳过
python -m experiments.study run @common @freeze --formal --out runs/field-v2
python -m experiments.study report --out runs/field-v2
```

每批 100 轮，种子 101、202、303。固定节点 7594，8 个不同目标，180 ms 截止，每轮最多 16 次请求。每个场景同种子用相同的节点、列、轮次附加延迟与失败标志。不同策略轮换执行顺序。可加 `--limit 1` 限制本次新增批数。首次完整后让 H、J 用目录副本核对。失败轮保留，残缺批整批重跑并保留 retry_of。更换代码、模型或授权材料时更换目录。切勿拼接、挑选成绩或用单机数据补缺。

## 5　交接、离线复核与存证

**记录网络条件。** E 汇总 A、F 对各条链路的观察，按时间段或 run_id 记录「来源机器、目标节点、开始与结束路径、往返延时、异常」。用 M4 → P1 这类代号，遮去真实地址、设备名和账号。Tailscale 下的 `lan` 表示未主动注入延迟的虚拟网络基线。代码不会自动记录直连或中继路径，H 应将物理局域网与 Tailscale 结果分开报告，路径改变的批次保留并注明。正式截止仍为 180 ms。

F 保留 field-v2 整个目录和独立的 faults 目录，另做一份备份。交付前排除配置、密钥、个人地址。H、J 用同一版本，在各自副本上运行 `python -m experiments.study report --out runs/field-v2`，检查缺失、未索引与排除记录。I 双击 report/replay.html 逐轮查看。试跑目录对应 pilot-report。A 收齐正式报表后单独运行以下命令。保留原文件字节，避免表格软件改写。

```powershell
wsl.exe -- bash -lc 'python3 fabric/lab.py ~/.cache/peerdas-fabric-2517 runs/field-v2/report/evidence.json runs/field-v2/receipt.json'
python fabric/check.py runs/field-v2/report/evidence.json runs/field-v2/receipt.json
```

授权与报告审计使用两次独立的临时账本。授权来源、交易号与历史摘要经批次计划及报表摘要关联。保管端信任 A 导入快照，M4 使用实验读取凭据，未在每次 HTTP 请求中执行 Fabric 身份验证或实时同步撤销。合约限制读取接口，不能阻止通道成员查看账本副本或收回已导出的记录。上链无法证明原始测量真实、四台设备实际存在或操作者独立。回执为本地一致性证据。不得用真实敏感数据。

**收尾。** 确认数据已备份后，A、E、B 停止本组 Python 服务，四人关闭保存临时凭据的终端。由管理员按实验约定撤销本次临时访问和临时防火墙例外，保留原有网络策略。详细指标和对照方法见[分析说明](study-analysis.md)。
