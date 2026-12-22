# PeerDAS · [E] 四机网络联调与 P1、P2 顺序停机实验

**负责人：成员 E**　｜　M2 保管 P1　｜　**验收人：成员 A**

**给成员**　把本文件交给能读取本地仓库的 AI，并发一句「我是成员 E，这次只做 #28。请按文件执行并验证。」后续把编号换成对应任务。仅聊天的 AI 还需要你提供相关源码、运行结果或文件。

**先读**　[全组开发规范](../../AGENTS.md) · [项目说明](../../README.md) · [排期](../team.md) · [接口总表](../interfaces.md)

**本岗位接口**　[服务接口](../interfaces.md#http) · [检查与快照](../interfaces.md#health)

## 给 AI 的工作说明

你协助成员 E 完成区块链导论的 PeerDAS 教学实验。只处理本次指定的一个子 Issue。先读仓库 AGENTS.md、docs/interfaces.md 的本岗位章节、README.md 和 docs/team.md 的 E 小节和协作约定，再看下方对应任务及当前代码。若有 GitHub 读取权限，核对[父任务 #6](https://github.com/weisi9188-dot/BlockChain_Project/issues/6)和指定子任务的最新正文及交接意见。离线可用本文件，初始代码基线为 `27082f3`，标为待实现的接口按当前代码核对。遇到版本差异先说明影响。

- 主要入口为 peerdas/network.py、peerdas/topology.py、docs/network.md（待建）。建议分支为 `codex/member-e-network`。先检查当前分支和未提交改动，保留已有工作。与其他成员共享的接口先对齐样例，涉及公共入口和 README 的集成由 A 负责。
- 先简述要交付什么、依赖谁、如何验证，再执行本地可完成的部分。代码改动后在仓库根目录运行相关测试和 `python -m unittest discover -v`，合并前另运行 `python -m peerdas demo --rounds 5`。
- M1/A 运行发布和 P0，M2/E 运行 P1，M3/B 运行 P2，M4/F 负责采样。缺少设备或他人输入时先做本地可验证部分，列明待联调步骤和要向谁索取的材料。不得将回环、样例、理论值写成四机实测，或把计划写成已完成。
- 交付时给出修改文件、实际命令、结果、证据位置、未完成项和接收人，附一段可粘贴的 Issue 评论。没有实际提交就写“未提交”。不公开地址、临时密钥、个人配置或原始大日志。提交、推送、对外发布和关单按成员明确授权执行。交接时使用 AGENTS.md 的五行模板。

## 本岗位容易出错的地方

先和 A、F、I 约定快照样例。现有 health 返回 peer、count、block_id，阶段、在线状态、run_id 需在记录时关联。停机需约定窗口，只操作本组实验服务，结束后重启并通知 A 重发。

下文方括号里的字母和数字代表成员与任务顺序。跨人沟通优先使用 GitHub 的 #编号，避免把实验编号 E1–E5 与成员 E 的任务混淆。

## [E1] [#28 打通 M4 到三台保管服务的连接](https://github.com/weisi9188-dot/BlockChain_Project/issues/28) · 第 1 天

**起点**　按 README 的四机部署操作，先在 `docs/network.md` 写下角色及端口。仅用可信实验局域网。

- [ ] 协调 A、B 启动 P0、P2，在 M2 启动 P1。地址和临时密钥私下交接，M4 只需本地配置。
- [ ] 请 M4 运行 `python -m peerdas health --config config.local.json`。记录各节点能否响应，区分尚未发布和连接失败。

**验收**　三台服务均能被 M4 访问。设备不足时可临时合并进程，记录实际机器数和待补联调项。

**交付**　把脱敏连通表给 A、F。文档仅用占位地址，补充三机备用部署方式。

## [E2] [#29 核验三份健康记录和 403、404 返回值](https://github.com/weisi9188-dot/BlockChain_Project/issues/29) · 第 2 天

**起点**　在 A 发布同一区块后取一次 health 输出。与 [B2 · #17](https://github.com/weisi9188-dot/BlockChain_Project/issues/17) 核对每列的两个来源。

- [ ] 检查 P0/P1/P2 的 peer、count、block_id，保存去地址的快照。
- [ ] 在本机实验服务测试错误发布密钥返回 403，向 P0 请求未分配的 82 列返回 404。核对原区块仍可读取。

**验收**　列数为 85/86/85，区块标识相同且非空，两个异常请求均按预期被拒绝。

**交付**　交 A、F 健康快照和两项状态码，给 I 说明快照字段。

## [E3] [#30 核对注入延时并演练重启后重新发布](https://github.com/weisi9188-dot/BlockChain_Project/issues/30) · 第 3 天

**起点**　使用 [G2 · #37](https://github.com/weisi9188-dot/BlockChain_Project/issues/37) 给出的固定延时表，选 82 列的主备请求作为样例。

- [ ] 把 F 的 events 中 delay_ms 同样例逐项比较，另记 end_ms 减 start_ms 的实测值。
- [ ] 在联调窗口重启本组 P1，观察空状态，让 A 向三个服务重新发布，随后再跑 health。

**验收**　计划延时与日志一致。实测耗时单列说明。重发后区块一致、列数恢复，F 能重新采样。

**交付**　给 F 一份核对表，在 `docs/network.md` 写明重启、超时排查和恢复步骤。

## [E4] [#31 完成 P1、P2 依次停机及恢复演练](https://github.com/weisi9188-dot/BlockChain_Project/issues/31) · 第 4–5 天

**起点**　与 F 约定独立窗口，确认常规批次已暂停。M4 用 `python -m peerdas sample --config config.local.json --scenario lan --strategy 50 --node-id 7594 --rounds 1 --deadline 1200 --out runs/failure`。

- [ ] 全在线运行一次，停本组 P1 后再跑，保持 P1 停止并请 B 停 P2 后再跑。每次保存带阶段和 run_id 的状态、日志。
- [ ] 重启 P1、P2，请 A 重发，再核对 health 和同一命令。

**验收**　三阶段覆盖预期 128/128/85，目标预期 8/8、8/8、7/8，最后缺 82。复原后预期 8/8，若有偏差附事件原因。

**交付**　给 I 三阶段快照与对应日志，向 A 交恢复记录。故障数据单独保存。
