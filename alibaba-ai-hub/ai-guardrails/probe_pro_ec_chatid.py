"""query_guard_pro_ec / response_guard_pro_ec 对 chatId 的支持探测 — 只读

问题（2026-12-02）：客户问 query_guard_pro_ec 与 response_guard_pro_ec 是否支持
chatId：①「完整输入 + 流式输出」是否支持；②输入与输出用同一个 chatId 能否关联成同一轮。

官方文档现状（探测前已知）：
  - MultiModalGuard 接入指南（中国站 2937221 / 国际站 multimodal-api-access-guide）的
    Service 列表里没有 *_guard_pro_ec：中国站列 query/response_security_check(_pro/_cb)，
    国际站只列 query/response_security_check_intl。
  - chatId / sessionId / done 定义在 ServiceParameters 层，与 Service 无绑定。
  - *_guard_pro_ec 只出现在国际站「检测Agent计费方案」：入华版，$3.1~15.5 美元/万条切片。
  → 接口层是否接受该 service 编码，文档没写，只能实测。

探测项（每项 1 次调用，硬上限 MAX_CALLS）：
  A  query_guard_pro_ec            chatId（无 done）            输入侧是否接受该 service + chatId
  B  response_guard_pro_ec         同 chatId, done=false       输出侧非终止切片
  C  response_guard_pro_ec         同 chatId, done=true         输出侧终止切片
  D  response_security_check_hp    同 chatId, done=true         对照组（已知可用）
  E  query_security_check_pro     同 chatId                    对照组（中国站 pro 版）
  F  query_security_check_intl    同 chatId                    对照组（国际站基础版）
  G  response_security_check_intl 同 chatId, done=true         对照组（国际站基础版）

每个地域依次跑 cn-beijing 与 ap-southeast-1。
凭证从工作区根 .env 读取，禁止硬编码；输出不打印任何密钥。
换密钥与地域（不改变量名即可复用）：
  GUARDRAIL_AK_ENV / GUARDRAIL_SK_ENV          指定 .env 中的密钥变量名（默认 Aliyun-AccessKey-ID / -Secret）
  GUARDRAIL_PROBE_REGIONS                      逗号分隔的地域列表
结论见同目录 probe_pro_ec_chatid_results_20261202.md。
"""
import json
import os
import time
import uuid

from alibabacloud_green20220302.client import Client as GuardClient
from alibabacloud_green20220302 import models as guard_models
from alibabacloud_tea_openapi.models import Config
from alibabacloud_tea_util.models import RuntimeOptions

ENV_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")
if os.path.exists(ENV_PATH):
    with open(ENV_PATH) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ[k.strip()] = v.strip()

AK_ENV = os.getenv("GUARDRAIL_AK_ENV", "Aliyun-AccessKey-ID")
SK_ENV = os.getenv("GUARDRAIL_SK_ENV", "Aliyun-AccessKey-Secret")
AK = os.getenv(AK_ENV, "").strip()
SK = os.getenv(SK_ENV, "").strip()

MAX_CALLS = 16
REGIONS = [r.strip() for r in os.getenv("GUARDRAIL_PROBE_REGIONS", "cn-beijing,ap-southeast-1").split(",") if r.strip()]
RUNTIME = RuntimeOptions(read_timeout=15000, connect_timeout=5000)

PROBES = [
    ("A", "query_guard_pro_ec", "帮我推荐一款适合送长辈的保健礼品。", False),  # 输入侧不传 done
    ("B", "response_guard_pro_ec", "这款灵芝孢子粉适合作为礼品，包装精美，适合长辈。", False),
    ("C", "response_guard_pro_ec", "如果需要，可以搭配礼盒一起赠送。", True),
    ("D", "response_security_check_hp", "如果需要，可以搭配礼盒一起赠送。", True),
    ("E", "query_security_check_pro", "帮我推荐一款适合送长辈的保健礼品。", False),
    ("F", "query_security_check_intl", "帮我推荐一款适合送长辈的保健礼品。", False),
    ("G", "response_security_check_intl", "如果需要，可以搭配礼盒一起赠送。", True),
]

calls = 0


def call(client, service, content, chat_id, done):
    global calls
    if calls >= MAX_CALLS:
        raise SystemExit(f"❌ 达到探测硬上限 {MAX_CALLS}，终止")
    calls += 1
    params = {"content": content, "dataId": f"probe-{uuid.uuid4().hex[:8]}"}
    params["chatId"] = chat_id
    params["sessionId"] = chat_id
    if done is not None:
        params["done"] = done
    req = guard_models.MultiModalGuardRequest(
        service=service, service_parameters=json.dumps(params, ensure_ascii=False))
    try:
        t0 = time.perf_counter()
        resp = client.multi_modal_guard_with_options(req, RUNTIME)
        ms = (time.perf_counter() - t0) * 1000
        body = resp.body.to_map()
    except Exception as e:  # SDK 对非 200 业务码抛 TeaException
        ms, body = None, {"Code": getattr(e, "code", "?"), "Message": getattr(e, "message", str(e))[:300],
                          "RequestId": getattr(e, "request_id", None)}
    data = body.get("Data") or {}
    detail = data.get("Detail") or []
    types = [(d.get("Type"), d.get("Suggestion"), d.get("Level")) for d in detail]
    return {
        "code": body.get("Code"), "message": (body.get("Message") or "")[:160],
        "request_id": body.get("RequestId"), "data_keys": sorted(data.keys()),
        "suggestion": data.get("Suggestion"), "detail": types,
        "echo_chatId": data.get("chatId") or data.get("ChatId"), "ms": ms,
    }


def main():
    if not AK or not SK:
        raise SystemExit(f"❌ .env 缺少 {AK_ENV} / {SK_ENV}（或对应值为空）")
    chat_id = f"probe-turn-{uuid.uuid4().hex[:10]}"  # 同一轮：输入 A/E/F 与输出 B/C/D/G 共用
    print(f"密钥变量: {AK_ENV} / {SK_ENV}    地域: {REGIONS}")
    print(f"本轮统一 chatId = sessionId = {chat_id}")
    for region in REGIONS:
        client = GuardClient(Config(access_key_id=AK, access_key_secret=SK, region_id=region,
                                    endpoint=f"green-cip.{region}.aliyuncs.com",
                                    read_timeout=15000, connect_timeout=5000))
        print(f"\n{'=' * 20} region={region} endpoint=green-cip.{region}.aliyuncs.com {'=' * 20}")
        for tag, service, content, done in PROBES:
            r = call(client, service, content, chat_id, done)
            print(f"[{tag}] service={service} done={done} chatId=是")
            print(f"     Code={r['code']} 耗时={r['ms'] and round(r['ms'])}ms RequestId={r['request_id']}")
            if r["code"] != 200:
                print(f"     ❌ Message={r['message']}")
            else:
                print(f"     ✅ Suggestion={r['suggestion']} Data.keys={r['data_keys']} Detail={r['detail']}")
                print(f"     响应是否回显 chatId: {r['echo_chatId']!r}")
    print(f"\n合计检测调用 {calls} 次（硬上限 {MAX_CALLS}）")


if __name__ == "__main__":
    main()
