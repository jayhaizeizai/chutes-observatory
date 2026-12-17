# 计分、排放与兑现

2026-12-16 SGT · [官方解释](https://chutes.ai/docs/miner-resources/scoring/) · [评分 SQL](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/metasync/constants.py) · [归一化](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/metasync/shared.py) · [提交权重](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/metasync/set_weights_on_metagraph.py)

## 1. Compute Units

源码 SCORING_WINDOW 为一天。实例必须已激活，并满足资格条件之一，包括尚未删除、有效终止、特定余额不足或版本过期等删除原因，或 billed_to 为空且删除前已激活至少一小时。不能对所有实例统一套一小时门槛。

在滚动窗口内，按每个合格实例的历史倍率分段累计。段贡献等于有效重叠秒数乘该段记录倍率。停止计费、删除和当前时间取最早边界。缺历史时使用实例存储倍率。已激活实例的启动段可能按折减倍率计入。目录当前倍数不能回填历史。硬件、TEE、紧迫度、私有部署和赏金都可能影响倍率。赏金次数、请求数不另按百分比加分。

## 2. Score 与 Incentive

按 Hotkey 累加各实例贡献，移除不在活跃集合和列入黑名单的地址。各地址的非负 CU 除以全体入选者非负 CU 之和得到份额。总和为零且存在入选者时均分。其他人增加供给会稀释同样 CU 的份额。

Chutes 以 UTC 整点小时窗口提交权重，对应 SGT 每小时整点。缓存、提交和结算时刻可能不同。链上 [Yuma 共识](https://guides.learnbittensor.org/learn/yuma-consensus) 综合验证者权重形成矿工激励。Incentive 是归一化指标，无货币单位。镜像样本有 incentive=10046，不能直接解读成比例。[SDK 解码](https://github.com/opentensor/bittensor/blob/84152b5dbcc3f87d63ae0e4be25433aa22d88700/bittensor/core/chain_data/neuron_info_lite.py#L107-L109) 对链上 incentive 作 u16 归一化，对 emission 除以 10 的九次方。不能对 SDK 已解码值重复转换。

## 3. Emission 与可兑现收入

[官方排放](https://www.bittensor.com/docs/concepts/emissions) 与 [分配权重](https://www.bittensor.com/docs/concepts/emission-weights) 说明子网排放有不同去向。SN64 实际配置、单个神经元 emission 的期间和矿工独占部分均需同块核对。不要硬编码固定矿工份额，也不要将单次快照逐块累加。未确认奖励归属前不能报告日收入。

先按结算期确认属于矿工的 α64 数量，剔除其他分配、转入和质押变化。再区分三种口径。

- 标记价值可按同一时点的 TAO/α64 和 USD/TAO 估算，未扣流动性影响。
- 可退出价值需要针对拟退出数量模拟报价，计算深度、滑点与费用，避免对已包含的成本重复扣减。
- 已实现净收益需要真实成交回款和账单，扣除整机租金、等待和失败期间费用、网络存储、运维及注册成本。按付费 GPU 小时计算，不能只除以激活小时。

以上是研究核算方法。公开样本不足以给出实际利润。没有签名、交易或资金操作。
