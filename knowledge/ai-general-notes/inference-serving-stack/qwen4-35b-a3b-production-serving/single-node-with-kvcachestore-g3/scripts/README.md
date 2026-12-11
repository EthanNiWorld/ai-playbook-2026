# scripts 测试要点：让 KVCacheStore 生效，减少 SDK 超时

> 最后更新: 2026-12-11
> 适用范围: 本目录的测试与测量脚本。完整方案、全部实测数字和报错速查见 [上级 README](../README.md)
> 数据来源: 下面的数字是 2026-12-10～11 在一台单卡节点上的实测（上级 README 第 6 节）；16 GiB 配置重复运行过，其余配置每组只跑了一次

按上级 README 的流程测试时，有两处容易得出错误结论：

1. **按默认配置测试，几乎看不到 KVCacheStore 的作用。** 需要先把主机内存层调小（第 1 节）。
2. **数据盘不够快时，vLLM 日志里会出现 SDK 超时。** 把数据盘从 ESSD PL1 改为 AutoPL 可以减少这类超时（第 2 节）。

## 1. 让 KVCacheStore 生效：调小主机内存层

### 为什么默认配置下看不到效果

vLLM 的缓存分三层：显存、主机内存、KVCacheStore。显存放不下的块会卸载到主机内存层，每一批卸载完成后随即异步复制到 KVCacheStore。之后再次用到某个前缀时，先查显存，再查主机内存层，最后才查 KVCacheStore。

所以，**只有已经从显存和主机内存两层被淘汰的块，才会从 KVCacheStore 读回。** 两层装得下工作集时，KVCacheStore 里虽然有数据，却很少被读到。

能调的是主机内存层的大小，不是显存。显存 KV 池的大小由 GPU 决定，脚本没有改动它。做法是用 `HOST_TIER_GIB` 限制主机内存层，让两层的容量小于并发的工作集。

| 主机内存层 | 主机内存层容量（引擎报告） | 两层合计 | c16 下的结果 |
|---|---:|---:|---|
| 44 GiB（默认） | 6,974,749 tokens | 约 1,000 万 tokens | 工作集装得下两层，存储层读回的数据约为全部命中所需 KV 的 0.5%；接 KVCacheStore 后输出只高 0.5% |
| 16 GiB | 2,535,491 tokens | 约 557 万 tokens | 工作集装不下，存储层读回约占全部输入的 31% |
| 2 GiB | 315,862 tokens | 约 335 万 tokens | 工作集装不下，存储层读回约为全部输入的 1.6 倍 |

显存 KV 池在本次节点上为 3,036,627 tokens，换节点后以启动日志为准。

### 做法

1. **启动对照组时设置 `HOST_TIER_GIB`**（默认 44）。

   ```bash
   P=single-node-with-kvcachestore-g3/deployment
   HOST_TIER_GIB=16 CACHE_EPOCH=small-$(date +%s) ARM=kvcs bash $P/deploy_vllm_arm.sh
   ```

2. **确认设置生效。** `deploy_vllm_arm.sh` 输出的 `deploy.txt` 里记录了 `host_tier_gib`；引擎指标 `kv_offload_config_info` 的 `cpu_kv_cache_size_tokens` 是这一层的容量，16 GiB 对应 2,535,491 tokens。

3. **跑 `kvcs` 组之前清空 G3 数据目录，并为每组换一个新的 `CACHE_EPOCH`。** 上一轮写入的缓存不会再被读到，两组都从空缓存开始。

4. **用 `run_small_tier_suite.sh` 一次跑完两组。** 脚本先跑 `kvcs` 组（之前清空 G3 数据目录），后跑 `host` 组，每组启动前清理上一组的容器和卸载缓冲，同时用 `disk_sampler.py` 每秒记录数据盘。

   ```bash
   HOST_TIER_GIB=16 TAG=c16-16gib CONC=16 \
     bash single-node-with-kvcachestore-g3/scripts/run_small_tier_suite.sh
   ```

   一轮约 50 分钟，结果在节点的 `/data/kvcs-bench/c16-16gib/`。

### 怎么判断 KVCacheStore 生效

| 证据 | 在哪里看 | 生效时 |
|---|---|---|
| 存储读回的日志 | vLLM 日志中的 `[KvcsSecondaryTierManager] loaded N/M EFC blocks`；用 `parse_kvcs_log.py` 汇总为 `loaded_blocks` | `loaded_blocks` 大于 0 |
| 存储服务的读出量 | `curl -s http://127.0.0.1:9093/metrics` 中 `kvcs_efc_data_bytes_total` 的 `op="get"`；或 `disk.csv` 的 `g3_get_b` 列 | 运行期间持续增长 |
| 两组的结果差异 | `/data/kvcs-bench/<标签>/<组名>.summary.json` | `host` 组过载，`kvcs` 组的 TTFT 中位数明显更低 |

不要用 `kv_offload_cpu_cache_usage_perc` 判断主机内存层是否装满。它表示正在传输的数据占该层的比例，不是占用量。两层是否装满要看结果：同一批提示在 `host` 组未命中，在 `kvcs` 组命中并伴随存储读回。

没有这行读回日志、请求的 `cached_tokens` 却大于 0 时，命中来自显存或主机内存层，与 KVCacheStore 无关。

### 实测参考（c16，900 秒，完整数据集）

| 主机内存层 | 数据盘 | `host`：完成请求 / TTFT P50 / 输出 | `kvcs`：完成请求 / TTFT P50 / 输出 |
|---|---|---|---|
| 44 GiB | 未记录 | 364 / 0.33 秒 / 360.8 tok/s | 367 / 0.41 秒 / 362.4 tok/s |
| 16 GiB | ESSD AutoPL | 133～161 / 7～16 秒 / 157～169 tok/s | 298～323 / 0.5～0.6 秒 / 271～306 tok/s |
| 2 GiB | ESSD PL1 | 90 / 23.1 秒 / 79.3 tok/s | 102 / 16.3 秒 / 113.2 tok/s |

- **推荐从 16 GiB 起步。** 这个配置下，`host` 组过载（等待队列平均 4.3～4.9 个请求），`kvcs` 组的 TTFT 中位数为 0.5～0.6 秒，存储层确实参与读取。
- **`kvcs` 组在这个配置下并不稳定。** `kvcs` 组共跑了 4 次，其中 2 次在预热阶段停滞（一个请求一直在排队，没有请求在处理，GPU 空闲），整轮没有结果。跑完的 2 次 P99 为 77 秒和 134 秒，尾部请求依然慢。判断与处理方法见上级 README 第 12 节「请求停滞」。
- **2 GiB 调得过小。** 两组都过载，TTFT 中位数在 16～23 秒，原因与数据盘有关，见第 2 节。
- **存储层被读到，不代表结果一定更好。** 读回只有在快于重新计算时才有收益。

### 行不通的做法

| 做法 | 结果 | 原因 |
|---|---|---|
| 提高并发到 64 | TTFT 中位数 47.0 秒，严重过载 | 未命中的前缀要重新计算，GPU 先过载 |
| 只回放长会话（峰值上下文不低于 512K tokens） | 两组都过载 | 一开始上下文就很长 |
| 只靠延长回放时间 | 存储层用不上 | 并发 16 时工作集装得下两层 |

## 2. 减少 SDK 超时：数据盘从 ESSD PL1 改为 AutoPL

### 现象

vLLM 日志出现下面两类日志，前后成对出现：

```text
IOChannel: timeout(-ETIMEDOUT) batch_id=S-<编号> op=11 keys=<n> elapsed_ms=<毫秒>
RingWorker[<线程>/S]: wait timeout(-ETIMEDOUT), expected <n> got 0
```

`S` 表示写入，`G` 表示读取，`E` 表示查询。超时的含义是 SDK 等到了时限，操作没有在时限内完成。存储服务一侧的操作全部成功，请求也没有因此失败。代价是：写入超时的那批块没有存进 KVCacheStore，之后再次用到时只能重新计算。

### 原因

- **PL1 盘的带宽到了上限。** 按 KV 块大小（约 14.55 MB）测试，4 个和 16 个并发的结果相同，读写都约为 380 MiB/s。
- **读回一个前缀的时间和重新计算差不多（估算）。** 平均每个请求输入约 15 万 tokens，对应的 KV 约 1.4 GB。读写同时进行时，平均每秒读约 0.19 GB，读回一个这样的前缀要约 4～7 秒，重新计算同样多的 tokens 要约 5～9 秒。

### 做法

1. **变更前先测数据盘的带宽。** `install_g3.sh` 自带的 `kvcs_cli bench` 用的是 128 KB 的小对象，结果（约 50 MiB/s）反映的是单次操作的开销，不能当作带宽。测带宽时把 `--value-size` 设为一个 KV 块的大小（约 14.55 MB）；`get` 要沿用 `put` 的 `--key-prefix`，并加 `--skip-warmup`。

2. **变更云盘。** 在控制台或用阿里云 CLI 调用 `ModifyDiskSpec`，把 `DiskCategory` 设为 `cloud_auto`，`ProvisionedIops` 设为 `50000`。可以先带 `DryRun=true` 预检。变更约 1 分钟生效，盘上的数据保留。这一步在云平台侧完成，不在节点上执行。

3. **变更后再测一遍带宽，并在压测期间采样。** `disk_sampler.py` 每秒记录数据盘的读写量和忙碌时间，结果写入 `disk.csv`。

### 效果

数据盘带宽（500 GiB，AutoPL 预配置 50,000 IOPS）：

| 测法 | ESSD PL1 | ESSD AutoPL |
|---|---:|---:|
| 写入，4 个并发 | 约 378 MiB/s | 985 MiB/s |
| 读取，4 个并发 | 约 380 MiB/s | 918 MiB/s |
| 写入，16 个并发 | 约 378 MiB/s | 1,214 MiB/s |
| 读取，16 个并发 | 约 380 MiB/s | 1,227 MiB/s |

SDK 超时的批次：

| 配置 | 写入超时 | 读取超时 | 超时涉及的块 | 查询超时 |
|---|---:|---:|---:|---:|
| 主机内存层 2 GiB，ESSD PL1 | 45 个批次 | 7 个批次 | 1,158 个，约占存入量的 18% | 512 条 |
| 主机内存层 16 GiB，ESSD AutoPL | 29 个批次 | 3 个批次 | 479 个，约占存入量的 10% | 52 条 |
| 同上，重复运行中跑完的一次 | 20 个批次 | 5 个批次 | 1,080 个，约占存入量的 22% | 0 条 |

第二组运行期间，数据盘的忙碌时间只占 10%，读写合计平均 136 MB/s，单秒峰值 1.54 GB/s。

### 使用时注意

- **超时减少了，但没有消失。** SDK 的等待时限默认 5 秒（`io_timeout_s`），任务排队的时间也算在时限内，所以数据盘只忙 10% 时仍有超时。调大或调小 `io_timeout_s` 之后超时数量如何变化，还没有验证。
- **改善不能只归到换盘上。** 两轮测试之间同时改了主机内存层的大小（2 GiB 到 16 GiB）和盘的类型。
- **升级到 PL2 解决不了问题。** 此前按官方公式核对过，500 GiB 这一档的 PL1 与 PL2 在吞吐和 IOPS 上几乎相同。
- **AutoPL 会产生额外费用。** 预配置性能和性能突发按量计费，本地域的单价和实际费用没有核对；16 个并发的结果超过了不开性能突发时的吞吐上限，说明用到了性能突发。
- **出现超时时按顺序排查**：存储服务有没有出错，数据盘是不是瓶颈，超时的数量和分布。命令见上级 README 第 12 节。

## 3. 每轮测试前后的检查清单

测试前：

- [ ] `HOST_TIER_GIB` 已按本轮的目的事先设好，并在 `deploy.txt` 里核对
- [ ] `kvcs` 组启动前已用 `reset_g3_data.sh` 清空 G3 数据目录
- [ ] 每一组都用了新的 `CACHE_EPOCH`
- [ ] 上一组的容器已删除，显存占用降到接近 0，`/dev/shm` 里的 `vllm_offload_*.mmap*` 文件已清理
- [ ] `disk_sampler.py` 已启动

测试后：

- [ ] `suite.log` 里没有 `AGENTX FAILED`，各组的汇总文件不为空。脚本正常退出不代表每一组都跑完了
- [ ] 回放期间没有出现请求停滞：正在处理的请求数不会长时间为 0（上级 README 第 12 节「请求停滞」）
- [ ] `loaded_blocks` 大于 0，存储服务的读出量有增长
- [ ] 统计了写入、读取、查询三类超时的数量

  ```bash
  grep -cE 'batch_id=S-' <vLLM 日志文件>          # 写入超时的批次数
  grep -cE 'batch_id=G-' <vLLM 日志文件>          # 读取超时的批次数
  grep -c 'returned error -110' <vLLM 日志文件>   # 查询超时的条数
  ```

- [ ] 数据盘的忙碌时间占比和每秒读写量（`disk.csv`）
- [ ] 失败请求数、TTFT 的 P50、P90、P99，以及按单个请求的 TTFT 分段计数
