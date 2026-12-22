# PeerDAS · [J] 独立复现、集成验收与缺陷回归

**负责人：成员 J**　｜　离线复核，额外电脑可选　｜　**验收人：成员 A**

**给成员**　把本文件交给能读取本地仓库的 AI，并发一句「我是成员 J，这次只做 #48。请按文件执行并验证。」后续把编号换成对应任务。仅聊天的 AI 还需要你提供相关源码、运行结果或文件。

**先读**　[全组开发规范](../../AGENTS.md) · [项目说明](../../README.md) · [排期](../team.md) · [接口总表](../interfaces.md)

**本岗位接口**　[区块和列](../interfaces.md#block) · [批次索引](../interfaces.md#batch) · [交付表格](../interfaces.md#reports)

## 给 AI 的工作说明

你协助成员 J 完成区块链导论的 PeerDAS 教学实验。只处理本次指定的一个子 Issue。先读仓库 AGENTS.md、docs/interfaces.md 的本岗位章节、README.md 和 docs/team.md 的 J 小节和协作约定，再看下方对应任务及当前代码。若有 GitHub 读取权限，核对[父任务 #11](https://github.com/weisi9188-dot/BlockChain_Project/issues/11)和指定子任务的最新正文及交接意见。离线可用本文件，初始代码基线为 `27082f3`，标为待实现的接口按当前代码核对。遇到版本差异先说明影响。

- 主要入口为 docs/reproduction.md、tests/test_acceptance.py（均待建）。建议分支为 `codex/member-j-acceptance`。先检查当前分支和未提交改动，保留已有工作。与其他成员共享的接口先对齐样例，涉及公共入口和 README 的集成由 A 负责。
- 先简述要交付什么、依赖谁、如何验证，再执行本地可完成的部分。代码改动后在仓库根目录运行相关测试和 `python -m unittest discover -v`，合并前另运行 `python -m peerdas demo --rounds 5`。
- M1/A 运行发布和 P0，M2/E 运行 P1，M3/B 运行 P2，M4/F 负责采样。缺少设备或他人输入时先做本地可验证部分，列明待联调步骤和要向谁索取的材料。不得将回环、样例、理论值写成四机实测，或把计划写成已完成。
- 交付时给出修改文件、实际命令、结果、证据位置、未完成项和接收人，附一段可粘贴的 Issue 评论。没有实际提交就写“未提交”。不公开地址、临时密钥、个人配置或原始大日志。提交、推送、对外发布和关单按成员明确授权执行。交接时使用 AGENTS.md 的五行模板。

## 本岗位容易出错的地方

先从 README 独立复跑。向 C、D 要实际启用的模式，向 F、H 要索引样例和统计命令。保留失败证据并交对应成员修复。最终复算使用 A 提供的脱敏包，不借用开发目录中的其他文件。

下文方括号里的字母和数字代表成员与任务顺序。跨人沟通优先使用 GitHub 的 #编号，避免把实验编号 E1–E5 与成员 E 的任务混淆。

## [J1] [#48 建立独立验收表并明确需要哪些证据](https://github.com/weisi9188-dot/BlockChain_Project/issues/48) · 第 1 天

**起点**　新建 `docs/reproduction.md`，对照 README 的当前能力和实验指标。

- [ ] 为环境、采样、纠删码、列校验、日志完整性、统计复算各建一行。列出负责人、命令、预期、实测、证据、复测状态。
- [ ] 填写已知基准，包含 128 列、8 个目标、双副本与 64 列恢复目标。给模拟列、可信清单、真实恢复分别列明所需证据。

**验收**　尚未测试的内容标为待测。真实恢复需逐字节一致，单次取齐不能作为全网可恢复证据。

**交付**　将验收表链接给 A、C、D、H，明确各人需要交来的文件。

## [J2] [#49 从全新目录重跑 README 的最短流程](https://github.com/weisi9188-dot/BlockChain_Project/issues/49) · 第 2 天

**起点**　在新目录克隆仓库，不复制开发者本地配置。记录 `git rev-parse --short HEAD` 和 `python --version`。

- [ ] 在仓库根目录逐条执行 `python -m unittest discover -v` 和 `python -m peerdas demo --rounds 5`。
- [ ] 用 `python -m peerdas summary 日志路径` 复算刚才的输出。把缺依赖、路径错误或说明不一致逐条记入 [J1 · #48](https://github.com/weisi9188-dot/BlockChain_Project/issues/48) 表。

**验收**　干净环境下得到测试结果和 5 轮日志，summary 与 demo 的取齐率、平均请求数一致。若失败附最短复现步骤。

**交付**　给 A 版本、命令、预期和实测差异，修复后在相同条件下复测。

## [J3] [#50 补充跨模块异常输入的验收测试](https://github.com/weisi9188-dot/BlockChain_Project/issues/50) · 第 3 天

**起点**　新建 `tests/test_acceptance.py`，复用 [D1 · #24](https://github.com/weisi9188-dot/BlockChain_Project/issues/24) 小样、[C3 · #22](https://github.com/weisi9188-dot/BlockChain_Project/issues/22) 的模式说明与 [H3 · #42](https://github.com/weisi9188-dot/BlockChain_Project/issues/42) 的短日志。

- [ ] 构造缺目标列、坏列和中断日志。断言前两项不能被计作按时取齐，后一项不能计为完整批次。
- [ ] 加测重复日志、缺失策略组合及仅模拟数据却声明真实恢复的情况。尚无法自动检查的声明在 [J1 · #48](https://github.com/weisi9188-dot/BlockChain_Project/issues/48) 表人工核对。

**验收**　运行 `python -m unittest tests.test_acceptance -v`，逐项附结果，区分自动测试、人工检查与待实现项。

**交付**　把最短失败样例分别给 C、D、F、H 中对应成员，在本单写明复测状态。

## [J4] [#51 从脱敏交付包独立复算一张核心结果表](https://github.com/weisi9188-dot/BlockChain_Project/issues/51) · 第 4–5 天

**起点**　第 4 天从 [F4 · #35](https://github.com/weisi9188-dot/BlockChain_Project/issues/35) 索引抽一个完整批次，拿 [H3 · #42](https://github.com/weisi9188-dot/BlockChain_Project/issues/42) 的命令。第 5 天仅使用 [A4 · #15](https://github.com/weisi9188-dot/BlockChain_Project/issues/15) 的候选交付包。

- [ ] 核查提交号、配置和 100 轮连续性。独立统计成功轮数及总请求数，除以全部轮数后与 [H4 · #43](https://github.com/weisi9188-dot/BlockChain_Project/issues/43) 结果核对。
- [ ] 在空目录重新生成一张核心表，逐行核对组合和数值。检查包内没有密钥、本地配置、个人路径或未脱敏日志。

**验收**　记录命令、运行编号、预期、实测和差异。每个未解决问题有责任编号与复现步骤，缺少数据时据实标注。

**交付**　在最终打包前给 A 通过项、未解决项与复算表，给 H 核对差异。
