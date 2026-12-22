# PeerDAS · [B] 区块分发与全量下载、8 列采样的载荷对照

**负责人：成员 B**　｜　M3 保管 P2　｜　**验收人：成员 H**

**给成员**　把本文件交给能读取本地仓库的 AI，并发一句「我是成员 B，这次只做 #16。请按文件执行并验证。」后续把编号换成对应任务。仅聊天的 AI 还需要你提供相关源码、运行结果或文件。

**先读**　[全组开发规范](../../AGENTS.md) · [项目说明](../../README.md) · [排期](../team.md) · [接口总表](../interfaces.md)

**本岗位接口**　[区块和列](../interfaces.md#block) · [交付表格](../interfaces.md#reports)

## 给 AI 的工作说明

你协助成员 B 完成区块链导论的 PeerDAS 教学实验。只处理本次指定的一个子 Issue。先读仓库 AGENTS.md、docs/interfaces.md 的本岗位章节、README.md 和 docs/team.md 的 B 小节和协作约定，再看下方对应任务及当前代码。若有 GitHub 读取权限，核对[父任务 #3](https://github.com/weisi9188-dot/BlockChain_Project/issues/3)和指定子任务的最新正文及交接意见。离线可用本文件，初始代码基线为 `27082f3`，标为待实现的接口按当前代码核对。遇到版本差异先说明影响。

- 主要入口为 peerdas/publisher.py、peerdas/topology.py、experiments/payload.py（待建）。建议分支为 `codex/member-b-payload`。先检查当前分支和未提交改动，保留已有工作。与其他成员共享的接口先对齐样例，涉及公共入口和 README 的集成由 A 负责。
- 先简述要交付什么、依赖谁、如何验证，再执行本地可完成的部分。代码改动后在仓库根目录运行相关测试和 `python -m unittest discover -v`，合并前另运行 `python -m peerdas demo --rounds 5`。
- M1/A 运行发布和 P0，M2/E 运行 P1，M3/B 运行 P2，M4/F 负责采样。缺少设备或他人输入时先做本地可验证部分，列明待联调步骤和要向谁索取的材料。不得将回环、样例、理论值写成四机实测，或把计划写成已完成。
- 交付时给出修改文件、实际命令、结果、证据位置、未完成项和接收人，附一段可粘贴的 Issue 评论。没有实际提交就写“未提交”。不公开地址、临时密钥、个人配置或原始大日志。提交、推送、对外发布和关单按成员明确授权执行。交接时使用 AGENTS.md 的五行模板。

## 本岗位容易出错的地方

先让 C、D 拿到同一组清单，再与 H 确认 CSV 示例。模拟列总大小不能当原文大小。测量未覆盖的字段填 NA。与 E 的 #31、F 的 #35 错开重新发布窗口。

下文方括号里的字母和数字代表成员与任务顺序。跨人沟通优先使用 GitHub 的 #编号，避免把实验编号 E1–E5 与成员 E 的任务混淆。

## [B1] [#16 生成 1、3、6 Blob 的区块清单样例](https://github.com/weisi9188-dot/BlockChain_Project/issues/16) · 第 1 天

**起点**　在 `peerdas/publisher.py` 找到 `make_block(blobs, seed)`，固定 seed 为 7594。

- [ ] 分别调用 1、3、6 Blob，保存 codec、block_id、列数、单列长度和一个列摘要。
- [ ] 用同一参数重复生成，比较清单和列数据，记录生成命令。

**验收**　每档都有 128 列，当前模拟模式单列分别为 2048、6144、12288 字节，同参数复跑一致。

**交付**　把三个小样和命令给 C、D，附样例所在路径。无需上传整块数据。

## [B2] [#17 核对 P2 的 85 列和全网双副本分布](https://github.com/weisi9188-dot/BlockChain_Project/issues/17) · 第 2 天

**起点**　打开 `peerdas/topology.py` 的 holders 和 `peerdas/publisher.py` 的 publish。M3 按 README 启动 P2。

- [ ] 枚举列 0–127，按主备统计每个节点的预期列号。与 E 核对 M1 发布后的三个服务回执和实际取列结果。
- [ ] 运行 `python -m unittest tests.test_lab.HttpTests.test_placement_and_wrong_block -v`，记录分发结束时间与 block_id。

**验收**　每列恰有两台不同机器保管，P0/P1/P2 分别为 85/86/85 列。任一回执失败则标记本次无效。

**交付**　交 A、E 一张分布表和脱敏回执。[E4 · #31](https://github.com/weisi9188-dot/BlockChain_Project/issues/31) 时按 E 指令停启 P2。

## [B3] [#18 实现全量下载与 8 列采样的字节计数脚本](https://github.com/weisi9188-dot/BlockChain_Project/issues/18) · 第 3 天

**起点**　新建 `experiments/payload.py`，拿 [B1 · #16](https://github.com/weisi9188-dot/BlockChain_Project/issues/16) 的 1 Blob 样例先跑一轮。

- [ ] 隔离全量对照进程和采样进程。全量路径传输原始数据，采样只访问目标列。模拟模式使用等长基准并标注。
- [ ] 每次输出一行 CSV，写入 blobs、mode、trial、payload_bytes、proof_bytes、duplicate_bytes、response_bytes，未测项记 NA。

**验收**　1 Blob 的全量基准为 131072 字节，8 列纯载荷为 16384 字节。重复返回单计，注明响应体与网卡流量的区别。

**交付**　把脚本、两行样例和运行命令给 F、H，说明各列单位和是否包含校验材料。

## [B4] [#19 跑完 120 次载荷对照并交付实验 E1 表格](https://github.com/weisi9188-dot/BlockChain_Project/issues/19) · 第 4–5 天

**起点**　用 [B3 · #18](https://github.com/weisi9188-dot/BlockChain_Project/issues/18) 脚本和 F 约好 M4 测量窗口，与正式策略实验错开。

- [ ] 依次发布 1、3、6 Blob，每档做 20 次全量下载和 20 次 8 列采样。切换前确认上一档已结束。
- [ ] 按 blobs、mode、trial 查重，核算 1 Blob 的一对记录。结束后恢复正式采样需要的 1 Blob，并核对健康状态。

**验收**　目标为 6 组各 20 行。缺测单列原因，保留实际读数和编码模式。

**交付**　交 H 脱敏 CSV、字节口径和一条复算示例，在本单附六组计数。
