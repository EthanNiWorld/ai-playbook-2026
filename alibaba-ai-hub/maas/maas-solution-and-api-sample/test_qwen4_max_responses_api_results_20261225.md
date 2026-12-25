# qwen4-max Responses API 支持情况实测（2026-12-25）

## 结论

**`qwen4-max` 支持 OpenAI 兼容的 Responses API。** 用新加坡测试密钥（`DASHSCOPE_API_KEY_INTL_SG_TEST`）实测，workspace 专属端点与国际站公共域名 `dashscope-intl` 均可通过 `POST {base_url}/responses` 调通。

- 官方文档（创建响应）：https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-responses
- 探测脚本：[test_qwen4_max_responses_api.py](test_qwen4_max_responses_api.py)，可带编号只跑部分用例（如 `python3 test_qwen4_max_responses_api.py 4 5`）
- 官方文档的支持模型列表包含 `qwen4-max`、`qwen4-35b-a3b`、`qwen3.8-max`、`qwen3.8-flash`、`qwen3.8-27b`、`qwen3.7-max` 等

## 实测矩阵（新加坡 workspace 专属端点，密钥与端点均从 `.env` 读取）

| 编号 | 用例 | 结果 | 观察 |
| --- | --- | --- | --- |
| 0 | 对照：Chat Completions 同端点同模型 | ✅ | 1.8~2.0 s |
| 1 | 基础非流式，`reasoning.effort=none`，`store=false` | ✅ | 1.3~2.4 s，`status=completed`，输出项 `['message']` |
| 2 | 思考模式 `reasoning.effort=low` | ✅ | 3.9~5.4 s，输出项 `['reasoning', 'message']`，`reasoning_tokens` 89~153 |
| 3 | 流式 `stream=true` | ✅ | 1.8 s，9 种事件，增量拼接与最终文本一致 |
| 4 | 多轮：`store` 默认 + `previous_response_id` | ✅ | 第二轮准确答出第一轮记住的暗号；`GET /responses/{id}` 返回 200 |
| 4b | 引用 `store=false` 的响应 | ❌ 预期报错 | HTTP 400 `InvalidParameter`，`Not found previous_response_id` |
| 5 | 自定义 function 工具两步调用（`store=false`） | ✅ | 返回 `function_call`，回填 `function_call_output` 后正常作答 |
| 6 | 结构化输出 `text.format`（json_schema，`strict=true`） | ✅ | 输出可解析为 JSON |
| 7 | 图片输入 `input_image` | ✅ | 描述正确；一张图计入 2568 个输入 token |
| 8 | 内置工具 `web_search` | ✅ | 13.6 s，输出项 `['reasoning', 'web_search_call', 'message']`，输入 3660 token |
| 8 | 内置工具 `code_interpreter` | ✅ | 14.1 s，输出项 `['reasoning', 'code_interpreter_call', 'reasoning', 'message']` |
| 9 | `background=true` 异步 + 轮询 | ✅ | 创建后 `queued`，约 3 s 后 `completed` |
| 10 | 文档未列明的 OpenAI 参数 | ✅ 未报错 | 见下方「参数被静默忽略」 |
| 对照 | 国际站公共端点 `dashscope-intl` 基础调用 | ✅ | 2.1~2.5 s，同一把 `sk-ws-` 密钥可用 |

合计约 17 次调用，输入约 8.2K、输出约 1.1K token。

## 注意事项

### 端点与路径

- 请求地址为 `{base_url}/responses`，即 `…/compatible-mode/v1/responses`
- 官方文档写明旧路径 `/api/v2/apps/protocols/compatible-mode/v1/responses` 已停止维护，应迁移到新路径
- 官方建议新加坡地域使用业务空间专属域名，公共域名 `dashscope-intl.aliyuncs.com` 仍可用

### 服务端过载（429）

- 一轮测试中 Responses 接口连续 10 次返回 `429 Throttling.ServiceOverloaded`（"An error occurred in model serving, error message is: [Too many requests.]"），同一端点的 Chat Completions 仍正常，重跑后恢复
- 客户端必须对 429 做带随机抖动的退避重试（脚本已内置，最多 6 次）
- `background=true` 的任务可能以 `failed` 状态结束，错误信息就是这条过载信息；轮询时要检查终态，不能只看是否创建成功

### 参数被静默忽略

- 官方文档写明：请求只处理文档列出的参数，未提及的 OpenAI 参数都会被忽略
- 实测一次传入 `truncation`、`include=["reasoning.encrypted_content"]`、`metadata`、`service_tier`、`prompt_cache_key`，返回 200 且无报错
- 配置不生效不会有错误提示，须以官方文档列出的参数为准；`include` 的加密推理内容是否真的返回未验证
- 用 OpenAI SDK 时，响应中部分字段恒为 null（服务端不支持），以文档列出的字段为准

### 存储与多轮

- `store` 默认为 `true`，响应保存在服务端；有数据合规要求时显式传 `store=false`。百炼文档提到 Responses API 的持久化会话历史不支持零数据留存（ZDR）
- `store=false` 后不能再用 `previous_response_id`，需要把历史输出项手工放进 `input`（function 工具回填即此写法）
- `previous_response_id` 有效期 7 天；不能与 `conversation` 同时使用；上一轮的 `instructions` 不会自动沿用，需要时每轮重新传入
- 官方建议多轮请求之间保留约 300 ms，避免高峰期上下文存储未完成导致调用失败

### Token 与计费

- `qwen4-max` 的 `max_output_tokens` 包含思考内容：思考模式下思考与回复合计上限 262144，非思考模式下回复上限 131072；预算过小会因思考占满而截断
- 思考 token 计入输出计费
- 内置工具会显著增加耗时与输入 token：`web_search` 一次使输入达到 3660 token（搜索结果按输入计费）
- Responses API 的最大输入上下文约为模型窗口的 80%，超出部分自动截断，不报错
- `usage` 字段名与 Chat Completions 不同：`input_tokens` / `output_tokens` / `output_tokens_details.reasoning_tokens` / `input_tokens_details.cached_tokens` / `cache_write_tokens`

### 思考与流式

- 优先使用 `reasoning.effort` 控制思考，官方文档写明 `enable_thinking` 后续将不再支持
- `background`、`enable_thinking` 等非 OpenAI 标准参数，用 Python SDK 时需放在 `extra_body` 中
- 流式事件（按首次出现顺序）：`response.created`、`response.in_progress`、`response.output_item.added`、`response.content_part.added`、`response.output_text.delta`、`response.output_text.done`、`response.content_part.done`、`response.output_item.done`、`response.completed`
- 本次非思考流式输出未收到 `data: [DONE]`，以 `response.completed` 结束；依赖 `[DONE]` 判断结束的客户端需改为监听终止事件
- 文档列出但本次未触发的流式事件：`response.reasoning_text.delta` / `.done`、`response.web_search_call.in_progress` / `searching` / `completed`、`response.code_interpreter_call.in_progress` / `interpreting` / `completed`、`response.incomplete`
- `web_extractor` 没有专门的事件类型，通过 `response.output_item.added` / `.done` 且 `item.type=web_extractor_call` 识别

## 未覆盖

- `conversation`（Conversations API）、`x-dashscope-session-cache` 会话缓存、`prompt_cache_breakpoint` 显式缓存
- `custom` 工具、MCP 工具、`web_extractor`、文搜图 / 图搜图、知识库搜索
- 流式下的思考事件与内置工具事件、`max_output_tokens` 截断时的 `response.incomplete`
- 思考模式下 `include` 加密推理内容、多轮间推理内容的回传
- 北京、美国等其他地域端点
