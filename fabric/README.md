# 独立许可链实验 · 两组织采样审计

**新版另有采样前的历史与授权实验。** 见 [四机操作单](../docs/study.md)。share.py 在同一套启动框架中登记 Org1 历史、验证 Org2 权限并导出四个策略版本。受控服务由发布者导入快照，使用实验读取凭据。下述原版无读取授权的描述仅适用于未开启 --guarded 的服务。最终报表审计使用另一个临时账本。

仅在 M1 或另一台独立实验机上运行。先完成[数据采集和复算](../docs/ai-four-machines.md)，关闭采样或避开计时窗口。Fabric 不在 M4 的补取计时路径中。现有 Python 存储服务不检查 Fabric 身份，读取授权未接入。

## 环境

WSL Ubuntu 或 Linux x86-64，需要 Bash、curl、tar、sha256sum、Python 3.10+ 和 PyYAML（本机验证 6.0.1，缺少时在虚拟环境执行 `python3 -m pip install PyYAML==6.0.1`）。在项目根目录使用 Bash。下载前确认可访问 GitHub、Go 下载站和 Go 模块代理。首次下载约 203 MB 加 Go 依赖。脚本校验官方归档后在选定的专用缓存中解压 Fabric 2.5.17 与 Go 1.26.12，并按 go.mod、go.sum 编译合约。无需 Docker Compose。

```bash
LAB="$HOME/.cache/peerdas-fabric-2517"
bash fabric/setup.sh "$LAB"
python3 fabric/lab.py "$LAB" runs/formal-ai/report/evidence.json runs/formal-ai/receipt.json
python3 fabric/check.py runs/formal-ai/report/evidence.json runs/formal-ai/receipt.json
```

试跑版把证据路径换为 `runs/ai-e2e/pilot-report/evidence.json`，并指定一个不存在的回执文件名。不要覆盖原始回执。若从 Windows Git 检出遇到脚本行尾问题，先将 setup.sh 恢复为 LF。请保留报告 CSV 原始字节，避免表格软件改写。

## 验证内容

- 每次运行生成临时证书与账本。单机启动一个 Raft 排序节点、两个独立组织各一个 Peer 和一个外部 Go 合约，仅使用本机回环地址。节点启用 TLS，外部合约连接仅用于本机教学，未启用 TLS。请勿对外开放 19043、19050、19053、19061–19063、19071–19073、19099 端口。
- Org1 登记区块清单摘要。Org2 无权自行授权，获准前不能登记报告。Org1 授权后，Org2 提交 evidence.json 摘要，写入需要两个组织的背书。两个 Peer 查询同一笔交易 ID，Org1 撤销授权后再次提交应被拒绝。
- evidence.json 绑定模型、区块、代码版本、数据类别及五份报表摘要。lab.py 先检查报表，再调用合约。链上登记不能证明实验者真实使用了四台电脑，也不代替从 JSONL 独立复算。
- 正常结束及异常退出时关闭本次进程并清理临时账本与密钥。回执保留在指定文件中。check.py 只做本地一致性检查，单靠该文件不能在网络结束后重新查询链，也不能独立证明其真实性。
- 禁止公开组织密钥和个人配置。试跑、正式数据分别登记。此验证未测多机共识性能或生产环境容灾。

参考 [Fabric 外部合约机制](https://hyperledger-fabric.readthedocs.io/en/release-2.5/cc_service.html) 和 [背书策略](https://hyperledger-fabric.readthedocs.io/en/latest/endorsement-policies.html)。
