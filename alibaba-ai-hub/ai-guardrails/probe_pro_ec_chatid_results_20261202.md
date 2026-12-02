# query_guard_pro_ec / response_guard_pro_ec 对 chatId 的支持验证

- 验证日期：2026-12-02
- 验证方式：官方文档核对 + `MultiModalGuard` 真实调用（只读；脚本 `probe_pro_ec_chatid.py`）
- 结论：**支持**。两个 service 带 chatId / done 调用均返回 200

## 一、结论

| 问题 | 答复 |
| --- | --- |
| `query_guard_pro_ec` / `response_guard_pro_ec` 支持 chatId 吗 | 支持。输入侧带 chatId、输出侧带 chatId + done 均返回 200 |
| 「完整输入 + 流式输出」支持吗 | 支持。输入整段送 `query_guard_pro_ec`，输出切片逐片送 `response_guard_pro_ec`，各片带同一 chatId，末片带 `done=true` |
| 输入和输出用同一个 chatId 能关联成同一轮吗 | 能打标，但只是打标。chatId 的官方定义就是「一轮用户输入 + 大模型输出的交互记录」，传同一个值即归入同一轮；但各切片仍独立送审，服务端不会把输入与输出拼起来做上下文判断 |

## 二、接入前提（需提前开通）

1. **国际站账号，并开通 AI 安全护栏**（商品 `lvwang_guardrail_public_intl`）。开通免费、按量计费，入口：`https://common-buy-intl.alibabacloud.com/?commodityCode=lvwang_guardrail_public_intl`。该商品只能走购买页开通，不能用 API 下单。
2. **RAM 用户需授权** `AliyunYundunGreenWebFullAccess`。
3. **接入点用中国内地地域**（北京已验证）。新加坡接入点对这两个 service 报 `service is invalid`。
4. **国内站账号不能调**：这两个 service 归属国际站商品，国内站开通护栏后同样不可用。

未开通时调用报 `408 you haven't activated the commodity:lvwang_guardrail_public_intl`，开通后即恢复正常。

## 三、实测记录

开通后，用同一 `chatId` 串起输入与输出，北京接入点 `green-cip.cn-beijing.aliyuncs.com`：

| 项 | service | chatId | done | Code | 耗时 | 结果 |
| --- | --- | --- | --- | --- | --- | --- |
| A | query_guard_pro_ec | 是 | 否 | 200 | 511ms | pass |
| B | response_guard_pro_ec | 是 | false | 200 | 137ms | pass |
| C | response_guard_pro_ec | 是 | true | 200 | 128ms | pass |

## 四、使用注意

- **响应不回显 chatId**：返回的 `Data` 只有 `DataId` / `Detail` / `Suggestion`，轮次对应关系需在网关侧自行维护。
- **默认只跑内容合规**：本次返回的检测项只有 contentModeration，没有提示词攻击。如需其他维度，在控制台确认该 Service 的防护维度开关。
- **按切片计费**：$3.1~15.5 美元/万条切片（随所选模型），流式每切片计 1 条；账户级 QPS 上限 50 次/秒，切片会放大调用次数。

## 五、未验证

- 平台侧是否真按 chatId 把输入与输出归到同一条记录（控制台日志未查）。
- `done=true` 与 `done=false` 的实际差异：两者响应结构相同，无可观测区别。
- 耗时为单次样本，不代表性能结论。

## 六、复现

```bash
cd alibaba-ai-hub/ai-guardrails
GUARDRAIL_AK_ENV=<国际站账号 AK 的 .env 变量名> GUARDRAIL_SK_ENV=<对应 Secret 变量名> \
  .venv/bin/python -u probe_pro_ec_chatid.py
```

不指定密钥变量时默认用国内站 AK，A/B/C 三项会返回 408。

## 信源

- [多模态实时审核 API 接入指南（国际站）](https://www.alibabacloud.com/help/zh/content-moderation/latest/multimodal-api-access-guide)
- [多模态实时审核 API 接入指南（中国站）](https://help.aliyun.com/zh/document_detail/2937221.html)
- [实现大模型生成内容的流式审核](https://help.aliyun.com/zh/document_detail/2980054.html)
- [检测 Agent 计费方案（国际站）](https://www.alibabacloud.com/help/zh/content-moderation/latest/detecting-agent-billing-schemes)
