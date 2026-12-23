# D2 列校验异常验收表

供 E、F 核对 [#25](https://github.com/weisi9188-dot/BlockChain_Project/issues/25)，供 J 在 [#50](https://github.com/weisi9188-dot/BlockChain_Project/issues/50) 复现。每项从独立的正常样本开始。

## 最小输入与本机结果

在 [校验测试](../tests/test_verify.py) 中，取 `m, i, samples = make_verification_samples()` 和 `p = samples[0].payload`。当前区块为 `synthetic-v1`、种子 7594、1 Blob，目标列 `i = 82`，正常载荷为 2048 字节。

| 异常 | 最小输入或改动 | 拒绝位置 | 实测结果 |
|---|---|---|---|
| 负列号 | `valid_column(m, -1, p)` | 客户端列校验 | `False` |
| 列号达到上界 | `valid_column(m, 128, p)` | 客户端列校验 | `False` |
| 少一个字节 | `valid_column(m, i, p[:-1])` | 客户端列校验 | `False`，即使按短载荷重算摘要和区块标识也被拒绝 |
| 清单不一致 | `m["digests"][83] = m["digests"][82]`，保留原 `block_id` | 采样入口 `sampler.run` | 抛出预期的 `ValueError("bad manifest")`，未发起取列请求 |
| 旧区块请求 | 已发布的 P0 上请求 `GET /column/old/0` | HTTP 服务端 | HTTP 404 |

清单测试只替换读取清单的网络响应。第 82 列仍与其摘要匹配，单独调用 `valid_column` 返回 `True`。采样入口重算整个清单的标识后拒绝采样。旧区块请求复用[本机 HTTP 回环测试](../tests/test_lab.py)，该测试发布 6 Blob 区块，P0 持有第 0 列。

## 在仓库根目录复现

```powershell
python -m unittest tests.test_verify.VerificationBoundaryTests -v
python -m unittest tests.test_lab.HttpTests.test_placement_and_wrong_block -v
```
