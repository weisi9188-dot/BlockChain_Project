# PeerDAS 团队 AI 开发约定

适用于整个仓库。目标是在五天内完成可复现的四机教学实验。先确定成员、当前子 Issue、验收人和要交付的文件，再动手。用户明确要求跨模块集成或维护文档时，按该任务范围执行。

## 接手一个任务

1. 运行 `git status -sb`、`git log -1 --oneline`。保留他人未提交的工作，检查本次改动是否会覆盖它。新任务从已同步的 `main` 建下表对应的个人分支，已有工作继续用原分支。
2. 读 [README](README.md)、[分工与排期](docs/team.md) 中自己的小节、下表对应的个人指令和 [接口约定](docs/interfaces.md) 的相关章节。能访问 GitHub 时再读指定子 Issue、父任务和最新交接评论。离线时用个人文件的任务快照，注明尚未核实的更新。
3. 用一两句话说明交付物、依赖、拟改文件及验证方法，然后执行。成员编号不能推断 GitHub 账号。只给出岗位时，先核对已完成项，从尚未完成的第一项开始。不要一次执行十个人的任务。
4. 子 Issue 定义交付范围，接口文档定义跨模块格式，源码和测试说明当前能力。若三者冲突，指出具体差异，保留兼容路径，先做不受影响的工作。缺输入时向对接人列出所需字段，先用明确标注的样例写测试。

## 文件与交接

点击成员查看四个子任务。路径含计划新增的文件。每人维护自己模块的测试，跨模块测试由 J 汇总。

| 成员与分支 | 主责范围 | 交付对象与内容 | 验收 |
|---|---|---|---|
| [A](docs/ai/A.md) · `codex/member-a-integration` | `peerdas/__main__.py`、配置模板、README、集成文档 | 给 F 正式检查函数，给全员版本表，给 J 交付包 | J |
| [B](docs/ai/B.md) · `codex/member-b-payload` | `publisher.py`、`experiments/payload.py` | 给 C、D 区块样例，给 H 载荷表 | H |
| [C](docs/ai/C.md) · `codex/member-c-codec` | `coding.py`、`experiments/recovery.py` | 给 B、D 编码接口，给 J 恢复证据 | B |
| [D](docs/ai/D.md) · `codex/member-d-verification` | `verify.py`、校验测试与说明 | 给 E、F 校验样例和失败预期 | F |
| [E](docs/ai/E.md) · `codex/member-e-network` | `network.py`、网络部署说明 | 给 A、F、I 服务状态和停机阶段 | A |
| [F](docs/ai/F.md) · `codex/member-f-sampler` | `sampler.py`、`experiments/batch.py` | 给 G、H、I 日志，给 H、J 批次索引 | H |
| [G](docs/ai/G.md) · `codex/member-g-strategy` | `strategy.py`、策略测试与说明 | 给 E、F 延时表，给 H 窗口对照 | F |
| [H](docs/ai/H.md) · `codex/member-h-analysis` | `analysis.py`、`experiments/probability.py`、`experiments/aggregate.py` | 给 I 指标定义，给 A、J 图表与复算命令 | J |
| [I](docs/ai/I.md) · `codex/member-i-replay` | `dashboard/` | 给 E 离线回放和三阶段核对记录 | E |
| [J](docs/ai/J.md) · `codex/member-j-acceptance` | `tests/test_acceptance.py`、`docs/reproduction.md` | 给 A 独立复算结果和缺陷清单 | A |

表中省略目录的 Python 模块均在 `peerdas/` 下。`topology.py` 由 B、E 共同核对，A 协调公共入口、共享配置和接口文档的合并。只在任务需要时改共享文件，避免顺手重排其他模块。接口变动要同时给出生产端、消费端、最小输入输出、失败行为和回归测试。接收人未跟进时先保留旧接口。

## 实验与实现边界

- 使用 Python 3.10+。现有默认演示只依赖标准库。新增库记录安装命令和版本，按需加载，保留 `synthetic-v1` 与原 CLI。不要为了通过测试删断言、改变截止时间或挑选结果。
- M1/A 发布并保管 P0，M2/E 保管 P1，M3/B 保管 P2，M4/F 仅采样。先本机测试，再约窗口联调。只停本组演练服务，停机、重新发布和正式采样错开。缺设备就交本机结果及待实测清单。
- 区分模拟列、实际编码、摘要校验和 KZG。64 个不同列只说明达到门槛。声明真实恢复成功须有独立原文逐字节比对。8 列取齐只说明本轮本地目标通过。
- 保存原始失败、超时、残缺批次和重跑关系。模拟、回环、四机、故障数据分开。不要将计划数、示例数或估算写成实测。仅在可信实验网运行，临时密钥私下交接。不要提交 `config.local.json`、密钥、个人地址、虚拟环境或批量原始日志。仓库小样先脱敏。

## 验证与完成

在仓库根目录先跑相关测试，代码改动和合并前再运行以下命令。文档改动核对本地链接、Issue 编号、命令及示例字段。使用新依赖时记录环境。

```powershell
python -m unittest discover -v
python -m peerdas demo --rounds 5
git diff --check
git status -sb
```

逐条对照子 Issue 的验收条件。人工联调或独立复核尚未完成时明确标为待验收。交接时填以下五行，可直接用作 PR 说明或 Issue 评论草稿。

```text
成员 / 子 Issue / 验收人
变更文件 / 分支 / 提交号（未提交则注明）
复现命令 / 环境 / 输入版本
实测结果 / 脱敏证据路径 / 接收人
未完成项 / 阻塞原因 / 需要谁提供什么
```

按用户授权执行提交、推送、发评论或合并。只暂存本次文件，检查 `git diff --cached`。交叉验收前用 `Refs #编号` 关联任务，避免自动关闭。验收人核实后关闭子任务，四项都通过再关闭父任务。
