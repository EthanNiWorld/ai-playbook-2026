# HappyWan 跨境提交耗时测试方案

> 目标：量化「美国客户端 → 北京节点 / 美国节点」的提交耗时差异，定位客户
> 「提交超过 60 秒未收到响应即 cancel」的根因，并给出可落地的方案建议。

## 1. 关键事实（官方文档 + 实测确认）

### 1.1 素材输入只有两种通道，且视频无 Base64

| 素材类型 | 允许形式 | 上限 |
|---|---|---|
| 图片 `first_frame` / `last_frame` / `reference_image` | 公网 URL、OSS 临时 URL、**Base64 data URI** | 单文件 ≤30MB；文档明确「大文件不要使用 Base64 编码」 |
| 视频 `reference_video` | **仅**公网 URL / OSS 临时 URL | 单文件 ≤200MB，单个 2–45s，总时长 ≤45s |
| 音频 `reference_audio` | URL、**Base64 data URI** | 单文件 ≤15MB，总时长 ≤45s |

**推论**：45 秒视频不可能内联进 request body。客户端→API 的 body 里最多只有
prompt + URL（<1KB）；大体积数据只可能通过 Base64 内联的**图片/音频**进入 body。

### 1.2 端点配对（实测，2026-12-12）

| 凭证 | 可用端点 | 说明 |
|---|---|---|
| 北京 Key（`happywan-prime`） | 公共域名 `dashscope.aliyuncs.com` | workspace 专属域名 `GET /tasks` 返回 200，但 `POST video-synthesis` 返回 **403 Endpoint.AccessDenied** |
| 美国 Key（`happywan-prime-us`） | workspace 专属域名、公共域名 `dashscope-us.aliyuncs.com` | 两条均可用 |

**口径不对称**：北京侧只能用公共域名，美国侧可用 workspace 域名。而记忆中的跨洋
实测显示两类入口的 per-connection 吞吐不同（公共 ~1.5Mbps、workspace ~3.3Mbps），
因此**主对比必须同口径（公共 vs 公共）**，workspace 组只作附加对照。

## 2. 四段计时口径

| 段 | 定义 | 采集方式 |
|---|---|---|
| **T1 客户端上传** | body 发完 − header 发完 | 自建 socket 分块发送，记录时间戳 |
| **T2 服务端收到请求** | 响应首字节 − body 发完 | 含服务端受理；URL 方式下若同步回源拉素材会计入此段 |
| **T3 服务端返回请求** | 响应体读完 − 首字节 | 响应体约 200B，通常可忽略 |
| **T4 服务端返回结果** | T4a 排队（`scheduled_time − submit_time`）+ T4b 执行（`end_time − scheduled_time`）+ T4c 客户端下载 `video_url` | 轮询任务 + 下载计时 |
| **T0**（URL 方式特有） | 客户端把素材传到 OSS 的耗时 | 跨洋下载 / 同地域上传分别计时 |

## 3. 测试矩阵

### 3.1 阶段 A：提交阶段零成本矩阵（不计费）

用「合法 Key + 合法端点 + 不存在的 model 名」构造请求：服务端必须收完整个 body
才返回 `Model not exist.`（已验证 `body_sent_before_response: true`），因此可在
**不创建任务、不计费**的前提下反复采样 T1/T2/T3。

- 端点：`cn-public` / `us-public` / `us-ws`
- body 梯度：0（仅 prompt）/ 1MB / 5MB / 15MB / 30MB（不可压缩随机字节 base64，模拟真实图片）
- 采样数：0→20、1MB→10、5MB→5、15MB→3、30MB→2（跨洋组按实测耗时下调）

### 3.2 阶段 B：素材链路 T0

美国 ECS 从北京 OSS 下载素材（跨洋下行）→ 上传到美国 OSS（同地域上行），
分别计时；产出预签名 URL 供阶段 C 使用。

### 3.3 阶段 C：真实任务四段计时（计费）

| case | 端点 | 场景 | 素材送法 | 规格 |
|---|---|---|---|---|
| t2v_cn / t2v_us | 北京 / 美国 | 文生视频 | 无 | 480P / 8s |
| i2v_cn_b64 / i2v_us_b64 | 北京 / 美国 | 图生视频 | **Base64 内联** | 480P / 8s |
| i2v_cn_urlcn / i2v_us_urlus | 北京 / 美国 | 图生视频 | URL（素材与推理同地域） | 480P / 8s |
| i2v_us_urlcn | 美国 | 图生视频 | URL（**素材在北京，跨地域**） | 480P / 8s |
| edit_cn_urlcn / edit_us_urlus | 北京 / 美国 | 视频编辑 | URL（同地域） | 720P / 8s |
| edit_us_urlcn | 美国 | 视频编辑 | URL（**素材在北京，跨地域**） | 720P / 8s |
| edit45_cn_urlcn / edit45_us_urlus | 北京 / 美国 | 视频编辑 | URL（同地域） | 720P / **45s** |

三处交叉设计用来回答三个独立问题：

1. **送法差异**：同一端点下 Base64 内联 vs URL，body 差 3 个数量级，提交耗时差多少；
2. **端点差异**：同一送法下，北京 vs 美国节点，提交耗时差多少；
3. **素材地域差异**：素材与推理节点同地域 vs 跨地域，服务端回源拉取落在 T2 还是 T4。

### 3.4 成本

按美国节点 720P 列表价（视频输入 0.612506 元/秒 + 视频生成 1.020844 元/秒）估算：
8s 编辑 ≈ 13 元/次，45s 编辑 ≈ 73.5 元/次。阶段 C 合计约 220 元；阶段 A/B 不计费；
ECS 按量实例成本可忽略。

## 4. 执行方式

- 客户端固定为 us-east-1 临时 ECS（ecs.e-c1m1.large，100Mbps 出网，Alibaba Cloud Linux 3 / Python 3.6.8）
- 远程执行走云助手（RunCommand），免 SSH、不改安全组
- 脚本：`http_timing.py`（分阶段计时）、`bench_submit.py`（阶段 A）、
  `bench_oss.py`（阶段 B）、`bench_task.py`（阶段 C）、`analyze.py`（汇总）
- 凭证通过环境变量注入，不落盘、不回显；公网 IP 与 workspace ID 在所有产出中掩码

## 5. 方案建议方向（待实测数据填充）

1. **图片改走 URL 而非 Base64 内联** —— 预期把 T1 从分钟级降到毫秒级，零成本；
2. **美国请求路由到美国节点** —— 预期把 T1 从跨洋降到同地域；
3. **素材与推理节点同地域** —— 消除服务端跨地域回源；
4. **提交超时与任务超时分离** —— 异步任务应只对 submit 阶段设短超时，任务轮询单独放宽；
5. **GA 的收益边界** —— 已有跨洋实测显示 GA 不改善 P50、只改善尾延迟，需按实测口径说明。
