> **当前工作范围已调整**　按 [V2 交接表](../study.md) 核实授权、撤销、坏列与服务记录。KZG 仅作[理论说明](../study-theory.md)，无需对接证明库。

# PeerDAS · [D] 列校验、异常样本与验证边界测试

**负责人：成员 D**　｜　独立开发，无需常驻　｜　**验收人：成员 F**

**给成员**　把本文件交给能读取本地仓库的 AI，并发一句「我是成员 D，这次只做 #24。请按文件执行并验证。」后续把编号换成对应任务。仅聊天的 AI 还需要你提供相关源码、运行结果或文件。

**先读**　[全组开发规范](../../AGENTS.md) · [项目说明](../../README.md) · [排期](../team.md) · [接口总表](../interfaces.md)

**本岗位接口**　[区块和列](../interfaces.md#block) · [服务接口](../interfaces.md#http) · [日志字段](../interfaces.md#rounds)

## 给 AI 的工作说明

你协助成员 D 完成区块链导论的 PeerDAS 教学实验。只处理本次指定的一个子 Issue。先读仓库 AGENTS.md、docs/interfaces.md 的本岗位章节、README.md 和 docs/team.md 的 D 小节和协作约定，再看下方对应任务及当前代码。若有 GitHub 读取权限，核对[父任务 #5](https://github.com/weisi9188-dot/BlockChain_Project/issues/5)和指定子任务的最新正文及交接意见。离线可用本文件，初始代码基线为 `27082f3`，标为待实现的接口按当前代码核对。遇到版本差异先说明影响。

- 主要入口为 peerdas/verify.py、tests/test_verify.py（待建）。建议分支为 `member-d-verification`。先检查当前分支和未提交改动，保留已有工作。与其他成员共享的接口先对齐样例，涉及公共入口和 README 的集成由 A 负责。
- 先简述要交付什么、依赖谁、如何验证，再执行本地可完成的部分。代码改动后在仓库根目录运行相关测试和 `python -m unittest discover -v`，合并前另运行 `python -m peerdas demo --rounds 5`。
- M1/A 运行发布和 P0，M2/E 运行 P1，M3/B 运行 P2，M4/F 负责采样。缺少设备或他人输入时先做本地可验证部分，列明待联调步骤和要向谁索取的材料。不得将回环、样例、理论值写成四机实测，或把计划写成已完成。
- 交付时给出修改文件、实际命令、结果、证据位置、未完成项和接收人，附一段可粘贴的 Issue 评论。没有实际提交就写“未提交”。不公开地址、临时密钥、个人配置或原始大日志。提交、推送、对外发布和关单按成员明确授权执行。交接时使用 AGENTS.md 的五行模板。

## 本岗位容易出错的地方

校验函数只处理给定清单下的列。清单自洽检查和 HTTP 拒绝分别在采样入口、服务端验证。给 F 的样例应含目标列号、预期判断和对应清单。涉及服务端改动先对接 E。

下文方括号里的字母和数字代表成员与任务顺序。跨人沟通优先使用 GitHub 的 #编号，避免把实验编号 E1–E5 与成员 E 的任务混淆。

## [D1] [#24 给采样端准备四种列校验样本](https://github.com/weisi9188-dot/BlockChain_Project/issues/24) · 第 1 天

**起点**　从 `tests/test_lab.py` 的 test_manifest 开始，在 `tests/test_verify.py` 增加可复用的小样生成函数。

- [ ] 用 make_block 生成两个不同种子的区块。取正常列、换成相邻列、改动一个字节、旧区块列各一份。
- [ ] 针对当前清单调用 `valid_column`，分别记录目标列号、输入来源、预期值和实际值。

**验收**　同一目标下只有正确载荷通过，其余三份都不能当作当前有效列。

**交付**　给 F 样本生成函数和四行预期结果，附 `python -m unittest tests.test_verify -v` 输出。

## [D2] [#25 测试越界列、截断载荷和清单不一致](https://github.com/weisi9188-dot/BlockChain_Project/issues/25) · 第 2 天

**起点**　打开 `peerdas/verify.py` 和 [D1 · #24](https://github.com/weisi9188-dot/BlockChain_Project/issues/24) 的测试文件。

- [ ] 新增列号 -1、128、载荷少 1 字节、摘要改变但 block_id 未更新四种情况。
- [ ] 分别核对 valid_column 与清单入口的检查。旧区块请求复用 `python -m unittest tests.test_lab.HttpTests.test_placement_and_wrong_block -v`。

**验收**　各异常均被正确拒绝且无未捕获异常。用表格标明客户端、服务端或清单入口各自拒绝哪一项。

**交付**　把验收表和测试提交号交 E、F，服务端改动与 E 协调。

## [D3] [#26 写清当前版本能验证哪些数据](https://github.com/weisi9188-dot/BlockChain_Project/issues/26) · 第 3 天

**起点**　向 C 确认实际编码模式，检查 `peerdas/verify.py` 使用的校验函数。

- [ ] 在 `docs/verification.md` 记录可信清单的来源假设、列编号和长度检查、摘要比对以及旧区块拒绝位置。
- [ ] 若已接入标准 KZG 库，附库版本和有效、无效样例测试。否则明确当前只有可信清单下的 SHA-256 校验。

**验收**　读者能区分列内容与清单一致、清单来源可信、KZG 验证三件事。每个已实现项能指向一项测试。

**交付**　交 A、J 文档链接和实际模式，用于版本表与验收。

## [D4] [#27 验证坏主份可补取、两份都坏时仍缺列](https://github.com/weisi9188-dot/BlockChain_Project/issues/27) · 第 4–5 天

**起点**　在本地测试中复用 [D1 · #24](https://github.com/weisi9188-dot/BlockChain_Project/issues/24) 样例，和 F 对照 `peerdas/sampler.py` 的 events。

- [ ] 以 82 列为例，在测试替身中让主份无效、备用有效，再让两个来源都无效。保留两轮记录。
- [ ] 检查 verified、error、backup、valid_count 和 missing。旧区块样例也不得增加有效列数。

**验收**　宽松截止内第一轮由 P2 补回且只计一次，第二轮 missing 含 82，失败请求仍计入成本。

**交付**　给 E、F 两份脱敏事件和复现命令，在本单附断言结果。
