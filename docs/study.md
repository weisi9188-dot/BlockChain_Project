# 四机操作单 · V2 许可链历史共享与机器学习智能补取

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

四台电脑解压**同一份**组长发布的冻结包到各自的新目录。以下 PowerShell 命令均在根目录运行。推荐 Python 3.12，支持 3.10+，采样不需要额外 Python 包。若使用 Git，先发布同一干净提交，预先运行 `python -m experiments.train_sources --out model.json` 一次并把同一模型给 M4。发布包已含 model.json，不再训练。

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

## 1　连接四台电脑

只在本组可信的隔离局域网内用合成数据。HTTP 明文传递实验凭据，勿对公网开放。A、F 复制 config.example.json 到 config.local.json，替换 P0、P1、P2 的地址为三台电脑的实际 IPv4，端口依次 8900、8901、8902。不要在地址末尾加斜杠。M4 无需监听端口。

A 本地运行两次 `python -c "import secrets;print(secrets.token_hex(24))"` 生成两串不同的临时值。第一串发布密钥只给 A、B、E，第二串读取凭据只给 A、F。不要发进仓库、截图、录屏或交付包。演练结束关闭使用这些环境变量的终端。

A、E、B 在各自服务终端先设置第一串。每人只运行对应的一条 serve。把示例 IP 换成该机局域网地址。保持终端运行。

```powershell
$env:PEERDAS_KEY = Read-Host '发布密钥'
# A
python -m peerdas serve P0 --host 192.168.1.11 --guarded
# E
python -m peerdas serve P1 --host 192.168.1.12 --guarded
# B
python -m peerdas serve P2 --host 192.168.1.13 --guarded
```

A 另开 PowerShell 控制终端执行下面各行。F 仅需在自己的终端设置第二串 `$env:PEERDAS_READER = Read-Host '读取凭据'`。读取凭据须为至少 24 位 ASCII 字母数字。

```powershell
$env:PEERDAS_KEY = Read-Host '发布密钥'
$env:PEERDAS_READER = Read-Host '读取凭据'
python -m peerdas publish --config config.local.json --blobs 1 --block-seed 7594
python -m peerdas health --config config.local.json
```

A、F 都检查 health，必须同一非空 block_id，列数 85、86、85。后续命令任何一步失败先停下核对，版本错误就重新解压。重发、停机、采集及 Fabric 操作错开。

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

F 在 M4 确认已设置 PEERDAS_READER。仅停本组演练服务。F 每次运行一条，等待 E、B 确认阶段。不要同时跑正式批次。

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

确认 pilot-report 下的 coverage.json 标注 pilot、fabric，12 批试跑完整。A 记录版本和模型后决定开跑。**解压版**运行下行，先把 RELEASE-ID.txt 的值与 A 单独通知的版本标识核对。**干净 Git 版**改用 `$freeze = @()`，脚本用 Git 提交号冻结，原版 Git 检查不变。

```powershell
$freeze = @('--release-id',(Get-Content RELEASE-ID.txt -Raw).Trim())
# 先跑 markov 三个种子共 36 批
python -m experiments.study run @common @freeze --formal --priority --out runs/field-v2
python -m experiments.study report --out runs/field-v2
# 继续补齐其他场景。中断后重复同一命令，已有完整批次会跳过
python -m experiments.study run @common @freeze --formal --out runs/field-v2
python -m experiments.study report --out runs/field-v2
```

每批 100 轮，种子 101、202、303。固定节点 7594，8 个不同目标，180 ms 截止，每轮最多 16 次请求。每个场景同种子用相同的节点、列、轮次附加延迟与失败标志。不同策略轮换执行顺序。可加 `--limit 1` 限制本次新增批数。首次完整后让 H、J 用目录副本核对。失败轮保留，残缺批整批重跑并保留 retry_of。更换代码、模型或授权材料时更换目录。切勿拼接、挑选成绩或用单机数据补缺。

## 5　交接、离线复核与存证

F 保留 field-v2 整个目录和独立的 faults 目录，另做一份备份。交付前排除配置、密钥、个人地址。H、J 用同一版本，在各自副本上运行 `python -m experiments.study report --out runs/field-v2`，检查缺失、未索引与排除记录。I 双击 report/replay.html 逐轮查看。试跑目录对应 pilot-report。A 收齐正式报表后单独运行以下命令。保留原文件字节，避免表格软件改写。

```powershell
wsl.exe -- bash -lc 'python3 fabric/lab.py ~/.cache/peerdas-fabric-2517 runs/field-v2/report/evidence.json runs/field-v2/receipt.json'
python fabric/check.py runs/field-v2/report/evidence.json runs/field-v2/receipt.json
```

授权与报告审计使用两次独立的临时账本。授权来源、交易号与历史摘要经批次计划及报表摘要关联。保管端信任 A 导入快照，M4 使用实验读取凭据，未在每次 HTTP 请求中执行 Fabric 身份验证或实时同步撤销。合约限制读取接口，不能阻止通道成员查看账本副本或收回已导出的记录。上链无法证明原始测量真实、四台设备实际存在或操作者独立。回执为本地一致性证据。不得用真实敏感数据。

详细指标和对照方法见[分析说明](study-analysis.md)。
