# MultiModalGuard 单次文本长度上限实测（国际站账号）

- 验证日期：2026-12-08
- 验证方式：`MultiModalGuard` 真实调用（只读；脚本 `probe_content_limit.py`，原始结果 `probe_content_limit_raw_20261208.json`）
- 结论：**单次上限就是 2000 字符，第 2001 个字符起被拒绝**。4 个国际站可用 service 表现一致，中文和英文都按 1 字符计。

## 一、结论

| 问题 | 答复 |
| --- | --- |
| 单次上限是否为 2000 字符 | 是。2000 字符返回 Code=200，2001 字符起返回 Code=400 |
| 超长时返回什么 | 响应体 `Code=400`，`Message=content is too long(>2,000)`。**HTTP 状态码仍是 200** |
| 中文和英文计数是否相同 | 相同。中英文都是 2000 通过、2001 被拒 |
| 各 service 是否一致 | 测到的 4 个一致，见下表 |
| 2000 是否为检测模型的最大输入 | 实测无法判断。只能确认这是接口层的校验 |

## 二、实测记录

账号为国际站账号。每个长度只调用 1 次，内容为重复的无风险中英文句子。

| 地域 | Service | 2000 字符 | 2001 字符 | 2100 / 4000 / 10000 字符 |
| --- | --- | --- | --- | --- |
| 新加坡 | `query_security_check_intl` | Code=200，pass | Code=400 | Code=400 |
| 新加坡 | `response_security_check_intl` | Code=200，pass | Code=400 | Code=400 |
| 北京 | `query_guard_pro_ec` | Code=200，pass | Code=400 | Code=400 |
| 北京 | `response_guard_pro_ec` | Code=200，pass | Code=400 | Code=400 |

超长请求的 `Message` 均为 `content is too long(>2,000)`。

## 三、使用注意

- **不能只看 HTTP 状态码**：被拒绝的请求 HTTP 状态码是 200，业务码 `Code` 才是 400。只按 HTTP 状态判断成败的网关会把拒绝当成检测通过，`Suggestion` 为空时应按异常处理。
- **国际站账号调不了国内站 service**：同一账号在北京接入点调用 `response_security_check_hp`，返回 `Code=408`，提示未开通 `lvwang_guardrail_public_cn`。
- **超长文本需业务侧切片**：按字符切片后分多次调用。各切片默认独立送检，拆分可能漏检跨切片的风险。

## 四、未验证

- **超长请求是否计费**：未核对账单，可用 `GetCipStats` 在次日查询。
- **国内站账号的 service**：`query_security_check`、`_pro`、`_hp`、`_cb` 本次未测。
- **特殊字符的计数方式**：只测了中英文、中文标点和空格，未测 emoji 等特殊字符。
- **是否自动截断**：未测 2000 字符以内的检测是否对内容做了截断。
- **性能**：每个长度只有 1 个样本，耗时不能作为性能结论。

## 五、复现

```bash
cd alibaba-ai-hub/ai-guardrails
GUARDRAIL_AK_ENV=<国际站账号 AK 的 .env 变量名> GUARDRAIL_SK_ENV=<对应 Secret 变量名> \
GUARDRAIL_PROBE_TARGETS="ap-southeast-1:query_security_check_intl,ap-southeast-1:response_security_check_intl,cn-beijing:query_guard_pro_ec,cn-beijing:response_guard_pro_ec" \
  .venv/bin/python -u probe_content_limit.py
```

不加 `GUARDRAIL_PROBE_TARGETS` 时默认探测前 4 个 service。脚本对每个 service 先做 1 次短文本基线，基线不通则跳过该 service 的长度探测。

## 信源

- [多模态实时审核 API 接入指南（中国站）](https://help.aliyun.com/zh/document_detail/2937221.html)
- [多模态实时审核 API 接入指南（国际站）](https://www.alibabacloud.com/help/zh/content-moderation/latest/multimodal-api-access-guide)
