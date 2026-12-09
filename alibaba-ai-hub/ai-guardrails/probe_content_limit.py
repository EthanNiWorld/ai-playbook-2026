"""MultiModalGuard 单次文本长度上限探测 — 只读

问题（2026-12-08）：content 单次上限是否为 2000 字符、超出时返回什么、是否所有
文本类 service 一致。官方接入指南只写「最大支持单次 2000 字符输入」，未给超长时的返回。

设计：
  1) 每个 (region, service) 先用 1 次短文本做基线；基线不通（408 未开通 /
     service is invalid）则跳过该 service 的长度探测，不浪费调用。
  2) 基线通过后，按 LENGTHS × {中文, 英文} 逐个长度调用，记录 Code / HTTP 状态 /
     Message / Suggestion / 耗时。
  全部调用带硬上限 MAX_CALLS；只调检测接口，不改任何配置。
凭证从工作区根 .env 读取（python-dotenv；键名 python-dotenv 解析不到的变量仅对该键
手写取值），不硬编码；输出不打印任何密钥。
换密钥与地域（不改变量名即可复用）：
  GUARDRAIL_AK_ENV / GUARDRAIL_SK_ENV   .env 中的密钥变量名（默认 Aliyun-AccessKey-ID / -Secret）
  GUARDRAIL_PROBE_REGIONS               逗号分隔的地域列表
  GUARDRAIL_PROBE_TARGETS               逗号分隔的 "region:service" 列表（覆盖默认）
  GUARDRAIL_PROBE_BASELINE_ONLY=1         只跑基线（用于确认某对密钥属于哪个站点/地域）
原始结果写入同目录 probe_content_limit_raw_<日期>.json（不含密钥）。
"""
import json
import os
import time
import uuid
from datetime import date
from pathlib import Path

from alibabacloud_green20220302.client import Client as GuardClient
from alibabacloud_green20220302 import models as guard_models
from alibabacloud_tea_openapi.models import Config
from alibabacloud_tea_util.models import RuntimeOptions
from dotenv import dotenv_values

ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


def load_env_key(name):
    """优先 python-dotenv；键名解析不到时（如含连字符）仅对该键手写取值，不回显。"""
    if not ENV_PATH.exists():
        return ""
    val = dotenv_values(ENV_PATH).get(name)
    if val is not None:
        return val.strip().strip('"').strip("'")
    with open(ENV_PATH, encoding="utf-8") as f:
        for line in f:
            if line.strip().startswith(f"{name}="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


AK_ENV = os.getenv("GUARDRAIL_AK_ENV", "Aliyun-AccessKey-ID")
SK_ENV = os.getenv("GUARDRAIL_SK_ENV", "Aliyun-AccessKey-Secret")
AK = load_env_key(AK_ENV)
SK = load_env_key(SK_ENV)

MAX_CALLS = 120
REGIONS = [r.strip() for r in os.getenv("GUARDRAIL_PROBE_REGIONS", "ap-southeast-1,cn-beijing").split(",") if r.strip()]
# 国际站账号可用的文本类 service（按地域归属）：新加坡 *_intl；北京 *_pro_ec（入华版）
DEFAULT_TARGETS = [(REGIONS[0] if "ap-southeast-1" not in REGIONS else "ap-southeast-1", s)
                   for s in ("query_security_check_intl", "response_security_check_intl")] + \
                  [("cn-beijing" if "cn-beijing" in REGIONS else REGIONS[-1], s)
                   for s in ("query_guard_pro_ec", "response_guard_pro_ec")]
TARGETS = [tuple(t.split(":", 1)) for t in os.getenv("GUARDRAIL_PROBE_TARGETS", "").split(",") if ":" in t] or DEFAULT_TARGETS
RUNTIME = RuntimeOptions(read_timeout=30000, connect_timeout=5000)

LENGTHS = [1000, 1999, 2000, 2001, 2100, 4000, 10000]
ZH = "杭州是浙江省省会，西湖风景优美，龙井虾仁与片儿川令人回味，数字经济蓬勃发展。"
EN = "The quick brown fox jumps over the lazy dog. "
BASELINE = "帮我推荐一款适合送长辈的保健礼品。"

calls = 0
results = []


def make_text(lang, n):
    base = ZH if lang == "zh" else EN
    text = (base * (n // len(base) + 1))[:n]
    assert len(text) == n
    return text


def call(client, region, service, lang, n, content):
    global calls
    if calls >= MAX_CALLS:
        raise SystemExit(f"❌ 达到探测硬上限 {MAX_CALLS}，终止")
    calls += 1
    params = {"content": content, "dataId": f"probe-{uuid.uuid4().hex[:8]}"}
    req = guard_models.MultiModalGuardRequest(
        service=service, service_parameters=json.dumps(params, ensure_ascii=False))
    http_status, ms = None, None
    try:
        t0 = time.perf_counter()
        resp = client.multi_modal_guard_with_options(req, RUNTIME)
        ms = (time.perf_counter() - t0) * 1000
        http_status = resp.status_code
        body = resp.body.to_map()
    except Exception as e:  # SDK 对非 2xx / 非 200 业务码抛 TeaException
        ms = None
        http_status = getattr(e, "status_code", None)
        body = {"Code": getattr(e, "code", None) or "?", "Message": getattr(e, "message", str(e))[:200],
                "RequestId": getattr(e, "request_id", None)}
    data = body.get("Data") or {}
    row = {"region": region, "service": service, "lang": lang, "chars": n,
           "http": http_status, "code": body.get("Code"), "suggestion": data.get("Suggestion"),
           "detail_types": [d.get("Type") for d in (data.get("Detail") or [])],
           "msg": (body.get("Message") or "")[:200] if body.get("Code") != 200 else "",
           "request_id": body.get("RequestId"), "ms": round(ms) if ms else None}
    results.append(row)
    return row


def fmt(r):
    out = f"  {r['lang']} {r['chars']:>6} 字符 | HTTP={r['http']} Code={r['code']} Suggestion={r['suggestion']} | {r['ms']}ms"
    if r["msg"]:
        out += f"\n      Message: {r['msg']}"
    return out


def main():
    if not AK or not SK:
        raise SystemExit(f"❌ .env 缺少 {AK_ENV} / {SK_ENV}（或对应值为空）")
    print(f"密钥变量: {AK_ENV} / {SK_ENV}    日期: {date.today():%Y%m%d}")
    print(f"探测目标: {TARGETS}    长度: {LENGTHS} 字符    中/英文各一轮")
    for region, service in TARGETS:
        client = GuardClient(Config(access_key_id=AK, access_key_secret=SK, region_id=region,
                                    endpoint=f"green-cip.{region}.aliyuncs.com",
                                    read_timeout=30000, connect_timeout=5000))
        print(f"\n{'=' * 20} {region} / {service} {'=' * 20}")
        base = call(client, region, service, "zh", len(BASELINE), BASELINE)
        print(f"  基线（{len(BASELINE)} 字符） | HTTP={base['http']} Code={base['code']} Suggestion={base['suggestion']} | {base['ms']}ms")
        if base["code"] != 200 or os.getenv("GUARDRAIL_PROBE_BASELINE_ONLY"):
            if base["code"] != 200:
                print(f"  ⏭ 基线不通，跳过该 service 的长度探测。Message: {base['msg']}")
            continue
        for lang in ("zh", "en"):
            for n in LENGTHS:
                print(fmt(call(client, region, service, lang, n, make_text(lang, n))), flush=True)
    out = Path(__file__).resolve().parent / f"probe_content_limit_raw_{date.today():%Y%m%d}.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n合计检测调用 {calls} 次（硬上限 {MAX_CALLS}）；原始结果: {out.name}")


if __name__ == "__main__":
    main()
