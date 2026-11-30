# GA（全球加速）加速百炼 US→SG TTFT 实测方案

复用 `us2sg_ttft` 既有框架（同 payload、同 100 请求、同 curl 分段计时口径），
仅把 TCP 目标从公网直连钉到 GA 加速 IP，用于量化 GA 对跨洋 TTFT 的真实收益。

官方方案蓝本：《使用GA加速调用百炼上的大模型API》
https://help.aliyun.com/zh/ga/use-cases/ga-accelerates-model-studio

## 测试拓扑（TCP 透传简化版，已实测验证流量确实走此路径）

```
us-east-1 bench ECS（美国弗吉尼亚 IP）
   │  curl --resolve 把调用域名:443 钉到 GA 加速 IP
   │  （①②组＝dashscope-intl.aliyuncs.com；③④组＝workspace 域名
   │   llm-<workspace-id-sg-1>.ap-southeast-1.maas.aliyuncs.com）
   ▼
GA 加速 IP <GA_EIP_1>（us-east-1 加速地域分配的 EIP = "上车点"，共 2 个；[已脱敏] 真实 EIP / 任播 IP 以 `<GA_EIP_n>` / `<GA_ANYCAST_IP_n>` 占位，本地复现时以 `state_ga_anycast.json` 为准）
   │  客户端 TCP 在此终结（实测 TCP connect 2.0ms，上车点就在美国本地）
   ▼
阿里骨干网（GA 隧道，跨洋段）
   ▼
GA 终端节点（ap-southeast-1 新加坡，Domain 类型终端节点，
   │  后端域名由 --backend 指定：公共域名或 workspace 域名）
   │  GA 在新加坡本地解析该域名，
   │  从 47.236.x.x 出口 IP 发起调用
   ▼
百炼新加坡端点（公共域名或 workspace 域名）
   （TLS 端到端：client↔百炼网关，SNI/Host/证书校验全程不变）
```

### 拓扑验证证据链（证明流量走了 GA 而非直连）

1. **tcp_ms = 2.0ms**（GA 组）vs 227ms（直连组）：TCP 握手目标是美国本地 GA 边缘
2. **背景 RTT 采样 2.2ms**（采样线程连 GA 加速 IP）：就近接入真实生效
3. **TLS 握手 260ms ≈ 1 个跨洋 RTT**：TLS 端到端，耗时反映"边缘→新加坡→百炼"
   整段跨洋路径 RTT，证明中间穿过 GA 隧道

### 配置要点

- 监听：TCP 443、不绑证书、无转发策略 —— SNI/Host/证书校验全部保持在
  dashscope-intl 域名上，测试无需自定义域名/证书/CNAME
- 终端节点：类型"自定义域名"，后端 dashscope-intl.aliyuncs.com，
  GA 在新加坡本地解析该域名，不硬编码 IP
- 客户生产推荐路径（自定义域名 + HTTPS 监听 + 转发策略重写 Host）见官方文档，
  传输层与本测试的 TCP 透传等价

### 客户场景映射与注意点

- 对应腾讯云美国网关的真实拓扑：唯一差异在第一跳——本测试客户端在阿里云
  us-east-1 内（到上车点 2ms），客户在腾讯云美国、到同一 GA 加速 IP 走美国境内
  公网（预计几~几十 ms）。该跳本就不是瓶颈（瓶颈在跨洋段），结论对客户拓扑成立
- **源 IP 变化**：GA 转发到百炼时源 IP 变为 GA 新加坡侧出口（47.236.x.x），
  百炼看到的不是客户原始 IP（TCP 监听默认不保持客户端源 IP）；客户如有基于源
  IP 的白名单/审计需求，需开启客户端 IP 保持或把 47.236.x.x 段加白

## 配置明细（provision_ga.py 自动执行）

| 步骤 | API | 关键参数 |
|---|---|---|
| 0 | OpenAcceleratorService（按需） | 后付费开通，Create 失败时自动触发 |
| 1 | CreateAccelerator | POSTPAY + BandwidthBillingType=CDT + Spec=1 |
| 2 | CreateIpSets | 加速地域 us-east-1，带宽峰值 100Mbps（过低会限速丢包），BGP |
| 3 | CreateListener | TCP，443/443，无证书 |
| 4 | CreateEndpointGroup | ap-southeast-1，Domain→dashscope-intl.aliyuncs.com，权重 100 |

注意：
- GA 控制面 API 只有 ga.cn-hangzhou.aliyuncs.com（资源分布与地域无关）
- ecsdeploy profile 对应 RAM 用户需有 GA 权限（如
  AliyunGlobalAccelerationFullAccess）
- 加速地域取值以 ListAccelerateAreas 为准，若 us-east-1 被拒，脚本会打印
  可用列表，用 `--area <id>` 重跑
- 健康检查保持关闭，避免 Domain 终端节点被误摘
- 美国→新加坡不经过中国内地，一般不触发跨境带宽包/合规；如报错按控制台提示处理

## 执行顺序（全部在 us2sg_ttft/ 目录）

```bash
python3 provision.py                      # 1. US 弹性 ECS（复用原脚本）
python3 provision_ga.py                   # 2. GA 链路，记下打印的加速 IP
python3 run_remote.py upload              # 3. 上传 bench 脚本
# 4. 同日直连对照组（推荐，消除跨天网络差异）
python3 run_remote.py launch --tag us2sg_direct
python3 run_remote.py poll --tag us2sg_direct
python3 run_remote.py fetch --tag us2sg_direct
# 5. GA 组
python3 run_remote.py launch --ga-ip <GA_EIP>
python3 run_remote.py poll --ga-ip <GA_EIP>
python3 run_remote.py fetch --ga-ip <GA_EIP>
# 6. 分析
python3 analyze.py --region us2sg_direct
python3 analyze.py --region us2sg_ga
# 7. 释放（GA 按小时计费，测完立刻删）
python3 teardown_ga.py
python3 teardown.py
```

结果目录：`results/us2sg_ga/`（GA 组）、`results/us2sg_direct/`（同日直连组）；
历史基线 `results/us-east-1/`（直连 P50 7.51s）、`results/ap-southeast-1/`（SG 同地域 P50 760ms）。

## 成本

按量付费 GA = 实例费（按小时）+ CU 费 + 流量费（CDT 结算）。本测试约 2~3 小时、
流量 ~200MB，成本预计在个位数美元量级（估算值，以实际账单为准）。

## 实测结果（2026-11-25，5 组对照，各 100/100 成功）

| 组 | TTFT P50 | TTFT P90 | TTFT P99 | stddev | 上传吞吐 | RTT 采样 | 服务端残差 |
|---|---|---|---|---|---|---|---|
| ① 公共域名直连（同日） | 6204ms | 7487ms | 9513ms | 842ms | 1.54Mbps | 227ms | ≈0 |
| ② 公共域名 + GA | 6523ms | 7880ms | 9897ms | 785ms | 1.48Mbps | 2.2ms（→边缘） | ≈0 |
| ③ workspace 域名直连 | **2688ms** | 3748ms | 4013ms | 544ms | 3.34Mbps | 229ms | ≈0 |
| ④ workspace + GA | 2770ms | **3006ms** | 3828ms | **244ms** | 3.53Mbps | 2.2ms（→边缘） | ≈0 |
| ⑤ workspace + Anycast GA | 2770ms | 3011ms | 3746ms | 295ms | 3.51Mbps | 2.3ms（→任播边缘） | ≈0 |
| （同地域 SG→SG 基线） | 760ms | 1155ms | 2220ms | 469ms | ~10.3Mbps | 4.6ms | ≈0 |

workspace 域名：`https://llm-<workspace-id-sg-1>.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1`；
GA 终端节点组以 `--backend` 参数切换后端域名；⑤为下午时段（①~④上午峰时）。

**结论（5 组矩阵裁决）**：
1. **端点域名是主导变量**：workspace 专属域名绕开公共入口的 ~1.5Mbps 单连接吞吐帽
   （→3.34Mbps，2.2×），TTFT P50 6204→2688ms（−57%），零成本（仅换 base_url）
2. **GA 对 P50 无改善**（两种域名下均 +3~5%）：骨干网峰值吞吐不超过公网快档（3.53 vs 3.34Mbps），
   “GA 预期 1.5~2.5s”估算作废；就近接入生效（client→边缘 2.2ms）但救不了跨洋段
3. **GA 的真实收益在尾延迟/稳定性，仅在 workspace 域名路径显现**：
   P90 3748→3006ms（−20%）、stddev 544→244ms（−55%）、吞吐分布双峰→单峰紧分布——
   GA 消除的是公网跨洋段的吞吐慢档；公共域名下无此收益（入口 pacing 帽太低，波动被掩盖）
4. 售前口径：必须留 SG 的美国客户 = 换 workspace 域名（必做）→ 可选加 GA 收尾延迟；
   GA 不得写 TTFT P50 承诺，P90/稳定性可引用本实测（注明单时段样本）；
   根治同地域仍是 dashscope-us
5. **Anycast EIP 与 UserDefine 持平**（⑤ vs ④ P50 完全一致，其余在噪声内）：两种模式下
   美国客户端都从本地 POP 进入（2.1 vs 2.0ms），第一跳非瓶颈，跨洋段/入口完全相同；
   Anycast 价值在运维侧（全球 2 个固定 IP、免逐地域配置、多地域客户端自动就近）

## Anycast EIP 接入实测附录（⑤组）

- 创建：`aliyun ga CreateAccelerator --InstanceChargeType POSTPAY --BandwidthBillingType CDT
  --Bandwidth 200 --IpSetConfig.AccessMode Anycast --force`（嵌套参数 IpSetConfig.AccessMode
  需 `--force` 透传，JSON 形式会被拒："Flat format is required"）
- 任播 IP 获取：`ListIpSets` 返回 18 个 POP 自动创建的 ipset（us-east-1-pop、cn-hongkong-pop
  等），全部共享同一对任播 IP（<GA_ANYCAST_IP_1> / <GA_ANYCAST_IP_2>）——即“全球 2 个固定 IP”形态
- 灰度状态：本次按量实例可直接创建，未遇灰度拦截（官方文档称灰度中，以下单实测为准）
- 监听/终端节点组配置与 UserDefine 完全相同（TCP 443 + Domain 后端）
- 删除：epg → 监听 → 实例逐级异步删除（监听删除需等 epg 完全消失，否则报
  Exist.EndpointGroup），18 个 POP ipset 随实例自动回收
