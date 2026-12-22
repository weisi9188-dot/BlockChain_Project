# PeerDAS · [C] 接入纠删码并验证 63 列与 64 列恢复边界

**负责人：成员 C**　｜　独立开发，无需常驻　｜　**验收人：成员 B**

**给成员**　把本文件交给能读取本地仓库的 AI，并发一句「我是成员 C，这次只做 #20。请按文件执行并验证。」后续把编号换成对应任务。仅聊天的 AI 还需要你提供相关源码、运行结果或文件。

**先读**　[全组开发规范](../../AGENTS.md) · [项目说明](../../README.md) · [排期](../team.md) · [接口总表](../interfaces.md)

**本岗位接口**　[区块和列](../interfaces.md#block) · [交付表格](../interfaces.md#reports)

## 给 AI 的工作说明

你协助成员 C 完成区块链导论的 PeerDAS 教学实验。只处理本次指定的一个子 Issue。先读仓库 AGENTS.md、docs/interfaces.md 的本岗位章节、README.md 和 docs/team.md 的 C 小节和协作约定，再看下方对应任务及当前代码。若有 GitHub 读取权限，核对[父任务 #4](https://github.com/weisi9188-dot/BlockChain_Project/issues/4)和指定子任务的最新正文及交接意见。离线可用本文件，初始代码基线为 `27082f3`，标为待实现的接口按当前代码核对。遇到版本差异先说明影响。

- 主要入口为 peerdas/coding.py、tests/test_coding.py（待建）、experiments/recovery.py（待建）。建议分支为 `codex/member-c-codec`。先检查当前分支和未提交改动，保留已有工作。与其他成员共享的接口先对齐样例，涉及公共入口和 README 的集成由 A 负责。
- 先简述要交付什么、依赖谁、如何验证，再执行本地可完成的部分。代码改动后在仓库根目录运行相关测试和 `python -m unittest discover -v`，合并前另运行 `python -m peerdas demo --rounds 5`。
- M1/A 运行发布和 P0，M2/E 运行 P1，M3/B 运行 P2，M4/F 负责采样。缺少设备或他人输入时先做本地可验证部分，列明待联调步骤和要向谁索取的材料。不得将回环、样例、理论值写成四机实测，或把计划写成已完成。
- 交付时给出修改文件、实际命令、结果、证据位置、未完成项和接收人，附一段可粘贴的 Issue 评论。没有实际提交就写“未提交”。不公开地址、临时密钥、个人配置或原始大日志。提交、推送、对外发布和关单按成员明确授权执行。交接时使用 AGENTS.md 的五行模板。

## 本岗位容易出错的地方

当前 recover 尚未实现。先和 B、D 对齐分片长度、编号、编码模式和错误返回。只在外部测试用原文核对。普通纠删码实验不可宣称兼容以太坊 KZG。库未接通时如实标明未测。

下文方括号里的字母和数字代表成员与任务顺序。跨人沟通优先使用 GitHub 的 #编号，避免把实验编号 E1–E5 与成员 E 的任务混淆。

## [C1] [#20 确定编码库和分片接口](https://github.com/weisi9188-dot/BlockChain_Project/issues/20) · 第 1 天

**起点**　读 `peerdas/coding.py` 的 encode、recover 和 [B1 · #16](https://github.com/weisi9188-dot/BlockChain_Project/issues/16) 的样例。标准纠删码库试接限时两小时。

- [ ] 用一份已知原文试跑库的最小示例，记录库名、版本、安装命令与支持的分片规模。
- [ ] 写清输入字节、128 列编号、恢复函数参数和出错方式，保留 `synthetic-v1` 供其他人联调。

**验收**　B、D 能依接口生成或读取示例。若库不可用，留下错误摘要并立即告诉 A，先做门槛测试。

**交付**　贴接口示例和选型结论，明确后续使用的模式。

## [C2] [#21 让 64 个不同有效分片恢复一份已知原文](https://github.com/weisi9188-dot/BlockChain_Project/issues/21) · 第 2 天

**起点**　按 [C1 · #20](https://github.com/weisi9188-dot/BlockChain_Project/issues/20) 接口修改 `peerdas/coding.py`。使用独立测试原文，解码器只能收到编号和分片。

- [ ] 将原文编码成 128 列，取包含校验分片的 64 个不同列，打乱后交给恢复函数。
- [ ] 用外部测试逐字节比较原文，再去掉一列重试。禁止解码函数读取原文或生成种子。

**验收**　真实模式下 64 列完全一致，63 列明确拒绝。若仅有模拟门槛，记录阻塞并标记真实恢复未完成。

**交付**　给 B 一条可重复命令和成功或失败输出。模拟结果不得标成解码成功。

## [C3] [#22 补齐 63 列、重复列和乱序列的回归测试](https://github.com/weisi9188-dot/BlockChain_Project/issues/22) · 第 3 天

**起点**　新建 `tests/test_coding.py`，复用 [C2 · #21](https://github.com/weisi9188-dot/BlockChain_Project/issues/21) 的小样。

- [ ] 分别构造 63 个不同列、63 个不同列加一份重复、64 个乱序有效列，先统计不同编号。
- [ ] 执行 `python -m unittest tests.test_coding -v`，请 B 在另一台设备运行同一命令。

**验收**　两组只有 63 个不同列的输入均不能恢复。乱序结果在真实模式逐字节比对，模拟模式明确标为跳过真实解码。

**交付**　附两台机器的测试摘要及依赖版本，给 J 说明跳过项。

## [C4] [#23 完成 20 组恢复边界实验并整理实验 E3 结果](https://github.com/weisi9188-dot/BlockChain_Project/issues/23) · 第 4–5 天

**起点**　建立 `experiments/recovery.py`，复用 [C3 · #22](https://github.com/weisi9188-dot/BlockChain_Project/issues/22) 的取列和比对逻辑。

- [ ] 固定并记录抽样种子，分别抽 10 组 63 列、10 组 64 列。计时只覆盖恢复调用。
- [ ] 逐组写出模式、种子、不同有效列数、耗时、字节一致性、失败原因。原文只供外部比对。

**验收**　两档各 10 行，成功数可由逐行比对得到。门槛模拟时耗时和真实比对填未测，另列未实现项。

**交付**　交 B、J 结果表、依赖版本和复跑命令，附一组可核查的列号。
