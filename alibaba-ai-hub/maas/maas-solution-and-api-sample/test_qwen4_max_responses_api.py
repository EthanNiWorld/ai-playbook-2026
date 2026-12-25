"""
探测 qwen4-max 对 OpenAI 兼容 Responses API 的支持情况。

覆盖：基础调用 / 思考模式 / 流式 / previous_response_id 多轮 / 自定义 function 工具 /
结构化输出 / 图片输入 / 内置工具(web_search、code_interpreter) / background 异步 /
未列明的 OpenAI 参数 / 公共域名对照，并以 Chat Completions 作为链路对照。

密钥与端点从仓库根 .env 读取（DASHSCOPE_API_KEY_INTL_SG_TEST / _URL），不硬编码、不打印。
运行: python3 test_qwen4_max_responses_api.py
官方文档: https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-responses
"""
import json
import random
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[3] / ".env")

import os  # noqa: E402

API_KEY = os.getenv("DASHSCOPE_API_KEY_INTL_SG_TEST")
WS_BASE = os.getenv("DASHSCOPE_API_KEY_INTL_SG_TEST_URL")
PUBLIC_BASE = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
MODEL = "qwen4-max"

ENDPOINTS = []
if WS_BASE:
    ENDPOINTS.append(("workspace 专属端点", WS_BASE.rstrip("/")))
ENDPOINTS.append(("国际站公共端点", PUBLIC_BASE))

client = httpx.Client(
    headers={"Authorization": "Bearer " + (API_KEY or "")},
    timeout=httpx.Timeout(240.0, connect=30.0),
)
TOTAL = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0}


def clean(text):
    """输出前脱敏：抹掉密钥与 workspace 域名。"""
    text = str(text)
    if API_KEY:
        text = text.replace(API_KEY, "***")
    if WS_BASE:
        host = httpx.URL(WS_BASE).host
        text = text.replace(host, "<workspace-host>")
    return text


def post(base, path, payload, stream=False):
    """带重试的 POST：连接失败(TLS reset 链路噪声)与 HTTP 429(服务端过载)均按 full jitter 退避重试。"""
    url = base + path
    for attempt in range(6):
        try:
            request = client.build_request("POST", url, json=payload)
            r = client.send(request, stream=stream)
        except httpx.TransportError as exc:
            if attempt == 5:
                print("   ❌ 连接失败(重试 5 次仍失败): %s" % clean(type(exc).__name__))
                return None
            time.sleep(random.uniform(0, 4 * 2 ** attempt))
            continue
        if r.status_code == 429 and attempt < 5:
            r.close()
            time.sleep(random.uniform(0, min(4 * 2 ** attempt, 30)))
            continue
        return r
    return None


def output_text(body):
    parts = []
    for item in body.get("output", []):
        if item.get("type") == "message":
            for c in item.get("content", []):
                if c.get("type") == "output_text":
                    parts.append(c.get("text", ""))
    return "".join(parts)


def item_types(body):
    return [item.get("type") for item in body.get("output", [])]


def count_usage(body):
    usage = body.get("usage") or {}
    TOTAL["calls"] += 1
    TOTAL["input_tokens"] += usage.get("input_tokens") or 0
    TOTAL["output_tokens"] += usage.get("output_tokens") or 0
    details = usage.get("output_tokens_details") or {}
    TOTAL["reasoning_tokens"] += details.get("reasoning_tokens") or 0
    return usage


def show_body(label, body, seconds):
    if body is None:
        print("   ❌ %s | 响应体不是 JSON | %.1fs" % (label, seconds))
        return
    if body.get("error") or body.get("status") == "failed":
        err = body.get("error") or body
        print("   ❌ %s | %.1fs | %s" % (label, seconds, clean(json.dumps(err, ensure_ascii=False))[:500]))
        return
    if body.get("choices"):
        # Chat Completions 对照响应
        print("   ✅ %s | %.1fs | 回复: %s" % (label, seconds, clean(body["choices"][0]["message"].get("content"))[:200]))
        return
    usage = count_usage(body)
    print("   ✅ %s | %.1fs | status=%s model=%s" % (label, seconds, body.get("status"), body.get("model")))
    print("      output 项类型: %s" % item_types(body))
    text = output_text(body).replace("\n", " ")
    print("      回复: %s" % clean(text)[:200])
    print("      usage: %s" % clean(json.dumps(usage, ensure_ascii=False)))
    if body.get("incomplete_details"):
        print("      incomplete_details: %s" % body["incomplete_details"])


def run(label, base, payload, path="/responses"):
    t0 = time.time()
    r = post(base, path, payload)
    if r is None:
        return None
    seconds = time.time() - t0
    try:
        body = r.json()
    except ValueError:
        print("   ❌ %s | HTTP %s | 非 JSON 响应 | %.1fs" % (label, r.status_code, seconds))
        return None
    if r.status_code != 200:
        print("   ❌ %s | HTTP %s | %.1fs | %s" % (label, r.status_code, seconds, clean(json.dumps(body, ensure_ascii=False))[:500]))
        return None
    show_body(label, body, seconds)
    return body


def base_payload(**kwargs):
    payload = {"model": MODEL, "store": False}
    payload.update(kwargs)
    return payload


def case_chat_completions(base):
    print("\n[0] 对照：Chat Completions 同端点同模型")
    run("chat/completions", base, {
        "model": MODEL,
        "messages": [{"role": "user", "content": "用一句话介绍你自己"}],
        "max_tokens": 512,
        "reasoning_effort": "none",
    }, path="/chat/completions")


def case_basic(base):
    print("\n[1] 基础调用：非流式 + 关闭思考 + store=false")
    run("responses", base, base_payload(
        input="用一句话介绍你自己",
        reasoning={"effort": "none"},
        max_output_tokens=512,
    ))


def case_reasoning(base):
    print("\n[2] 思考模式：reasoning.effort=low")
    run("responses", base, base_payload(
        input="9.11 和 9.9 哪个大？",
        reasoning={"effort": "low"},
        max_output_tokens=2048,
    ))


def case_stream(base):
    print("\n[3] 流式输出：SSE 事件类型统计")
    t0 = time.time()
    events = []
    deltas = []
    final = None
    ctx = post(base, "/responses", base_payload(
        input="用两句话说明什么是 Responses API",
        reasoning={"effort": "none"},
        max_output_tokens=512,
        stream=True,
    ))
    if ctx is None:
        return
    try:
        r = ctx
        if r.status_code != 200:
            print("   ❌ 流式 | HTTP %s | %s" % (r.status_code, clean(r.read())[:400]))
            return
        for line in r.iter_lines():
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                events.append("[DONE]")
                continue
            try:
                obj = json.loads(data)
            except ValueError:
                continue
            etype = obj.get("type", "?")
            events.append(etype)
            if etype == "response.output_text.delta":
                deltas.append(obj.get("delta", ""))
            elif etype in ("response.completed", "response.incomplete", "response.failed"):
                final = obj.get("response")
    finally:
        ctx.close()
    seconds = time.time() - t0
    uniq = []
    for e in events:
        if e not in uniq:
            uniq.append(e)
    print("   事件类型(按首次出现顺序): %s" % uniq)
    print("   事件总数: %d | %.1fs" % (len(events), seconds))
    if final is None:
        print("   ❌ 未收到终止事件")
        return
    show_body("流式最终响应", final, seconds)
    print("      delta 拼接与最终文本一致: %s" % ("".join(deltas) == output_text(final)))


def case_previous_response_id(base):
    print("\n[4] 多轮：store 默认(true) + previous_response_id + GET 查询响应")
    first = run("第一轮", base, {
        "model": MODEL,
        "input": "记住暗号：海盐拿铁。只回复“好的”。",
        "reasoning": {"effort": "none"},
        "max_output_tokens": 256,
    })
    if not first:
        return
    print("      response.id=%s store=%s" % (first.get("id"), first.get("store")))
    t0 = time.time()
    r = client.get(base + "/responses/" + first["id"])
    print("   GET /responses/{id}: HTTP %s | %.1fs" % (r.status_code, time.time() - t0))
    time.sleep(0.3)  # 文档建议多轮之间保留约 300ms，避免上下文存储未完成
    second = run("第二轮(previous_response_id)", base, {
        "model": MODEL,
        "previous_response_id": first["id"],
        "input": "刚才我让你记住的暗号是什么？只回复暗号本身。",
        "reasoning": {"effort": "none"},
        "max_output_tokens": 256,
    })
    if second:
        print("      命中暗号: %s" % ("海盐拿铁" in output_text(second)))
    print("   store=false 的响应用于 previous_response_id（预期报错）:")
    nostore = run("store=false 首轮", base, base_payload(input="你好", reasoning={"effort": "none"}, max_output_tokens=64))
    if nostore:
        run("引用 store=false 的响应", base, {
            "model": MODEL,
            "previous_response_id": nostore["id"],
            "input": "刚才我说了什么？",
            "reasoning": {"effort": "none"},
            "max_output_tokens": 64,
        })


def case_function_tool(base):
    print("\n[5] 自定义 function 工具：两步调用（store=false，手工回填工具结果）")
    tools = [{
        "type": "function",
        "name": "get_current_weather",
        "description": "查询指定城市的实时天气",
        "parameters": {
            "type": "object",
            "properties": {"location": {"type": "string", "description": "城市名"}},
            "required": ["location"],
        },
    }]
    first = run("第一步：触发 function_call", base, base_payload(
        input="上海现在天气怎么样？",
        tools=tools,
        tool_choice={"type": "function", "name": "get_current_weather"},
        reasoning={"effort": "none"},
        max_output_tokens=512,
    ))
    if not first:
        return
    calls = [item for item in first.get("output", []) if item.get("type") == "function_call"]
    if not calls:
        print("   ❌ 未返回 function_call 项")
        return
    call = calls[0]
    print("      function_call: name=%s call_id=%s arguments=%s" % (call.get("name"), call.get("call_id"), call.get("arguments")))
    run("第二步：回填 function_call_output", base, base_payload(
        input=[
            {"role": "user", "content": "上海现在天气怎么样？"},
            {"type": "function_call", "call_id": call["call_id"], "name": call["name"], "arguments": call["arguments"]},
            {"type": "function_call_output", "call_id": call["call_id"], "output": "上海市当前晴，气温 5℃，湿度 40%。"},
        ],
        tools=tools,
        reasoning={"effort": "none"},
        max_output_tokens=512,
    ))


def case_structured_output(base):
    print("\n[6] 结构化输出：text.format json_schema(strict)")
    schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "capital": {"type": "string"},
            "population": {"type": "integer"},
        },
        "required": ["name", "capital", "population"],
        "additionalProperties": False,
    }
    body = run("json_schema", base, base_payload(
        input="给出法国的国名、首都和大致人口。",
        reasoning={"effort": "none"},
        max_output_tokens=512,
        text={"format": {"type": "json_schema", "name": "country", "strict": True, "schema": schema}},
    ))
    if body:
        try:
            json.loads(output_text(body))
            print("      输出可解析为 JSON: True")
        except ValueError:
            print("      输出可解析为 JSON: False")


def case_image_input(base):
    print("\n[7] 图片输入：input_image（官方示例图）")
    run("input_image", base, base_payload(
        input=[{
            "role": "user",
            "content": [
                {"type": "input_image", "image_url": "https://dashscope.oss-cn-beijing.aliyuncs.com/images/dog_and_girl.jpeg"},
                {"type": "input_text", "text": "用一句话描述图片内容。"},
            ],
        }],
        reasoning={"effort": "none"},
        max_output_tokens=512,
    ))


def case_builtin_tools(base):
    print("\n[8] 内置工具：web_search / code_interpreter（各自单独请求）")
    run("web_search", base, base_payload(
        input="搜索一下阿里云百炼 Responses API 的官方文档链接，并给出一句话总结。",
        tools=[{"type": "web_search"}],
        reasoning={"effort": "low"},
        max_output_tokens=4096,
    ))
    run("code_interpreter", base, base_payload(
        input="用 Python 计算 123456789 的平方根，保留 6 位小数，只输出结果。",
        tools=[{"type": "code_interpreter"}],
        reasoning={"effort": "low"},
        max_output_tokens=4096,
    ))


def case_background(base):
    print("\n[9] background=true：异步创建 + 轮询完成信号")
    t0 = time.time()
    r = post(base, "/responses", {
        "model": MODEL,
        "input": "写一首关于冬天的四行小诗",
        "reasoning": {"effort": "none"},
        "max_output_tokens": 512,
        "background": True,
    })
    if r is None:
        return
    body = r.json()
    if r.status_code != 200:
        print("   ❌ 创建后台任务 | HTTP %s | %s" % (r.status_code, clean(json.dumps(body, ensure_ascii=False))[:400]))
        return
    rid = body.get("id")
    print("   创建成功: id=%s status=%s | %.1fs" % (rid, body.get("status"), time.time() - t0))
    deadline = time.time() + 180
    wait = 3
    final = None
    while time.time() < deadline:
        time.sleep(wait)
        wait = min(wait * 2, 15)
        g = client.get(base + "/responses/" + str(rid))
        cur = g.json()
        if cur.get("status") in ("completed", "failed", "incomplete", "cancelled"):
            final = cur
            break
    if final is None:
        print("   ❌ 轮询 180s 未结束")
    else:
        show_body("后台任务终态", final, time.time() - t0)


def case_unknown_params(base):
    print("\n[10] 文档未列明的 OpenAI 参数：是否被静默忽略")
    run("携带 truncation/include/metadata/service_tier/prompt_cache_key", base, base_payload(
        input="只回复 OK",
        reasoning={"effort": "none"},
        max_output_tokens=64,
        truncation="auto",
        include=["reasoning.encrypted_content"],
        metadata={"case": "probe"},
        service_tier="auto",
        prompt_cache_key="probe-1",
    ))


def main():
    if not API_KEY:
        print("缺少 DASHSCOPE_API_KEY_INTL_SG_TEST")
        return
    print("model=%s" % MODEL)
    for name, base in ENDPOINTS:
        print("\n" + "=" * 70)
        print("端点: %s" % name)
        print("=" * 70)
        if name.startswith("国际站公共"):
            # 公共端点只做最小对照，判断密钥是否兼容公共域名
            case_basic(base)
            continue
        cases = [
            ("0", case_chat_completions), ("1", case_basic), ("2", case_reasoning),
            ("3", case_stream), ("4", case_previous_response_id), ("5", case_function_tool),
            ("6", case_structured_output), ("7", case_image_input),
            ("8", case_builtin_tools), ("9", case_background), ("10", case_unknown_params),
        ]
        only = set(sys.argv[1:])  # 可选：只跑指定编号的 case，如 `python3 x.py 4 5`
        for key, func in cases:
            if only and key not in only:
                continue
            func(base)
    print("\n" + "=" * 70)
    print("合计: 调用 %d 次 | 输入 %d | 输出 %d（其中思考 %d）tokens" % (
        TOTAL["calls"], TOTAL["input_tokens"], TOTAL["output_tokens"], TOTAL["reasoning_tokens"]))


if __name__ == "__main__":
    main()
