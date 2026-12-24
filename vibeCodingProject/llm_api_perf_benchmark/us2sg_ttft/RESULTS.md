# US(Virginia) → 新加坡百炼 TTFT 实测：200k 输入 × 100 请求（含 SG 对照、冷/暖 2×2 矩阵与 GA 加速对照）

> 测试日期：2026-11-18（四组基线）｜2026-11-25（GA 对照 + 同日直连对照）｜各 100/100 成功｜模型：deepseek-v4.1-flash｜端点：`https://dashscope-intl.aliyuncs.com/compatible-mode/v1`（公共 compatible-mode，SGP Key）
>
> 脱敏说明：文中 ECS / GA 实例 ID 均使用占位符；复测时请替换为当次实际资源 ID，历史真实值不随公开文档提供。

## 结论先行

**一句话：美国客户调新加坡百炼、200k 长输入，TTFT 的 ~94% 卡在跨洋上传 1.26MB 请求体，~6% 是握手，推理侧可见贡献≈0。根治靠切同地域端点，不是模型服务问题。**

### 延迟卡在哪（US→SG，TTFT P50 = 7.51s，n=100）

| 阶段 | 耗时 | 占比 | 性质 |
|---|---|---|---|
| **body 跨洋上传** | **~7.04s** | **93.7%** | 230ms RTT 下单连接有效吞吐仅 ~1.35Mbps，物理约束 |
| TCP+TLS 握手 | ~0.47s | 6.3% | 2 个 RTT，keep-alive 可省 |
| 服务端（排队+prefill+首步 decode） | ≈0（可见≤10ms） | ~0% | 藏在上传段里流水线执行 |

### 2×2 矩阵（TTFT P50，同 payload 规模/同方法）

| | 暖（缓存命中） | 冷（缓存 miss，已验证） | 冷增量 |
|---|---|---|---|
| **US→SG** | 7.51s | 7.51s | **≈0** |
| **SG→SG** | 0.76s | 2.21s | +1.45s |

### 五个关键判定

1. **跨洋净代价 P50 ≈ 6.75s（9.9×），全在上传段**。同地域 0.76s 满足 SLA（P50<4s），US 跨洋 7.5s 不达标。客户案例（1MB/248K、TTFT 4s+、trace 收包 4.26s）与本实测同构，差异仅是单连接吞吐（~2 vs 1.35Mbps）。
2. **TTFT ≈ max(上传, 服务端处理)，不是串行相加**：200k 冷 prefill 至多 ~1.45s，在 US 路径被完全掩盖（冷/暖差 <1ms）；四组服务端残差均≈0。
3. **"网络波动"≠ RTT 抖动**：RTT 232±7.4ms 且与 TTFT 波动零相关；真凶是单连接上传吞吐档位波动（1.35↔1.0Mbps），SG 域内部分档位实为缓存命中/miss 路径签名（见 §4）。
4. **同地域上传也不快**：1.26MB 在 SG 域内仍需 ~0.95s（网关单连接 ~10Mbps 上限），长 body 即使同地域也要留 ~1s 上传预算。
5. **缓存话术分地域**：跨洋客户缓存省的是钱不是 TTFT；同地域客户命中省 ~1.45s P50。TTFT 卖点不可跨地域照搬。

### 解法（按优先级）

| 方案 | 效果 | 改动量 |
|---|---|---|
| **切 `dashscope-us.aliyuncs.com` 同地域端点** | 上传段消失，TTFT 回 ~1s 量级 | 一行 base_url + US 地域 Key |
| **换 workspace 专属域名**（必须留 SG 时第一步） | **实测 P50 6.2→2.7s（−57%）**——公共入口 ~1.5Mbps 单连接吞吐帽被绕开（见 §8） | 一行 base_url |
| workspace 域名 + GA（可选第二步） | P50 不变，**P90 −20%、波动减半**（实测） | GA 采购+配置，按小时计费 |
| keep-alive 连接复用 | 省 ~0.47s 握手（零头） | 客户端配置 |

已堵死/不成立的路：gzip（网关不解压实测 400）；裁剪上下文（服务方不可控客户 input，且与长上下文业务目的矛盾）。

**客户话术**："4s 里约 3s 花在把 1MB 请求体从美国传到新加坡，推理本身不到 1s。这是光速+TCP 的物理账，有现成解法（同地域端点）。"

---

以下为测试方法与完整数据。

## 1. 测试目的与方法

**目的**：量化"美国 IP → 新加坡百炼"链路上，网络波动对 TTFT 的影响（200k 长输入场景）。

**环境**：临时按量 ECS `ecs.e-c1m1.large`（2C2G，us-east-1a 弗吉尼亚，Alibaba Cloud Linux 3，100Mbps PayByTraffic 公网），实例 `<ECS_INSTANCE_ID_1>`，测后已释放。与 dashscope-us 端点同地域，代表真实美国客户出口。

**方法**（`bench_us2sg.py`，纯标准库 + curl 7.61）：
- payload 经 probe 校准为 **200,610 prompt tokens**（±0.3%），body **1.26MB**，100 个请求**同一份 payload、串行、每请求新建 TCP+TLS 连接**（固定服务端变量，放大网络敏感度）；
- TTFT 口径：**首个任意 token**（content 或 reasoning_content delta 到达时刻，Python 单调时钟），与既往 kimi/GLM 压测口径一致；
- 分段计时用 curl `-w`：DNS / TCP / TLS / TTFB / total；上传时长估算 = size_upload ÷ speed_upload；
- 后台线程每 0.5s 采样一次到端点 443 的 TCP-connect RTT（共 1161 个样本），用于抖动相关性分析；
- `max_tokens=64` 让请求快速完整结束（输出成本≈0），429 退避重试（实际 0 次触发）。

## 2. 核心结果（100/100 成功，0 失败）

| 指标 | P50 | P75 | P90 | P99 | mean | stddev | min | max |
|---|---|---|---|---|---|---|---|---|
| **TTFT（首 token）** | **7510ms** | 7511ms | 7876ms | 9520ms | 7365ms | 651ms | 6508ms | 10246ms |
| TTFB（首个响应字节） | 469ms | 478ms | 481ms | 491ms | 470ms | 8.5ms | 457ms | 494ms |
| 上传时长估算 | 7500ms | 7543ms | 8042ms | 9512ms | 7483ms | 614ms | 6740ms | 10399ms |
| TCP 握手 | 229ms | 234ms | 235ms | 240ms | 230ms | 4.2ms | 223ms | 241ms |
| TLS 握手 | 238ms | 243ms | 244ms | 249ms | 239ms | 4.3ms | 232ms | 250ms |
| 背景 RTT（TCP-connect） | 230ms | 235ms | 237ms | 244ms | 232ms | 7.4ms | 222ms | 356ms |

TTFT 分布（500ms 桶）：6.5–7s ×33｜7–7.5s ×13｜7.5–8s ×47｜8–8.5s ×2｜9.5–10s ×4｜10–10.5s ×1 —— **双峰 + 长尾**。

## 3. SG→SG 同地域对照（补测）

**环境**：同规格临时 ECS `ecs.e-c1m1.large`（ap-southeast-1a 新加坡，实例 `<ECS_INSTANCE_ID_2>`，测后已释放）；**同一份 payload**（200,610 tokens / 1.26MB，缓存已被 US 组预热）、同脚本、同方法（串行、每请求新连接），100/100 成功。

| 指标 | US→SG | SG→SG | 跨洋代价 |
|---|---|---|---|
| **TTFT P50** | **7510ms** | **760ms** | **≈6.75s（9.9×）** |
| TTFT P90 | 7876ms | 1155ms | 6.8× |
| TTFT P99 | 9520ms | 2220ms | 4.3× |
| TTFT max | 10246ms | 2999ms | 3.4× |
| TTFT stddev | 651ms | 469ms | — |
| TCP+TLS 握手 | 469ms | 16ms | 29× |
| 背景 RTT | 232±7.4ms | 4.6±0.9ms | 50× |
| 有效上传吞吐（mean） | 1.35Mbps | 10.3Mbps | 7.6× |
| TTFT vs 上传时长 r | 0.985 | 0.988 | 两侧一致 |
| 服务端残差（缓存命中） | ≈0 | ≈0 | 两侧一致 |

**对照带来的三个新结论**：
1. **跨洋代价 P50 ≈ 6.75s，几乎全部在上传段**：两组服务端残差都≈0（缓存命中后 200k prefill 贡献可忽略），TTFT 差值 ≈ 上传时长差值。同地域 TTFT P50 0.76s 满足 SLA（P50<4s），US 跨洋 7.5s 不达标。
2. **同地域上传也不快**：1.26MB 在 SG 域内仍需 ~0.95s（~10Mbps，远低于 100Mbps 带宽帽）——网关单连接吞吐存在上限，长 body 场景即使同地域也要为上传留出 ~1s 量级预算。
3. **离散吞吐档位是网关侧行为，不是跨洋专属**：SG 组同样出现 4 个请求精确聚在 2210ms（吞吐掉到 4.57Mbps）、最慢 3.0s（3.23Mbps）；且两组 TTFT 波动都与 RTT 抖动零相关。"网络波动"的准确表述是**网关单连接上传吞吐的档位波动**，跨洋只是把每档的绝对时延按 RTT 放大。（后续冷缓存对照进一步表明：SG 的 2210ms 聚簇实为 cache miss 路径签名，见 §4。）

## 4. 冷缓存对照：2×2 矩阵（补测）

**方法**：`--cold` 模式每请求加唯一 nonce 前缀使前缀缓存失效，并从 usage 记录 `cached_tokens` 验证：**两组冷请求 cached_tokens 全部为 0（确认 miss）**。同 payload 规模（200,610 tokens / 1.26MB）、同方法。US 组 UTC 07:28–07:42 / SG 组 07:30–07:36。

| TTFT | 暖（缓存命中） | 冷（缓存 miss） | 冷增量 |
|---|---|---|---|
| **US→SG** | P50 7510 / P90 7876 / P99 9520ms | P50 7511 / P90 7817 / P99 8396ms | **≈0** |
| **SG→SG** | P50 760 / P90 1155 / P99 2220ms | P50 2214 / P90 2216 / P99 2345ms | **+1454ms** |

| 辅助指标 | US 冷 | SG 冷 |
|---|---|---|
| 上传吞吐 mean | 1.33Mbps | 4.57Mbps（暖命中为 10.3） |
| TTFT stddev | 265ms | **109ms（极稳）** |
| 服务端残差 | ≈0 | ≈0.8ms |
| TTFT vs 上传 r | 0.961 | 0.914 |

**四个新发现**：
1. **200k 冷 prefill 的净代价至多 ~1.45s（SG 增量），在 US 路径上被 7.5s 上传完全掩盖**。四组残差都≈0 且 US 冷==US 暖，说明 TTFT 不是"上传+prefill"串行相加，而是上传与服务端处理流水线化，TTFT ≈ 两者取大。
2. **SG 冷组上传吞吐被锁在 4.57Mbps**（暖命中 10.3Mbps）且极稳。推测机制：网关按后端消化速度收 body，冷 prefill 的 KV 分配/消化变慢 → TCP 流控反压上传；US 跨洋 TCP（1.33Mbps）本就低于两种模式的消化速度，故冷/暖无差。（客户端数字为实测，网关流控机制为推测。）
3. **暖 SG 组的 2210ms 尾部聚簇重解释**：与冷组签名（2214ms / 4.57Mbps）精确吻合，那 4 个请求很可能实际是 cache miss（逐出或写入延迟）——"离散档位"至少部分是**命中/miss 路径的签名**而非随机网络状态。US 暖组 9512ms/1.06Mbps 尾部在冷组无对应，归因仍为跨洋 TCP 变异。
4. **客户话术分地域**：对 US 跨洋客户，上下文缓存对 TTFT 几乎无收益（瓶颈在上传，缓存省的是钱不是时间）；对同地域客户，命中可省 ~1.45s P50。缓存的 TTFT 卖点不能跨地域照搬。

## 5. 归因：TTFT 波动来自哪里（US 组）

### 分段延迟账本（四组 P50，各 n=100，单位 ms）

| 阶段 | US 暖 | US 冷 | SG 暖 | SG 冷 |
|---|---|---|---|---|
| DNS | 1.6 | 1.3 | 1.1 | 1.4 |
| TCP 握手 | 229.1 | 229.6 | 3.7 | 3.6 |
| TLS 握手 | 238.0 | 241.7 | 12.3 | 12.4 |
| 握手小计 | 468.7 | 472.6 | 17.1 | 17.4 |
| body 上传段（TTFT−握手） | 7040.9 | 7038.1 | 742.4 | 2196.4 |
| 服务端可见增量（残差中位数） | +9.6 | +9.2 | −188.5* | +9.8 |
| **TTFT 合计** | **7509.6** | **7510.7** | **759.5** | **2213.8** |

\* SG 暖组残差为负：首 token 在 body 按均速估算"传完"之前已到——服务端边收边算（流水线），upload_est（size÷speed 均速口径）略高估阻塞时间，恰是 prefill 被掩盖的直接证据。

### 相关性分析

| 相关性（Pearson） | 值 | 解读 |
|---|---|---|
| TTFT vs 上传时长 | **0.985** | TTFT 几乎完全由上传时长决定 |
| TTFT vs 请求窗口内 RTT 均值 | -0.076 | RTT 抖动与 TTFT 波动**无关** |
| TTFT vs 请求窗口内 RTT 峰值 | -0.036 | 同上 |
| 上传时长 vs RTT 均值 | -0.092 | 上传吞吐波动也不是 RTT 抖动引起 |

- **服务端残差（TTFT − 上传估算）均值 -118ms、max +11ms**：重复 payload 命中隐式缓存后，200k prefill 的服务端贡献≈0，首 token 在 body 上传完成后几乎立即到达。负残差是 speed_upload 均值口径的测量偏差，不影响结论。
- **有效上传吞吐仅 ~1.35Mbps**（min 0.97 / max 1.49）：1.26MB ÷ 7.5s。远未触及 100Mbps 带宽帽，是 230ms RTT 跨洋单连接的窗口/ pacing 约束（BDP ≈ 1.35Mbps × 0.23s ≈ 39KB，疑似网关侧单连接窗口限制）。
- **长尾（9.5–10.2s ×5）全部对应吞吐掉到 ~1.0Mbps**，且这些请求窗口内 RTT 完全正常（230±6ms）——尾部劣化是吞吐档位下移，不是丢包/RTT 尖峰。4 个请求精确聚在 9512ms，提示离散档位而非连续随机抖动。
- TTFB 470ms ≈ TCP(230)+TLS(239) 两个 RTT，为 curl Expect:100-continue 的 interim 响应/早期 SSE 头，**不是首 token**，勿与 TTFT 混用。

## 6. 口径与局限

- 暖组为缓存命中口径，冷组已用 nonce 前缀 + cached_tokens=0 验证 miss；2×2 矩阵其余条件一致（同 payload 规模、串行、新连接、峰时）。
- 串行 + 每请求新连接：无并发争用、无连接复用收益；keep-alive 可省 ~470ms 握手，但省不掉 7.5s 上传。
- 两组均为单时段（北京峰时）单地域样本；跨时段/跨 ISP 的吞吐档位分布可能不同。SG 组缓存由 US 组预热，两组缓存条件一致。
- ECS 为经济型 e 系列，CPU 不是瓶颈（纯网络转发负载）。

## 7. 文件清单

| 文件 | 说明 |
|---|---|
| `provision.py` / `teardown.py` | 临时 ECS 开通/释放（`--region` 参数化，aliyun CLI profile ecsdeploy，云助手免 SSH） |
| `provision_ga.py` / `teardown_ga.py` | GA 链路开通/释放（POSTPAY+CDT 实例 → us-east-1 加速地域 → TCP:443 监听 → SG 终端节点组，蓝本与注意项见 `GA.md`） |
| `bench_us2sg.py` | 压测主脚本（ECS 上运行，py3.6 兼容，两地域通用，`--cold` nonce 强制 miss，`--resolve`/`--rtt-host` 支持 GA 路径） |
| `run_remote.py` | 云助手 upload/launch/poll/fetch（`--region` 参数化；`--ga-ip`/`--tag` 支持分组；输出 >24KB 会截断，逐文件 gzip+base64 回传，rtt.csv 需分两段） |
| `analyze.py` | 本地分解与相关性分析（`--region` 参数化，目录名即参数） |
| `GA.md` | GA 对照方案：配置明细、执行手册、实测结论 |
| `results/us-east-1/` 与 `results/ap-southeast-1/` | 暖组：requests.csv / rtt.csv / summary.json / analysis.json |
| `results/us-east-1-cold/` 与 `results/ap-southeast-1-cold/` | 冷组：同上四件套（requests.csv 含 prompt_tokens / cached_tokens 列） |
| `results/us2sg_direct/` 与 `results/us2sg_ga/` | 2026-11-25 ①公共域名直连与②公共域名+GA：同上四件套 |
| `results/us2sg_ws/` 与 `results/us2sg_ga_ws/` | 2026-11-25 ③workspace 直连与④workspace+GA：同上四件套 |
| `results/us2sg_ac/` | 2026-11-25 ⑤workspace+Anycast GA：同上四件套（Anycast 实例已释放，配置快照见 state_ga_anycast.json） |

## 8. GA 与端点域名 5 组对照（2026-11-25 补测：端点域名是主导变量，GA 收尾延迟，Anycast 与 UserDefine 持平）

**背景**：既有“GA 预期压到 1.5~2.5s”为方案评估估算，先由 GA 组（公共域名）实测推翻；随后按用户提示追加 workspace 专属域名对照，排除“URL 不同导致带宽差异”的混淆变量——**该怀疑被证实：公共域名入口存在更强的单连接吞吐帽**；再追加 Anycast EIP 接入模式对照（用户要求），裁决 Anycast 与 UserDefine 的差异。①~④ 同日上午（北京峰时），⑤ 同日下午时段；⑤组与①~④同 payload（200,610 tokens / 1.26MB，缓存命中）、同客户端、同方法，各 100/100。

**GA 配置**（`provision_ga.py`，官方《使用GA加速调用百炼上的大模型API》蓝本的 TCP 透传简化版）：
- 标准型按量 GA 实例 `<GA_INSTANCE_ID_1>`（POSTPAY + CDT 计费）
- 加速地域 us-east-1（2 个 EIP：<GA_EIP_1> / <GA_EIP_2>，100Mbps 帽，BGP；[已脱敏] 真实地址以占位符表示）
- TCP 443 监听、无证书透传（SNI/Host 保持 dashscope-intl，TLS 证书校验通过）
- 终端节点组 ap-southeast-1，Domain 终端节点 `dashscope-intl.aliyuncs.com`（GA 新加坡侧出口 47.236.x.x）
- 客户端 curl `--resolve` 把域名钉到加速 IP <GA_EIP_1>，bench 其余口径与直连组完全一致
- 四组（北京 10:14–11:13 峰时）：① `us2sg_direct` 公共域名直连；② `us2sg_ga` 公共域名+GA；③ `us2sg_ws` workspace 域名直连（`https://llm-<workspace-id-sg-1>.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1`）；④ `us2sg_ga_ws` workspace 域名+GA（终端节点组以 `--backend` 重建为 workspace 域名）；⑤ `us2sg_ac` workspace 域名+Anycast GA（独立实例 `<GA_INSTANCE_ID_2>`，`IpSetConfig.AccessMode=Anycast`、Bandwidth 200Mbps，任播 IP <GA_ANYCAST_IP_1>/<GA_ANYCAST_IP_2>，测后已释放；北京 17:27–17:33 时段）

**实测拓扑与验证证据**（证明流量确实走 GA 而非直连；详细版见 `GA.md`）：

```
us-east-1 ECS ──curl --resolve──> GA 加速IP <GA_EIP_1>（us-east-1 上车点，
2×EIP；客户端 TCP 在此终结，实测 2.0ms）──阿里骨干网隧道──> GA 新加坡终端
节点（本地解析后端域名，从 47.236.x.x 出口；后端＝公共域名或 workspace 域名，
由 --backend 指定）──> 百炼 SG 端点（TLS 端到端不变）
```

- 证据：tcp_ms 2.0ms（直连 227ms）→ 握手目标是美国本地 GA 边缘；TLS 握手
  260ms ≈ 1 个跨洋 RTT → 端到端 TLS 确实穿过 GA 隧道；背景 RTT 采样 2.2ms
- 客户场景映射：腾讯云美国网关到同一上车点走美国境内公网（几~几十 ms），
  该跳非瓶颈，结论对客户拓扑成立；注意 GA 转发后源 IP 变为 47.236.x.x
  （TCP 监听默认不保持客户端源 IP），客户源 IP 白名单/审计需加白或开 IP 保持

### 4×1 矩阵（TTFT ms，各 100/100 成功）

| 路径 | TTFT P50 | TTFT P90 | TTFT P99 | stddev | 上传吞吐（mean） | 相对公共直连 |
|---|---|---|---|---|---|---|
| ① 公共域名直连 | **6204** | 7487 | 9513 | 842 | 1.54Mbps | 基线 |
| ② 公共域名 + GA | 6523 | 7880 | 9897 | 785 | 1.48Mbps | P50 +5% |
| ③ workspace 域名直连 | **2688** | 3748 | 4013 | 544 | 3.34Mbps | **P50 −57%** |
| ④ workspace + GA | 2770 | **3006** | 3828 | **244** | 3.53Mbps | P50 −55%，P90 −60% |
| ⑤ workspace + Anycast GA | 2770 | 3011 | 3746 | 295 | 3.51Mbps | ≈④（差异在误差内） |

| 辅助指标 | ① 公共直连 | ② 公共+GA | ③ ws 直连 | ④ ws+GA | ⑤ ws+Anycast |
|---|---|---|---|---|---|
| TTFT vs 上传 r | 0.996 | 0.997 | 0.993 | 0.982 | 0.990 |
| 服务端残差 | ≈0 | ≈0 | ≈0 | ≈0 | ≈0 |
| 客户端→接入点 TCP | 227ms | 2.0ms | 228ms | 2.0ms | 2.1ms |
| 端到端路径 RTT | ~230ms | ~250ms | ~230ms | ~250ms | ~250ms |
| 上传吞吐分布 | 1.01–1.73 | 1.0–1.69 | 2.26–3.97（双峰） | 2.14–3.73（单峰紧） | 1.85–3.75（单峰） |

（历史基线：11-18 公共域名直连 TTFT P50 7510ms，同日组 6204ms 同量级，对比以同日为准。⑤为下午时段，与①~④存在时段差异，但与④差异在噪声内，不影响判读。）

### 判定（含 workspace 对照后的修正）

1. **端点域名是主导变量（用户怀疑被证实）**：同 RTT（~230ms）、同客户端、同 payload 下，workspace 专属域名把单连接上传吞吐从 1.54 提到 3.34Mbps（2.2×），TTFT P50 从 6204 降到 2688ms（−57%）。**~1.5Mbps 吞吐帽是公共 dashscope-intl 入口的特性（per-connection 收包 pacing/限速），不是跨洋链路的普遍约束**——此前“长肥管道普遍约束”的归因作废。
2. **GA 对 P50 仍无改善（两种域名下均 +3~5%）**：骨干网路径峰值吞吐不超过公网快档（3.53 vs 3.34Mbps），路径 RTT 还略高 ~20ms。“GA 预期 1.5~2.5s”估算正式作废。
3. **GA 的真实收益在尾延迟与稳定性，且只在 workspace 域名路径上显现**：④ vs ③ P90 3748→3006ms（−20%）、stddev 544→244ms（−55%）、上传吞吐分布从双峰（2.26~3.97）收敛为单峰紧分布（2.14~3.73）——GA 骨干网消除的是公网跨洋段的吞吐慢档。公共域名下无此收益（② stddev 785 vs ① 842）：入口 pacing 帽太低，公网波动被帽掩盖。
4. **售前结论修正（必须留 SG 的美国客户，按优先级）**：
   - **第一步（零成本，必做）：换 workspace 专属域名** `https://{id}.{region}.maas.aliyuncs.com/compatible-mode/v1` → P50 6.2s→2.7s
   - **第二步（可选）：加 GA** → P90 再 −20%、波动减半；GA 按小时计费，收益讲“尾延迟与稳定性”，不讲 P50
   - 仍回不到同地域 760ms（RTT 物理下限 + 上传 ~1s 量级）；根治同地域仍首选 dashscope-us
   - GA 不得写 TTFT P50 承诺；P90/稳定性改善可引用本实测口径（注明单时段样本）
5. 对照公平性：GA 仅用 2 个加速 IP 之一；加速地域 100Mbps 帽远未触及；①~④同日同时段，缓存态一致（cached_tokens≈200k）。
6. **Anycast EIP 接入与 UserDefine 持平（实测裁决，验证了瓶颈位置分析）**：⑤ vs ④ P50 完全一致（2770ms），P90/P99/stddev 差异均在噪声内；client→任播边缘 TCP 2.1ms（与 UserDefine 的 2.0ms 相同）——美国客户端在两种模式下都从本地 POP 进入，第一跳本就非瓶颈，跨洋段/入口 pacing 两模式完全相同。Anycast 的价值是运维侧而非性能侧：全球 2 个固定 IP（免逐地域配置加速地域、便于白名单）、多地域客户端自动就近接入；实测还确认：任播模式在按量实例上可直接创建（未遇灰度拦截，`CreateAccelerator --IpSetConfig.AccessMode Anycast`，CLI 需 `--force` 透传该嵌套参数），任播 IP 经 `ListIpSets` 获取（18 个 POP 共享同一对 IP）。

> 资源状态：主 GA 链路（UserDefine，终端节点=workspace 域名）与 US ECS 测后保留（用户指示）；Anycast 实例 `<GA_INSTANCE_ID_2>` 测后已释放（epg/监听/实例均确认删除）。复测公共域名路径需 `--backend dashscope-intl.aliyuncs.com` 重建终端节点组。