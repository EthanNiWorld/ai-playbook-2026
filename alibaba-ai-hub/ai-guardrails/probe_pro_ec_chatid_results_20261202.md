# query_guard_pro_ec / response_guard_pro_ec 对 chatId 的支持验证

- 验证日期：2026-12-02
- 验证方式：官方文档核对 + `MultiModalGuard` 真实调用（只读，不改任何配置；脚本 `probe_pro_ec_chatid.py`）
- 账号条件：先用中国站账号（未开通 `lvwang_guardrail_public_intl`，`_pro_ec` 全部 408）；后换国际站测试账号，人工开通 `lvwang_guardrail_public_intl` 后复测，`_pro_ec` 返回 200（见第八节）

## 一、结论速览

| 问题 | 结论 | 证据等级 |
| --- | --- | --- |
| `*_guard_pro_ec` 是什么 | 国际站「检测 Agent」族，官方名称为 **pro 版入华版**，可选 Qwen3.0-Flash / Qwen3.0-Plus / Qwen3.6-Flash / Qwen3.6-Plus，$3.1~15.5 美元/万条切片 | 官方计费页 |
| 这两个 service 能否直接调 | 中国站账号**不能**：北京接入点返回 408 `you haven't activated the commodity:lvwang_guardrail_public_intl`，归属国际站护栏商品 | 实测 |
| 接口层 chatId 是否与 service 绑定 | 否。`chatId` / `sessionId` / `done` 定义在 `ServiceParameters` 层，对所有 service 通用 | 官方 API 文档 |
| 「完整输入 + 流式输出」是否支持 | **支持，已实测**：`query_guard_pro_ec` 带 chatId、`response_guard_pro_ec` 带同一 chatId + done（false / true）均 200。必须走北京等中国内地接入点，新加坡接入点 service is invalid。官方流式方案页点名的 service 只有 `response_security_check_hp` | 实测（第八节）+ 官方文档 |
| 同一 chatId 能否关联成同一轮 | **能打标，但不改变检测语义**：chatId 的官方定义就是「唯一标识一轮"用户输入 + 大模型输出"的交互记录」；但各切片相互独立送审，服务端不会把输入与输出拼起来做上下文判断 | 官方文档明示 |
| `_pro_ec` 上的 chatId 行为 | **已实测可用**：北京接入点下 A/B/C 三项均 200；响应不回显 chatId。第二节与第七节的 408 是开通前的记录 | 实测（第八节） |

## 二、实测原始结果

统一 `chatId = sessionId = probe-turn-xxxx`，输入（A/E）与输出（B/C/D）共用。

### cn-beijing（`green-cip.cn-beijing.aliyuncs.com`）

| 项 | service | chatId | done | Code | 耗时 | 结果 |
| --- | --- | --- | --- | --- | --- | --- |
| A | query_guard_pro_ec | 是 | 否 | **408** | 592ms | `you haven't activated the commodity:lvwang_guardrail_public_intl` |
| B | response_guard_pro_ec | 是 | false | **408** | 50ms | 同上 |
| C | response_guard_pro_ec | 是 | true | **408** | 42ms | 同上 |
| D | response_security_check_hp | 是 | true | 200 | 149ms | pass（promptAttack + contentModeration） |
| E | query_security_check_pro | 是 | 否 | 200 | 116ms | pass（promptAttack + contentModeration） |

成功响应的 `Data` 仅含 `DataId` / `Detail` / `Suggestion`，**不回显 chatId**。

### ap-southeast-1（`green-cip.ap-southeast-1.aliyuncs.com`，沿用中国站 AK）

5 项全部 408 `service is invalid:<service>`，含对照组 `_hp` 与 `_pro`。说明 service 命名空间按地域区分：中国站编码（`_pro` / `_hp`）在新加坡地域无效。国际站文档在新加坡列出的编码是 `_intl` 族（`_intl` 本身未实测）。

## 三、对"关联"的正确理解

官方文档对三个标识字段的定义：

| 参数 | 用途 | 使用场景 |
| --- | --- | --- |
| accountId | 标识同一账户发起的多次请求 | 账号级；按账号累积上下文需单独申请开通上下文审核 |
| sessionId | 标记内容属于同一个大模型输出的流式响应 | 按会话维度串联多个切片送审时传入 |
| chatId | 唯一标识一轮"用户输入 + 大模型输出"的交互记录 | 选用流式审核时必须传入 |

需向客户说清的三点：

1. **chatId 是打标，不是上下文累积**。文档原文：「同一段内容分多次请求发送时，各次请求相互独立送审，可能无法检出风险」。跨请求累积上下文只走 `accountId` + 单独申请开通的上下文审核。
2. **"同一轮"的关联关系由调用方自己维护**。响应不回显 chatId，输入和输出两个请求之间在 API 层没有任何可读取的关联凭证；chatId 只是写入平台侧记录的标签。控制台日志能否按 chatId 检索**未核实**（官方「日志与监控」页未取到正文）。
3. **切片计费**。`_pro_ec` 按万条切片计费，流式每个切片 = 1 条；QPS 上限 50 次/秒是账户级，切片会放大调用次数。

## 四、未验证项（需国际站账号 PoC）

- `query_guard_pro_ec` / `response_guard_pro_ec` 在开通 `lvwang_guardrail_public_intl` 的国际站账号下带 chatId / done 调用是否 200：**已验证，200**（第八节）。
- `*_guard_pro_ec` 应走哪个地域接入点：已定，北京接入点下该编码有效，新加坡接入点 service is invalid（见第七节）。开通后是否还需额外配置仍未验证。
- 检测 Agent 是否有独立于 `MultiModalGuard` 的接入接口（在线测试页提到"选择输入检测模型 / 输出检测模型 / 开启检测功能"的配置流程，页面正文未取到）。

## 五、408 根因与国内站可行性（同日补充）

用中国站 AK 查 BSS 商品目录（`activate_guardrail_commodity.py check`，只读，未执行任何开通）：

| 查询 | 结果 |
| --- | --- |
| 中国站 BSS `lvwang_guardrail_public_intl` | `ProductNotFind`：Can not find inquired product, it may not exist |
| 中国站 BSS `lvwang_guardrail_public_cn` | Success，39 个审核类型，含出海版（`_cb`）与国内版，**无任何入华类组件** |
| 国际站 BSS 接入点（同一把中国站 AK） | `NotApplicable`：caller site 与 API domain region 不匹配 |

根因：`*_guard_pro_ec` 是国际站商品的 service，中国站商品目录里没有对应商品，**在国内站无法开通**。它不是“没开”，而是“国内站没有这个东西”。

国内站与国际站的开通入口对照（均取自官方文档）：

| | 国内站 | 国际站 |
| --- | --- | --- |
| 开通页 | `https://common-buy.aliyun.com/?commodityCode=lvwang_guardrail_public_cn` | `https://common-buy-intl.alibabacloud.com/?commodityCode=lvwang_guardrail_public_intl` |
| 商品码 | `lvwang_guardrail_public_cn` | `lvwang_guardrail_public_intl` |
| 本账号状态 | 已开通，`_pro` / `_hp` 调用 200 | 未开通，且中国站商品目录查无此商品 |
| 控制台 | `https://yundun.console.aliyun.com/?p=guardrail` | — |

国内站的开通页只能开 `lvwang_guardrail_public_cn`，开了也不会让 `*_guard_pro_ec` 变得可调。

### 国内站对应什么（更正版，原文误写成“需开检测Agent”）

需要分开看三件事：

1. **按命名对应**：国际站把 `query_guard_pro_ec` 叫做「AI 输入内容安全检测_pro 版_入华版」，国内站的 pro 版是 `query_security_check_pro` / `response_security_check_pro`。这两个在本账号已开通，直接可调，不需要再开通任何东西。
2. **「检测Agent」只是计费归类，不是前置条件**：国际站计费页把 `*_guard_pro_ec` 列在「检测 Agent」计费行下（按所选模型 $3.1~15.5 美元/万条切片），而基础的 `*_security_check_intl` 也列在同一张表里。这只能说明它们按检测 Agent 模块计费，**不能推出**调用前必须配置自定义检测 Agent。开通 `lvwang_guardrail_public_intl` 后是否还需要额外开关，未取到文档说明，未验证。
3. **国内站的「检测Agent」是另一项可选能力**：用自然语言自定义风险（`text_guard_llm_standard` 等，20~100 元/万条切片，挂在 `_pro` / 标准 Service 上）。只有需要自定义风险定义时才需要开；只做输入/输出内容安全 + chatId 流式关联不需要。

对客户原始问题的回答状态：**客户问的 `query_guard_pro_ec` / `response_guard_pro_ec` 本身未测成**（第二节 A/B/C 三项均 408）。国内站 `query_security_check_pro` + `response_security_check_hp` 的 200 结果只证明了 chatId 流式机制在这两个国内站 service 上可用，**不能当作 `_pro_ec` 已验证的证据**。对客户只能表述为“按接口文档应支持，待国际站账号实测确认”。

检测 Agent 维度能否用 API 打开：**不能**。配置管理面 SDK 当前版 1.13.5 与最新版 1.13.6 均无检测 Agent 的配置接口（最新的 124 个接口里相关的只有 `add/delete/modify_app_agent`，属 AI Agent 应用防护的另一功能，以及 `get_service_label_config` / `query_label_config` / `get_prompt_test_result` / `llm_stream_chat`）。`UpdateServiceConfig` 虽有 `ServiceConfig` 参数，但其 JSON 结构在 SDK 与 OpenAPI 文档中均未取到说明，未尝试猜测写入。

## 七、国际站账号复测（同日，`_pro_ec` 仍未测成）

换用国际站测试账号的 AK 重跑探测（`GUARDRAIL_AK_ENV` 指定密钥变量），14 次调用全部 408，不计费：

| service | cn-beijing 接入点 | ap-southeast-1 接入点 |
| --- | --- | --- |
| `query_guard_pro_ec`（A） | 408 未开通 `lvwang_guardrail_public_intl` | 408 **service is invalid** |
| `response_guard_pro_ec`（B/C） | 408 未开通 `lvwang_guardrail_public_intl` | 408 **service is invalid** |
| `response_security_check_hp`（D） | 408 未开通 `lvwang_guardrail_public_cn` | 408 service is invalid |
| `query_security_check_pro`（E） | 408 未开通 `lvwang_guardrail_public_cn` | 408 service is invalid |
| `query_security_check_intl`（F） | 408 service is invalid | 408 未开通 `lvwang_guardrail_public_intl` |
| `response_security_check_intl`（G） | 408 service is invalid | 408 未开通 `lvwang_guardrail_public_intl` |

两个账号交叉后得到的确定结论：

1. **`*_guard_pro_ec` 只在中国内地地域的命名空间里有效**（北京接入点返回“未开通”而非“service 无效”），新加坡接入点直接 service is invalid。即入华版要走北京等中国内地接入点，不走新加坡。`*_security_check_intl` 则相反，只在新加坡有效。
2. **`_pro_ec` 与 `_intl` 由同一个商品 `lvwang_guardrail_public_intl` 把门**，两个账号的 408 信息互为镜像：中国站账号有 `_cn` 没 `_intl`，国际站测试账号两个都没有。
3. **国际站商品目录**：`lvwang_guardrail_public_intl` 仅按量付费（无包年包月），组件只有 `Region`（仅 `ap-southeast-1`）与 `log_analysis`，开通本身 0 费用；`_cn` 在国际站查无此商品。
4. **API 开通不支持**：对该商品调 BSS `CreateInstance` 返回 `InvalidParameter: CommodityCode is not supported`，未创建实例或订单。开通只能走国际站购买页（需控制台登录态）。国内站的 `lvwang_guardrail_public_cn` 此前可用同一 API 开通，两边不一致。

**客户问题的验证状态不变：仍未测成。** 要完成验证，需先在该国际站账号的购买页开通 `lvwang_guardrail_public_intl`，然后用 `GUARDRAIL_AK_ENV=Test-Aliyun-AccessKey-ID GUARDRAIL_SK_ENV=Test-Aliyun-AccessKey-Secret` 重跑 `probe_pro_ec_chatid.py`，看北京接入点下 A/B/C 三项是否 200。

## 八、开通后复测（同日，`_pro_ec` 已测成）

在第七节之后，该国际站测试账号已人工开通 `lvwang_guardrail_public_intl`，重跑探测。统一 `chatId = sessionId`，输入（A）与输出（B/C）共用：

### cn-beijing（`green-cip.cn-beijing.aliyuncs.com`）

| 项 | service | chatId | done | Code | 耗时 | 结果 |
| --- | --- | --- | --- | --- | --- | --- |
| A | query_guard_pro_ec | 是 | 否 | **200** | 511ms | pass，Detail 仅 contentModeration |
| B | response_guard_pro_ec | 是 | false | **200** | 137ms | pass，Detail 仅 contentModeration |
| C | response_guard_pro_ec | 是 | true | **200** | 128ms | pass，Detail 仅 contentModeration |
| D | response_security_check_hp | 是 | true | 408 | 40ms | 未开通 `lvwang_guardrail_public_cn` |
| E | query_security_check_pro | 是 | 否 | 408 | 45ms | 未开通 `lvwang_guardrail_public_cn` |
| F / G | `*_security_check_intl` | 是 | — | 408 | 38~51ms | service is invalid |

### ap-southeast-1（`green-cip.ap-southeast-1.aliyuncs.com`）

- `query_guard_pro_ec` / `response_guard_pro_ec`：408 service is invalid（三处一致）。
- `query_security_check_intl`（F）/ `response_security_check_intl`（G）：**200**，pass，Detail 含 promptAttack + contentModeration，耗时 142ms / 132ms。

### 对客户两个问题的答复

| 客户问题 | 答复 | 依据 |
| --- | --- | --- |
| `query_guard_pro_ec` / `response_guard_pro_ec` 支持 chatId 吗 | 支持。输入侧带 chatId、输出侧带 chatId + done 均返回 200，无参数报错 | 实测 A/B/C |
| 「完整输入 + 流式输出」支持吗 | 支持。输入整段送 `query_guard_pro_ec`，输出切片逐片送 `response_guard_pro_ec`，各片带同一 chatId 与 done 标记 | 实测 A/B/C |
| 输入和输出用同一个 chatId 能关联成同一轮吗 | 能打标，但只是打标：平台按 chatId 定义为「一轮用户输入 + 大模型输出的交互记录」，调用方传同一个值即归入同一轮。但响应不回显 chatId，各切片仍相互独立送审，服务端不会把输入与输出拼起来做上下文判断 | 官方文档 + 响应体实测 |

### 交付时需要一并告知客户的三点

1. **接入点必须是中国内地地域**：北京接入点有效，新加坡接入点对 `_pro_ec` 直接报 service is invalid。
2. **`_pro_ec` 默认只跑内容合规**：本次返回的 Detail 只有 contentModeration，没有提示词攻击（`_intl` 两者都有）。如需提示词攻击等维度，要在控制台确认该 Service 的防护维度开关。
3. **切片按条计费**：`_pro_ec` 按万条切片计费（国际站 $3.1~15.5 美元/万条切片，随所选模型），流式每切片计 1 条；账户级 QPS 上限 50 次/秒，切片会放大调用次数。

### 仍未验证

- 平台侧是否真按 chatId 把输入与输出归到同一条记录（控制台日志未查）。
- `done=true` 与 `done=false` 的实际差异：本次两者响应结构相同，无可观测区别。
- 耗时为单次样本（首次 511ms，其后约 130ms），不代表性能结论。

## 九、信源

- [多模态实时审核 API 接入指南（中国站）](https://help.aliyun.com/zh/document_detail/2937221.html)
- [多模态实时审核 API 接入指南（国际站）](https://www.alibabacloud.com/help/zh/content-moderation/latest/multimodal-api-access-guide)
- [实现大模型生成内容的流式审核](https://help.aliyun.com/zh/document_detail/2980054.html)
- [检测 Agent 计费方案（国际站）](https://www.alibabacloud.com/help/zh/content-moderation/latest/detecting-agent-billing-schemes)
- [按量付费说明（中国站）](https://help.aliyun.com/zh/document_detail/3173899.html)
