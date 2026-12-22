# PeerDAS · [F] 采样批处理、断点续跑与四机正式实验

**负责人：成员 F**　｜　M4 独立采样计时　｜　**验收人：成员 H**

**给成员**　把本文件交给能读取本地仓库的 AI，并发一句「我是成员 F，这次只做 #32。请按文件执行并验证。」后续把编号换成对应任务。仅聊天的 AI 还需要你提供相关源码、运行结果或文件。

**先读**　[全组开发规范](../../AGENTS.md) · [项目说明](../../README.md) · [排期](../team.md) · [接口总表](../interfaces.md)

**本岗位接口**　[检查与快照](../interfaces.md#health) · [采样策略](../interfaces.md#sampling) · [日志字段](../interfaces.md#rounds) · [批次索引](../interfaces.md#batch)

## 给 AI 的工作说明

你协助成员 F 完成区块链导论的 PeerDAS 教学实验。只处理本次指定的一个子 Issue。先读仓库 AGENTS.md、docs/interfaces.md 的本岗位章节、README.md 和 docs/team.md 的 F 小节和协作约定，再看下方对应任务及当前代码。若有 GitHub 读取权限，核对[父任务 #7](https://github.com/weisi9188-dot/BlockChain_Project/issues/7)和指定子任务的最新正文及交接意见。离线可用本文件，初始代码基线为 `27082f3`，标为待实现的接口按当前代码核对。遇到版本差异先说明影响。

- 主要入口为 peerdas/sampler.py、experiments/batch.py（待建）。建议分支为 `codex/member-f-sampler`。先检查当前分支和未提交改动，保留已有工作。与其他成员共享的接口先对齐样例，涉及公共入口和 README 的集成由 A 负责。
- 先简述要交付什么、依赖谁、如何验证，再执行本地可完成的部分。代码改动后在仓库根目录运行相关测试和 `python -m unittest discover -v`，合并前另运行 `python -m peerdas demo --rounds 5`。
- M1/A 运行发布和 P0，M2/E 运行 P1，M3/B 运行 P2，M4/F 负责采样。缺少设备或他人输入时先做本地可验证部分，列明待联调步骤和要向谁索取的材料。不得将回环、样例、理论值写成四机实测，或把计划写成已完成。
- 交付时给出修改文件、实际命令、结果、证据位置、未完成项和接收人，附一段可粘贴的 Issue 评论。没有实际提交就写“未提交”。不公开地址、临时密钥、个人配置或原始大日志。提交、推送、对外发布和关单按成员明确授权执行。交接时使用 AGENTS.md 的五行模板。

## 本岗位容易出错的地方

把 5 行 JSONL 交给 H、I。正式批处理前和 A 确认 #13 检查函数，与 H 的 #42 对齐一条批次索引样例，至少说明运行编号、文件、实验条件、计划轮数和完成状态。试跑、停机与正式数据分开保存。

下文方括号里的字母和数字代表成员与任务顺序。跨人沟通优先使用 GitHub 的 #编号，避免把实验编号 E1–E5 与成员 E 的任务混淆。

## [F1] [#32 生成首份 5 轮采样日志给统计和回放使用](https://github.com/weisi9188-dot/BlockChain_Project/issues/32) · 第 1 天

**起点**　执行 `python -m peerdas demo --scenario mixed --strategy adaptive --rounds 5 --seed 101 --out runs/pilot`。

- [ ] 打开新生成的 JSONL，核对 5 行 run_id 相同、slot 从 0 到 4，每行 targets 有 8 个不同列且含 82。
- [ ] 挑一轮标注 events 中的 column、peer、backup、verified、end_ms、bytes 和 error，请 H 确认单位。

**验收**　用 `python -m peerdas summary 日志路径` 可读回 5 轮，抽查一轮的 requests 等于事件条数。

**交付**　把脱敏小样和字段说明交 H、I，给 A 一份样例路径。

## [F2] [#33 在 M4 连跑 20 轮核查 82 列补取](https://github.com/weisi9188-dot/BlockChain_Project/issues/33) · 第 2 天

**起点**　[E2 · #29](https://github.com/weisi9188-dot/BlockChain_Project/issues/29) 核对健康后，请 E 暂停实验 P1 并保持 P2 在线。

- [ ] 在 M4 执行 `python -m peerdas sample --config config.local.json --scenario lan --strategy 50 --rounds 20 --deadline 1200 --out runs/pilot`。
- [ ] 逐轮筛选 column 为 82 的事件，核对 P1 失败后向 P2 请求的列号、是否验证通过及到达时间。结束后协调 E、A 恢复并重发。

**验收**　交代 20 轮中按时补回、超时和仍缺失各几轮。每轮最多 16 次请求，迟到和重复仍计成本。

**交付**　给 D、E 一条完整补取轨迹及异常列表。该批不纳入正式结果。

## [F3] [#34 实现能跳过完整批次的批量采样脚本](https://github.com/weisi9188-dot/BlockChain_Project/issues/34) · 第 3 天

**起点**　把 README 的对照批次循环移入 `experiments/batch.py`，调用 [A2 · #13](https://github.com/weisi9188-dot/BlockChain_Project/issues/13) 的正式检查和 sampler.run。

- [ ] 生成 stable/jitter/mixed × 50/70/100/adaptive × 101/202/303 共 36 个组合。轮换执行次序，每批清空历史，绑定健康快照及 run_id。
- [ ] 用短批次人为中断一次再续跑。索引记录参数、文件、版本、计划轮次和状态，保留残缺文件并另开新批。

**验收**　续跑跳过已完整批次，重跑未完成组合。每个组合只有一份有效记录，故障与试跑日志不会进入索引。

**交付**　给 H、J 一份小索引、启动及续跑命令。预设正式参数为 1 Blob、8 列、180 ms、每批 100 轮。

## [F4] [#35 执行 36 批正式采样并提交实验 E4 数据索引](https://github.com/weisi9188-dot/BlockChain_Project/issues/35) · 第 4–5 天

**起点**　拿到 [A3 · #14](https://github.com/weisi9188-dot/BlockChain_Project/issues/14) 的版本号和 [E3 · #30](https://github.com/weisi9188-dot/BlockChain_Project/issues/30) 的健康记录后，确认 M4 独立计时、1 Blob、节点 7594。先跑 mixed。

- [ ] 使用 [F3 · #34](https://github.com/weisi9188-dot/BlockChain_Project/issues/34) 脚本跑 3 场景 × 4 策略 × 3 种子，每批 100 轮。保留超时、重复与迟到事件，实验期间不重新发布。
- [ ] 检查每批 slot 连续、run_id 唯一、每轮请求数不超过 16。与 H 对照缺失清单，异常重跑另存。

**验收**　目标 36 批 3600 轮。时间不足先保 mixed 的 12 批 1200 轮，明列缺口。排除试跑与故障数据。

**交付**　交 A、H 批次索引、日志和复跑命令，给 G 自适应日志。另约 [B4 · #19](https://github.com/weisi9188-dot/BlockChain_Project/issues/19)、[E4 · #31](https://github.com/weisi9188-dot/BlockChain_Project/issues/31) 窗口。
