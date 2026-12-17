# 数据源登记与验证记录

调查日 2026-12-16 SGT。所有 Chutes 路径均为 GET，基址 https://api.chutes.ai 。[官方 OpenAPI](https://api.chutes.ai/openapi.json) 已读到 3.1.0。无参数记作 —。除另注外，响应为 JSON。表中的“已读”表示浏览器直接 GET 看到了业务响应，未提供密钥、签名或登录信息。未独立捕获 HTTP 状态码、响应头或服务端部署 SHA。所有表中 UNKNOWN 表示尚未确认，特别是限流未知不代表无限制。窗口长度和刷新频率分别记录。

## 匿名可读

|端点与源码|参数|已读字段或结构|刷新|Rate Limit|
|---|---|---|---|---|
|[/openapi.json](https://api.chutes.ai/openapi.json)|—|openapi, paths|UNKNOWN|UNKNOWN|
|[/chutes/](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/chute/router.py)|page=1, limit=1。可选 name, slug, template, offset 等|total, page, limit, items[], cord_refs。条目有 chute_id, version, supported_gpus, node_selector, tee, max_instances, concurrency, instances[], effective_compute_multiplier, compute_multiplier_factors, bounty|UNKNOWN|UNKNOWN|
|[/chutes/utilization](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/chute/router.py#L1330-L1351)|—|数组，chute_id, timestamp, utilization_current, utilization_5m/15m/1h（同前缀）, total_requests_5m, rate_limit_ratio_5m, instance_count, active_instance_count, total_instance_count, target_count, scalable, scale_allowance, effective_multiplier|最近容量日志及 Redis，周期 UNKNOWN|UNKNOWN|
|[/chutes/gpu_count_history](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/chute/router.py#L989-L1004)|—|数组，chute_id, gpu_count。每个模型最新有效历史配置，无时间序列|UNKNOWN|UNKNOWN|
|[/bounties/](https://api.chutes.ai/openapi.json)|—|数组，chute_id, bounty_amount, seconds_elapsed, time_remaining, created_at。金额单位 UNKNOWN|UNKNOWN|UNKNOWN|
|[/miner/metagraph](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/miner/router.py#L629-L645)|—|数组，netuid, node_id, hotkey, coldkey, incentive, synced_at 等。样本无 emission|数据库镜像，周期 UNKNOWN|UNKNOWN|
|[/miner/scores](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/miner/router.py#L573-L597)|可选 hotkey，均测|raw_values 与 final_scores 按地址索引。前者含 total_instances, bounty_score, instance_seconds, instance_compute_units|滚动一天，缓存刷新 UNKNOWN|UNKNOWN|
|[/miner/stats](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/miner/router.py#L344-L571)|per_chute=true，可选 miner_hotkey，均测|past_hour, past_day, all 对应 1h、24h、7d。instance_stats[] 含 miner_hotkey, chute_id, total_instances, bounty_count, compute_seconds, compute_units, invocation_count|[预热](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/cacher.py)，周期 UNKNOWN|UNKNOWN|
|[/miner/unique_chute_history/{hotkey}](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/miner/router.py#L598-L627)|路径 SS58|数组，time, count, total_count。[七天 GPU 加权历史](https://chutes.ai/docs/miner-resources/scoring/)，无序列号|样本逐小时，刷新 UNKNOWN|UNKNOWN|
|[/audit/](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/audit/router.py#L61-L72)|—|数组，entry_id, hotkey, block, path, created_at, start_time, end_time|计分窗加一小时，实际延时 UNKNOWN|UNKNOWN|
|[/audit/download](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/audit/router.py#L73-L94)|path 必须取自索引并 URL 编码|已读两类 JSON。[Validator](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/audit_exporter.py) 有 instance_audit 和 compute_history。Miner 有 miner_hotkey, deployment_audit, prometheus_metrics, prometheus_message|样本按小时，完整性 UNKNOWN|UNKNOWN|

模型需求取 node_selector.gpu_count、min_vram_gb_per_gpu、include、exclude 和 supported_gpus。实例列表实见 instance_id、region、active、verified、last_verified_at。目录样本 total=491 是该次分页元数据。容量日志有一条 active_instance_count=22、total_instance_count=27、target_count=27、scale_allowance=5，说明已创建数量可能已达到目标。rate_limit_ratio_5m 是模型流量指标，不能推导观察接口的调用配额。

## Miner 认证边界

以下五项实测均返回 {"detail":"Invalid BT Auth."}。认证成功格式未实测，表中给出源码用途。各自刷新和 Rate Limit 均为 UNKNOWN。官方 schema 列出 X-Chutes-Hotkey、X-Chutes-Signature、X-Chutes-Nonce、Authorization，未测试其组合。仅传公开地址查询评分不等于通过 Miner 认证。

|GET 与来源|查询参数|权限与返回|
|---|---|---|
|[/miner/inventory](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/miner/router.py#L246-L283)|—|注册 Miner。SQL 关联 gpu_id、active、chute_id 等，不保证覆盖空闲卡|
|[/miner/servers/](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/miner/router.py#L150)|—|认证 Miner 自有服务器及嵌套 GPU|
|[/miner/nodes/](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/miner/router.py)|—|Miner 节点，成功格式 UNKNOWN|
|[/miner/instances/](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/miner/router.py)|explicit_null 可选|Miner 实例，成功格式 UNKNOWN|
|[/miner/active_instances/](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/miner/router.py#L284)|—|面向 Miner 的平台活动实例，成功格式 UNKNOWN|

## 源码可查，未完成网络验证

|端点或 SDK 调用|参数|认证、响应及单位|更新|Rate Limit|
|---|---|---|---|---|
|[/instances/reconciliation_csv](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/instance/router.py#L909-L934)|—|源码无签名依赖，CSV instance_id, deleted_at|查询时，未删除或近 7d+1h|UNKNOWN|
|[/instances/compute_history_csv](https://github.com/chutesai/chutes-api/blob/3b5609f42f84e29dea374382ef1fa95b0fda329c/api/instance/router.py#L936-L964)|—|源码无签名依赖，CSV instance_id, compute_multiplier, started_at, ended_at|查询时，未结束或近 8d|UNKNOWN|
|[neurons_lite](https://github.com/opentensor/bittensor/blob/84152b5dbcc3f87d63ae0e4be25433aa22d88700/bittensor/core/subtensor.py#L4871-L4899)|netuid=64, block=B|只读 NeuronInfoRuntimeApi.get_neurons_lite → [NeuronInfoLite 列表](https://github.com/opentensor/bittensor/blob/84152b5dbcc3f87d63ae0e4be25433aa22d88700/bittensor/core/chain_data/neuron_info_lite.py)，uid, hotkey, incentive, emission|按块读取，奖励按周期，SN64 当前周期 UNKNOWN|UNKNOWN|
|[get_subnet_price](https://github.com/opentensor/bittensor/blob/84152b5dbcc3f87d63ae0e4be25433aa22d88700/bittensor/core/subtensor.py#L4113-L4142)|netuid=64, block=B|只读 SwapRuntimeApi.current_alpha_price → Balance，TAO/α64|块状态|UNKNOWN|
|[recycle](https://github.com/opentensor/bittensor/blob/84152b5dbcc3f87d63ae0e4be25433aa22d88700/bittensor/core/subtensor.py#L4935-L4953)|netuid=64, block=B|只读 Burn → Balance 或 None，原始 rao，换算 TAO|块状态|UNKNOWN|
|[Coinbase Exchange](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-ticker) GET https://api.exchange.coinbase.com/products/TAO-USD/ticker|product_id 在路径|公开 ticker 规范含 price, bid, ask。该交易对实际可用性 UNKNOWN|实时性 UNKNOWN|UNKNOWN|

链上三项共用 [Finney 节点](https://github.com/opentensor/bittensor/blob/84152b5dbcc3f87d63ae0e4be25433aa22d88700/bittensor/core/settings.py#L29) wss://entrypoint-finney.opentensor.ai:443，无钱包签名。B 是选定的已最终确认区块高度。未完成 WebSocket 调用，不报告任何当前币价、排放量或注册费。get_subnet_burn_cost 查询创建子网成本，不适用于注册矿工。

## 外部租赁

[Runpod 官方定价](https://www.runpod.io/pricing) GET，无参数、公开 HTML，已读取 GPU 型号、显存、小时标价。刷新和 Rate Limit 均为 UNKNOWN。此次页面 H100 SXM 80 GB 显示 USD 4.39/h，属于页面快照。地区库存、整机折扣、TEE 可用性和成交价格 UNKNOWN。没有租用。

## 复查

匿名访问 [目录](https://api.chutes.ai/chutes/?limit=1&page=1)、[容量](https://api.chutes.ai/chutes/utilization)、[评分](https://api.chutes.ai/miner/scores)、[审计索引](https://api.chutes.ai/audit/)。评分任选一个公开键作 hotkey，统计改用 miner_hotkey。比对方式及报告编号见 [关联验证](chutes_architecture.md)。本机 curl 遇到 DNS 错误，Chutes 业务响应来自独立浏览器。大响应仅抽查字段，统计匹配使用完整 JSON。
