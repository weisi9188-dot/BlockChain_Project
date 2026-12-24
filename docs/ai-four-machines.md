# 机器学习驱动的智能补取 · 四机实验操作单

**研究问题**　同样的 8 个目标、180 ms 截止和最多 16 次请求下，决策树能否比固定等待和原有自适应规则更早发现慢响应，同时控制额外请求？各策略都保留失败轮。不要预先假设 AI 一定更好。

## 四台机器怎么变

| 机器与成员 | 采样时 | 另外负责 |
|---|---|---|
| M1 / A | P0，8900，发布 1 Blob，85 列 | 核对版本。实验结束后另行运行 Fabric 审计验证 |
| M2 / E | P1，8901，86 列 | 保存连通情况。停机实验另约时段 |
| M3 / B | P2，8902，85 列 | 核对双副本和发布回执。换负载前暂停批次 |
| M4 / F | 只读采样，决策树在本机推理，计时、保存日志 | 交出完整目录，不接收发布密钥 |

```text
A 发布 → P0、P1、P2 通过 HTTP 供应列
                         ↑
M4 用先前已结束轮次 → 风险预测 → 等待 50 / 100 ms → 对未取齐目标请求第二来源
                         ↓
日志和快照 → H 复算 → I 离线回放 → J 独立核对
                 ↓
        evidence.json → A 在独立 Fabric 测试网验证审计权限，保留回执
```

四机服务仍使用可信清单、HTTP 与临时发布密钥。Fabric 验证的是**谁有权为该数据登记审计摘要**。现有 GET 取列未接入链上访问控制，不能声称已经实现链上数据读取授权、四机共识或 KZG。不要在任何一台采样机上同时跑链上压测、训练或故障实验。

## 1. 四人先确认版本

Windows PowerShell 在同一份项目根目录执行。使用 Python 3.10+，Windows 也可将 python 换成 py -3。四机采样路径只用标准库。请 A 先发布集成代码并把完整提交号交给全组，未发布时用同一份候选包做试跑。

```powershell
git rev-parse HEAD
python --version
python -m unittest discover -v
python -m peerdas demo --rounds 5
```

正式采集前，四个操作者分别回报同一提交号、环境和测试结果。M4 批处理在正式模式下需要 Git 和没有未提交代码改动的 peerdas、experiments 目录。机器数由操作员确认，程序不能从地址证明物理机数。未提交版本或解压包只跑试验命令。

## 2. A、E、B 启动，A 发布

四机连同一可信实验局域网，允许设备互访。下列地址全部换成现场 IPv4。只允许本组访问对应端口。A 和 F 在各自根目录准备相同的 config.local.json，不提交。只需三个服务地址，结尾不能有斜杠。

```json
{
  "P0": "http://192.168.1.11:8900",
  "P1": "http://192.168.1.12:8901",
  "P2": "http://192.168.1.13:8902"
}
```

A 运行一次 `python -c "import secrets; print(secrets.token_hex(16))"`，私下给 B、E。A 的两个终端、E 和 B 的服务终端各自先运行 `$env:PEERDAS_KEY = Read-Host '输入本次临时密钥'`，输入同一个值。服务窗口保持打开。掉线重启后，由 A 向三台重新发布并重做健康检查。

```powershell
# A 的第一个终端
python -m peerdas serve P0 --host 192.168.1.11
# E
python -m peerdas serve P1 --host 192.168.1.12
# B
python -m peerdas serve P2 --host 192.168.1.13
# 三台都已启动后，A 的第二个终端
python -m peerdas publish --config config.local.json --blobs 1 --block-seed 7594
```

## 3. F 在 M4 冻结模型并试跑

只训练一次。模型独立于本次四机日志。已有文件不会覆盖，续跑直接复用。A、G 同时记录模型 SHA-256。

```powershell
python -m experiments.train_model --out runs/model.json
Get-FileHash runs/model.json -Algorithm SHA256
python -m peerdas health --config config.local.json
```

检查 P0/P1/P2 数量为 85/86/85，block_id 相同且非空。先跑一次无延时联通测试，再让五种策略各跑 60 轮，经过 mixed 的场景切换。试跑不进入正式统计。

```powershell
python -m peerdas sample --config config.local.json --scenario lan --rounds 5 --deadline 1200 --out runs/connect
python -m experiments.batch --config config.local.json --machines 4 --model runs/model.json --out runs/pilot-ai --rounds 60 --limit 5
python -m experiments.aggregate runs/pilot-ai --pilot
```

`--limit 5` 指本次最多新增五批。试跑报告在 `runs/pilot-ai/pilot-report/replay.html`，点击 AI 决策树，再切换至 slot 49、50 附近查看策略。场景切换不保证模型立即切换，检查它是否只读取历史。设备不足时去掉批处理命令的 `--config config.local.json --machines 4`，另用空目录即可跑单机回环。

## 4. F 采集正式数据

A 完成 #14 冻结、E 交 #30 恢复记录后再开跑。固定 1 Blob、节点 7594、8 个不同目标、180 ms、每列最多两次请求、每批独立冷启动 100 轮。每组场景与种子轮换策略次序，策略间共用确定性注入延时，实际调度耗时不一定相同。

```powershell
# 第一段优先 mixed，15 批
python -m experiments.batch --config config.local.json --machines 4 --formal --model runs/model.json --out runs/formal-ai --mixed-only
# 第二段补齐 stable 和 jitter，自动跳过已验证的完整组合
python -m experiments.batch --config config.local.json --machines 4 --formal --model runs/model.json --out runs/formal-ai
python -m experiments.aggregate runs/formal-ai
```

- 计划为 3 场景 × 5 策略 × 3 种子（101、202、303）× 100 轮，共 45 批 4500 轮。原四策略基线仍为 36 批 3600 轮，ML 增加 9 批。若单独重跑旧基线，省略 --model，使用全新目录。
- 轮次失败是有效数据。中断后重复同一批处理命令，核对残缺文件仍在、retry_of 指向原编号、完整组合被跳过。不要拼接、删失败或按成绩挑选。预检失败先恢复服务，正式期间不重发。变更版本、模型或区块使用新目录。
- 试验目录和正式目录分别备份。交接至少含 plan.json、model.json、index.jsonl、logs/、health/、异常时的 failures.txt。不要上传本地配置、密钥或未脱敏大日志。
- 载荷、节点停机测试用原 [README](../README.md) 的独立流程。故障演练用普通 sample，不能混进正式索引。

## 5. 模型和评价口径

- 训练脚本用内置延时生成器构造主请求轨迹。训练种子 1001–1012，验证种子 2001–2004，均与正式种子隔离。训练样本仅模拟注入延时，现场出现的主请求失败和系统开销会带来分布差异。报告中区分模拟验证和四机结果。
- 标签是本轮 8 个主请求是否至少一个未通过或超过 100 ms。预测时只读过去已结束轮次的慢响应比例，包括上一轮、最近 5 轮均值、最近 20 轮均值、两均值之差。模型不读场景、轮号、种子或未发生事件。
- 浅层 CART 分类树按 Gini 不纯度分裂，最大深度 3、最小叶子 25，叶子中正例占比为风险估计。阈值按验证集 F1 选择，训练后固定。首轮无预测，等 100 ms。其后风险达到阈值等 50 ms，低于阈值等 100 ms。等待值是上限，主请求全部结束可以提前处理失败列。
- 主指标为按时取齐率、请求数、响应字节和截止截断 P95。另报包含决策时间的取齐率，按同一轮的决策耗时加原取齐时间核算。预测 F1 只反映风险识别，不能代替补取效果。与相同场景、种子的四种基线配对比较，并保留不利结果。
- 主结果按全部轮次计，首轮仅从分类指标中排除。JSONL 保留 decision_ms，ml 另有 risk、risk_threshold、model_id、inference_ms。风险为 null 说明首轮冷启动，任何缺测和失败不得改为成功。

## 6. 收数后各自做什么

| 成员 | 交接与验收 |
|---|---|
| A | 版本表、四机确认、脱敏包及单机 Fabric 结果，交 J 核对 |
| B、E | 发布回执、连通表及故障阶段记录。私下交付对应日志与快照 |
| C、D | 记录实际 codec、摘要机制、异常用例和真实恢复限制 |
| F | 完整批次目录和异常备注。首个完整批次即可交 H、J 复核 |
| G | 比较决策树与原规则的切换轮次，记录 50 ms 选择次数和模型版本 |
| H | 运行 aggregate，按场景与种子比较成功率和请求代价，报告样本量与波动 |
| I | 断网打开 replay.html，检查迟到、重复、失败及同列备用响应，截取对应帧 |
| J | 从干净交付目录独立复算，核对缺失组合、原始行、模型决策与报告摘要 |

正式报告默认在 report/。summary.csv 每批一行，groups.csv 对种子等权汇总，一次观测的标准差为 NA。timing.csv 记录决策耗时、含决策的取齐率和补取量，predictions.csv 记录混淆矩阵与分类指标。coverage.json 列出缺失和排除项。evidence.json 记录报表摘要、区块与模型标识，供[独立许可链实验](../fabric/README.md)使用。离线网页展示已选批次的逐轮记录，未包含故障快照时不要推断全网覆盖。
