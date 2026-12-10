# Qwen4-35B-A3B 单机接入 KVCacheStore G3：TTFT、缓存命中率与吞吐的对照方案

> 最后更新: 2026-12-10
> 状态: 2026-12-10 在 1 台单卡节点上完成 G3 安装与验收、正确性闸门和 W3 的 c16 对照；W1、W2 和 W3 的其他并发未执行。引擎镜像含一处 SDK 兼容补丁，所有结果只代表「SDK 加该补丁」，不是官方支持的组合
> 验证对象: KVCacheStore G3 分布式缓存池（自行部署的 Trial 软件）+ vLLM `OffloadingConnector` / `KvcsTieringSpec`
> 不包含: 阿里云托管 KVCacheStore 实例、灵骏 EBOF 硬件、多节点共享与 RDMA

本目录在 [single-node](../single-node/README.md) 基线上增加缓存层级，回答一个问题：**同一台单机、同一个模型，接入 KVCacheStore 后 TTFT、缓存命中率和吞吐各变化多少，其中多少是产品带来的。** 它落实的是 [优化思路第 3 节](../agentx/optimization-playbook.md) 的「前缀 KV 分级与卸载」。

## 主要结论

1. **主机内存层为默认大小（44 GiB）时，收益几乎全部来自主机内存层。** c16 的真实 traces 下，加上主机内存层后输出提高到 3.4 倍、TTFT 中位数从 17.0 秒降到 0.33 秒；再加 KVCacheStore，输出只再高 0.5%（见 5.5）。
2. **显存加 16 GiB 主机内存装不下工作集时，KVCacheStore 起作用。** 数据盘为 ESSD AutoPL 时，不接 KVCacheStore 的那组过载（TTFT 中位数 16.0 秒）；接上后中位数降到 0.61 秒，输出提高到 1.8 倍（见 5.10）。
3. **以上结果每组只跑了一次**，两组的差值与单次运行的波动分不开。

想直接了解细节时看这几节：技术架构与数据流见第 10 节，已验证可用的测试配置见第 11 节，遇到的问题见第 12 节，报错速查见第 13 节。

## 1. 需不需要 ACK Pro

不需要。G3 有两种部署方式，官方文档对两者的要求如下：

| 方式 | 前提 | 适合 |
|---|---|---|
| 手动部署 | 支持 systemd 的 Linux 主机，APT/YUM 安装组件 | 本项目：单台 GPU 节点 |
| Helm Chart | 已有 Kubernetes 集群（1.20 及以上，runc 运行时），数据面 Pod 需要 privileged、宿主机网络和宿主机端口 | 多节点缓存池 |

本方案采用手动部署。Helm 在单节点上没有收益：DaemonSet 分组、跨节点放置和 3 副本 Master 都是多节点才用到的能力，而集群本身、镜像仓库和 GPU 节点接入都有额外的成本和工作量。

文档只约束 Kubernetes 版本和运行时，没有绑定 ACK Pro。以后做多节点验证时，也可以继续手动部署。

## 2. 验证范围与三条边界

1. **验证的是 G3 软件，不是托管产品。** 托管 KVCacheStore 要求灵骏裸金属节点和 VSC 挂载，起步 300 TiB 并从创建起计费，在当前 GPU 节点上无法使用。两者通过相同的本机 EFC socket 和同一套 SDK 接入引擎，但介质不同。
2. **存储介质是节点数据盘上的目录，不是本地 NVMe。** 节点只有一块数据盘，上面还有模型，所以 EFC 使用 `fs` 后端，脚本不格式化任何磁盘。数据盘的读写带宽用 `kvcs_cli bench` 实测，结果只代表这台节点，不能当作产品硬件的性能。本次节点的数据盘最初是 ESSD PL1，后来在线变更为 ESSD AutoPL 并预配置性能（见 5.1）。
3. **单节点没有「跨节点共享」收益。** 产品提升命中率靠容量、共享范围、存活时间三个因素，本方案只能观察到容量和引擎重启后的存活时间。

文档列出的 G3 环境是灵骏裸金属，并称多云或自建 IDC 部署需要白名单授权；普通 ECS 不在已列明的范围内。如果组件安装后拒绝运行，需要联系商务或提交工单，这不属于脚本能解决的问题。

## 3. 实验设计

### 三个对照组

vLLM 侧的缓存分三层：显存 → 主机内存 → KVCacheStore。只比较「开」和「关」会把主机内存层的收益算到产品头上，所以设三个对照组，三者使用同一个镜像，只有缓存层不同。

| 对照组 | 显存 | 主机内存 | KVCacheStore | 回答的问题 |
|---|---|---|---|---|
| `baseline` | 有 | 无 | 无 | 现有基线 |
| `host` | 有 | 有 | 无 | 只增加主机内存层能拿到多少 |
| `kvcs` | 有 | 有 | 有 | 在主机内存层之上，产品再增加多少 |

产品的增量是 `kvcs − host`，而不是 `kvcs − baseline`。官方文档的参考数据也说明了这一点：在其测试条件下，命中率从 6.2% 提升到 34.3% 来自主机内存层，提升到 99.6% 才用到 KVCacheStore（官方口径，硬件为单张 RTX 2080 Ti、模型为 Qwen2.5-0.5B，不代表本机结果）。

### 容量与工作集（估算，以启动日志为准）

| 项目 | 取值 | 说明 |
|---|---:|---|
| 显存 KV 池 | 3,036,627 tokens | 本次节点三组的启动日志值（单机基线记录为 2,773,978） |
| 主机内存层 | 44 GiB；引擎指标给出 6,974,749 tokens | `kv_offload_config_info` 的 `cpu_kv_cache_size_tokens` |
| 两层合计 | 约 1,000 万 tokens | 超过这个规模的工作集才会用到 KVCacheStore。引擎不报告主机内存层里已经缓存了多少数据；`kv_offload_cpu_cache_usage_perc` 是正在传输的数据占该层的比例，不是占用量（见 5.6 读数第 3 条） |

### 工作负载

| 负载 | 内容 | 看什么 |
|---|---|---|
| W1 随机冷请求 | 与 [单机稳态表](../single-node/README.md) 相同的输入长度、并发和随机种子 | 命中率为 0% 是预期；`kvcs` 相对 `baseline` 的 TTFT 和吞吐差值就是未命中请求的写入开销 |
| W2 重复长前缀 | 第一遍写入缓存，第二遍重放同一批请求 | 第二遍的命中率和 TTFT；两遍分别报告，不做平均 |
| W3 真实 Agent traces | AgentX，c8 / c16 / c32，900 秒，设置与单机表一致 | 真实负载下命中率从 47%～50%（c16、c32 历史值）能回升多少，TTFT 长尾和吞吐如何变化 |
| W4 引擎重启 | 发送同一长请求，重启 vLLM 后再发送 | `kvcs` 组重启后仍能命中；`host` 组的主机内存层随进程消失 |

### 顺序

1. G3 部署并通过验收。
2. 正确性闸门：三个对照组各走一遍「显存命中」「主机内存命中」「存储命中」三条路径，回答有确定答案的查找任务，正确率与 `baseline` 组的冷请求比较。
3. W4，确认存储层确实参与读取。
4. W1、W2。
5. W3。

正确性闸门不通过时，后面各步的性能数字不能用于评价产品。

## 4. 操作步骤

把本目录同步到 GPU 节点，在节点上的 `qwen4-35b-a3b-production-serving/` 目录下执行。`deployment/` 负责安装、构建镜像和启动对照组，`scripts/` 是测试与测量脚本。脚本在本机可以先做一次离线自测：

```bash
python3 single-node-with-kvcachestore-g3/scripts/selftest_local.py
```

**部署 G3 并验收**（依次做环境检查、安装、验收，任一步不通过即停止）

```bash
bash single-node-with-kvcachestore-g3/deployment/install_g3.sh
```

**构建带 SDK 的 vLLM 镜像**（构建后检查镜像能否导入分层缓存模块，并打印压测客户端的数据集参数名）

```bash
bash single-node-with-kvcachestore-g3/deployment/build_vllm_image.sh
```

**正确性闸门（三条路径各测一组）**

```bash
P=single-node-with-kvcachestore-g3/deployment
D=single-node-with-kvcachestore-g3/scripts
# 显存命中：baseline 组，同一进程内重复发送
CACHE_EPOCH=parity-$(date +%s) ARM=baseline bash $P/deploy_vllm_arm.sh
ARM=baseline python3 $D/check_parity.py --tag baseline-cold --repeat 10
# 主机内存命中：每次请求前先预填充 340 万 token 的其他前缀，把显存 KV 池换一遍
CACHE_EPOCH=parity-$(date +%s) ARM=host bash $P/deploy_vllm_arm.sh
ARM=host python3 $D/check_parity.py --tag host-dram --repeat 2 --evict-tokens 3400000
CACHE_EPOCH=parity-$(date +%s) ARM=kvcs bash $P/deploy_vllm_arm.sh
ARM=kvcs python3 $D/check_parity.py --tag kvcs-cold --repeat 10
ARM=kvcs python3 $D/check_parity.py --tag kvcs-dram --repeat 2 --evict-tokens 3400000
# 存储命中：每次请求前重启引擎，显存和主机内存都清空
ARM=kvcs python3 $D/check_parity.py --tag kvcs-storage --repeat 2 \
  --restart "bash $P/deploy_vllm_arm.sh --restart"
python3 $D/check_parity.py --summarize
```

`--evict-tokens` 取 340 万是因为本次节点上 `kvcs` 组的显存 KV 池为 3,036,627 tokens；换节点后以启动日志为准。不要用 `docker restart` 重启引擎：进程退出后 `/dev/shm` 里的卸载缓冲文件不会清理，再次启动会因空间不足失败。`deploy_vllm_arm.sh --restart` 先清理再启动。

**引擎重启后的命中检查**

```bash
ARM=kvcs CACHE_EPOCH=restart-$(date +%s) bash $P/deploy_vllm_arm.sh
ARM=kvcs bash $D/restart_hit_check.sh
```

**性能对照（每组执行一次）**

```bash
for arm in baseline host kvcs; do
  CACHE_EPOCH=w-$arm-$(date +%s) ARM=$arm bash $P/deploy_vllm_arm.sh
  ARM=$arm bash $D/run_kvcs_bench.sh all
done
python3 $D/summarize_arms.py /data/kvcs-bench
```

**真实 traces**

```bash
ARMS="baseline host kvcs" CONCS="8 16 32" \
  bash single-node-with-kvcachestore-g3/scripts/run_agentx_matrix.sh
```

`run_agentx_matrix.sh` 每次运行都启动新容器并使用新的 `CACHE_EPOCH`，上一次运行写入的缓存不会被下一次读到。开始前会检查数据盘剩余空间，不足时用 `reset_g3_data.sh` 清空 G3 数据目录。只跑两组、一个并发并调小主机内存层的做法见第 11 节。

每组的结果汇总在 `/data/kvcs-bench/<组名>/agentx-c<并发>.summary.json`，原始数据在 `/data/agentx-runs/<组名>-agentx-c<并发>/`。

**组与组之间的清理。** 每次测试前依次做四件事，并把检查值记进日志：删除上一组的全部容器，等到显存占用降到接近 0；删除 `/dev/shm` 里的 `vllm_offload_*.mmap*` 文件；跑 `kvcs` 组之前用 `reset_g3_data.sh` 清空 G3 数据目录；为每组换一个新的 `CACHE_EPOCH`。主机内存层是引擎进程的内存，新容器启动后为空。

**只回放长会话。** 先用 `filter_long_traces.py` 选出长会话，再通过 `DATASET_FILE` 指给 `run_agentx.sh`，做法见 [AgentX 工具说明](../agentx/README.md#1-单机)。

## 5. 结果

### 5.1 部署验收、命中路径与数据盘带宽（2026-12-10，1 台单卡节点）

| 项目 | 结果 |
|---|---|
| 节点 | ecs.gn9gc.8xlarge，Ubuntu 22.04（内核 5.15，不在官方已验证列表），32 vCPU、185 GB 内存，`/data` 可用 398 GB，`/dev/shm` 93 GB |
| G3 | 组件 0.8.0-1，三个服务 active，节点注册成功，本机读写与池化读写正确 |
| vLLM | 基础镜像内版本 `0.1.dev26393+gf247de72b`；派生镜像加装 kvcs SDK 0.8.0 与兼容补丁 |
| 三组启动 | `baseline`、`host`、`kvcs` 均能启动并通过健康检查；`kvcs` 组显存 KV 池 3,036,627 tokens（可用 KV 缓存显存 26.88 GiB） |
| 显存命中 | 冷请求 `cached_tokens` 为 0；同一进程内再次发送约 7500 token 的提示，命中 6528 |
| 主机内存命中 | 预填充 401.8 万 token 的其他前缀把显存 KV 池换过一遍后，`host` 与 `kvcs` 组仍能命中，日志没有存储读回记录 |
| 存储命中 | 引擎重启后 `kvcs` 组仍命中 6528，日志出现 `loaded 9/9 EFC blocks` |

G3 在普通 ECS 上可以安装并运行，文档没有声明支持这种环境，遇到问题时官方不承担兼容性责任。部署中修正的问题见第 12 节。

**数据盘带宽**

按一个 KV 块的大小（约 14.55 MB）测试，每批 4 个键，读取的是刚写入的同一批键：

| 测法 | ESSD PL1 | ESSD AutoPL（预配置 50,000 IOPS） |
|---|---:|---:|
| 写入，4 个并发 | 约 378 MiB/s | 985 MiB/s |
| 读取，4 个并发 | 约 380 MiB/s | 918 MiB/s |
| 写入，16 个并发 | 约 378 MiB/s | 1,214 MiB/s |
| 读取，16 个并发 | 约 380 MiB/s | 1,227 MiB/s |

- **PL1 的结果到达了数据盘的上限**：4～16 个并发的结果相同，数据盘计数也是同一水平；清掉系统页缓存前后读取速度相同，说明读取确实经过磁盘。
- **128 KB 小对象的测试结果不能当作带宽**：这种测法只有约 50 MiB/s，反映的是单次操作的开销。
- **数据盘在 2026-12-10 在线变更为 AutoPL**（`ModifyDiskSpec`，`DiskCategory=cloud_auto`、`ProvisionedIops=50000`），约 1 分钟生效，盘上的数据保留。按官方公式，这块 500 GiB 的盘基准吞吐量是 350 MB/s，预配置部分是 781 MB/s，不开性能突发时合计上限是 1,131 MB/s。16 个并发的结果高于这个上限，说明用到了默认开启的性能突发。预配置性能和性能突发按量计费，本地域的单价和实际费用没有核对；按官方文档的示例单价估算，50,000 IOPS 约 3.1 元/小时。
- **存储读回是否划算，要用真实请求判断**（估算）：按约 2.1～2.8 万 tok/s 的 Prefill 速度和每 token 约 6.8～9.5 KB 的 KV 折算，重新计算相当于约 0.17～0.27 GB/s 的存储带宽。

### 5.2 正确性闸门

2026-12-10 实测，数字取自 `check_parity.py --summarize`。76 个请求全部答对。

| 路径 | 对照组 | 请求数 | 正确率 | 平均 `cached_tokens` | 存储读回次数 |
|---|---|---|---:|---:|---:|
| 显存命中 | baseline | 30 | 100% | 2103 | — |
| 显存命中 | kvcs | 30 | 100% | 2103 | 0 |
| 主机内存命中 | host | 5 | 100% | 2176 | — |
| 主机内存命中 | kvcs | 5 | 100% | 2176 | 0 |
| 存储命中 | kvcs | 6 | 100% | 2176 | 6 |

闸门通过。样本只有几十个请求、提示约 2400 token，一次答错不构成结论，也不能据此排除长上下文下的差异。

### 5.3 W1 随机冷请求（未命中的代价）

未执行。

### 5.4 W2 重复长前缀

未执行。

### 5.5 W3 真实 Agent traces

**c16，正式采样 900 秒，三组**（2026-12-10，同一节点、同一镜像、同一天，每组各跑一次；原始汇总见 [results/](results/)）

| 指标 | baseline | host | kvcs |
|---|---:|---:|---:|
| 完成的请求数 | 88 | 364 | 367 |
| 失败请求 | 0 | 0 | 0 |
| TTFT P50 (ms) | 17,011 | 333 | 410 |
| TTFT P90 (ms) | 151,082 | 17,665 | 4,007 |
| TTFT P99 (ms) | 203,800 | 45,740 | 45,361 |
| TPOT P50 (ms) | 37.2 | 15.7 | 15.9 |
| 输入 (tok/s) | 13,132 | 53,071 | 54,845 |
| 输出 (tok/s) | 106.4 | 360.8 | 362.4 |
| 缓存命中率 | 33.43% | 54.18% | 58.74% |
| KV 使用率，均值 / 峰值 | 55.7% / 99.7% | 47.0% / 99.7% | 46.5% / 99.9% |
| 抢占次数，峰值 | 1 | 1 | 3 |

**结论**

- 加上主机内存层（`host − baseline`）：输出由 106.4 提高到 360.8 tok/s（3.4 倍），TTFT P50 由 17.0 秒降到 0.33 秒，P90 由 151 秒降到 17.7 秒，命中率由 33.43% 升到 54.18%。不走 G3 时显存 KV 池被占满，请求大量排队；加上主机内存层后排队基本消失。
- 再加上 KVCacheStore（`kvcs − host`）：输出只再提高 0.5%（360.8 到 362.4 tok/s），命中率再升 4.6 个百分点（54.18% 到 58.74%），TTFT P90 由 17.7 秒降到 4.0 秒，P50 由 333 ms 升到 410 ms，P99 两者都在 45 秒左右。
- 在这台单机、c16 的真实 traces 下，收益几乎全部来自主机内存层；KVCacheStore 存储层的增量很小。`kvcs` 组从存储读回的记录只有 8 条、共 83 个 EFC 块（约 1.2 GB），约为同一运行全部命中所需 KV（约 263 GB）的 0.5%：c16 的活跃上下文远小于显存加主机内存两层的容量。

读这组数字时要注意三点：

1. **三组处理的不是同一批请求。** 回放按固定并发进行，服务越快，900 秒内推进的会话轮次越多。因此三组的命中率只说明各自运行期间的情况；TTFT 和吞吐的差距可以直接比较。
2. **每组只跑了一次**，`kvcs − host` 的差值大小与单次运行的波动分不开。`kvcs` 组的 vLLM 日志里有 13 条 SDK 超时，请求没有失败。
3. **基线与历史数字不同。** 本次 `baseline` 在 c16 的命中率为 33.43%，[单机历史结果](../single-node/README.md)为 47.25%；本次三组都加了 `--block-size 16`、`--enable-prompt-tokens-details` 和 `PYTHONHASHSEED=0`，历史数字只作参照。

W3 的其他并发未执行。参考值（[单机历史结果](../single-node/README.md)，当时未启用 `--enable-prompt-tokens-details`）：c8 命中 93.05%、输出 384.4 tok/s；c32 命中 50.02%。

### 5.6 让存储层更多参与的两次尝试

两次都在 `host` 和 `kvcs` 之间比较，每组只跑了一次，都没有得到可用的对照。

**提高并发到 c64（完整数据集）**

`kvcs` 组完成 194 个请求，TTFT 中位数 47.0 秒、P90 412.6 秒，输出 152.3 tok/s，命中率 5.48%，严重过载。从存储读回 6,660 个 EFC 块（约 97 GB），存储层被大量读取，但没有换来可用的服务指标。`host` 组在同一并发的预热阶段中止，没有形成对照。

**长会话，c16**

只回放峰值上下文不低于 512K tokens 的 70 个会话（平均峰值约 74.8 万 tokens），16 个并发会话的上下文合计超过显存加主机内存两层的容量。

| 指标 | host | kvcs |
|---|---:|---:|
| 完成的请求数 | 102 | 130 |
| 失败请求 | 0 | 0 |
| TTFT P50 (ms) | 1,023 | 19,366 |
| TTFT P90 (ms) | 278,422 | 184,077 |
| TTFT P99 (ms) | 371,481 | 383,100 |
| 输出 (tok/s) | 162.7 | 202.5 |
| 缓存命中率 | 25.62% | 22.57% |
| 等待队列，均值（个） | 约 8 | 约 8 |

`kvcs` 组存储服务计数器记录写入 91.2 GB、读出 134.1 GB。

读数：

1. 两组都过载，TTFT 的 P90 在 3～4.6 分钟，这个负载下无法评价存储层对 TTFT 的作用。
2. `kvcs` 组完成的请求多 27%、输出高 24%，TTFT 中位数却差得多（19.4 秒对 1.0 秒）。这个差值不来自旧缓存（两组都从空缓存开始），而是来自快、慢两类请求数量的比例：

   | TTFT | host | kvcs |
   |---|---:|---:|
   | 1 秒以内 | 51 | 50 |
   | 1 秒～1 分钟 | 26 | 40 |
   | 1～3 分钟 | 3 | 26 |
   | 3 分钟以上 | 22 | 14 |
   | 合计 | 102 | 130 |

   两组 1 秒以内的请求数几乎相同，中位数正好落在快、慢两群的交界上。过载且快慢两极分化时，TTFT 中位数不宜用来比较两组。
3. 这两次尝试里读到的存储层数据，不能直接归因为「主机内存层已满后溢出」。引擎不报告主机内存层里已经缓存了多少数据；`kv_offload_cpu_cache_usage_perc` 按指标说明是「正在传输的数据占主机内存层的比例」（0 表示空闲，1 表示饱和），不是占用量。判断两层是否装满改用结果：同一批提示在不接 KVCacheStore 的一组未命中，在接 KVCacheStore 的一组命中并伴随存储读回（5.10）。

### 5.7 W4 引擎重启

| 检查点 | kvcs |
|---|---|
| 同一进程内再次发送，`cached_tokens` | 6528 |
| 重启后发送，`cached_tokens` | 6528（`loaded 9/9 EFC blocks`） |

以上为 `restart_hit_check.sh` 的实测值，提示约 7500 token。`baseline` 和 `host` 组没有跨进程保存 KV 的层，重启后不命中是设计预期，本次没有测。

### 5.8 单条长提示在各条路径上的 TTFT（部分）

`kvcs` 组，单并发；存储命中路径和另外两组没有测。

| 提示长度（实际 token 数） | 冷请求（重新计算） | 显存命中 | 主机内存命中 |
|---|---:|---:|---:|
| 约 8K（13,119） | 592 ms | 29 ms | 36～48 ms |
| 约 32K（54,329） | 2,732 ms | 111 ms | 124～125 ms |

从主机内存读回一个 5.4 万 token 提示的 KV 只需约 125 ms，约为重新计算（2.7 秒）的 4.6%。这组数字测于改用 AgentX 对照之前，当时冷请求与命中路径使用了内容不同、长度相同的提示；脚本已改为同一条提示，改动后没有重跑。

### 5.9 主机内存层调小到 2 GiB 后的对照（2026-12-10，c16，完整数据集）

两组的主机内存层都设为 2 GiB（引擎报告 315,862 tokens），其余设置与 5.5 相同，先跑 `kvcs` 并在之前清空 G3 数据目录。两层容量因此降到约 335 万 tokens，低于 16 个并发同时活跃的上下文，存储层被大量读到。数据盘当时还是 ESSD PL1。

| 指标 | host | kvcs |
|---|---:|---:|
| 完成的请求数 | 90 | 102 |
| 失败请求 | 0 | 0 |
| TTFT P50 (ms) | 23,071 | 16,329 |
| TTFT P90 (ms) | 125,876 | 148,008 |
| TTFT P99 (ms) | 191,254 | 207,509 |
| 输出 (tok/s) | 79.3 | 113.2 |
| 缓存命中率 | 34.32% | 36.65% |
| 等待队列，均值（个） | 5.4 | 5.4 |

`kvcs` 组存储服务计数器记录读出 171.9 GB、写入 102.8 GB；vLLM 日志记录读回 11,360 个块、存入 6,355 个块。读回量约 2,470 万 tokens，是同一运行全部输入（1,510 万 tokens）的 1.6 倍。

读数：

1. 两组都过载：等待队列平均 5.4 个请求，TTFT 中位数 16～23 秒，没有达到「中位数 1 秒以内」的目标。
2. 存储层这次确实被读到：读回的 tokens 是全部输入的 1.6 倍，说明同一批前缀被多次读回。
3. 配置相同时，`kvcs` 组完成的请求多 13%，输出高 43%，但 P90 和 P99 更高。
4. 原因（估算）：平均每个请求输入约 15 万 tokens，对应的 KV 约 1.4 GB。PL1 盘读写同时进行时，这次运行平均每秒读约 0.19 GB、写约 0.11 GB，读回一个这样的前缀要约 4～7 秒，重新计算同样多的 tokens 要约 5～9 秒，两者接近。
5. SDK 超时：45 个写入批次、7 个读取批次、3 个查询批次超时，涉及 1,158 个块（约占存入量的 18%），另有 512 条查询超时；存储服务一侧记录的操作全部成功。原因见第 10 节。

汇总文件是 `results/agentx-c16-2gib-<组名>-summary.json`。

### 5.10 数据盘改为 AutoPL、主机内存层调小到 16 GiB 后的对照（2026-12-10，c16，完整数据集）

两组的主机内存层都设为 16 GiB（引擎报告 2,535,491 tokens），两层容量约 557 万 tokens。数据盘已变更为 ESSD AutoPL（见 5.1）。其余设置与 5.9 相同，运行期间每秒采集一次数据盘的读写量和忙碌时间。

| 指标 | host | kvcs |
|---|---:|---:|
| 完成的请求数 | 133 | 323 |
| 失败请求 | 0 | 0 |
| TTFT P50 (ms) | 16,039 | 606 |
| TTFT P90 (ms) | 96,115 | 13,028 |
| TTFT P99 (ms) | 216,110 | 76,604 |
| 输入 (tok/s) | 20,699 | 47,805 |
| 输出 (tok/s) | 166.7 | 306.2 |
| 缓存命中率 | 25.04% | 49.79% |
| 等待队列，均值（个） | 4.9 | 1.7 |

按单个请求的 TTFT 分段计数：

| TTFT | host | kvcs |
|---|---:|---:|
| 1 秒以内 | 34 | 185 |
| 1 秒～10 秒 | 24 | 98 |
| 10 秒～1 分钟 | 46 | 35 |
| 1～3 分钟 | 20 | 5 |
| 3 分钟以上 | 9 | 0 |

`kvcs` 组在正式采样期间从存储读出 90.6 GB、写入 42.5 GB，读回 6,236 个块（约 1,360 万 tokens，是同一运行全部输入 4,415 万 tokens 的 31%）。同一期间数据盘的忙碌时间占 10%，读写合计平均 136 MB/s，单秒峰值 1.54 GB/s。

读数：

1. 「溢出到存储」和「TTFT 中位数 1 秒以内」这次同时成立：`kvcs` 组的中位数是 0.61 秒，存储层读回量占全部输入的 31%。
2. `host` 组过载：等待队列平均 4.9 个请求，中位数 16.0 秒。显存加 16 GiB 主机内存（约 557 万 tokens）装不下 16 个并发的工作集。接上 KVCacheStore 后，完成的请求是 2.4 倍，输出高 84%，中位数从 16.0 秒降到 0.61 秒；P99 为 76.6 秒，尾部仍然慢。
3. 与主机内存层为 44 GiB 时的 `kvcs` 组（367 个请求、362 tok/s、P50 0.41 秒、P90 4.0 秒）相比，16 GiB 加存储达到了请求数的 88%、输出的 85%，P90 更差。
4. 与 5.9 相比，这次同时改了两项（主机内存层从 2 GiB 到 16 GiB，数据盘从 PL1 到 AutoPL），改善不能单独归到换盘上。
5. 数据盘这次不是瓶颈：磁盘忙碌时间只占 10%。
6. SDK 超时减少了，但没有消失：29 个写入批次、3 个读取批次超时，涉及 479 个块（约占存入量的 10%），另有 52 条查询超时。磁盘只忙 10% 时仍有超时，说明「数据盘被读写占满」不是唯一原因；之后读镜像内的源码确认了另一个原因：任务排队的时间算在 SDK 的 5 秒时限内（见第 10 节），这一点还没有通过调整参数验证。这些超时对结果的影响没有量化，请求没有因此失败。

汇总文件是 `results/agentx-c16-16gib-autopl-<组名>-summary.json`。

## 6. 判读口径

1. **命中率同时看两个来源**：`vllm:prefix_cache_hits` 计数器的增量，以及 vLLM 日志中 `[KvcsSecondaryTierManager] loaded` 的块数。前者是否包含存储层命中尚未确认；后者为 0 而前者上升时，收益来自主机内存层。存储侧的读写量以存储服务的计数器 `kvcs_efc_data_bytes_total` 为准。
2. **TTFT 看 P50、P90、P99**，过载时加看按单个请求的分段计数（见 5.6）。
3. **吞吐看输出 tok/s 和总 TPM。** 命中率上升而 TTFT 或吞吐没有改善，说明瓶颈在读取路径：从存储读取 KV 只有在带宽高于重算时才有收益（见 5.1）。
4. **结论以同批的对照组为准**，历史数字只作参照。

## 7. 换环境时需要重新确认的风险

| 风险 | 确认方式 | 不通过时 |
|---|---|---|
| vLLM 镜像版本低于 0.23.0，没有分层缓存模块 | `build_vllm_image.sh` 构建后的导入检查 | 更换基础镜像 |
| 换 SDK 或 vLLM 版本后，镜像里的 SDK 兼容补丁是否还需要 | 第一个请求能否返回 | 重新确认补丁；仍不兼容则停止 |
| 官方文档只以 Qwen2.5-0.5B 为例；Qwen4-35B-A3B 的混合架构、NVFP4 KV 和 MTP 能否与卸载连接器一起工作没有文档说明 | 三组能否启动；`check_parity.py` | 用 `DROP_SPEC=1` 去掉投机解码后对三组重测；仍不一致则停止 |
| 节点操作系统（官方已验证的是 Alibaba Cloud Linux 3、Ubuntu 24.04）和普通 ECS 都不在文档列明的范围内 | 组件能否安装并启动 | 联系商务或提交工单确认兼容性 |
| 压测客户端的前缀重复数据集参数名随 vLLM 版本变化 | `build_vllm_image.sh` 末尾打印的参数名 | 修改 `run_kvcs_bench.sh` 中的 `PREFIX_DATASET` 及 W2 参数 |
| 工作集写满数据盘，连带影响模型、日志和结果文件 | `run_agentx_matrix.sh` 运行前的剩余空间检查 | 用 `reset_g3_data.sh` 清空 G3 数据目录 |

## 8. 脚本

`deployment/`：安装、构建镜像、启动对照组

| 脚本 | 作用 |
|---|---|
| [install_g3.sh](deployment/install_g3.sh) | 环境检查，然后安装 Redis、kvcs-efc、kvcs-master、kvcs-node-manager 并验收（节点注册、本机与池化读写、小对象的读写开销）；不格式化磁盘 |
| [build_vllm_image.sh](deployment/build_vllm_image.sh) 与 [Dockerfile.vllm-kvcs](deployment/Dockerfile.vllm-kvcs) | 构建带 kvcs SDK 的 vLLM 镜像，并检查镜像能否导入分层缓存模块 |
| [patch_kvcs_sdk.py](deployment/patch_kvcs_sdk.py) | 构建镜像时运行的 SDK 兼容补丁 |
| [deploy_vllm_arm.sh](deployment/deploy_vllm_arm.sh) | 启动指定对照组，`HOST_TIER_GIB` 设置主机内存层的大小；加 `--restart` 时重启该组的引擎 |
| [reset_g3_data.sh](deployment/reset_g3_data.sh) | 清空 G3 数据目录，需要显式确认路径 |
| [lib.sh](deployment/lib.sh) | 公共函数：容器名、健康检查、缓存计数器、日志窗口、压测客户端、共享内存清理、引擎重启 |

`scripts/`：测试与测量

| 脚本 | 作用 |
|---|---|
| [check_parity.py](scripts/check_parity.py) | 正确性闸门：查找任务的正确率，覆盖显存、主机内存、存储三条命中路径 |
| [restart_hit_check.sh](scripts/restart_hit_check.sh) | 引擎重启后的命中检查 |
| [ttft_paths.py](scripts/ttft_paths.py) | 单条长提示在冷请求、显存命中、主机内存命中、存储命中四条路径上的 TTFT |
| [run_kvcs_bench.sh](scripts/run_kvcs_bench.sh) | W1 与 W2 |
| [run_agentx_matrix.sh](scripts/run_agentx_matrix.sh) | W3，复用 [AgentX 工具](../agentx/README.md) |
| [run_small_tier_suite.sh](scripts/run_small_tier_suite.sh) | 主机内存层调小后的两组对照（先 `kvcs` 后 `host`），见第 11 节 |
| [disk_sampler.py](scripts/disk_sampler.py) | 每秒记录数据盘的读写量、忙碌时间和存储服务的读写计数 |
| [parse_kvcs_log.py](scripts/parse_kvcs_log.py) | 汇总存储层的写入和读回 block 数 |
| [summarize_arms.py](scripts/summarize_arms.py) | 合并三组结果为 `comparison.csv` |
| [selftest_local.py](scripts/selftest_local.py) | 不依赖节点的离线自测 |

节点上生成的 Redis 密码保存在 `/data/kvcs-g3/redis.pass`，不进入仓库。`deployment/` 下的脚本由原来的编号脚本合并而来，合并后没有在节点上重跑；节点上的 G3 是用合并前的脚本安装的，节点上的脚本目录也还是合并前的结构。

## 9. 参考资料

- G3 分布式缓存池概述：https://help.aliyun.com/zh/kvcachestore/user-guide/g3-distributed-cache-pool-overview/
- 手动部署 G3 分布式缓存池：https://help.aliyun.com/zh/kvcachestore/user-guide/manually-deploy-the-g3-distributed-cache-pool
- 使用 Helm Chart 部署 G3 分布式缓存池：https://help.aliyun.com/zh/kvcachestore/user-guide/deploy-g3-distributed-cache-pool-using-helm-chart
- vLLM 接入 KVCacheStore：https://help.aliyun.com/zh/kvcachestore/vllm-integrates-with-kvcachestore
- ESSD AutoPL 云盘：https://help.aliyun.com/zh/ecs/user-guide/essd-autopl-disks
- 变更云盘类型或性能级别（`ModifyDiskSpec`）：https://help.aliyun.com/zh/ecs/developer-reference/api-ecs-2014-05-26-modifydiskspec
- 产品说明：[KVCacheStore](../../../../../alibaba-ai-hub/ai-infra/kvcachestore.md)
- 单机基线：[single-node](../single-node/README.md) · 优化思路：[agentx/optimization-playbook.md](../agentx/optimization-playbook.md)

## 10. 走 KVCacheStore 的技术架构与数据流

### 组件

```
┌──────────────── vLLM 容器 ────────────────┐
│ OffloadingConnector + KvcsTieringSpec     │
│ 第 1 层：显存 KV 池                        │
│ 第 2 层：主机内存层（/dev/shm 中的卸载缓冲）│
└──────────┬────────────────────┬───────────┘
           │ 卸载缓冲（ipc=host）  │ 本机 socket
┌────────────────── 宿主机 ──────────────────────────────┐
│ kvcs-efc：数据面，fs 后端，数据目录 /data/kvcs-g3/fs0        │
│ kvcs-master、kvcs-node-manager：控制面（systemd 服务）      │
│ Redis 容器：元数据（127.0.0.1:6379）                         │
└─────────────────────────────────────────────────────────┘
数据盘：模型文件与 KVCacheStore 的数据共用一块
```

| 部分 | 位置 | 作用 | 怎么观察 |
|---|---|---|---|
| 显存 KV 池 | GPU | 第 1 层缓存。本次节点为 3,036,627 tokens | `vllm:kv_cache_usage_perc`（只统计被运行中请求占用的块） |
| 主机内存层 | 引擎进程的内存，经 `/dev/shm` 里的卸载缓冲传递 | 第 2 层缓存。默认 44 GiB，由 `HOST_TIER_GIB` 调整 | 容量看 `vllm:kv_offload_config_info`；从这一层读回的字节看 `vllm:kv_offload_load_bytes_total` |
| kvcs-efc | 宿主机的 systemd 服务 | 数据面：按键读写 KV 块。引擎通过本机 socket `/var/run/kvcs/efc-grpc.sock` 访问 | `http://127.0.0.1:9093/metrics`，主要是 `kvcs_efc_data_bytes_total` 和 `kvcs_efc_data_ops_total` |
| kvcs-master、kvcs-node-manager | 宿主机的 systemd 服务 | 控制面：节点注册与缓存池管理 | `systemctl status` |
| Redis | 宿主机上的容器 | 元数据 | 容器状态 |

### 一个请求的数据流

1. **查找前缀。** 请求到达后，引擎按前缀逐级查找已经算过的 KV：先查显存，再查主机内存层，最后查 KVCacheStore。
2. **读回命中的部分。** 命中的块从所在层读回显存，从 KVCacheStore 读回时日志写 `loaded N/M EFC blocks`（`N` 是读回成功的块数，`M` 是要读的块数）；没有这行日志而请求返回的 `cached_tokens` 大于 0 时，命中来自显存或主机内存层。
3. **计算未命中的部分。** 引擎只对没有命中的 tokens 做 prefill。
4. **写入下层。** 显存放不下的块卸载到主机内存层。每一批卸载完成后，后台线程随即把它异步复制到 KVCacheStore，不等主机内存层放不下才写。日志写 `stored N/M EFC blocks`。
5. **缓存键。** 键的前缀包含模型标识、块大小和 `CACHE_EPOCH`。换一个新的 `CACHE_EPOCH` 等于换一批键，上一轮运行写入的缓存不会再被读到。

块的大小分两种：引擎的块是 16 tokens（`--block-size 16`）；卸载和存储使用的块约 14.55 MB，约合 2,176 tokens，即 136 个引擎块。

### 各层的淘汰顺序

以下结论来自镜像内的源码（vLLM nightly 的 `vllm/v1/kv_offload/` 和 kvcs SDK 0.8.0 的 `kvcs/integrations/vllm/tiering.py`）。

| 层 | 什么时候写入 | 按什么顺序淘汰 |
|---|---|---|
| 显存 KV 池 | 引擎算出新块的 KV | 由 vLLM 调度器管理，本方案没有改动 |
| 主机内存层 | 显存放不下的块卸载到这里 | 最近最少使用：最久没被访问的先淘汰（默认配置 `lru`，可改为 `arc`）。正在传输的块受引用计数保护，不会被淘汰 |
| KVCacheStore | 每批数据写入主机内存层后，随即异步复制过来 | 接入层没有删除逻辑，数据一直保留到清空数据目录。本次运行中存储服务的删除计数为 0 |

与淘汰相关的三点：

- **默认只存新算出的块。** 前缀命中、没有重新计算的块不会重复写入（`OffloadPolicy.CHUNK_LEVEL`）。
- **写入 KVCacheStore 是异步的，不阻塞请求。** 复制期间，对应的主机内存块受保护，不会被淘汰。
- **写入 KVCacheStore 失败的块，在主机内存层淘汰后就丢失了。** 之后再次用到只能重新计算。

### SDK 的等待时限

- **时限从提交时开始算。** 每个传输任务（一次存入或一次读回）在提交时拿到总时限：提交时刻加上 `io_timeout_s`。SDK 默认 5 秒，部署脚本没有设置这个参数，所以本次是 5 秒。
- **任务排队执行，排队时间算在时限内。** SDK 只用一个后台线程逐个处理任务，读回优先于存入。
- **同一任务里的各批共用剩余时间。** 任务的键按 `max_keys_per_batch`（本次为 256）分批，每一批拿到的时限是总时限的剩余部分。
- **一批里的键全部超时，任务立即结束。** 已经成功的键保留，其余的键按失败处理：存入失败的键不会出现在 KVCacheStore 里；读回失败的键在 2 秒内直接当作未命中。
- **待处理任务有上限。** 达到 `max_pending_jobs`（本次为 64）时，新任务不排队，直接按失败处理。
- **连续 3 次超时后，SDK 断开连接**，1 秒后重连。
- **查询某个键是否存在时，时限同样是 5 秒**，查询结果缓存 0.5 秒。

这解释了日志里等待几毫秒就超时的现象：任务在队列里等掉了大部分时限，轮到它时只剩下几毫秒。日志与此不矛盾：5.10 那轮的 32 次超时中，有 10 次发生在一次 64 个块以上的大传输完成后 5 秒之内。这只是佐证，排队时间没有直接测量。

还没有验证的部分：把 `io_timeout_s` 调大或调小之后，超时数量和 TTFT 各有什么变化。

## 11. 已验证可用的测试配置

这是 5.10 那轮测试使用的配置。当时「溢出到存储」和「TTFT 中位数 1 秒以内」同时成立。

| 项目 | 取值 |
|---|---|
| 节点 | 单卡 GPU 节点（32 vCPU、192 GB 内存），Ubuntu 22.04 |
| 模型与引擎 | Qwen4-35B-A3B-FP8，单卡，MTP 3，NVFP4 KV，`--block-size 16` |
| 镜像 | `vllm-openai:qwen4-kvcs`（vLLM nightly + kvcs SDK 0.8.0 + 兼容补丁） |
| KVCacheStore | G3 0.8.0 手动部署，`fs` 后端 |
| 数据盘 | 500 GiB ESSD AutoPL，预配置 50,000 IOPS |
| 主机内存层 | 16 GiB（`HOST_TIER_GIB=16`），两层合计约 557 万 tokens |
| 负载 | AgentX 回放完整的 `semianalysis_cc_traces_weka_062126`，并发 16，正式采样 900 秒 |
| 顺序 | 先跑 `kvcs` 组，之前清空 G3 数据目录；后跑 `host` 组 |
| 采集 | 每秒记录数据盘的读写量和忙碌时间；引擎与存储服务的指标 |
| SDK 访问存储的参数 | 每批最多 256 个块，待处理任务最多 64 个，超时时限 5 秒（前两项在部署脚本里设置，时限用的是 SDK 默认值） |

```bash
HOST_TIER_GIB=16 TAG=c16-16gib CONC=16 \
  bash single-node-with-kvcachestore-g3/scripts/run_small_tier_suite.sh
```

一轮约 50 分钟，结果在节点的 `/data/kvcs-bench/c16-16gib/`。数据见 5.10。

使用这个配置时注意三点：

- **存储层是否被用到取决于工作集的大小。** 主机内存层为默认的 44 GiB 时，16 个并发的工作集装得下两层，存储层几乎不被读到（见 5.5）。
- **不接 KVCacheStore 的那一组在这个配置下会过载**，这是对照组的预期结果，不是故障。
- **数据盘的性能会影响结果。** 同样的负载在 ESSD PL1 上的结果见 5.9，两轮之间同时改了内存层大小和盘的类型。

`run_small_tier_suite.sh` 和 `disk_sampler.py` 由节点上实际运行的临时脚本改路径而来，入库后没有原样重跑。

## 12. 问题汇总

### 部署阶段（已解决）

| 现象 | 原因 | 处理 |
|---|---|---|
| Redis 容器启动报 `Permission denied` | 镜像的入口脚本以 root 启动后仍切换到 uid 999 | 配置文件和数据目录的属主改为 999 |
| `kvcs_efc_server --check-config` 报 `backend=fs requires non-empty 'fs_dirs'` | 独立部署的配置键是顶层 `fs_dirs`，不是 Helm Chart 附录里的嵌套写法 | 修正 `install_g3.sh` 里的 `efc.yaml` |
| 第一个请求到达时引擎报 `'RequestOffloadingContext' object has no attribute 'receives_stores'` | SDK 0.8.0 的 `on_new_request` 返回基类对象，镜像内的 vLLM 读取子类的字段 | `patch_kvcs_sdk.py` 在派生镜像中改为返回 `SecondaryTierRequestContext`（实验性补丁） |
| 引擎第二次启动报 `/dev/shm` 空间不足 | 每次引擎启动留下 32 个 `vllm_offload_*.mmap.*` 文件（共 44 GB），进程退出后不清理 | `lib.sh` 增加 `clean_offload_shm`，用 `deploy_vllm_arm.sh --restart` 重启 |

### 测量方法（已更正）

| 问题 | 影响 | 更正后的做法 |
|---|---|---|
| 同一提示的贪心解码输出不能逐字复现 | 无法用输出文本比对三条命中路径 | 改为回答有确定答案的查找任务，比较正确率 |
| 压测客户端的参数名随 vLLM 版本变化 | W2 的数据集参数不识别 | 改为 `--prefix-repetition-*` |
| 节点上没有宿主机 vLLM | 压测客户端无法在宿主机运行 | 在服务容器或镜像内运行压测客户端 |
| 把 `kv_offload_cpu_cache_usage_perc` 当成主机内存层的占用量 | 得出「主机内存层从未装满」的错误结论 | 该指标是正在传输的数据比例；是否装满改用结果判断（见 5.6） |
| 把一个 EFC 块当成 16 个 tokens | 存储读回量被低估一百倍以上 | 一个 EFC 块是 2,176 tokens |
| 用 128 KB value 的测试结果判断存储带宽 | 把小对象的操作开销当成了带宽 | 按 KV 块大小（14.55 MB）测试 |
| `kvcs_cli bench get` 换了键前缀 | 读的是不存在的键，结果无效 | `get` 沿用 `put` 的 `--key-prefix` 并加 `--skip-warmup` |
| 过载时用 TTFT 中位数比较两组 | 中位数落在快、慢两类请求的交界处，会误导 | 改看按单个请求的分段计数和 P90 |

### 测试设计（已解决）

| 做法 | 结果 | 原因 | 改用 |
|---|---|---|---|
| 提高并发（64） | TTFT 中位数 47 秒 | 未命中的前缀要重新计算，GPU 先过载 | 保持并发 16 |
| 只回放长会话 | 两组都过载 | 一开始上下文就很长 | 用完整的公开数据集 |
| 只靠拉长回放时间 | 存储层用不上 | 不让 TTFT 超过 1 秒时，并发最多 16 左右，工作集装得下两层 | 调小主机内存层（16 GiB） |
| 主机内存层 2 GiB 加 ESSD PL1 | 两组都过载，中位数 16～23 秒 | 盘的带宽不够，读回和重新计算一样慢 | 数据盘改为 AutoPL（5.10） |

### 尚未解决

| 问题 | 现状 | 已有的线索 |
|---|---|---|
| SDK 等不到存储操作完成而超时 | 原因已在源码层面定位，还没有通过调整参数验证 | 任务排队的时间算在 5 秒时限内（见第 10 节） |
| SDK 超时对 TTFT 和吞吐的影响 | 没有量化 | 请求没有因此失败 |
| 引擎的 `prefix_cache_hits` 是否包含存储层命中 | 未确认 | 5.9 那轮存储读回约 2,470 万 tokens，该计数只有约 590 万 |
| 每组只跑一次 | 两组的差值与单次运行的波动分不开 | 需要重复运行 |
| vLLM 日志记录的读回块数换算成的数据量，与存储服务计数器的读出量对不上（5.6 的长会话、5.9） | 原因未定位 | 读写量以存储服务计数器为准 |
| 主机内存层 16 GiB 配原来的 PL1 盘 | 没有测 | 无法把内存层大小和换盘的影响分开 |

## 13. 报错与告警速查

下面的日志都出自 vLLM 容器的日志（`docker logs <容器名>`）。`<编号>` 是批次编号，`<n>` 是块数。

### 存储操作超时

| 日志原文（节选） | 含义 |
|---|---|
| `IOChannel: timeout(-ETIMEDOUT) batch_id=S-<编号> op=11 keys=<n> elapsed_ms=<毫秒>` | 一批写入（`S`）等到了时限。`elapsed_ms` 是已经等待的时间 |
| `RingWorker[<线程>/S]: wait timeout(-ETIMEDOUT), expected <n> got 0` | 紧跟上一行出现。这批有 `<n>` 个块要写，等到的完成数是 0 |
| `IOChannel: timeout(-ETIMEDOUT) batch_id=G-<编号> op=10 keys=<n> …` | 一批读取（`G`）等到了时限 |
| `IOChannel: timeout(-ETIMEDOUT) batch_id=E-<编号> …` | 一批查询（`E`，查某个块是否存在）等到了时限 |
| `IOChannel: batch_id=E-<编号> … failed rc=-110(Connection timed out)` | 查询时连接超时 |
| `ll_batch_query: key <序号> returned error -110` | 查询某个键是否存在时超时。`-110` 是 Linux 的超时错误码 |
| `[Error distribution] E2BIG=0 EAGAIN=0 TIMEOUT=<数量> OTHER=<数量>` | SDK 对各类错误数量的汇总。日志里印出的 `ENBIG` 是 `E2BIG` 的笔误 |

`elapsed_ms` 很小并不表示存储操作很快返回，而是轮到这个任务时时限已经快用完了，含义见第 10 节。排查顺序：

1. **存储服务有没有出错。** 下面两条命令的输出都应为 0。不为 0 时先看 `systemctl status kvcs-efc`。

   ```bash
   curl -s http://127.0.0.1:9093/metrics | grep -E 'data_ops_total.*result="error"'
   curl -s http://127.0.0.1:9093/metrics | grep -E 'io_throttle_wait_total|cqe_ring_full_drops'
   ```

2. **数据盘是不是瓶颈。** 看 `disk_sampler.py` 的采样：忙碌时间占比和每秒的读写量。参考值见 5.1。
3. **超时的数量和分布。** 统计写入、读取、查询三类超时的批次数，以及它们集中在哪几分钟。

   ```bash
   grep -cE 'batch_id=S-' <日志文件>     # 写入超时的批次数
   grep -cE 'batch_id=G-' <日志文件>     # 读取超时的批次数
   grep -c 'returned error -110' <日志文件>   # 查询超时的条数
   ```

4. **对结果的影响。** 看失败请求数、TTFT 分段计数和等待队列长度。

### 不是错误、但容易被误读的日志

| 日志原文（节选） | 实际含义 |
|---|---|
| `[KvcsSecondaryTierManager] stored <n>/<m> EFC blocks groups=<数量>` | 向 KVCacheStore 写入了 `<n>` 个块 |
| `[KvcsSecondaryTierManager] loaded <n>/<m> EFC blocks` | 从 KVCacheStore 读回了 `<n>` 个块 |
| `IOChannel: perf report` | SDK 每 10 秒输出一次统计，包括各类操作的批次数、键数、失败数、吞吐量和平均等待时间 |
| AgentX 报告里 `submission_valid=false` | 只回放了一部分会话，不是完整数据集 |

部署和启动阶段的报错见第 12 节。

## Changelog

| 日期 | 变更内容 |
|---|---|
| 2026-12-10 | 创建：三对照组方案、W1～W4 四类负载、G3 手动部署与验收脚本、正确性闸门、离线自测 |
| 2026-12-10 | 节点实测：G3 在普通 ECS 上安装并通过验收，正确性闸门通过，完成 W3 的 c16 三组对照；按实测修正部署脚本并加入 SDK 兼容补丁；数据盘在线变更为 ESSD AutoPL（本地域的预配置性能单价和实际费用未核对） |
| 2026-12-10 | 补充让存储层参与的两轮对照（5.9、5.10）及其复现脚本；新增技术架构与数据流、可用配置、问题汇总、报错速查（第 10～13 节），其中淘汰顺序和 SDK 等待时限读镜像内源码确认；复现脚本入库后未原样重跑 |
| 2026-12-10 | 部署类脚本合并到 `deployment/` 目录（环境检查、安装、验收合成一个脚本，重启并入启动脚本），测试脚本留在 `scripts/`；合并后未在节点上重跑 |
