# PeerDAS · [H] 概率对照、批次完整性检查与三张实验图

**负责人：成员 H**　｜　独立开发，无需常驻　｜　**验收人：成员 J**

**给成员**　把本文件交给能读取本地仓库的 AI，并发一句「我是成员 H，这次只做 #40。请按文件执行并验证。」后续把编号换成对应任务。仅聊天的 AI 还需要你提供相关源码、运行结果或文件。

**先读**　[全组开发规范](../../AGENTS.md) · [项目说明](../../README.md) · [排期](../team.md) · [接口总表](../interfaces.md)

**本岗位接口**　[日志字段](../interfaces.md#rounds) · [批次索引](../interfaces.md#batch) · [交付表格](../interfaces.md#reports)

## 给 AI 的工作说明

你协助成员 H 完成区块链导论的 PeerDAS 教学实验。只处理本次指定的一个子 Issue。先读仓库 AGENTS.md、docs/interfaces.md 的本岗位章节、README.md 和 docs/team.md 的 H 小节和协作约定，再看下方对应任务及当前代码。若有 GitHub 读取权限，核对[父任务 #9](https://github.com/weisi9188-dot/BlockChain_Project/issues/9)和指定子任务的最新正文及交接意见。离线可用本文件，初始代码基线为 `27082f3`，标为待实现的接口按当前代码核对。遇到版本差异先说明影响。

- 主要入口为 peerdas/analysis.py、experiments/probability.py、experiments/aggregate.py（待建）。建议分支为 `codex/member-h-analysis`。先检查当前分支和未提交改动，保留已有工作。与其他成员共享的接口先对齐样例，涉及公共入口和 README 的集成由 A 负责。
- 先简述要交付什么、依赖谁、如何验证，再执行本地可完成的部分。代码改动后在仓库根目录运行相关测试和 `python -m unittest discover -v`，合并前另运行 `python -m peerdas demo --rounds 5`。
- M1/A 运行发布和 P0，M2/E 运行 P1，M3/B 运行 P2，M4/F 负责采样。缺少设备或他人输入时先做本地可验证部分，列明待联调步骤和要向谁索取的材料。不得将回环、样例、理论值写成四机实测，或把计划写成已完成。
- 交付时给出修改文件、实际命令、结果、证据位置、未完成项和接收人，附一段可粘贴的 Issue 评论。没有实际提交就写“未提交”。不公开地址、临时密钥、个人配置或原始大日志。提交、推送、对外发布和关单按成员明确授权执行。交接时使用 AGENTS.md 的五行模板。

## 本岗位容易出错的地方

与 F 的 #34 确认索引样例，跟 B 的 #18 确认 CSV 单位。run_id 在同一批的每一轮重复是正常的，轮次用 run_id 与 slot 一起识别。不同文件重复收录同一批才需要排查。

下文方括号里的字母和数字代表成员与任务顺序。跨人沟通优先使用 GitHub 的 #编号，避免把实验编号 E1–E5 与成员 E 的任务混淆。

## [H1] [#40 用一份 5 轮日志确定统计字段和单位](https://github.com/weisi9188-dot/BlockChain_Project/issues/40) · 第 1 天

**起点**　拿 [F1 · #32](https://github.com/weisi9188-dot/BlockChain_Project/issues/32) 的 JSONL，未收到时先执行 `python -m peerdas demo --rounds 5`。打开 `peerdas/analysis.py`。

- [ ] 在 `docs/metrics.md` 写 run_id、slot、seed、scenario、strategy、events 的含义和时间、字节单位。
- [ ] 手算 5 轮的成功轮数除以总轮数、总请求数除以总轮数，再执行 `python -m peerdas summary 日志路径` 核对。

**验收**　手算与脚本在显示精度内一致。失败和超时计入分母，P95 标清按截止时间截断，重复响应计成本。

**交付**　给 F、I 字段表和复算示例，写明使用的 run_id。

## [H2] [#41 输出 8 组理论概率和模拟概率对照](https://github.com/weisi9188-dot/BlockChain_Project/issues/41) · 第 2 天

**起点**　在仓库根目录运行 `python -m experiments.probability --trials 100000 --seed 7594 > probability.csv`。

- [ ] 核对可取列数 128、100、64、63 各有目标数 8、16 两行，记录试验次数及种子。
- [ ] 用 C(A,k)/C(128,k) 独立核算一行，另列理论值和观测值的绝对差。

**验收**　共 8 行，128 列可取时两行均为 1。零次命中保留观测值 0，并注明理论值可能非零。

**交付**　交 J 一份实验 E2 表和命令，标明这是离线随机可取集合实验。

## [H3] [#42 拦截重复批次、缺轮和缺失实验组合](https://github.com/weisi9188-dot/BlockChain_Project/issues/42) · 第 3 天

**起点**　新建 `experiments/aggregate.py`，复用 analysis.summarize。先用 [F3 · #34](https://github.com/weisi9188-dot/BlockChain_Project/issues/34) 小索引或自行构造短日志。

- [ ] 按 run_id 与 slot 核对轮次，再按场景、策略、种子核对 36 个组合。区分重复文件、重跑和已选中的有效批次。
- [ ] 分别准备缺一轮、重复 run_id、同条件两份有效批次、缺一个组合四种输入，再试一份正常数据。

**验收**　能列出四类异常和对应文件或组合。残缺批次不进入均值，缺失组合不补零，正常数据按种子输出。

**交付**　给 F 异常清单示例，给 J 一条从索引生成表格的命令。

## [H4] [#43 生成三张实验图和可复算的源表](https://github.com/weisi9188-dot/BlockChain_Project/issues/43) · 第 4–5 天

**起点**　收 [B4 · #19](https://github.com/weisi9188-dot/BlockChain_Project/issues/19) 的载荷 CSV、[H2 · #41](https://github.com/weisi9188-dot/BlockChain_Project/issues/41) 的概率表、[F4 · #35](https://github.com/weisi9188-dot/BlockChain_Project/issues/35) 的批次索引。缺少某一项时先做已齐的图。

- [ ] 输出三张图，分别展示各 Blob 数下的载荷、理论与模拟概率、不同策略的取齐率和平均请求数。每张图保留对应 CSV。
- [ ] 策略结果按场景和种子先分组，再给均值与波动。标注单位、样本数及缺测，单机与四机数据分开。

**验收**　三张图能追溯到源表和运行编号。抽查一个策略的数值，J 能用一条命令重建对应表。

**交付**　第 4 天先给 J 样表，第 5 天给 A 三张图、CSV、复算命令及实际覆盖范围。
