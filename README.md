# Chutes Observatory

SN64 · 2026-12-16 调查 · 2026-12-17 第二阶段只读采集原型（新加坡时间）

**可以观察模型容量缺口和矿工贡献，尚不能证明租卡套利可持续。** 最有价值的公开交集是 Validator 小时审计、矿工评分和模型容量日志。实际收款、空闲卡成本和退出滑点仍缺证据。

## 阅读顺序

1. [数据源与匿名请求](docs/data_sources.md) 说明哪些数据能拿到。
2. [架构与关联验证](docs/chutes_architecture.md) 记录一次真实跨表比对。
3. [奖励机制](docs/reward_mechanism.md) 解释怎样从计分走到可兑现收益。
4. [限制与失效条件](docs/limitations.md) 列出不能从数据推断的结论。
5. [路线图](ROADMAP.md) 给出下一阶段验收标准。

## 项目状态

Python 3.12 命令行原型。可离线回放、存储快照、比较容量缺口、关联审计与镜像身份。在线路径待联调。尚未发布或选定开源许可证。

### 快速验证

在解压后的 chutes-observatory 目录下，用 Python 3.12 运行。Windows 可将 python 换成 py -3.12。

```sh
python -m observatory --db sqlite:///sample.db replay examples/partial.json
python -m observatory --db sqlite:///sample.db report
python -m unittest discover -s tests -v
```

示例仅保留 12 月 16 日实测响应中的少量字段和行。各接口截取的首行可能属于不同矿工和模型。示例的 score 匹配数为 0，仅因选取的评分键与审计地址不同。预期 audit.mirror_matches 为 1，active_gap_without_total_gap 为 1。不得将回放输出用作市场统计。

### 有网络时单次采集

```sh
python -m pip install -e ".[test]"
python -m pytest -q
python -m observatory collect
python -m observatory report
```

默认读取最新一份 Validator 小时报告。--no-audit 跳过审计。--miner 后接公开 Hotkey 时额外匹配同一窗口的 Miner 报告。不要输入私钥。--block 后接已确认最终性的 Finney 区块高度，需先安装 .[chain]。SDK 版本兼容性仍需验证。命令只核对读取前后的区块哈希，不能自行证明最终性。

每次 collect 只运行一轮。数据库默认 observatory.db，支持环境变量 DATABASE_URL 或全局选项 --db，不自动加载 .env。生产计划使用 PostgreSQL，尚未联调。详情见 [采集与验证记录](docs/collector.md)。

## 调查版本

以下 SHA 来自本次 GitHub commits/HEAD 读取。它们标识所查源码，线上部署版本 UNKNOWN。

- [chutes-api](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/metasync/constants.py) 3b5609f42f84e29dea374382ef1fa95b0fda329c
- [chutes-miner](https://github.com/chutesai/chutes-miner/blob/a4ff5af0260e0b108c2f52df4d93b95a37bf78ab/src/chutes-miner/chutes_miner/gepetto.py) a4ff5af0260e0b108c2f52df4d93b95a37bf78ab
- [opentensor/bittensor](https://github.com/opentensor/bittensor/blob/84152b5dbcc3f87d63ae0e4be25433aa22d88700/bittensor/core/subtensor.py) 84152b5dbcc3f87d63ae0e4be25433aa22d88700
- [第三方 SN64 报告](https://github.com/mikyoch/bittensor-subnet-analyses/blob/d2d421d7d9362e4eb9c90f88825691172bf1b57b/subnets/SN64_CHUTES_ANALYSIS.md) d2d421d7d9362e4eb9c90f88825691172bf1b57b。该文引用较早的 Miner 版本 e32943ec，仅用于发现线索。其历史倍数和报价不作为当前参数。
- [官方接入](https://chutes.ai/docs/miner-resources/overview/) · [官方计分](https://chutes.ai/docs/miner-resources/scoring/) · [线上 OpenAPI](https://api.chutes.ai/openapi.json)
