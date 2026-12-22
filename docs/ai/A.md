# PeerDAS · [A] 四机集成、版本冻结与可复现交付

**负责人：成员 A**　｜　M1 出块和 P0　｜　**验收人：成员 J**

**给成员**　把本文件交给能读取本地仓库的 AI，并发一句「我是成员 A，这次只做 #12。请按文件执行并验证。」后续把编号换成对应任务。仅聊天的 AI 还需要你提供相关源码、运行结果或文件。

**先读**　[全组开发规范](../../AGENTS.md) · [项目说明](../../README.md) · [排期](../team.md) · [接口总表](../interfaces.md)

**本岗位接口**　[检查与快照](../interfaces.md#health) · [批次索引](../interfaces.md#batch)

## 给 AI 的工作说明

你协助成员 A 完成区块链导论的 PeerDAS 教学实验。只处理本次指定的一个子 Issue。先读仓库 AGENTS.md、docs/interfaces.md 的本岗位章节、README.md 和 docs/team.md 的 A 小节和协作约定，再看下方对应任务及当前代码。若有 GitHub 读取权限，核对[父任务 #2](https://github.com/weisi9188-dot/BlockChain_Project/issues/2)和指定子任务的最新正文及交接意见。离线可用本文件，初始代码基线为 `27082f3`，标为待实现的接口按当前代码核对。遇到版本差异先说明影响。

- 主要入口为 README.md、config.example.json、peerdas/__main__.py。建议分支为 `codex/member-a-integration`。先检查当前分支和未提交改动，保留已有工作。与其他成员共享的接口先对齐样例，涉及公共入口和 README 的集成由 A 负责。
- 先简述要交付什么、依赖谁、如何验证，再执行本地可完成的部分。代码改动后在仓库根目录运行相关测试和 `python -m unittest discover -v`，合并前另运行 `python -m peerdas demo --rounds 5`。
- M1/A 运行发布和 P0，M2/E 运行 P1，M3/B 运行 P2，M4/F 负责采样。缺少设备或他人输入时先做本地可验证部分，列明待联调步骤和要向谁索取的材料。不得将回环、样例、理论值写成四机实测，或把计划写成已完成。
- 交付时给出修改文件、实际命令、结果、证据位置、未完成项和接收人，附一段可粘贴的 Issue 评论。没有实际提交就写“未提交”。不公开地址、临时密钥、个人配置或原始大日志。提交、推送、对外发布和关单按成员明确授权执行。交接时使用 AGENTS.md 的五行模板。

## 本岗位容易出错的地方

先给 F 的 #34 一份正式检查函数的调用示例，和 E 的 #29 对齐快照。正式检查失败应中止批处理。E 的 #31 和 F 的 #33 刻意关闭节点，不能被正式检查拦截。四台机器的提交号、联调时间和 J 的验收结论要等实际确认。

下文方括号里的字母和数字代表成员与任务顺序。跨人沟通优先使用 GitHub 的 #编号，避免把实验编号 E1–E5 与成员 E 的任务混淆。

## [A1] [#12 建立四机分工表并跑通单机基线](https://github.com/weisi9188-dot/BlockChain_Project/issues/12) · 第 1 天

**起点**　在仓库根目录新建 `docs/integration.md`，对照 README 的四机部署段落。

- [ ] 写下 M1/A/P0、M2/E/P1、M3/B/P2、M4/F/采样和各自分支。约好第 2、3 天各 60 分钟、第 4 天 90 分钟的联调时间。
- [ ] 执行 `python --version`、`git rev-parse --short HEAD`、`python -m unittest discover -v` 和 `python -m peerdas demo --rounds 5`。

**验收**　表中有四个角色、三个时间段、版本与 5 轮结果。若失败，写出失败命令和待修复人。

**交付**　贴分工表链接。请 B、E、F 分别提供清单、健康快照、JSONL 各一份。

## [A2] [#13 给正式采样增加三台服务的一致性检查](https://github.com/weisi9188-dot/BlockChain_Project/issues/13) · 第 2 天

**起点**　打开 `peerdas/__main__.py` 的 health 分支和 `config.example.json`。先用 [E2 · #29](https://github.com/weisi9188-dot/BlockChain_Project/issues/29) 的健康记录或本地样例。

- [ ] 提取可供 [F3 · #34](https://github.com/weisi9188-dot/BlockChain_Project/issues/34) 调用的检查函数。要求 P0/P1/P2 同一非空 block_id，列数依次为 85/86/85。
- [ ] 新增测试覆盖正常、服务缺失、区块不一致和列数错误。仅在正式批处理前强制检查，保留 [E4 · #31](https://github.com/weisi9188-dot/BlockChain_Project/issues/31) 故障演练入口。

**验收**　正常时返回去除地址的快照。其余三例在发起采样前中止，指出异常节点及原因。

**交付**　贴测试结果，把调用示例给 F，把快照字段给 I。快照由 F 关联 run_id。

## [A3] [#14 冻结正式实验的代码版本和参数](https://github.com/weisi9188-dot/BlockChain_Project/issues/14) · 第 3 天

**起点**　收齐 C 的编码结论、G 的参数表和 E 的联调结果，在 `docs/integration.md` 增加版本表。

- [ ] 只集成通过测试的改动，重跑 `python -m unittest discover -v` 和 5 轮 demo。记录实测提交号、Python、依赖及实际 codec。
- [ ] 与 F 核对节点 7594、1 Blob、8 列、180 ms、场景、策略、种子和批次目录。单列仍未实现的功能。

**验收**　四台电脑回报相同的实验提交号。版本表能区分真实编码和模拟列，并附一条可复制的采样命令。

**交付**　在本单贴版本表和测试摘要，通知 E、F 可以按该版本开跑。

## [A4] [#15 整理脱敏实验包并通过独立复现](https://github.com/weisi9188-dot/BlockChain_Project/issues/15) · 第 4–5 天

**起点**　第 4 天从 F 收批次索引、从 E 收状态快照。先交一份给 H、I，避免等打包。

- [ ] 把带版本、机器角色、异常记录的原日志分两处备份。按 run_id 核对工作副本，去掉地址、密钥和个人路径。
- [ ] 第 5 天汇合源码、配置模板、测试、脱敏数据和 H 的图表，交 [J4 · #51](https://github.com/weisi9188-dot/BlockChain_Project/issues/51) 复算，依据反馈修订 README。

**验收**　J 能从干净目录运行 demo 并复算一张表。提交包排除本机配置、临时密钥、虚拟环境及未脱敏日志。

**交付**　截止前两小时锁定交付包。在本单贴文件清单、版本和 J 的复核结论。
