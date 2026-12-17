# 从 GPU 到链上身份

2026-12-16 SGT · [接入说明](https://chutes.ai/docs/miner-resources/overview/) · [Miner 仓库](https://github.com/chutesai/chutes-miner/blob/a4ff5af0260e0b108c2f52df4d93b95a37bf78ab/README.md)

## 控制路径

1. Miner 运行控制面（Miner API、Gepetto、Postgres、Redis 和监控）及 GPU worker。Miner API 维护库存，注册 worker 时提交硬件证据，由 Validator 检查。具体机型支持与证明要求应逐版核实。
2. Validator 侧的 [autoscaler](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/chute_autoscaler.py) 决定模型容量目标。[容量路由](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/chute/router.py#L1330-L1351) 优先用 Redis 目标计算 scalable 和 scale_allowance，缺失时读日志。返回的 target_count 可能与此次计算使用的值不同。
3. [Gepetto](https://github.com/chutesai/chutes-miner/blob/a4ff5af0260e0b108c2f52df4d93b95a37bf78ab/src/chutes-miner/chutes_miner/gepetto.py#L463-L560) 是矿工侧 GPU 调度策略。它查看可扩容性和可用服务器，以 effective_multiplier / (potential_server.hourly_cost × chute.gpu_count) 排序。循环含 15 秒等待，不能据此推断 API 刷新频率。策略可定制，[赏金事件](https://github.com/chutesai/chutes-miner/blob/a4ff5af0260e0b108c2f52df4d93b95a37bf78ab/src/chutes-miner/chutes_miner/gepetto.py#L909) 可触发抢占尝试。
4. [启动授权](https://github.com/chutesai/chutes-miner/blob/a4ff5af0260e0b108c2f52df4d93b95a37bf78ab/src/chutes-miner/chutes_miner/gepetto.py#L347) 与 Kubernetes 放置、验证、激活属于不同步骤。调度器看到空位不保证拿到授权。观察系统不申请启动令牌。
5. Validator 记录生命周期和倍率，按 Hotkey 汇总，再对应到当前 UID 提交权重。链上共识另行决定激励。[官方计分说明](https://chutes.ai/docs/miner-resources/scoring/)

## 真实样本

2026-12-16 18:00–19:00 SGT（原始 10:00–11:00 UTC）。取 [索引](https://api.chutes.ai/audit/) 的 path 调用 [下载路由](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/audit/router.py#L73)。索引会滚动过期。以下是本次读取时的结果，没有保留原始文件或核验链上哈希。

|检查|结果|解释|
|---|---|---|
|scores.final_scores 与 miner/metagraph 按 hotkey 连接|14/14 命中，镜像 256 行，正 incentive 14 行|不能把所有节点都视为正在提供 GPU 的矿工|
|Validator entry c84492aa-2dc8-5774-873a-221f1ff4d732，block 9734548|238 个不同 instance_id，13 个不同 miner_hotkey，238 行均命中评分键|窗口内审计与滚动一天的覆盖范围不同|
|审计 miner_uid 与镜像 node_id，加 hotkey 双键|严格类型相等 0/238，统一十进制字符串后 238/238|实见字符串 "194" 对整数 194。保存原始值和类型|
|Miner entry d5c6fc9f-219a-5054-8714-3583b7c438b4，block 9734546|143 条 deployment_audit，12 条缺实例 ID。其余 131 条均按 instance_id、chute_id、报告矿工地址匹配 Validator|全样本覆盖 131/143，不能只报非空样本|
|另一 Miner entry b591c469-183f-5045-acd9-60433ecb1873|部署数组为空，监控信息提示无法判断可用性|缺测不能填零|

[Validator 报告生成逻辑](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/audit_exporter.py#L68-L95) 包含未删除实例及该小时删除的实例。跨小时重复出现是正常现象。索引 hotkey 是报告方，Validator 文件内的 miner_hotkey 才是供应者。block 为报告关联区块，不代表实例创建或结算区块。

## 建议连接规则

- 链上以网络、netuid、区块哈希、UID 标识快照，同时核对 Hotkey。跨区块分段记录注册有效期。UID 被复用或地址不一致时暂停归因。
- Validator instance_audit 以 instance_id 连接 compute_history，同一实例可有多段。用 chute_id 与 version 查模型规格。目录只有当前版本时，历史型号标 UNKNOWN。
- 按 miner_hotkey 和窗口与 stats 交叉核验。审计字段 activated_at、stop_billing_at、valid_termination、deleted_at 支持资格分析。矿工上报不能取代 Validator 记录。
- [库存 SQL](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/miner/router.py#L246-L283) 表明内部可经 instance_nodes 关联物理卡。公开样本没有完整 GPU UUID、型号及空闲时段。不能将模型要求直接归给某张卡或某笔链上奖励。
