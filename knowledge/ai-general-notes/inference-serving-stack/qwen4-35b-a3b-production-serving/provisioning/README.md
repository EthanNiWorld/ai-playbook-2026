# GPU 测试节点开通：系统盘、eRDMA、公网带宽、模型下载与 DCGM

> 最后更新: 2026-12-10
> 状态: 2026-12-07 在 cn-beijing-i 实开 1 台 ecs.gn9gc.8xlarge，五项验收全部通过；同日在 us-east-1a 实开 2 台并完成初始化，node 0 的 `fetch` 结束且无 FAILED，但两节点的 `serve`/`merge` 与 Mooncake 1P1D 在节点释放前未能验证，`merge` 目前只有本地回环自测通过。2026-12-10 在 us-east-1a 用自定义镜像加数据盘快照开通 1 台，从开通到可用约 15 分钟，已验收
> 适用: 本目录的单机 / PD / AgentX 实验节点；默认规格 ecs.gn9gc.8xlarge（1 × RTX PRO 5000 72GB）
> 边界: 凭证只存在本机 `aliyun` CLI profile；实例 ID、私网/公网 IP 只写入 `/tmp/qwen4_gpu_state.json`，不进入仓库

## 五条开通要点

| # | 要点 | 落点 | 验收 |
|---|---|---|---|
| a | 系统盘 200GB | `provision_gpu_nodes.py`：`--SystemDisk.Size 200`（驱动镜像默认 100GB） | `node_init.sh` 报 `PASS: system disk 196G`（200GB 盘的 GiB 读数） |
| b | 开通 eRDMA（规格支持时） | 创建实例后挂 HighPerformance 辅助 ERI，实例内配地址、MTU 1400、加载 `nvidia_peermem` | `rdma link` 为 ACTIVE、`ibv_devices` 非空、`PASS: nvidia_peermem loaded` |
| c | 公网带宽按流量、配置足够大 | `--InternetChargeType PayByTraffic --InternetMaxBandwidthOut 99` | `speedtest` 选出最快源并给出预计分钟数 |
| d | 拉模型前测速；多节点分开下载再合并 | `download_model.py`：list → speedtest → plan → fetch → serve → merge | 合并节点 `.download_complete` 存在，全部文件 size + sha256 通过 |
| e | 开启 DCGM 供 AgentX 归因 | `node_init.sh`：dcgm-exporter 容器 + 自定义 counters（含 `PROF_*`） | `PASS: dcgm-exporter ... with PROF metrics` |

### a. 系统盘 200GB

官方驱动镜像 `..._100G_with_open_source_gpu_driver_and_cuda_...` 自带 100GB 系统盘。`RunInstances` 把 `SystemDisk.Size` 设为 200 后，cloud-init 在首次启动时自动扩容根分区；`node_init.sh` 只在扩容没有发生时补做 `growpart` + `resize2fs`/`xfs_growfs`。模型、容器与日志放在数据盘 `/data`，系统盘留给 Docker 镜像层与系统包。

### b. eRDMA

Mooncake / PD 分离的 KV 传输需要 RDMA。gn9gc 支持 eRDMA，但必须显式开通，已验证路径见 [pd/README.md「开通并配置 ERI」](../pd/README.md#2-开通并配置-eri)：

1. 实例以 Standard 主网卡创建。
2. `CreateNetworkInterface --NetworkInterfaceTrafficMode HighPerformance` 创建辅助 ERI。
3. `AttachNetworkInterface` 在线挂载，**不传 `NetworkCardIndex`**。
4. 实例内 `ip addr replace <ERI_IP>/24 dev eth1`、`mtu 1400`、`link up`，随后才出现 `erdma_0`。
5. `modprobe nvidia_peermem`，否则 Mooncake 启动时注册 GPU/DMA-BUF 区域失败（`ret=-202`）。

脚本默认走这条路径（`GPU_ERDMA=1`），本次在北京也实测通过：辅助 ERI 挂载后实例内识别为 `eth1`，`rdma link` 显示 `erdma_0 ... state ACTIVE`。规格不支持 eRDMA 时设 `GPU_ERDMA=0`，`node_init.sh` 跳过 RDMA 相关步骤。两点注意：

- `CreateNetworkInterface`、`AttachNetworkInterface`、`DescribeNetworkInterfaces` 都是 ECS API，`aliyun vpc` 下没有创建网卡的命令。
- ecs.gn9gc.8xlarge 每台只能挂 1 块 ERI，第二块会报 `EniPerInstanceLimitExceeded`。中断后用 `resume` 续跑，脚本会按网卡名称复用已创建的 ERI。

### c. 公网带宽

阿里云固定公网 IP 的规则：购买的带宽值是**出网**带宽；**入网**免费，且在出网带宽大于 10 Mbit/s 时与购买值相等。按流量计费只对出方向收费，拉模型是入方向，不产生带宽费；出入峰值是上限而非承诺值，同一地域按流量计费实例的峰值总和不超过 5 Gbit/s，单实例还受规格网络带宽约束。

当前账号创建实例时带宽峰值必须小于 100 Mbit/s（填 200 报 `InvalidParameter.Bandwidth`），更大峰值需要提工单，所以脚本默认 99。本次北京节点实测：对 ModelScope 测速 19.05 MB/s，hf-mirror 9.7 MB/s，HuggingFace 不可达；随后全量下载的持续速率约 12 MB/s。单节点跑不满或模型更大时，靠增加节点并行下载（要点 d）而不是继续加带宽。

us-east-1 两节点同日实测：ModelScope 11.53 MB/s、HuggingFace 12.39 MB/s（最快，单节点约 81 分钟）、hf-mirror 报 HTTP 308。境内节点 HuggingFace 不可达，境外节点前两者可达，所以选源要按节点实测，不能沿用另一个地域的结论。

境内节点曾出现「镜像 manifest 可访问但 blob 零速率」，提高 ECS 带宽无效。因此先用 `speedtest` 把模型源、镜像源与 ECS 带宽三者分开判断，再决定是否加带宽。

镜像同理：北京节点访问不了 Docker Hub，开通时用 `GPU_DOCKER_MIRRORS` 指定镜像源。us-east 节点可以直连 Docker Hub，但一次 `docker pull vllm/vllm-openai:qwen4` 以 `failed to copy: invalid input: magic number mismatch` 结束，没有生成镜像；日志里出现 `Download complete` 不代表拉取成功，要以 `docker image inspect` 的结果为准。

### d. 模型下载：测速 → 分开下载 → 合并

`download_model.py` 只依赖 Python 标准库，可直接在新节点运行。Qwen4-35B-A3B-FP8 在 ModelScope 列表为 52 个文件、约 60GB（2026-12-07），最大单文件约 4GB。

| 步骤 | 命令（节点内） | 说明 |
|---|---|---|
| 1 列文件 | `list --repo Qwen/Qwen4-35B-A3B-FP8 --manifest m.json` | ModelScope API 返回 size + sha256；失败时回退 HF API。默认排除 `.bin/.pt/onnx/` 等重复权重 |
| 2 测速 | `speedtest --manifest m.json` | 对 ModelScope、HuggingFace、hf-mirror 各下载 64MB，输出 MB/s 与单节点预计分钟数，选最快；报错的源不计入 |
| 3 生成计划 | `plan --manifest m.json --nodes 2 --out-prefix plan` | 小文件（<64MB）每个节点各自下载；大文件按负载均衡整文件分给不同节点；仅超过 `--split-bytes`（默认 8GB）的文件按字节范围切分 |
| 4 各节点下载 | `fetch --plan plan_<i>.json --base-url <最快源> --dir /data/models/Qwen4-35B-A3B-FP8` | 断点续传、重试、size 校验；sha256 只对 ≥1MiB 的文件强制 |
| 5 对等节点起服务 | `serve --dir /data/models/Qwen4-35B-A3B-FP8 --bind <本节点私网IP>` | 仅绑定私网 IP，端口 18080；走 VPC 内网，不计公网流量 |
| 6 合并 | `merge --plan plan_0.json --manifest m.json --dir <同上> --peers http://<ip0>:18080,http://<ip1>:18080` | 在合并节点执行；从对等节点拉缺失文件/分片，拼接后校验 sha256，写 `.download_complete` |

两节点、每节点 30GB 时，按实测 12 MB/s 预计每节点约 42 分钟；单节点约 85 分钟。其余节点若也需要本地权重，用 `rsync` 从合并节点经内网复制。

sha256 清单取自 ModelScope，而下载源可能是 HuggingFace。LFS 权重在两边的哈希一致，非 LFS 的小文本文件（如 `LICENSE`、`encoding_qwen4.py`）不一致，曾因此出现 `FAILED LICENSE#None: sha256 mismatch`。现在小于 1MiB 的文件只校验 size，`fetch` 输出中带 `sha256-not-enforced` 标记，`merge` 的本地检查采用同一口径。

### e. DCGM

AgentX 的瓶颈归因依赖 `DCGM_FI_PROF_PIPE_TENSOR_ACTIVE`（Prefill 算力）与 `DCGM_FI_PROF_DRAM_ACTIVE`（Decode 显存带宽）。本次实测的三条前提：

- dcgm-exporter 默认字段集不含任何 `PROF_*` 字段。`node_init.sh` 写入 `/etc/dcgm-exporter/counters.csv` 并挂载为 `default-counters.csv`，缺失时返回空值而不是报错，必须用 `PASS ... with PROF metrics` 验收。
- counters 文件每行必须正好三列（字段名、类型、说明）。五列写法会让 dcgm-exporter 4.6.x 反复重启，日志报 `malformed CSV record ... expected 3 fields`。
- profiling 字段是独占资源。同机运行 `nsys`/`ncu` 或另一个 DCGM profiling 会话时采不到数据；压测前关闭其他 profiler。

本次节点上 17 个字段全部出现；`DCGM_FI_DEV_PCIE_TX/RX_THROUGHPUT` 两项在该镜像中不输出，已从默认字段表移除。

exporter 绑定节点私网 IP 的 9400 端口，VPC 内可访问、公网不可访问。采集方式见 [agentx/README.md](../agentx/README.md)：`collect_observability.py --dcgm-url <name>=http://<私网IP>:9400/metrics`，并用 `OBS_REQUIRE_DCGM=1` 按角色验收。

## 使用流程

```bash
cd knowledge/ai-general-notes/inference-serving-stack/qwen4-35b-a3b-production-serving/provisioning

# 1. 本机开通（创建实例 -> 挂 ERI -> 下发并执行 node_init.sh）。单卡：
GPU_PROFILE=<aliyun CLI profile> GPU_REGION=cn-beijing GPU_ZONE=cn-beijing-i GPU_AMOUNT=1 python3 provision_gpu_nodes.py

# 1b. 用已保存的自定义镜像和数据盘快照开通（不拉模型、不拉镜像）
GPU_PROFILE=<profile> GPU_REGION=us-east-1 GPU_ZONE=us-east-1a GPU_AMOUNT=1 GPU_ERDMA=0 \
  GPU_NAME=qwen4-kvcs GPU_STATE=/tmp/qwen4_kvcs_state.json \
  GPU_IMAGE_ID=<自定义镜像ID> GPU_DATA_SNAPSHOT_ID=<数据盘快照ID> python3 provision_gpu_nodes.py

# 2. 查看状态
python3 provision_gpu_nodes.py status

# 3. 中断后续跑（只补挂 ERI、重跑 node_init，不新建实例）
GPU_AMOUNT=<与状态文件一致> python3 provision_gpu_nodes.py resume

# 4. 向已有状态文件追加节点（GPU_AMOUNT 为本次新增台数，GPU_ROLES 为新增节点的角色）
GPU_PROFILE=<profile> GPU_REGION=us-east-1 GPU_ZONE=us-east-1a GPU_AMOUNT=1 GPU_ROLES=decode \
  python3 provision_gpu_nodes.py add

# 5. 镜像只让一个节点 docker pull，其余节点经 VPC 内网复制（脚本用 gpu_remote.push_script 推到 /root）
#   源节点（pull 进行中即可启动）  ：nohup bash copy_image.sh save <镜像> /data/dl &
#                                    nohup bash copy_image.sh serve /data/dl &
#   其他节点                      ：nohup bash copy_image.sh load /data/dl http://<源节点私网IP>:18081 &
#   （copy_image.sh 与 finish_model.sh 尚未在云上跑到完成：本轮镜像没有拉取成功，两节点也在合并前被释放）

# 6. 任一节点执行命令（index / role / instance-id 均可）
python3 gpu_remote.py 0 'rdma link show; curl -s http://$(hostname -I | cut -d" " -f1):9400/metrics | grep -c PROF_'
```

`node_init.sh` 可以重复执行，每一步单独报 PASS/FAIL，任一步失败时整体返回非零。

默认值与常用环境变量：

| 变量 | 默认 | 说明 |
|---|---|---|
| `GPU_ZONE` | 必填 | 可用区，需有该规格库存（本次 cn-beijing 仅 cn-beijing-i 有货）；已有交换机时可改传 `GPU_VSWITCH_ID` |
| `GPU_AMOUNT` / `GPU_ROLES` | `2` / `prefill,decode` | 节点数与角色名；1 台时角色为 `single` |
| `GPU_ITYPE` | `ecs.gn9gc.8xlarge` | 实例规格 |
| `GPU_SYSTEM_DISK_GB` / `GPU_DATA_DISK_GB` | `200` / `500` | 系统盘与数据盘 |
| `GPU_IMAGE_ID` | 空 | 自定义镜像 ID；设置后不再查找公共驱动镜像 |
| `GPU_DATA_SNAPSHOT_ID` | 空 | 数据盘快照 ID；设置后不新建空数据盘，改为从快照建盘、挂载并按 UUID 写入 `/etc/fstab`（`nofail`），全程不格式化 |
| `GPU_BANDWIDTH_MBPS` | `99` | 按流量计费的出网带宽峰值；本账号必须小于 100 |
| `GPU_ERDMA` | `1` | 是否创建并挂载 HighPerformance 辅助 ERI |
| `GPU_RELEASE_HOURS` | `0` | 0 表示不自动释放；长压测曾因固定窗口被中途释放 |
| `GPU_SPOT` | 关 | 抢占式实例 |
| `GPU_SKIP_INIT` | 关 | 跳过 node_init 下发 |
| `GPU_FORCE_INIT` | 关 | `1` 时对 `inited` 的节点也重跑 node_init |
| `GPU_DOCKER_MIRRORS` | 空 | 逗号分隔的 registry mirror，写入节点 `/etc/docker/daemon.json`；境内节点访问不了 Docker Hub 时使用 |
| `GPU_STATE` | `/tmp/qwen4_gpu_state.json` | 状态文件（含实例 ID 与 IP，不入库） |

脚本不提供释放命令。任务结束后由用户确认再手动释放。

## 开通后验收清单

- [x] `status` 显示实例 Running，无自动释放时间
- [x] `PASS: system disk 196G`、数据盘挂载在 `/data`（492G）
- [x] `PASS: eRDMA device ACTIVE`，`rdma link` 中 `erdma_0` 为 ACTIVE
- [x] `PASS: nvidia_peermem loaded`（镜像自带 580 驱动已含该模块，无需先升级驱动）
- [x] `PASS: dcgm-exporter ... with PROF metrics`（`collect_observability.py --require-dcgm` 尚未在新节点上跑）
- [x] `speedtest` 选出最快源，单节点 `fetch` 已启动
- [ ] 单节点 `fetch` 完成且无 FAILED；两节点 `merge` 输出 `"failed": []`
- [ ] （PD）两节点 `ib_write_bw` 带宽记录 QP 数与消息大小；Mooncake 日志出现 `Using RDMA transport` 与真实请求的 `RDMA ready ACK`

以上勾选项为 2026-12-07 北京单卡节点的实测结果。

## 已知限制

1. 实例内的 ERI 地址配置不持久，节点重启后需重跑 `node_init.sh`（传入 `ERI_IP`）。
2. `merge` 需要在合并节点上能读到全部 `plan_<i>.json`，因此 `plan` 应在合并节点上执行，再把 `plan_<i>.json` 分发到对应节点。
3. `serve` 使用 Python 内置 HTTP 服务，适合实验室内网分发，不用于生产。
4. DCGM exporter 镜像默认取自 `nvcr.io`；拉取慢时可设 `DCGM_IMAGE` 为可达的镜像仓库地址。
5. 按流量计费的带宽峰值不承诺 SLA；`speedtest` 结果只代表测试时刻。
6. 本次只实开了 1 台，两节点的 `serve`/`merge` 尚未在云上实跑；PD 节点间的 RDMA 带宽与 Mooncake 验收也未在新节点上执行。

## 实开时踩到的坑

| 现象 | 原因 | 处理（已写入脚本） |
|---|---|---|
| `InternetMaxBandwidthOut` 填 200 被拒 | 本账号带宽峰值必须小于 100 Mbit/s | 默认改为 99；更大需提工单 |
| `"CreateNetworkInterface" is not a valid api` | 误用了 `aliyun vpc` 产品 | 改为 `ecs CreateNetworkInterface` |
| 第二次续跑时报 `EniPerInstanceLimitExceeded` | 每台实例只能挂 1 块 ERI，而续跑没有复用已建网卡 | 按网卡名称查找并复用；误建的那块空闲网卡已删除 |
| `AuthorizeSecurityGroup` 用 `IpProtocol=all` 报 `PortRange` 不合法 | 该写法在本环境不通 | 改为分别放行 tcp 与 udp 的 1/65535（udp 覆盖 RoCE 4791） |
| dcgm-exporter 反复重启 | counters 文件写了五列，4.6.x 只接受三列 | 改为三列 |
| `nvidia_peermem` 明明已加载，脚本却报 FAIL | `set -o pipefail` 下 `lsmod \| grep -q` 因 SIGPIPE 返回 141 | 改用 `grep -c` 计数判断 |
| 北京账号没有默认 VPC | 原脚本只找默认 VPC | 只有一个 VPC 时直接使用，否则要求显式传入 |
| `FAILED LICENSE#None: sha256 mismatch` | 清单取自 ModelScope、文件下载自 HuggingFace，非 LFS 小文件两边哈希不同 | 只对 ≥1MiB 的文件强制 sha256 |
| `speedtest` 中 hf-mirror 报 HTTP 308 | 节点 Python 3.10 的 urllib 不跟随 308 重定向 | 该源记为不可用，改用另外两个源之一 |
| 北京节点拉 Docker Hub 镜像没有进展 | 境内访问 Docker Hub 不通 | 用 `GPU_DOCKER_MIRRORS` 配置镜像源 |
| us-east 节点 `docker pull` 两次失败，分别以 `failed to copy: invalid input: magic number mismatch` 和 `connection reset by peer` 结束 | 从 Docker Hub 拉大层时连接中断或内容损坏，原因未定位 | 拉取后用 `docker image inspect` 确认；重试会复用已完成的层。同 VPC 其余节点用 `copy_image.sh` 内网复制 |
| 想把 us-east 的镜像经公网传到北京节点 | 安全组只放行 VPC 内网；临时放行北京公网 IP 后连接仍超时 | 跨地域不复制镜像，各地域各自拉取或走镜像源（临时规则已撤销） |
| node 0 下载完成后立即 `merge`，报 `URLError` | node 1 仍在下载，文件服务还没启动 | `finish_model.sh` 先等每个对等节点的文件服务可访问再合并（该等待逻辑尚未在云上复测） |
| `CreateDisk` 传 `DeleteWithInstance` 报参数不合法 | 该参数不属于 `CreateDisk` | 建盘并挂载后用 `ModifyDiskAttribute` 设置，避免释放实例后快照盘残留计费 |
| 快照盘状态判断一直等到超时 | 接口返回的状态值是 `In_use`，脚本按 `InUse` 比较 | 状态比较改为不区分大小写 |
| 快照盘已挂载，`node_init.sh` 仍准备格式化 | `/data` 还没挂载时，脚本按新盘处理 | 先运行 `mount_snapshot_disk.sh`，再以 `DATA_DISK_KEEP=1` 运行 `node_init.sh`；`/data` 未挂载时脚本直接报错退出 |

`mount_snapshot_disk.sh` 只接受「容量匹配、不是系统盘、已有文件系统」的唯一一块盘，按 UUID 挂载并写入 `/etc/fstab`（`nofail`）；找不到文件系统或候选盘不唯一时直接报错，不格式化。

## 参考资料

- [阿里云：ECS 实例网络带宽（入网/出网规则、按流量峰值限制）](https://help.aliyun.com/zh/ecs/user-guide/network-bandwidth/)
- [阿里云：在 GPU 实例上启用 eRDMA](https://help.aliyun.com/zh/ecs/user-guide/on-the-gpu-instance-configuration-erdma)
- [阿里云：RunInstances](https://help.aliyun.com/zh/ecs/developer-reference/api-ecs-2014-05-26-runinstances)
- [NVIDIA dcgm-exporter 自定义 counters](https://github.com/NVIDIA/dcgm-exporter/blob/main/docs/metrics.md)
- [单机基线](../single-node/README.md)、[PD 部署与 eRDMA 排障](../pd/README.md)、[AgentX 可观测采集](../agentx/README.md)

## Changelog

| 日期 | 变更内容 |
|---|---|
| 2026-12-07 | 新建 GPU 测试节点开通工具：200GB 系统盘、辅助 ERI 开通 eRDMA、按流量带宽、多节点模型下载（测速/分片/合并）与含 PROF 字段的 DCGM exporter；`download_model.py` 附本地回环自测 |
| 2026-12-07 | 在 cn-beijing-i 实开 1 台单卡节点并逐项验收；按实测修正带宽上限（99 Mbit/s）、网卡 API、ERI 复用、安全组规则、DCGM counters 格式与 peermem 判断，新增 `resume` 续跑 |
| 2026-12-07 | 新增 `add` 追加节点、`GPU_DOCKER_MIRRORS`、`GPU_FORCE_INIT`、`copy_image.sh`（VPC 内复制镜像）与 `finish_model.sh`（下载后互相合并）；`fetch`/`merge` 仅对 ≥1MiB 文件强制 sha256。us-east 两节点的合并、镜像复制与 Mooncake 未验证；北京 1 台与 us-east 4 台单卡实验节点已按用户要求释放 |
| 2026-12-10 | 新增从自定义镜像开通（`GPU_IMAGE_ID`）与从快照恢复数据盘（`GPU_DATA_SNAPSHOT_ID`、`mount_snapshot_disk.sh`、`DATA_DISK_KEEP`）；在 us-east-1a 实开 1 台并验收 |
