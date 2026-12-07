"""glm-5.4 百炼可用性探测 — 国际站新加坡 workspace

背景（2026-12-04）：
  知识库与问答站口径为「glm-5.4 未上架百炼」，但中国站上新页出现过转售条目，
  需用真实调用确认 glm-5.4 在当前 workspace 能否调通。

做法：
  1. models.list() 过滤 glm 系列型号，看 5.4 是否在目录中
  2. 逐个候选 model id 发一条短对话，对照 glm-5.3（区分「型号不存在」与
     「Key / 端点本身不通」）

端点与凭证：DASHSCOPE_API_KEY_INTL_SG_TEST / _URL（.env）
"""
import re
import time
from pathlib import Path

from dotenv import dotenv_values
from openai import OpenAI

# 仓库根 .env：脚本位于 alibaba-ai-hub/maas/maas-solution-and-api-sample/，向上 4 级
ENV_PATH = Path(__file__).resolve().parents[3] / ".env"
_env = dotenv_values(ENV_PATH)

API_KEY = (_env.get("DASHSCOPE_API_KEY_INTL_SG_TEST") or "").strip()
BASE_URL = (_env.get("DASHSCOPE_API_KEY_INTL_SG_TEST_URL") or "").strip()

# 候选型号代码：小写直调名 + 中国站转售条目的厂商前缀写法
CANDIDATES = ["glm-5.4", "ZHIPU/GLM-5.4"]
CONTROL = "glm-5.3"

PROMPT = "9.11 和 9.9 哪个大？只回答较大的那个数。"


def mask(url):
    """workspace 域名脱敏，只保留节点地域。"""
    return re.sub(r"(llm|ws)-[a-z0-9]+", r"\1-<ws>", url)


def probe(client, model):
    t0 = time.time()
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": PROMPT}],
            max_tokens=2048,
        )
    except Exception as e:
        return {"ok": False, "err": f"{type(e).__name__}: {str(e)[:240]}"}
    ch = resp.choices[0]
    msg = ch.message
    usage = resp.usage
    return {
        "ok": True,
        "latency_s": round(time.time() - t0, 2),
        "finish_reason": ch.finish_reason,
        "content": (msg.content or "").strip()[:80],
        "reasoning_len": len(getattr(msg, "reasoning_content", None) or ""),
        "prompt_tokens": usage.prompt_tokens if usage else None,
        "completion_tokens": usage.completion_tokens if usage else None,
        "served_model": getattr(resp, "model", None),
    }


def main():
    if not API_KEY or not BASE_URL:
        print("❌ 未检测到 DASHSCOPE_API_KEY_INTL_SG_TEST / _URL（.env）")
        raise SystemExit(1)
    client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=300)
    print(f"Base URL: {mask(BASE_URL)}\n")

    # 1) 模型目录
    print("----- models.list() 中的 glm 系型号 -----")
    try:
        ids = sorted({m.id for m in client.models.list().data})
        glm_ids = [i for i in ids if "glm" in i.lower()]
        print(f"  目录总数 {len(ids)}，glm 系列 {len(glm_ids)} 个：")
        for i in glm_ids:
            print(f"    - {i}")
        has_54 = [i for i in glm_ids if "5.4" in i]
        print(f"  含 5.4 的条目：{has_54 or '（无）'}")
    except Exception as e:
        print(f"  ❌ {type(e).__name__}: {str(e)[:240]}")

    # 2) 逐个型号实调
    results = {}
    for model in [CONTROL] + CANDIDATES:
        tag = "对照" if model == CONTROL else "候选"
        print(f"\n----- {tag} {model} -----")
        r = probe(client, model)
        results[model] = r
        if r["ok"]:
            print(f"  ✅ 调通  {r['latency_s']}s  finish_reason={r['finish_reason']}  served_model={r['served_model']}")
            print(f"     tokens: prompt={r['prompt_tokens']} completion={r['completion_tokens']} reasoning_len={r['reasoning_len']}")
            print(f"     content: {r['content']!r}")
        else:
            print(f"  ❌ {r['err']}")

    print("\n" + "=" * 20 + "结论汇总" + "=" * 20)
    for model, r in results.items():
        state = f"✅ 可调通（{r['latency_s']}s）" if r["ok"] else "❌ 不通"
        print(f"  {model}: {state}")


if __name__ == "__main__":
    main()
