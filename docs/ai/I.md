# PeerDAS · [I] 128 列可视化及逐轮离线日志回放

**负责人：成员 I**　｜　独立开发，无需常驻　｜　**验收人：成员 E**

**给成员**　把本文件交给能读取本地仓库的 AI，并发一句「我是成员 I，这次只做 #44。请按文件执行并验证。」后续把编号换成对应任务。仅聊天的 AI 还需要你提供相关源码、运行结果或文件。

**先读**　[全组开发规范](../../AGENTS.md) · [项目说明](../../README.md) · [排期](../team.md) · [接口总表](../interfaces.md)

**本岗位接口**　[检查与快照](../interfaces.md#health) · [日志字段](../interfaces.md#rounds)

## 给 AI 的工作说明

你协助成员 I 完成区块链导论的 PeerDAS 教学实验。只处理本次指定的一个子 Issue。先读仓库 AGENTS.md、docs/interfaces.md 的本岗位章节、README.md 和 docs/team.md 的 I 小节和协作约定，再看下方对应任务及当前代码。若有 GitHub 读取权限，核对[父任务 #10](https://github.com/weisi9188-dot/BlockChain_Project/issues/10)和指定子任务的最新正文及交接意见。离线可用本文件，初始代码基线为 `27082f3`，标为待实现的接口按当前代码核对。遇到版本差异先说明影响。

- 主要入口为 dashboard/（待建），参考 peerdas/sampler.py 和 peerdas/topology.py。建议分支为 `codex/member-i-replay`。先检查当前分支和未提交改动，保留已有工作。与其他成员共享的接口先对齐样例，涉及公共入口和 README 的集成由 A 负责。
- 先简述要交付什么、依赖谁、如何验证，再执行本地可完成的部分。代码改动后在仓库根目录运行相关测试和 `python -m unittest discover -v`，合并前另运行 `python -m peerdas demo --rounds 5`。
- M1/A 运行发布和 P0，M2/E 运行 P1，M3/B 运行 P2，M4/F 负责采样。缺少设备或他人输入时先做本地可验证部分，列明待联调步骤和要向谁索取的材料。不得将回环、样例、理论值写成四机实测，或把计划写成已完成。
- 交付时给出修改文件、实际命令、结果、证据位置、未完成项和接收人，附一段可粘贴的 Issue 评论。没有实际提交就写“未提交”。不公开地址、临时密钥、个人配置或原始大日志。提交、推送、对外发布和关单按成员明确授权执行。交接时使用 AGENTS.md 的五行模板。

## 本岗位容易出错的地方

先用 F 的 #32 或本地 demo 日志。向 E 的 #29、#31 要带阶段的快照，向 A 核对副本版本。8 个目标列的采样结果无法推出全网覆盖。快照缺失时显示未知。

下文方括号里的字母和数字代表成员与任务顺序。跨人沟通优先使用 GitHub 的 #编号，避免把实验编号 E1–E5 与成员 E 的任务混淆。

## [I1] [#44 用固定样例画出 128 列和 8 个目标列](https://github.com/weisi9188-dot/BlockChain_Project/issues/44) · 第 1 天

**起点**　新建 `dashboard/index.html`。从 `peerdas/topology.py` 读取默认节点 7594 的目标列。

- [ ] 按 0–127 画出 128 个格子，标出 48、113、0、18、45、102、89、82，添加文字或符号图例。
- [ ] 准备全取齐和缺 82 两个本地样例，切换时同步更新有效计数、目标样式和缺失提示。

**验收**　离线打开页面能看到 128 个编号和 8 个目标。两个样例分别显示 8/8 和 7/8，缺失列可凭文字辨认。

**交付**　贴入口路径和两张样例截图，标注当前展示的是固定样例。

## [I2] [#45 导入 JSONL 并按轮查看主备请求](https://github.com/weisi9188-dot/BlockChain_Project/issues/45) · 第 2 天

**起点**　用 [F1 · #32](https://github.com/weisi9188-dot/BlockChain_Project/issues/32) 的 5 轮样例，未拿到时运行 `python -m peerdas demo --rounds 5 --out runs/replay`。

- [ ] 在页面增加本地文件选择和轮次选择。逐行解析 run_id、slot、targets、valid_count、missing 和 events。
- [ ] 选中一列时列出 peer、backup、verified、error、起止时间、delay_ms 和字节数。按 [H1 · #40](https://github.com/weisi9188-dot/BlockChain_Project/issues/40) 口径展示单位。

**验收**　可在五轮之间切换。首尾两轮的目标、有效数量和请求条数与源文件一致。错误行能定位行号。

**交付**　给 F 一份原日志与页面逐项核对记录，不上传本地文件。

## [I3] [#46 区分迟到、重复、失败响应和全网覆盖](https://github.com/weisi9188-dot/BlockChain_Project/issues/46) · 第 3 天

**起点**　使用 [I2 · #45](https://github.com/weisi9188-dot/BlockChain_Project/issues/45) 的事件列表和 [E2 · #29](https://github.com/weisi9188-dot/BlockChain_Project/issues/29) 的健康快照，读取 `deadline_ms`、`end_ms` 与 `verified`。

- [ ] 标明超时、校验失败、晚到和重复返回。每列仅第一个按时有效的响应计入取齐数量。
- [ ] 按 run_id 或对应阶段匹配快照，用在线节点和保管分配计算不同列覆盖数。无匹配快照时显示“覆盖未知”。

**验收**　导入同一日志有无快照各一次，目标数保持一致，覆盖提示发生相应变化。重复和迟到不增加有效数。

**交付**　给 E 一份带快照和一份缺快照的对照截图，附使用的数据编号。

## [I4] [#47 离线回放三阶段停机过程并核对第 82 列](https://github.com/weisi9188-dot/BlockChain_Project/issues/47) · 第 4–5 天

**起点**　从 [E4 · #31](https://github.com/weisi9188-dot/BlockChain_Project/issues/31) 拿全在线、停 P1、再停 P2 的快照及日志，核对阶段和运行编号。

- [ ] 逐次回放，突出 82 列的主备来源、验证结果和缺失状态。按实测值显示，记录与预期的偏差。
- [ ] 把脱敏小样、打开方式、选文件和切换轮次的步骤放入 `dashboard/README.md`。断网后从头操作一遍。

**验收**　三阶段分别有原始记录和页面核对结论。预期覆盖 128/128/85，目标 8/8、8/8、7/8。页面无需外部资源。

**交付**　交 E 离线入口、三条验收记录和匿名样例，给 A 可直接打包的目录。
