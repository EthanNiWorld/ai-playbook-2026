# QwenCloud API 网关技术链路

> 最后更新: 2026-12-22
> 所属厂商: 阿里云
> 产品类别: MaaS
> 状态: Published

<!-- SUMMARY_START -->
**定位**: 从域名解析到模型调用的实测链路拆解：客户端 → DNS（CNAME）→ 阿里云 NLB 前端 → 网关节点（Envoy / Istio，推测 TLS 在此终止）→ 模型服务；并给出分层可观测埋点地图与相关产品目录价。确定性结论以 2026-12-22 新加坡节点（ap-southeast-1）实测为主，workspace ID / NLB 实例 ID / 公网 IP 均已脱敏。
**适用**: 客户链路排障（延迟分解、连接重置定界）、`ws-*` / `llm-*` / `dashscope-intl` 端点入口差异对照、入口可观测与自建成本估算、GA/PrivateLink 等网络方案落地前的现状确认
**关键结论**: `ws-*` 工作空间端点一跳 CNAME 直连国际站 NLB（无 GSLB 中间层），多个工作空间共用同一 NLB 实例；A 记录是 NLB 多可用区前端 IP，网关节点在其后的服务器组内、对客户端不可见；网关数据面为 Envoy（`server: istio-envoy`，HTTP/2），请求体不做 gzip 解压；实测该 NLB 约 10% 新建连接在 TLS 握手阶段被 RST——平台侧反馈为个别网关节点内存压力、20:45 摘除后恢复（侧面说明 TLS 在网关节点终止、NLB 为四层透传，待平台确认监听协议）
<!-- SUMMARY_END -->

## 1. 链路总览

```
客户端
  │ ① DNS 解析：CNAME 链 → NLB 域名 → A 记录（2~4 个公网 IP）
  ▼
阿里云 NLB（网络型负载均衡，公网入口）
  │  多个 A 记录 = NLB 多可用区前端（EIP / VIP），不是后端网关节点
  │ ② TCP 443 转发（实测中国大陆 → 新加坡 ~1 RTT ≈ 78ms）
  ▼
网关节点集群（服务器组内，Envoy / Istio 数据面，HTTP/2）
  │ ③ TLS 1.3 握手（maas.aliyuncs.com 多地域共享证书；推测在此终止，见 §3）
  │ ④ API Key 鉴权 → 路由 → 限流 / 超时（请求体原样透传）
  ▼
模型服务 / 业务后端（同步响应或 SSE 流式）
```

| 层 | 组件 | 客户端可观测证据 |
|----|------|-----------------|
| DNS | 阿里云权威 DNS | `dig` 返回 CNAME 链与 NLB A 记录 |
| 入口负载均衡 | 阿里云 NLB 前端（多可用区 EIP / VIP） | CNAME 最终指向 `nlb-*.{region}.nlb.aliyuncs*.com`，A 记录 2~4 个 |
| TLS 接入层 | 多地域共享 OV 证书，TLS 1.3；终止位置推测在网关节点（待确认） | `openssl s_client` 证书 Subject / SAN；客户端无法区分终止点，见 §3 |
| API 网关 | 服务器组内网关节点（Envoy / Istio），HTTP/2 | 响应头 `server: istio-envoy` + `x-request-id` + 服务端计时头 |
| 后端 | 模型推理服务 | 200 / 异步 task_id / SSE |

## 2. 接入域名体系与 DNS 链路

### 2.1 三类接入域名

| 类型 | 域名格式 | 说明 |
|------|----------|------|
| 业务空间专属域名（推荐） | `{WorkspaceId}.{region}.maas.aliyuncs.com` | 仅访问当前业务空间；请求超时 3600s；实测存在 `ws-*` 与 `llm-*` 两种工作空间 ID 前缀形态 |
| DashScope 公共域名（存量） | `dashscope.aliyuncs.com`（中国大陆）/ `dashscope-intl.aliyuncs.com`（新加坡）/ `dashscope-us.aliyuncs.com`（美国） | 可访问账号下所有业务空间；请求超时 600s |
| 试用域名 | `trial.{region}.maas.aliyuncs.com` | 快速体验；不提供 SLA |

> 鉴权方式、协议支持、SLA 等横向对比见 [QwenCloud 网络接入方案](maas-solution-and-api-sample/bailian-network-access-solutions.md) §1.1。

### 2.2 实测 DNS 链路（2026-12-22 `dig`）

| 端点类型 | 示例域名（脱敏） | CNAME 链 | 最终 A 记录 | 出口 NLB 实例归属 |
|----------|------------------|----------|-------------|-------------------|
| QwenCloud 工作空间（`ws-*`） | `ws-<workspace-id>.ap-southeast-1.maas.aliyuncs.com` | 直接 CNAME → `nlb-<id>.ap-southeast-1.nlb.aliyuncsslbintl.com` → A | 2 个 | NLB A（国际站域名 `aliyuncsslbintl.com`）· **多个 `ws-*` 工作空间共用同一实例** |
| 存量工作空间（`llm-*`） | `llm-<workspace-id>.{region}.maas.aliyuncs.com` | CNAME → `wildcard.{region}.maas.aliyuncs.com.vipgds.alibabadns.com`（GSLB）→ CNAME → `nlb-<id>.{region}.nlb.aliyuncsslb[intl].com` → A | 2 个 | 新加坡 NLB B（与 trial 共用）；北京同构（`aliyuncsslb.com`） |
| 试用域名 | `trial.ap-southeast-1.maas.aliyuncs.com` | 同上（`vipgds` → NLB B） | 2 个 | NLB B（与 `llm-*` 新加坡共用） |
| 公共端点（新加坡） | `dashscope-intl.aliyuncs.com` | CNAME → `nlb-<id>.ap-southeast-1.nlb.aliyuncs.com` → A | 3 个 | NLB C（独立实例，注意域名后缀是 `nlb.aliyuncs.com`） |
| 公共端点（美国） | `dashscope-us.aliyuncs.com` | CNAME → `nlb-<id>.us-east-1.nlb.aliyuncsslbintl.com` → A | 2 个 | 美国 us-east-1 NLB |
| 公共端点（中国大陆） | `dashscope.aliyuncs.com` | CNAME → `gtm-cn-<id>.dashscope.aliyuncs.com`（GTM 多活调度）→ A | 4 个 | GTM 调度 |

### 2.3 从 DNS 读出的五个事实

1. **`ws-*` 与 `llm-*` / `trial` 走法不同**：`ws-*` 一跳 CNAME 直达 NLB；`llm-*` 与 `trial` 先 CNAME 到 GSLB 域名 `*.vipgds.alibabadns.com`，再指到 NLB。
2. **NLB 按端点类型分实例，不是全站共用一个**：以新加坡为例至少三类——`ws-*` 共用实例 A、`llm-*` + `trial` 共用实例 B、`dashscope-intl` 独立实例 C。两个不同 `ws-*` 工作空间解析结果完全一致 → 共用入口与证书，实例级抖动/限流的影响面跨工作空间。
3. **无 GA / CDN 前置**：整条链路只有 DNS → NLB，客户端拿到的最终 IP 即 NLB 公网 IP；国内公共端点另走 GTM 做多活调度。
4. **TTL 短**：工作空间域名 CNAME TTL 300s（实测 300 / 169 递减），NLB 域名 A 记录 TTL 60s，DNS 切换约 1 分钟级生效。多 IP 由客户端系统轮询或故障转移（macOS 实测轮询两个 IP）。
5. **A 记录是 NLB 前端地址，不是后端网关节点**：客户端连到的是 NLB 多可用区前端（公网 NLB 通过绑定按量 EIP 对外，至少两个不同可用区；`nlb-*.nlb.aliyuncsslbintl.com` 的多个 A 记录即这类前端地址）。网关节点在 NLB 服务器组内（ECS / ECI / ENI / IP 后端），不对客户端暴露。按解析 IP 做 A/B 只能区分 NLB 前端 / AZ，无法归因到某个后端节点（见 §6.3）。

## 3. TLS 接入层

- **协议**：TLS 1.3，实测协商 `TLS_AES_256_GCM_SHA384`；HTTP/2（响应行即 `HTTP/2`）。
- **证书**：多地域共享 OV 证书（2026-12-22 实测）
  - Subject：`C=CN, ST=浙江省, L=杭州市, O=阿里巴巴（中国）网络技术有限公司, CN=cn-beijing.maas.aliyuncs.com`
  - Issuer：`GlobalSign RSA OV SSL CA 2018`
  - 有效期：2026-03-06 → 2027-02-14
  - SAN：5 个地域的 `maas.aliyuncs.com` 裸域 + 通配符——`cn-beijing` / `ap-southeast-1` / `cn-hongkong` / `us-east-1` / `eu-central-1`
- **「CN 是 cn-beijing」不代表接入了北京**：新加坡 `ws-*` 端点返回同一张证书，校验证书看 SAN 通配符匹配（`*.ap-southeast-1.maas.aliyuncs.com` 在 SAN 内即可），不要凭 CN 判定地域路由错误。

### TLS 终止位置（2026-12-22 补充，推断待平台确认）

客户端侧无法区分 TLS 是终止在 NLB（监听协议 TCPSSL，SSL 卸载）还是终止在网关节点（监听协议 TCP，四层透传）：两种模式下客户端看到的证书、协议与握手时序完全一致。区分方式依赖「网关节点内存压力是否会导致 TLS 握手期 RST」——两种模式后果不同：

| NLB 监听模式 | TLS 终止点 | 网关节点内存压力在客户端的表现 |
|-------------|-----------|-------------------------------|
| TCPSSL（SSL 卸载） | NLB 前端 | TLS 在 NLB 已完成，后端节点内存压力只会导致 TLS 之后的请求失败（断连 / 5xx），**不会**出现「TCP 成功、TLS=0」的握手期 RST |
| TCP（四层透传） | 网关节点（Envoy） | 应用层处理 ClientHello 时分配 TLS 上下文 / socket 缓冲失败 → 进程中止连接 → 内核发 RST（非优雅 FIN），表现为 TCP 握手成功、`time_appconnect=0`、约 1 RTT 后 `Connection reset by peer` |

平台侧 2026-12-22 反馈为「个别网关节点内存压力，20:45 摘除异常节点后恢复」，与第二种模式吻合——**推测 TLS 在网关节点（Envoy）终止、NLB 为 TCP 透传**；最终以平台确认监听协议为准。

### 计时字段怎么读（curl -w，中国大陆 → 新加坡 `ws-*` 实测）

| curl 字段 | 含义 | 实测值（401 未鉴权样本） |
|-----------|------|--------------------------|
| `time_namelookup` | DNS 解析完成 | ~5ms（TTL 内命中；首次 ~120ms） |
| `time_connect` | TCP 握手完成 | ~75~90ms（≈1 RTT） |
| `time_appconnect` | TLS 握手完成 | 累计 ~150~170ms（较 TCP 再增 ~75~85ms，≈1 RTT） |
| `time_total` | 全程（含等待 401 响应） | ~275~300ms |

其余 ~120~130ms 为请求发出到收到 401 响应（网关鉴权处理 + 回包传输），服务端处理部分可对照 §4.1 的计时头。

## 4. API 网关层（Envoy / Istio）

### 4.1 响应指纹（未鉴权 401 实测）

向 `ws-*` / `llm-*` / `dashscope-intl` 发送 `POST /api/v1/services/aigc/video-generation/video-synthesis`、body `{}`、不带 Key，三者返回同一套响应头：

```
HTTP/2 401
content-type: application/json
x-request-id: <uuid>
server: istio-envoy
req-cost-time: 52
req-arrive-time: <epoch-ms>
resp-start-time: <epoch-ms>
x-envoy-upstream-service-time: 52
vary: Accept-Encoding
```

- `server: istio-envoy`：网关数据面是 Istio 托管的 Envoy 代理；公共端点与工作空间端点返回同一套头，属同一网关数据面体系。
- 服务端计时三字段：`req-arrive-time`（网关接单，epoch ms）、`resp-start-time`（开始回包，epoch ms）、`req-cost-time`（≈ 两者之差，ms）、`x-envoy-upstream-service-time`（上游处理耗时，ms）。实测 `resp-start-time − req-arrive-time = 53ms` 与 `req-cost-time = 52ms` 吻合。可用来把「网络耗时」与「服务端处理」分开。
- 单次采样差异（不作 SLA）：401 未鉴权时 `dashscope-intl` 公共端点 `req-cost-time` = 2ms；`ws-*` 与 `llm-*` 工作空间端点 = 51~52ms（疑多一次工作空间路由/鉴权环节，未深究）。

### 4.2 网关行为约束（实测 + 官方口径）

| 行为 | 结论 | 依据 |
|------|------|------|
| 鉴权在网关层 | 空 body、无 Key 也返回 HTTP 401 JSON（带 `x-request-id`），请求不落模型服务 | 2026-12-22 实测 |
| Key 与端点绑定 | `sk-ws-` 工作空间 Key 只能配自身工作空间端点；错配打公共端点 → 401 `Incorrect API key`；非该工作空间 Key 打 workspace 域名 → 401 `InvalidApiKey` 或 403 `Endpoint.AccessDenied` | 2026-11-09 / 2026-12-12 实测 |
| 请求体不做 gzip 解压 | `Content-Encoding: gzip` 的压缩字节原样进 JSON 解析：工作空间端点 400 `JSON decode error: invalid character '\x1f'`（gzip 魔数 0x1f8b 首字节），公共端点 400 `Required body invalid` | 2026-11-17 实测（compatible-mode，deepseek-v4.1-flash） |
| 请求超时 | 工作空间专属域名 3600s，dashscope 域名 600s，试用域名 600s | 官方文档口径（见网络接入方案 §1.1） |
| 协议 | HTTP/2；SSE 流式、WebSocket 等按端点/接口类型支持 | 实测 + 官方文档 |

## 5. 入口稳定性实测（2026-12-22 快照）

| 端点（脱敏） | 所在 NLB | 请求数 | HTTP 401 | TLS 握手重置 | 重置率 |
|--------------|----------|--------|----------|--------------|--------|
| `ws-*` 工作空间 A | NLB A | 50 | 44 | 6 | 12% |
| `ws-*` 工作空间 B（同 NLB A） | NLB A | 20 | 18 | 2 | 10% |
| `llm-*` 存量工作空间（SG） | NLB B | 15 | 15 | 0 | 0% |
| `dashscope-intl` 公共端点（SG） | NLB C | 20 | 20 | 0 | 0% |

失败样本特征：

- 错误形态统一：`curl (35) Recv failure: Connection reset by peer`，HTTP 状态码 `000`。
- 时序：DNS ~5ms → TCP 建连成功 ~75~90ms → `time_appconnect` 为 `0.000000`（TLS 未完成）→ 总耗时 ~150ms（≈ TCP + 1 RTT），即 ClientHello 发出后约 1 RTT 收到 RST。
- `openssl s_client` 独立复现 8 次中 2 次 `write:errno=54`（ECONNRESET），量级一致。
- NLB A 的两个 IP 都出现过重置；同窗口 NLB B、NLB C 零重置。
- 定位：RST 产生在目的侧接入侧（NLB A 及其后的网关节点），非客户端本地网络；失败拿不到 HTTP 状态码，不属鉴权或配额错误。
- **快照声明**：单时段、单客户端样本；NLB A 为多个 `ws-*` 工作空间共用，影响面随实例级。引用时注明日期，可能在后续修复后失效。

### 事后归因（2026-12-22 20:45 平台侧反馈）

- 平台侧确认个别网关节点内存压力，20:45 已摘除异常节点；我们 21:00 复测 100/100 全部成功。内存 → RST 的机理见 §3。
- **时间窗对齐待办**：客户侧报错 16:01–17:29，本地复测 18:23–18:39，摘除发生在 20:45，18:40–20:45 之间未复测。建议拉客户侧 / 平台侧 5xx 曲线与 20:45 对齐，确认错误是否在摘除时刻归零。
- **健康检查盲区**：TCP 健康检查只验证端口可建连。节点内存紧张但内核 accept 仍可用时节点保持健康、继续分到约 10% 流量（与 12% 重置率同量级），不会自动摘除；需人工摘除或改用应用层探活（TLS / HTTP）。
- **根因未结**：摘除是止血。需平台侧确认内存压力来自流量分配不均（后端权重 / 哈希偏斜）还是进程内存泄漏（摘除后内存是否持续增长）。
- 12% 的重置率对应「每 N 个网关节点中约 1 个亚健康（N ≈ 8~10）」或「多节点各自概率性失败」，客户端侧无法区分；单节点归因须依赖服务端计数器（§6.3）。

### 应对建议

1. 客户端启用 HTTP keep-alive / 连接池复用，把曝光摊薄到建连阶段一次；
2. 对无 HTTP 状态码的瞬时错误（`Connection reset` / `EOF` / `SSL_ERROR_SYSCALL`）做 2~3 次指数退避重试；
3. 排障先看有无 HTTP 状态码与 `x-request-id`：有 → 网关语义问题（401/403/429/400）；无 → 建连/TLS 层，按 §6.1 先定界 NLB。

## 6. 排障与选型含义

### 6.1 排障顺序

1. `dig <host> CNAME` + `dig <nlb> A`：确认端点落在哪个 NLB、IP 几个；与 `dashscope-intl.aliyuncs.com` 对照是否同实例；
2. `curl -w` 分段：DNS / TCP / TLS / 总耗时，看失败发生在哪一段；
3. TLS 阶段 reset 且无 HTTP 状态码 → 入口/TLS 层（§5），先重试复测；有状态码 → 网关语义排查（Key 与 workspace 端点配对、限流、body 格式）；
4. 服务端耗时看 `req-cost-time` / `x-envoy-upstream-service-time`，配合 `x-request-id` 向阿里云报障定位。

### 6.2 对网络方案的输入

- 工作空间端点链路即「公网 → NLB」，无 GA/CDN 中间层；跨洋加速只能在客户端侧自建 GA + DNS/hosts 覆盖指向原工作空间域名（见 [网络接入方案](maas-solution-and-api-sample/bailian-network-access-solutions.md)）。
- PrivateLink 为独立私网接入通道（官方文档），不走公网 NLB 解析链路。
- 入口 NLB 按端点类型分立：不要用 `dashscope-intl` 或 `llm-*` 的稳定性测试结果外推 `ws-*`（反之亦然）。

### 6.3 可观测埋点地图（按层）

本次故障形态是「TCP 握手成功、TLS 握手期被 RST」：HTTP 成功率、网关 access log 都看不到这些连接（TLS 未完成就断开，不会产生 HTTP 访问记录），必须靠连接级 / 监听级指标。分层落点如下：

| 层 | 观测对象 | 关键指标 / 数据 | 能回答什么 | 归属 |
|----|---------|----------------|-----------|------|
| DNS / 客户端解析 | CNAME 与 A 记录 | 解析结果、A 记录 IP 数、TTL、变化事件 | 流量打到了哪个 NLB / 哪个前端 IP | 客户端可直接采 |
| 客户端拨测（自建） | 端到端建连 | 分阶段耗时与结果：DNS / TCP / TLS / HTTP；**TLS 握手成功率**、失败阶段分布、按端点 / 按解析 IP / 按时间；保留 `x-request-id` | 故障是否发生、发生在哪一段、影响面多大；无法定位到具体后端节点 | 客户 / SA 可自建（用无 Key POST 返回 401，不消耗额度） |
| NLB 前端 | 四层连接与流量 | 云监控分钟级：活跃连接、新建连接、丢弃连接、失败连接、入出带宽 / 包速率；高精度秒级（SLS MetricStore）：`actConns`、`connsPS`、`dropConnPS`、`failConnPS`、`inActConnPS`、`totalConns`、`flow_in_*` / `flow_out_*`。仅统计新建连接、约 5s 延迟；健康检查状态与后端节点健康变更事件 | 入口是否丢连接；哪个监听 / 实例异常；节点何时被摘除 | NLB 平台侧（需向平台申请核查 / 开启秒级监控） |
| 网关节点（主机 / 容器） | 内存与进程 | `MemAvailable`、PSI `/proc/pressure/memory`、cgroup `memory.events` 中 `oom_kill` 计数、swap 换入换出速率、进程重启次数、fd 使用率、监听 backlog 溢出 | 是否内存压力、是否触发 OOM / 重启；具体哪个节点 | 平台侧 |
| 网关节点（内核协议栈） | 中止连接原因 | `netstat -s` 的 `TcpExtTCPAbortOnMemory`、`TcpExtTCPAbortOnData`、`ListenOverflows`、`ListenDrops` | **直接区分**因内存中止连接 vs 限流 / 其他策略中止——客户端侧两者都是 RST，无法区分 | 平台侧 |
| 网关数据面（Envoy） | TLS 握手结果 | listener 级 `ssl.handshake` / `ssl.fail` / 握手超时、`downstream_cx_total` 等连接级统计 | TLS 失败数是否与拨测重置率对得上；按节点维度打 label 才能定位异常节点 | 平台侧 |
| 网关应用日志 | 已建连请求 | `x-request-id`、`req-arrive-time`、`resp-start-time`、`req-cost-time` | 已通过 TLS 的请求慢在哪一段；**注意握手失败的连接不会出现在这里** | 平台侧 / 客户可留存客户端侧的 `x-request-id` |
| 变更与事件台账 | 节点摘除 / 重启 / 配置变更 | 带时间戳的事件记录（如本次 20:45 摘除） | 与拨测曲线、5xx 曲线同轴对齐，闭合时间窗 | 平台侧（人工记录也应进系统） |

最小可用组合（建议向平台提出的清单）：

1. **客户端**：定时拨测（每 1–5 分钟，小批量，覆盖各端点类型），以 TLS 握手成功率为主指标，而非 HTTP 成功率；失败按阶段分类；告警阈值建议「TLS 握手失败率 > 1% 连续 3 个周期」。
2. **NLB 层**：把 `dropConnPS` / `failConnPS` 与节点健康状态变更接入告警；摘除节点的事件必须有时间戳台账。
3. **网关节点层**：节点维度（per-node label）的内存水位、OOM kill、`TcpExtTCPAbortOnMemory`、Envoy listener TLS 握手失败数——这是单节点归因的唯一途径。
4. **关联**：拨测时间线、节点内存曲线、摘除事件、5xx 曲线放同一时间轴；客户端保留 `x-request-id` 用于已建连请求的端到端串联。

> 对客户可承诺的边界：客户端可自建「发现问题 / 判断阶段 / 评估影响面」；「单节点归因 / 证明是内存导致」必须依赖平台侧服务端指标——客户端只能看到 RST，分不清内存中止、限流中止还是中间盒重置。

### 6.4 相关产品目录价（2026-12 快照，仅供估算，以购买页为准）

**NLB**（若自建同架构入口，或按平台内部成本口径估算；QwenCloud 现网 NLB 由平台自有，客户不单独付费）：

| 计费项 | 国际站（USD） | 中国站（CNY） | 说明 |
|--------|--------------|--------------|------|
| 实例费 | 0.02 /小时（≈ 14.6 /月） | 0.147 /小时（≈ 106 /月） | 按小时计费，不足 1 小时按 1 小时 |
| LCU 费 | 0.005 /LCU/小时 | 0.037 /LCU/小时 | 每小时取三项最大：新建连接 / 并发连接 / 流量 |
| TCP 监听 1 LCU 系数 | 同左 | 同左 | 800 新建连接/秒 或 100,000 并发连接/分钟 或 1 GB/小时 |
| TCPSSL 监听 1 LCU 系数 | 同左 | 同左 | 50 新建连接/秒 或 3,000 并发连接/分钟 或 1 GB/小时（连接维度严 16 倍，并发维度严约 33 倍） |
| 公网网络费 | 另计 | 另计 | 公网 NLB 通过绑定按量付费 EIP（按使用流量）对外，EIP 费用单列 |

> 监听协议侧写：TCPSSL 的 LCU 系数远严于 TCP，账单侧可侧面验证监听是 TCP 还是 TCPSSL，但仍以平台确认为准。

**可观测相关**：

| 产品 / 计费项 | 价格（国际站，2026-12） | 备注 |
|--------------|------------------------|------|
| 云监控基础版 — 报警短信 | 1,000 条/月免费，超出 0.0064 /条 | 按量出账 |
| 云监控基础版 — 报警电话 | 0.0212 /次 | 无免费额度（未接听不收费） |
| 云监控基础版 — 查询监控数据 API | 100 万次/月免费，超出 0.017 /万次 | 控制台调用不计 |
| 云监控基础版 — 智能阈值 | 0.0004 /指标时间序列/小时（≈ 0.288 /序列/月） | 分钟级指标 |
| NLB 高精度秒级监控 | 功能不单独收费 | 指标写入 SLS 后按 SLS 存储 / 读写 / 请求等计费；支持新加坡；仅统计新建连接，存量长连接不计；约 5s 延迟 |
| 网络分析与监控 — PC 端拨测 | 中国大陆探点 1.7 /万次；境外探点 8.4 /万次；Last Mile 34 /万次；Mobile（中国大陆）60 /万次；VPC 0.17 /万次；浏览器监控 0.0015（境内）/ 0.0075（境外）每次 | 另有探测次数资源包，需先开按量付费 |
| 可观测监控 Prometheus 版 | 自定义指标 50 GB/月（账号级）免费，超出按量 | 容器基础指标存储 7 天免费 |
| 日志服务 SLS | 按存储空间 / 读写流量 / 请求数 / 数据加工 / 投递计费 | 详见官方定价页 |

成本参考（本场景）：客户端自建拨测（现有脚本或小规格 ECS）几乎无增量成本；NLB 分钟级监控 + 基础告警在免费额度内；网关节点自采 Prometheus 若在 50 GB/月免费额度内为 $0；若用云监控代理解析探点做境外拨测，1 探点 × 1 次/分钟 ≈ 43,200 次/月 ≈ $36/月（1 次/5 分钟 ≈ $7/月）；SLS 秒级监控建议仅在排查窗口开启或短期保留。自建公网 NLB 的最低门槛约 $14.6/月（国际站实例费，未含 LCU 与 EIP）。

## 7. 复现命令

```bash
# 1) DNS 链路
dig +short ws-<workspace-id>.ap-southeast-1.maas.aliyuncs.com CNAME
dig +short ws-<workspace-id>.ap-southeast-1.maas.aliyuncs.com

# 2) 证书与 SAN
openssl s_client -connect ws-<workspace-id>.ap-southeast-1.maas.aliyuncs.com:443 \
  -servername ws-<workspace-id>.ap-southeast-1.maas.aliyuncs.com </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName

# 3) 响应头指纹（未鉴权 401，不消耗额度）
curl -q -sS -D - -o /dev/null -X POST \
  "https://ws-<workspace-id>.ap-southeast-1.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis" \
  -H "Content-Type: application/json" -d '{}'

# 4) 连接稳定性探测（重复 N 次，统计 curl 退出码非 0 的 TLS 阶段重置）
for i in $(seq 1 50); do
  curl -q -sS --connect-timeout 22 --max-time 30 -X POST "<URL>" \
    -H "Content-Type: application/json" -d '{}' -o /dev/null \
    -w 'HTTP:%{http_code} IP:%{remote_ip} DNS:%{time_namelookup}s TCP:%{time_connect}s TLS:%{time_appconnect}s TOTAL:%{time_total}s\n' 2>&1
  sleep 2
done
```

## 8. 参考资料

- 官方《选择地域、服务部署范围和接入域名》: https://www.alibabacloud.com/help/zh/model-studio/regions/
- 官方 NLB 计费规则（中国站）: https://help.aliyun.com/zh/slb/network-load-balancer/product-overview/nlb-billable-items
- 官方 NLB Billing items（国际站）: https://www.alibabacloud.com/help/en/slb/network-load-balancer/product-overview/nlb-billable-items
- 官方 NLB 高精度秒级监控: https://www.alibabacloud.com/help/zh/slb/network-load-balancer/user-guide/nlb-access-high-precision-second-monitoring-to-be-modified
- 官方 CloudMonitor Basic 按量付费（国际站）: https://www.alibabacloud.com/help/en/cms/product-overview/pay-as-you-go-1
- 官方 网络分析与监控按量付费（国际站）: https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/product-overview/pay-as-you-go
- 官方 Prometheus 版计费: https://www.alibabacloud.com/help/zh/prometheus/product-overview/billing-of-prometheus-instances-for-container-service
- 官方 日志服务 SLS 定价: https://www.alibabacloud.com/product/log-service/pricing
- 本地：[QwenCloud 网络接入方案](maas-solution-and-api-sample/bailian-network-access-solutions.md)（域名体系、PrivateLink、GA）
- 本地：[跨洋 TTFT 诊断报告](../../vibeCodingProject/llm_api_perf_benchmark/us2sg_ttft/RESULTS.md)（workspace 域名 vs 公共端点跨洋上传实测）
- 本地：[HappyWan 跨地域链路实测](../../vibeCodingProject/llm_api_perf_benchmark/happywan_crossregion/RESULTS.md)（新加坡 workspace 端点大 body 上传与 GA 对照）

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-22 | 初版：沉淀 QwenCloud API 网关实测链路——三类接入域名的 CNAME 链与 NLB 归属（`ws-*` 直连 NLB、`llm-*`/`trial` 经 GSLB、公共端点独立 NLB / GTM）；TLS 1.3 + 多地域共享证书 SAN；Envoy/Istio 网关指纹与服务端计时头；gzip 不解压 / 鉴权 / 超时等网关约束；`ws-*` 所在 NLB 新建连接 ~10% TLS 握手重置快照与对照；排障顺序与复现命令。客户标识已脱敏 |
| 2026-12-22 | 增补：修正架构表述——A 记录为 NLB 多可用区前端（EIP / VIP），网关节点在服务器组内对客户端不可见；补充 TLS 终止位置推断（平台反馈网关节点内存压力致 TLS 阶段 RST ⇒ 推测 TLS 在网关节点终止、NLB 为 TCP 透传，待确认监听协议）；§5 补 20:45 摘除节点的事后归因、健康检查盲区与时间窗对齐待办；新增 §6.3 分层可观测埋点地图、§6.4 NLB 与可观测相关产品目录价（2026-12 查询）；参考资料补官方计费与监控文档链接 |
