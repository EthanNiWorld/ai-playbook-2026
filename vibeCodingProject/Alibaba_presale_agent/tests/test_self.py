"""
自测套件 — 离线单测（不调 LLM、不打外部搜索）
运行: .venv/bin/python tests/test_self.py
"""

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

PASS, FAIL = 0, 0


def check(name: str, cond: bool, detail: str = ""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        print(f"  ❌ {name}  {detail}")


def test_price_verifier_units():
    """价格校验：问题识别 / 模型名提取（不联网）"""
    print("[1] price_verifier 单元逻辑")
    from app import price_verifier as pv

    # 价格问题识别
    check("价格问题识别: 中文'价格'", pv.is_price_question("qwen3.8-max 价格是多少"))
    check("价格问题识别: '多少钱'", pv.is_price_question("wan3.0 多钱"))
    check("价格问题识别: 英文 pricing", pv.is_price_question("qwen3.8-max pricing"))
    check("价格问题识别: '$'符号", pv.is_price_question("deepseek cost in $"))
    check("非价格问题不触发", not pv.is_price_question("qwen3.8-max 和 deepseek 哪个强"))

    # 模型名提取
    check("模型名提取: qwen3.8-max", pv.extract_model_names("Qwen3.8-Max 的价格") == ["qwen3.8-max"])
    check("模型名提取: 空格归一 'qwen3.8 max'→'qwen3.8-max'",
          pv.extract_model_names("qwen3.8 max 定价") == ["qwen3.8-max"])
    check("模型名提取: 多模型去重",
          set(pv.extract_model_names("qwen3.8-max 与 deepseek-v4.1-flash 对比价格")) ==
          {"qwen3.8-max", "deepseek-v4.1-flash"})
    check("模型名提取: wan3.0", pv.extract_model_names("Wan3.0-Video 秒价") == ["wan3.0-video"])
    # wan 视频线档位后缀：漏掉 prime 会让详情页去抓 wan3-0（空壳页），
    # 拿不到分辨率分档价 → 模型在残缺证据上长篇内耗（思考 5818 字事故）
    check("模型名提取: 'wan3.0 prime'→'wan3.0-prime'",
          pv.extract_model_names("wan3.0 prime多少钱") == ["wan3.0-prime"])
    check("模型名提取: 'wan3.0 video prime' 多段后缀",
          pv.extract_model_names("wan3.0 video prime 多少钱") == ["wan3.0-video-prime"])
    check("模型名提取: 'wan2.2 t2v plus' 多段后缀",
          pv.extract_model_names("wan2.2 t2v plus 价格") == ["wan2.2-t2v-plus"])
    check("slug 候选: wan3.0-prime → wan3-0-video-prime",
          "wan3-0-video-prime" in pv._slug_candidates("wan3.0-prime"))
    check("slug 候选: 裸版本号同时对应 video / video-prime",
          pv._slug_candidates("wan3.0") == ["wan3-0", "wan3-0-video", "wan3-0-video-prime"])

    # 生图线：qwen-image-* 漏识别会退化成泛化 token "qwen"，把一整片模型扒进证据
    check("模型名提取: qwen-image-2.1-pro",
          pv.extract_model_names("qwen-image-2.1-pro 多少钱") == ["qwen-image-2.1-pro"])
    check("模型名提取: 'qwen image 2.1 pro' 口语写法",
          pv.extract_model_names("qwen image 2.1 pro 多少钱") == ["qwen-image-2.1-pro"])
    check("模型名提取: qwen-mt-image-2.0",
          pv.extract_model_names("qwen-mt-image-2.0 价格") == ["qwen-mt-image-2.0"])
    check("slug→ID: qwen-image-2-1-pro",
          pv._id_from_slug("qwen-image-2-1-pro") == "qwen-image-2.1-pro")

    # 生图详情页：输入图/输出图两个价各占一列（Image Input / Image Generation）
    image_text = (
        "Pricing This page only shows the original pricing. "
        "China (Beijing) Billing Item Price (USD) Unit "
        "1KImageInput 0.00275 Per image 1KImage Generation 0.03438 Per image "
        "2KImage Generation 0.068761 Per image "
        "Singapore Scope: International Billing Item Price (USD) Unit "
        "1K Image Input 0.003 Per image 1K Image Output 0.04 Per image "
        "2K Image Output 0.075 Per image Rate limits"
    )
    img = pv._parse_media_pricing(image_text)
    img_block = pv._media_evidence("qwen-image-3.0-pro", img)[0]
    check("生图计费: 输入图价与输出图价各占一列，生成价列仍是输出价",
          "Image Input<br>(1K) | Image Generation<br>(1K) | Image Generation<br>(2K) | 备注 |" in img_block
          and "| $0.003/张 | $0.04/张 | $0.075/张 | — |" in img_block, img_block)
    # 夹具的 Singapore 段没有 2K 输入价：不得从 1K 挪用或编造 2K 输入列
    check("生图计费: 官方未给的 2K 输入价不编造列", "Image Input<br>(2K)" not in img_block)
    check("生图计费: 输入图价不再塞备注", "输入图 $" not in img_block)
    check("生图计费: 分辨率档位保留（无空格写法也要认）",
          "1K" in img_block and "2K" in img_block and "$0.075/张" in img_block)

    # 视频模型详情页按秒计费（"Video generation (480P) 0.068 Per second"）
    media_text = (
        "Pricing This topic only shows the original price. "
        "China (Beijing) Billing item Price (USD) Unit "
        "Video generation (480P) 0.063600 Per second "
        "Video generation (720P) 0.127199 Per second "
        "Singapore Service scope: International Billing item Price (USD) Unit "
        "Video generation (480P) 0.068 Per second "
        "Video generation (1080P) 0.28 Per second "
        "Japan (Tokyo) Service scope: Global Billing item "
        "Video generation (480P) 0.999 Per second Rate limits"
    )
    media = pv._parse_media_pricing(media_text)
    check("视频计费解析: 取到 Singapore/Beijing 两节点",
          set(media) == {"Singapore", "China (Beijing)"}, list(media))
    check("视频计费解析: 分辨率与单位保留",
          media["Singapore"][0][0] == "480P" and media["Singapore"][0][2] == "$0.068/秒",
          media.get("Singapore"))
    check("视频计费解析: 不串入 Tokyo 等其他 region 价格",
          all("0.999" not in p for items in media.values() for _, _, p in items))
    block = pv._media_evidence("wan3.0-video-prime", media)[0]
    check("视频证据表: 横排（分辨率各占一列），不含 token 列",
          "模型 (Model ID)" in block and "输入价格" not in block and "$0.28/秒" in block
          and "Video Generation<br>(480P)" in block, block)
    check("视频证据表: 默认仅 Singapore",
          "Singapore" in block and "China (Beijing)" not in block)
    # 口语空格/前缀写法归一（'kimi k3.1 pro' 曾因提取失败回退挪用历史模型）
    check("模型名提取: 'kimi k3.1 pro'→'kimi-k3.1-pro'",
          pv.extract_model_names("kimi k3.1 pro的价格呢？") == ["kimi-k3.1-pro"])
    check("模型名提取: 'kimi k3.1-pro' 混合写法",
          pv.extract_model_names("kimi k3.1-pro多少钱") == ["kimi-k3.1-pro"])
    check("模型名提取: 'kimi k3.1' 无后缀",
          pv.extract_model_names("kimi k3.1 定价") == ["kimi-k3.1"])
    check("模型名提取: 'deepseek v4.1 flash'→'deepseek-v4.1-flash'",
          pv.extract_model_names("deepseek v4.1 flash 价格") == ["deepseek-v4.1-flash"])
    check("模型名提取: 'qwen 3.8 max'→'qwen3.8-max'",
          pv.extract_model_names("qwen 3.8 max 价格") == ["qwen3.8-max"])
    check("模型名提取: 规范 ID 不受归一化二次改写",
          pv.extract_model_names("kimi-k3.1-pro 价格") == ["kimi-k3.1-pro"])
    # 2026-11-09 事故：用户问 "deepseek4.1呢？" 抽不出型号 → 家族词守卫禁止挪用历史
    # → 无证据只能甩"暂未能联网核实"。省略 v 前缀/连字符的写法必须补齐。
    check("模型名提取: 'deepseek4.1呢？' 省略 v 与连字符",
          pv.extract_model_names("deepseek4.1呢？") == ["deepseek-v4.1"])
    check("模型名提取: 'deepseek 4.1' 空格写法",
          pv.extract_model_names("deepseek 4.1") == ["deepseek-v4.1"])
    check("模型名提取: 'deepseekv4.1' 连写",
          pv.extract_model_names("deepseekv4.1") == ["deepseek-v4.1"])
    check("模型名提取: 'deepseek4.1 flash呢' 带档位",
          pv.extract_model_names("deepseek4.1 flash呢") == ["deepseek-v4.1-flash"])
    check("模型名提取: deepseek 规范 ID 不被二次改写",
          pv.extract_model_names("deepseek-v4.1-flash 价格") == ["deepseek-v4.1-flash"])
    check("模型名提取: 'glm4.6' 省略连字符",
          pv.extract_model_names("glm4.6多少钱") == ["glm-4.6"])
    check("官方 ID 剥标记: 折扣/缓存后缀不进模型名",
          pv._official_id("qwen3.8-max 50% batch inference discount context caching discount") == "qwen3.8-max")
    # 2026-11-16 事故：qwen4-max 已上架，用户口语写 qwen4.0-max → slug 拼出
    # qwen4-0-max 空壳页、主表也失配 → LLM 凭旧 Prompt 清单断言"尚未上架"并改报 qwen3.8-max。
    check("模型名提取: 'qwen4.0-max' .0 别名归一",
          pv.extract_model_names("qwen4.0-max价格") == ["qwen4-max"])
    check("模型名提取: 'qwen4.0 max' 空格 + .0 别名",
          pv.extract_model_names("qwen4.0 max价格") == ["qwen4-max"])
    check("模型名提取: 'qwen4.0-max-preview' .0 别名带 preview",
          pv.extract_model_names("qwen4.0-max-preview价格") == ["qwen4-max-preview"])
    check("模型名提取: wan3.0 保留 .0（官方 ID 带 .0）",
          pv.extract_model_names("wan3.0-video价格") == ["wan3.0-video"])
    check("模型名提取: qwen3.8-max 不受 .0 规则影响",
          pv.extract_model_names("qwen3.8-max价格") == ["qwen3.8-max"])
    check("官方 ID 剥标记: Cache price 链接尾注不进模型名",
          pv._official_id("qwen4-max Cache price (per million tokens)") == "qwen4-max")
    # 2026-12-09：官方页徽标改为 "Context cache enjoys discounts"，逐字枚举旧文案漏配，
    # 徽标被拼进证据标题与「官方模型 ID」。三种在册写法都必须剥干净。
    check("官方 ID 剥标记: 新徽标 Context cache enjoys discounts（2026-12-09）",
          pv._official_id("deepseek-v4.1-flash Context cache enjoys discounts") == "deepseek-v4.1-flash")
    check("官方 ID 剥标记: 旧徽标 Context cache enjoys a discount",
          pv._official_id("qwen4-max Context cache enjoys a discount") == "qwen4-max")
    check("官方 ID 剥标记: kimi 行徽标 Context cache is offered at a discount",
          pv._official_id("kimi-k3 Context cache is offered at a discount") == "kimi-k3")
    # 实时在售目录候选召回（离线合成行，不联网）：知识库/Prompt 滞后时
    # 给 LLM 重核线索，而不是任其断言"尚未上架"
    cat_rows = [
        {"model_id": "qwen4-max Cache price (per million tokens)"},
        {"model_id": "qwen4-max-preview"},
        {"model_id": "qwen3.8-max context caching discount"},
        {"model_id": "qwen3.8-max-0902 context caching discount"},
        {"model_id": "qwen3.7-max-2026-06-08"},
        {"model_id": "deepseek-v4.1-flash"},
    ]
    check("目录候选: qwen4.0-max 召回 qwen4-max（.0 别名）",
          pv._catalog_candidates("qwen4.0-max", cat_rows) == ["qwen4-max"])
    check("目录候选: 裸版本号 qwen4.0 也能召回",
          pv._catalog_candidates("qwen4.0", cat_rows) == ["qwen4-max", "qwen4-max-preview"])
    check("目录候选: preview 问法精确命中 preview（不误带正式版）",
          pv._catalog_candidates("qwen4-max-preview", cat_rows) == ["qwen4-max-preview"])
    check("目录候选: 快照版本号不占名额",
          pv._catalog_candidates("qwen3.8-max", cat_rows) == ["qwen3.8-max"])
    check("目录候选: 跨家族不误召回",
          pv._catalog_candidates("glm-5.3", cat_rows) == [])
    check("目录候选: 泛化 token qwen 不召回",
          pv._catalog_candidates("qwen", cat_rows) == [])
    # 目录优先裁决（2026-11-17 事故）：参数量后缀 -27b / -2.4t-a95b 被正则
    # 白名单削成 qwen3.8，家族前缀"假命中"主表合并行又绕过候选兜底。
    # ID 裁决前移到实时行目录，正则降级为口语归一兜底。
    os_rows = cat_rows + [
        {"model_id": "qwen3.8-2.4t-a95b context caching discount"},
        {"model_id": "qwen3.8-27b context caching discount"},
        {"model_id": "qwen3.8-flash"},
    ]
    check("目录裁决: qwen3.8-27b 全串命中（不被削成 qwen3.8）",
          pv._resolve_official_ids("qwen3.8-27b", os_rows) == ["qwen3.8-27b"])
    check("目录裁决: qwen3.8-2.4t-a95b 全串命中",
          pv._resolve_official_ids("qwen3.8-2.4t-a95b", os_rows) == ["qwen3.8-2.4t-a95b"])
    check("目录裁决: 口语空格写法 'qwen3.8 27b'",
          pv._resolve_official_ids("qwen3.8 27b", os_rows) == ["qwen3.8-27b"])
    check("目录裁决: 汉字紧贴最长匹配优先",
          pv._resolve_official_ids("qwen3.8-27b价格", os_rows) == ["qwen3.8-27b"])
    check("目录裁决: 多模型句各自命中",
          pv._resolve_official_ids("qwen3.8-27b和qwen3.8-flash价格差多少", os_rows)
          == ["qwen3.8-27b", "qwen3.8-flash"])
    check("目录裁决: .0 别名 qwen4.0-max → qwen4-max",
          pv._resolve_official_ids("qwen4.0-max", os_rows) == ["qwen4-max"])
    check("目录裁决: preview 精确命中不误带正式版",
          pv._resolve_official_ids("qwen4-max-preview", os_rows) == ["qwen4-max-preview"])
    check("目录裁决: 目录未收录退回口语归一（竞品/未上架）",
          pv._resolve_official_ids("glm-5.3", os_rows) == ["glm-5.3"])
    check("目录裁决: 空目录降级正则路径",
          pv._resolve_official_ids("qwen3.8 max", []) == ["qwen3.8-max"])
    check("目录裁决: 泛化 qwen 不命中目录",
          pv._resolve_official_ids("qwen", os_rows) == ["qwen"])
    # 2026-11-22 事故：目录只有 kimi-k3 与 kimi-k3.1-pro，用户省略 -pro 写
    # kimi-k3.1，正向包含把版本号被截断的 kimi-k3（kimik3 ⊂ kimik31）当成
    # 裁决结果，LLM 思考流里自行发现并补调 pro 才救回。反向命中优先修复。
    kimi_rows = [
        {"model_id": "kimi-k2.5"},
        {"model_id": "kimi-k3"},
        {"model_id": "kimi-k3.1-pro"},
    ]
    check("目录裁决: kimi-k3.1 省略后缀收敛到 pro（不被截断成 kimi-k3）",
          pv._resolve_official_ids("kimi-k3.1", kimi_rows) == ["kimi-k3.1-pro"])
    check("目录裁决: kimi-k3.1-pro 精确命中不受反向规则影响",
          pv._resolve_official_ids("kimi-k3.1-pro", kimi_rows) == ["kimi-k3.1-pro"])
    check("目录裁决: kimi-k3 精确命中不误带 pro",
          pv._resolve_official_ids("kimi-k3", kimi_rows) == ["kimi-k3"])
    check("目录裁决: 裸家族名 kimi 不召回整个家族",
          pv._resolve_official_ids("kimi", kimi_rows) == ["kimi"])
    check("目录裁决: 带中文噪声问句也能收敛（归一 key 剥 CJK）",
          pv._resolve_official_ids("kimi-k3.1，多少钱", kimi_rows) == ["kimi-k3.1-pro"])
    snap_rows = [{"model_id": "qwen3.8-max-0902"}, {"model_id": "qwen3.8-flash"}]
    check("目录裁决: 反向命中不召回快照版本号",
          pv._resolve_official_ids("qwen3.8", snap_rows) == ["qwen3.8-flash"])
    # 2026-12-04 事故：问 glm5.4，glm-5 是 glm-5.4 的版本号前缀，被当成同款，
    # 报出 glm-5 的北京官方价并亮「价格已联网核实」。版本号长短不同 = 两款型号。
    glm_rows = [{"model_id": m} for m in ("glm-5", "glm-5.1", "glm-5.3", "glm-5.3-prime", "glm-4.5-air")]
    check("型号裁决: glm5.4 不被削成 glm-5（版本号前缀不算同款）",
          pv._resolve_official_ids("glm5.4", glm_rows) == ["glm-5.4"]
          and pv._resolve_official_ids("GLM-5.4多少钱", glm_rows) == ["glm-5.4"])
    check("型号裁决: glm-5 精确命中不受影响；glm-5.3 → glm-5.3-prime 的省略后缀收敛保留",
          pv._resolve_official_ids("glm-5", glm_rows) == ["glm-5"]
          and pv._resolve_official_ids("glm-5.3", glm_rows) == ["glm-5.3"])
    check("型号裁决: glm-5 不作为 glm-5.4 的目录候选",
          pv._catalog_candidates("glm-5.4", glm_rows) == [])
    check("型号裁决: 版本延续判定——小数位/短数字算延续，档位后缀与快照日期不算",
          pv._extends_version("glm-5", "glm-5.4")
          and pv._extends_version("kimi-k3", "kimi-k3.1-pro")
          and not pv._extends_version("glm-5", "glm-5-flash")
          and not pv._extends_version("qwen3.8-max", "qwen3.8-max-0902")
          and not pv._extends_version("qwen3.8-max", "qwen3.8-max-2026-09-02"))
    check("型号裁决: 目录型号出现在查询串里须在字符边界上",
          pv._id_in_query("zhipu/glm-5.4", "glm-5.4")
          and pv._id_in_query("qwen3.8-27b和qwen3.8-flash", "qwen3.8-flash")
          and not pv._id_in_query("zhipuglm54", "glm-5.4"))
    # 百炼未上架口径是应用层通用机制（app/unlisted.py）：任何型号官方价格来源里
    # 没有就按它回，不写进厂商知识文档
    from app import pipeline as ppl
    from app import unlisted as unl

    check("未上架口径: 有转售信息的型号带上转售半句和联系人",
          unl.unlisted_reply("glm-5.4") == "glm-5.4 目前还未上架百炼，目前是转手 "
          "`ZHIPU/GLM-5.4`（百炼转售条目），无折扣；如有需要，可以联系我的义父。")
    check("未上架口径: 未登记的型号只回未上架 + 联系人，不编转售信息",
          unl.unlisted_reply("kimi-k9") == "kimi-k9 目前还未上架百炼；如有需要，可以联系我的义父。")

    # 接线：目录与文档页都只有 glm-5 时，问 glm5.4 不得拿到 glm-5 的官方价
    import contextlib

    async def _cat_none(region, force=False):
        return {"glm-5": [], "glm-5.3": []}

    async def _no_fresh(region):
        return None

    async def _cat_empty(region, force=False):
        return {}

    async def _pricing_empty():
        return ""

    async def _no_search(*a, **k):
        return []

    glm_html = (
        "<h2>China (Beijing)</h2>"
        "<table><tr><th>Model ID</th><th>Input price (per 1 million tokens)</th>"
        "<th>Output price (per 1 million tokens)</th></tr>"
        "<tr><td>glm-5</td><td>$0.6</td><td>$2.2</td></tr></table>"
    )

    async def _glm_pricing():
        return glm_html

    orig = (pv._get_catalog, pv._get_pricing_html, pv._freshen_catalog, pv.web_search)
    pv._get_catalog, pv._get_pricing_html, pv._freshen_catalog, pv.web_search = (
        _cat_none, _glm_pricing, _no_fresh, _no_search)
    try:
        ev54 = asyncio.run(pv.verify_price_for("glm5.4", search_web=False))
        ev5 = asyncio.run(pv.verify_price_for("glm-5", search_web=False))
        # 官方价格来源一个都没取到（目录 / 定价页抓取失败）→ 无从判断，不得判未上架
        pv._get_catalog, pv._get_pricing_html = _cat_empty, _pricing_empty
        ev_down = asyncio.run(pv.verify_price_for("glm5.4", search_web=False))
    finally:
        pv._get_catalog, pv._get_pricing_html, pv._freshen_catalog, pv.web_search = orig
    check("未上架判定: 官方来源没取到时不判未上架",
          ev_down["sources_ok"] is False and ev_down["unlisted"] == []
          and "未上架" not in (ev_down.get("evidence_md") or ""), ev_down)
    check("未上架判定: glm-5.4 判未上架并附答复原句；已上架的 glm-5 不判",
          ev54["unlisted"] == ["glm-5.4"] and ev54["sources_ok"] is True
          and "### 未上架说明" in ev54["evidence_md"]
          and "glm-5.4 目前还未上架百炼" in ev54["evidence_md"] and "义父" in ev54["evidence_md"]
          and ev5["unlisted"] == [] and "未上架说明" not in ev5["evidence_md"],
          (ev54["unlisted"], ev54["evidence_md"][-200:]))

    async def _fake_verify(m, competitor="", region="", search_web=True):
        return {"unlisted": ["glm-5.4"] if m == "glm-5.4" else [], "sources_ok": True}

    async def _fake_verify_down(m, competitor="", region="", search_web=True):
        return {"unlisted": [], "sources_ok": False}

    orig_v = ppl.verify_price_for
    try:
        ppl.verify_price_for = _fake_verify
        blk = asyncio.run(ppl._unlisted_block(["glm-5.4"]))
        none = asyncio.run(ppl._unlisted_block(["qwen4-max"]))
        ppl.verify_price_for = _fake_verify_down
        down = asyncio.run(ppl._unlisted_block(["glm-5.4"]))
    finally:
        ppl.verify_price_for = orig_v
    check("未上架口径块: 判未上架时注入原句；已上架 / 来源不可用时不注入",
          "义父" in blk and blk.startswith("\n\n## 已确认：百炼未上架口径") and none == "" and down == "",
          blk[:120])
    check("接线: 问 glm5.4 不出任何官方价、不亮已核实（对照组 glm-5 仍可核实）",
          ev54["status"] == "none" and not ev54.get("official_md")
          and "glm-5 ·" not in (ev54.get("evidence_md") or "")
          and ev5["status"] == "official" and "glm-5" in ev5["models"],
          (ev54["status"], (ev54.get("evidence_md") or "")[:200], ev5["status"]))
    # 开源线详情页把显式缓存读取价写作 "Explicit Cache Hit"（a95b 实测），
    # 不归一会静默丢价；Input (Cache Hit) 则归隐式命中列
    hit_text = (
        "original pricing for model API calls. "
        "Singapore Billing Item Price (USD) Unit "
        "Input 2 Per 1M tokens Output 6 Per 1M tokens "
        "Input (Cache Hit) 0.25 Per 1M tokens "
        "Explicit Cache Creation 2.5 Per 1M tokens "
        "Explicit Cache Hit 0.17 Per 1M tokens "
        "Rate Limits dynamic"
    )
    hp = pv._parse_model_pricing(hit_text)
    check("详情页缓存别名: Explicit Cache Hit 归一为读取价",
          hp.get("Singapore", {}).get("explicit cache read") == "$0.17")
    check("详情页缓存别名: Input (Cache Hit) 归隐式命中",
          hp.get("Singapore", {}).get("input(implicit cache)") == "$0.25")
    hev = pv._detail_evidence("qwen3.8-2.4t-a95b", "https://example.com", hp)
    check("详情页缓存别名: 读取价进备注列", "显式缓存读取 $0.17" in hev[0])
    # qwen4 代起缓存价独立成子表（紧跟同地域主表后）：不接住则缓存列全 "—"，
    # LLM 会反断言"该模型无缓存计费项"（2026-11-16 追问事故）
    cache_html = (
        "<h2>Singapore</h2>"
        "<table><tr><th>Model ID</th><th>Input price (per 1 million tokens)</th>"
        "<th>Output price (per 1 million tokens)</th></tr>"
        "<tr><td>qwen4-max Cache price (per million tokens)</td><td>$1.5</td><td>$4.5</td></tr></table>"
        # 真实页面每个 region 拆多张主表，缓存子表跟在最后一张后：
        # 中间插一张存量表，验证归属按 region 累积而非“最近一张主表”
        "<table><tr><th>Model ID</th><th>Input price (per 1 million tokens)</th>"
        "<th>Output price (per 1 million tokens)</th></tr>"
        "<tr><td>qwen3.8-max context caching discount</td><td>$2</td><td>$6</td></tr></table>"
        "<table><tr><th>Cache write (5m)</th><th>Cache write (1h)</th>"
        "<th>Explicit/implicit cache read</th></tr>"
        "<tr><td>$1.875</td><td>$3</td><td>$0.075</td></tr></table>"
        "<h2>China (Beijing)</h2>"
        "<table><tr><th>Model ID</th><th>Input price (per 1 million tokens)</th>"
        "<th>Output price (per 1 million tokens)</th></tr>"
        "<tr><td>qwen4-max Cache price (per million tokens)</td><td>$1.413</td><td>$4.24</td></tr></table>"
        "<table><tr><th>Model ID</th><th>Input price (per 1 million tokens)</th>"
        "<th>Output price (per 1 million tokens)</th></tr>"
        "<tr><td>qwen3.8-max context caching discount</td><td>$1.65</td><td>$4.951</td></tr></table>"
        "<table><tr><th>Cache write (5m)</th><th>Cache write (1h)</th>"
        "<th>Explicit/implicit cache read</th></tr>"
        "<tr><td>$1.767</td><td>$2.827</td><td>$0.071</td></tr></table>"
    )
    crows = pv._parse_pricing_rows(cache_html)
    check("缓存子表: 读价挂到带 Cache price 链接的行",
          crows[0].get("cache_prices", {}).get("read") == "$0.075")
    check("缓存子表: 地域归属不跨表（Beijing 读价）",
          next(r for r in crows if r["region"] == "China (Beijing)"
               and r["model_id"].startswith("qwen4")).get("cache_prices", {}).get("read") == "$0.071")
    cblock = pv._model_evidence(crows, "qwen4-max")[0]
    cblock_bj = pv._model_evidence(crows, "qwen4-max", "China (Beijing)")[0]
    check("节点选择: 默认主表仅 Singapore",
          "| Singapore" in cblock and "China (Beijing)" not in cblock)
    check("节点选择: 北京主表仅 Beijing",
          "| China (Beijing)" in cblock_bj and "Singapore" not in cblock_bj)
    check("节点选择: 中文别名等价归一",
          pv._model_evidence(crows, "qwen4-max", "北京节点")[0] == cblock_bj)
    check("缓存子表: 默认只带 Singapore 读价",
          "$0.075" in cblock and "$0.071" not in cblock)
    check("qwen4-max: Singapore Cache Input 列必须取到 $0.075",
          "| Singapore | $1.5 | $0.075 | $4.5 |" in cblock)
    check("缓存子表: 北京只带 Beijing 读价",
          "$0.071" in cblock_bj and "$0.075" not in cblock_bj)
    check("qwen4-max: Beijing Cache Input 列必须取到 $0.071",
          "| China (Beijing) | $1.413 | $0.071 | $4.24 |" in cblock_bj)
    check("缓存子表: 写价按 5m/1h 两档进 Cache Write 列",
          "$1.875 | $3" in cblock)
    check("主表证据附来源 URL（Prompt 要求引用证据内 URL）",
          "model-studio/model-pricing" in cblock)
    check("缓存子表: 无缓存链接的 qwen3.8 主行不误挂",
          all("cache_prices" not in r for r in crows if r["model_id"].startswith("qwen3.8")))
    check("官方 ID: Cache unit price 尾注同样剥离",
          pv._official_id("qwen4-max Cache unit price (per million tokens)") == "qwen4-max")

    # 2026-11-18 id=179：官方将 Cache write 改为 Cache creation、Cache price 改为
    # Cache unit price。两处匹配独立，必须覆盖完整的 2×2 新旧文案组合。
    for main_label in ("Cache price", "Cache unit price"):
        for sub_label in ("Cache write", "Cache creation"):
            variant_html = cache_html.replace("Cache price", main_label).replace("Cache write", sub_label)
            vrows = pv._parse_pricing_rows(variant_html)
            sg = next(r for r in vrows if r["region"] == "Singapore" and r["model_id"].startswith("qwen4"))
            bj = next(r for r in vrows if r["region"] == "China (Beijing)" and r["model_id"].startswith("qwen4"))
            case = f"{main_label} × {sub_label}"
            check(f"缓存别名矩阵: {case} 双节点挂接",
                  sg.get("cache_prices") == {"write_5m": "$1.875", "write_1h": "$3", "read": "$0.075"}
                  and bj.get("cache_prices") == {"write_5m": "$1.767", "write_1h": "$2.827", "read": "$0.071"})
            sg_block = pv._model_evidence(vrows, "qwen4-max", "Singapore")[0]
            bj_block = pv._model_evidence(vrows, "qwen4-max", "China (Beijing)")[0]
            check(f"缓存别名矩阵: {case} 证据不跨地域",
                  "$0.075" in sg_block and "$1.875 | $3" in sg_block
                  and "$0.071" not in sg_block
                  and "$0.071" in bj_block and "$1.767 | $2.827" in bj_block
                  and "$0.075" not in bj_block)
    # 产品（非百炼模型）定价题不走百炼校验（Qoder 事故：百炼回落证据会误导 LLM 把
    # model-pricing 链接安到产品头上）；产品定价交给知识库检索回答
    check("产品定价题不触发模型校验: qoder", not pv.is_price_question("qoder是怎么计费的"))
    check("产品定价题不触发模型校验: Qoder Teams", not pv.is_price_question("Qoder Teams 多少钱"))
    check("产品定价题不触发模型校验: qoderwake", not pv.is_price_question("qoderwake 价格"))
    check("产品定价题不触发模型校验: 汉字紧贴", not pv.is_price_question("那qoder的价格呢？"))
    check("产品+模型混问仍触发（含模型名）", pv.is_price_question("qoder 和 kimi k3.1 pro 多少钱"))
    check("纯模型价格题仍触发", pv.is_price_question("qwen3.8-max 价格"))
    check("泛化价格题仍触发（无产品无模型）", pv.is_price_question("百炼怎么收费"))


def test_media_main_page_rows():
    """主定价页按秒/按张表：rowspan 续行 + 缩写单位 + 分辨率列名变体。

    2026-12-18 事故：happywan-prime 的 720P/1080P/4K 续行首格只有分辨率、被当表头
    丢弃；单位写成 "$0.068/s" 缩写不认；分辨率列叫 "Output video specifications"
    也不认 —— 三处叠加导致只剩 480P 一档，并被套进「每 1M tokens」六列表报给客户。
    """
    print("[2a] 主定价页按秒/按张表（rowspan 续行 / 缩写单位 / 分辨率列名）")
    from app import price_verifier as pv

    html = (
        "<h3>Singapore</h3>"
        "<table><thead><tr>"
        "<th>Model ID</th><th>Service Deployment Scope</th>"
        "<th>Output video specifications</th><th>Input unit price</th>"
        "<th>Output unit price</th><th>Free quota</th>"
        "</tr></thead><tbody>"
        '<tr><td rowspan="3">happywan-prime</td><td rowspan="3">International</td>'
        "<td>480P</td><td>$0.0408/s</td><td>$0.068/s</td>"
        '<td rowspan="3">None</td></tr>'
        "<tr><td>720P</td><td>$0.084/s</td><td>$0.14/s</td></tr>"
        "<tr><td>4K HDR</td><td>$0.31/s</td><td>$0.59/s</td></tr>"
        "</tbody></table>"
    )
    rows = pv._parse_pricing_rows(html)
    media_rows = pv._parse_pricing_rows(html, media_only=True)
    check("媒体表: 展开 rowspan 后拿到全部分辨率档",
          len(media_rows) == 3, str(media_rows))
    blocks = pv._model_evidence(rows, "happywan-prime", "", {}, media_rows)
    block = blocks[0] if blocks else ""
    check("媒体表: 出分辨率×单价表而非每 1M tokens 六列表",
          "按秒/按张计费" in block and "每 1M tokens" not in block
          and "输入价格" not in block, block)
    check("媒体表: 单价取生成价、输入视频价进备注",
          "$0.068/秒" in block and "$0.14/秒" in block and "$0.59/秒" in block
          and "输入视频 $0.0408/秒" in block, block)
    check("媒体表: 4K HDR 限定词保留（不与 4K SDR 合并）", "4K HDR" in block, block)
    # 守卫：命中行是按秒/按张价却解析不出分辨率表时，宁可无证据也不套 token 六列表
    check("媒体守卫: 解析失败时不渲染 token 表",
          pv._model_evidence(rows, "happywan-prime", "", {}, []) == [])


def test_image_main_page_rows():
    """主定价页生图表：输入图价与生成价各占一列（2026-12-30）。

    用户要求生图场景记录 input 价格：此前输入图价只写在备注列，横排后看不出属于哪一档；
    现在与官方页一致，Image Input / Image Generation 按分辨率各自成列。
    """
    print("[2a'] 主定价页生图表（输入图价单独成列）")
    from app import price_verifier as pv

    html = (
        "<h3>Singapore</h3>"
        "<table><thead><tr>"
        "<th>Model ID</th><th>Output image resolution</th><th>Input unit price</th>"
        "<th>Output unit price</th></tr></thead><tbody>"
        '<tr><td rowspan="2">qwen-image-3.5</td><td>1K</td>'
        "<td>$0.008/image</td><td>$0.012/image</td></tr>"
        "<tr><td>2K</td><td>$0.008/image</td><td>$0.024/image</td></tr>"
        "</tbody></table>"
    )
    media_rows = pv._parse_pricing_rows(html, media_only=True)
    block = pv._model_evidence(
        pv._parse_pricing_rows(html), "qwen-image-3.5", "", {}, media_rows
    )[0]
    check("生图主定价页: 输入图价与生成价按分辨率各占一列",
          "Image Input<br>(1K) | Image Generation<br>(1K) | Image Input<br>(2K) | "
          "Image Generation<br>(2K) | 备注 |" in block
          and "| qwen-image-3.5 | Singapore | $0.008/张 | $0.012/张 | $0.008/张 | $0.024/张 | — |" in block,
          block[:400])
    check("生图主定价页: 备注不再承载输入图价，也不套 token 六列",
          "输入图 $" not in block and "每 1M tokens" not in block, block[:400])


def test_catalog_media_res_from_type():
    """目录按秒/按张：分辨率取机器生成的 Type，4K SDR/HDR 不合并、540p 不被误标。

    2026-12-18：目录路径原先取 PriceName 里的裸分辨率 —— happywan-prime 的
    4K SDR/HDR 两档被合并成同一个 "4K"（只能靠备注区分，输入视频价同键互相覆盖），
    pixverse/vidu 的 video_ratio_540p 因官方 PriceName 误写成 480P 而报错档位。
    """
    print("[2b] 目录媒体计费：分辨率取 Type + SDR/HDR 限定词")
    from app import price_verifier as pv

    def entry(type_, price, name, unit="Per second"):
        return {
            "type": type_, "band": "standard", "price": price, "unit": unit, "name": name,
        }

    hw = [
        entry("480P_input", "0.0408", "Video input（480P output）"),
        entry("480P_output", "0.068", "Video generation（480P output）"),
        entry("4K_SDR_input", "0.31", "Video input（4K SDR output）"),
        entry("4K_SDR_output", "0.51", "Video generation（4K SDR output）"),
        entry("4K_HDR_input", "0.35", "Video input（4K HDR output）"),
        entry("4K_HDR_output", "0.59", "Video generation（4K HDR output）"),
    ]
    items = pv._catalog_media_items(hw)
    check("目录媒体: 分辨率取 Type 并带 SDR/HDR 限定词",
          [it[0] for it in items] == ["480P", "480P", "4K SDR", "4K SDR", "4K HDR", "4K HDR"],
          str(items))
    blk = pv._catalog_evidence("happywan-prime", hw, "Singapore")[0]
    check("目录媒体: 4K 两档各占一列，输入价不同也不互相覆盖",
          "Video Generation<br>(4K SDR)" in blk and "Video Generation<br>(4K HDR)" in blk
          and "$0.51/秒" in blk and "$0.59/秒" in blk
          and "4K SDR 输入视频 $0.31/秒" in blk and "4K HDR 输入视频 $0.35/秒" in blk,
          blk[:600])
    check("目录媒体: 分辨率列已带限定词时备注不再重复",
          "4K SDR 输出" not in blk and "4K HDR 输出" not in blk, blk[:600])

    px = [
        entry("video_ratio_540p", "0.04", "Video Generation(480P)"),
        entry("video_ratio_720p", "0.054", "Video Generation(720P)"),
    ]
    pblk = pv._catalog_evidence("pixverse/pixverse-v6-t2v", px, "Singapore")[0]
    check("目录媒体: PriceName 误写时以 Type 为准（540P 不报成 480P）",
          "540P" in pblk and "480P" not in pblk, pblk[:400])

    # 限定词边界：下划线/数字都不算字母边界，但 "HDR10" 这类不能当限定词
    check("限定词边界: Type 写法 4K_SDR_output 能提出限定词，HDR10 不误判",
          pv._media_res_label("4K_SDR_output") == "4K SDR"
          and pv._media_res_label("4K HDR") == "4K HDR"
          and pv._media_res_label("4K HDR10") == "4K",
          f'{pv._media_res_label("4K_SDR_output")} / {pv._media_res_label("4K HDR10")}')


def test_table_render_and_followup():
    """价格表代码渲染（排版一致性）+ 追问触发与历史模型名回退"""
    print("[1b] 标准表格渲染 / 追问触发")
    from app import price_verifier as pv

    pricing = {
        "Singapore": {
            "input": "$2",
            "output": "$6",
            "input(implicit cache)": "$0.25",
            "explicit cache creation": "$2.5",
            "explicit cache read": "$0.17",
            "input(batch file)": "$1",
        },
        "China (Beijing)": {
            "input|idle hours": "$1.6",
            "input|busy hours": "$1.65",
            "output|idle hours": "$4.8",
            "output|busy hours": "$4.951",
            "input(implicit cache)|idle hours": "$0.2",
            "input(implicit cache)|busy hours": "$0.206",
        },
    }
    tb = pv._detail_evidence("m1", "", pricing)[0]
    tb_bj = pv._detail_evidence("m1", "", pricing, "China (Beijing)")[0]
    check("节点选择: 详情页默认仅 Singapore",
          "| Singapore" in tb and "China (Beijing)" not in tb)
    check("节点选择: 详情页指定北京仅 Beijing",
          "| China (Beijing)" in tb_bj and "Singapore" not in tb_bj)
    check(
        "表头列序固定（Cache Write 在 Output 右侧）",
        "| Region | 输入价格<br>(Input) | 缓存输入价格<br>(Cache Input) "
        "| 输出价格<br>(Output) | 显式缓存创建 5m<br>(Cache Write) | 显式缓存创建 1h<br>(Cache Write) | 备注 |" in tb,
    )
    check("SG 行 Cache Input/Write 就位，显式读取进备注（详情页创建价未标时长，进 5m 档）",
          "| Singapore | $2 | $0.25 | $6 | $2.5 | — | 显式缓存读取 $0.17 |" in tb)
    check("Cache Write 拆列: 两档各归其位",
          pv._split_write("$1.875 (5m) / $3 (1h)") == ("$1.875", "$3"))
    check("Cache Write 拆列: 只有 1h 档时 5m 留 —",
          pv._split_write("$4 (1h)") == ("—", "$4"))
    check("Cache Write 拆列: 无创建价两格都是 —",
          pv._split_write("—") == ("—", "—") and pv._split_write("") == ("—", "—"))
    check("Batch 批次价不进备注（口径：一律忽略）", "Batch" not in tb)
    check("busy/idle 按 qualifier 拆行",
          "| China (Beijing) · idle hours | $1.6 | $0.2 | $4.8 | — | — |" in tb_bj
          and "| China (Beijing) · busy hours | $1.65 | $0.206 | $4.951 | — | — |" in tb_bj)

    hist = [
        {"role": "user", "content": "deepseek-v4.1-flash 的价格是多少？"},
        {"role": "assistant", "content": "价格如下..."},
    ]
    # v3 工具循环：“是否查价/追问锚定”由 LLM 决策，is_price_question 仅服务
    # 缺型号反问快路径；追问里含型号 → 不反问（交工具循环重查同一型号）
    check("追问含型号 → 不反问（交工具循环）",
          not pv.needs_model_clarify("qwen3.8 flash呢？"))
    check("追问'呢？'含型号仍命中价格意图（反问快路径可用）",
          pv.is_price_question("qwen3.8 flash呢？", hist))
    check("追问'呢？'无历史不触发", not pv.is_price_question("qwen3.8 flash呢？"))
    check("选型对比（无价格历史）不触发", not pv.is_price_question("qwen3.8-max 和 deepseek 哪个强"))


def test_region_fallback_and_usage_cost():
    """默认地域回退、多模态分档价与确定性账单算术回归。"""
    print("[1c] 地域回退 / 多模态价格 / token 成本计算")
    from app import price_verifier as pv, tpm_calc, tools
    import json

    embedding_html = (
        "<h4>Singapore</h4>"
        "<table><tr><th>Model ID</th><th>Input unit price (per million tokens)</th></tr>"
        "<tr><td>tongyi-embedding-vision-plus</td><td>$0.09</td></tr></table>"
        "<h4>China (Beijing)</h4>"
        "<table><tr><th>Model ID</th><th>Input unit price (per million tokens)</th></tr>"
        "<tr><td>qwen3-vl-embedding</td><td>Image/Video: $0.258 Text: $0.1</td></tr></table>"
    )
    rows = pv._parse_pricing_rows(embedding_html)
    block = pv._model_evidence(rows, "qwen3-vl-embedding", "China (Beijing)")[0]
    check("多模态价格: Image/Video 与 Text 拆成两行",
          "China (Beijing) · Image/Video | $0.258" in block
          and "China (Beijing) · Text | $0.1" in block)
    check("多模态价格: Beijing 来源带分表锚点", "#china-beijing-h4" in block)
    detail_text = (
        "original pricing for model API calls. China (Beijing) "
        "Billing Item Price (USD) Unit Image Input 0.258 Per 1M tokens "
        "Text Input 0.1 Per 1M tokens Rate Limits"
    )
    detail = pv._parse_model_pricing(detail_text)
    detail_block = pv._detail_evidence(
        "qwen3-vl-embedding", "https://example.com/model", detail, "China (Beijing)"
    )[0]
    check("多模态详情页: Image/Text 两种输入价都保留",
          "China (Beijing) · image | $0.258" in detail_block
          and "China (Beijing) · text | $0.1" in detail_block
          and "#china-beijing-h4" in detail_block)

    async def fake_pricing_html():
        return embedding_html

    async def fake_detail(*args, **kwargs):
        return ""

    async def fake_search(*args, **kwargs):
        return []

    original = pv._get_pricing_html, pv._cached_fetch, pv.web_search
    pv._get_pricing_html, pv._cached_fetch, pv.web_search = (
        fake_pricing_html, fake_detail, fake_search
    )
    try:
        fallback = asyncio.run(pv.verify_price_for("qwen3-vl-embedding"))
        explicit_sg = asyncio.run(
            pv.verify_price_for("qwen3-vl-embedding", region="Singapore")
        )
    finally:
        pv._get_pricing_html, pv._cached_fetch, pv.web_search = original
    check("默认地域: Singapore 未列出时自动回退 Beijing",
          fallback["status"] == "official" and fallback["region_fallback"]
          and fallback["region"] == "China (Beijing)"
          and "$0.258" in fallback["official_md"] and "$0.1" in fallback["official_md"])
    check("默认地域: 证据明确说明回退且链接到 Beijing 分表",
          "已自动回退 China (Beijing)" in fallback["evidence_md"]
          and any(s["url"].endswith("#china-beijing-h4") for s in fallback["sources"]))
    check("显式 Singapore: 不跨区、不把型号介绍当价格证据",
          explicit_sg["status"] != "official" and "$0.258" not in explicit_sg["official_md"]
          and "China (Beijing) |" not in explicit_sg["evidence_md"])

    # 合成大数：覆盖原始整数减法、百万换算、三个分量、小计与汇率合计。
    item = {
        "model": "qwen4-max",
        "input_tokens": "24,000,000,000",
        "cached_input_tokens": "23,000,000,000",
        "output_tokens": "300,000,000",
        "input_price_per_million": "1.5",
        "cache_input_price_per_million": "0.075",
        "output_price_per_million": "4.5",
    }
    cost_md = tpm_calc.usage_cost_md([item], region="Singapore", fx_rate="7.25")
    check("成本计算: 非缓存输入由原始整数相减", "| 1,000,000,000 | 23,000,000,000 |" in cost_md)
    check("成本计算: 三个费用分量与小计准确",
          "$1,500.00" in cost_md and "$1,725.00" in cost_md
          and "$1,350.00" in cost_md and "$4,575.00" in cost_md)
    check("成本计算: 人民币合计使用指定汇率", "¥33,168.75" in cost_md)
    try:
        tpm_calc.usage_cost_md([{**item, "input_tokens": "1", "cached_input_tokens": "2"}])
        invalid_rejected = False
    except ValueError:
        invalid_rejected = True
    check("成本计算: 缓存量大于输入总量时拒绝猜测", invalid_rejected)

    names = {t["function"]["name"] for t in tools.TOOLS}
    check("成本工具: schema 已注册", "calculate_token_cost" in names)
    tool_result = asyncio.run(tools.execute_tool(
        "calculate_token_cost",
        json.dumps({"region": "Singapore", "items": [item]}, ensure_ascii=False),
    ))
    check("成本工具: 返回独立派生证据", tool_result.get("calculated_md", "").startswith("### Token 成本测算"))
    check("成本工具: 成品表不泄漏提示词指令（硬闸门直接渲染给用户）",
          "逐字输出" not in tool_result.get("calculated_md", "")
          and "逐字输出" in tool_result.get("content", ""))
    official = (
        "| Region | 输入价格<br>(Input) | 缓存输入价格<br>(Cache Input) | 输出价格<br>(Output) |\n"
        "| Singapore | $1.5 | $0.075 | $4.5 |"
    )
    audited = pv.audit_answer_prices(
        cost_md, official + "\n" + tool_result["calculated_md"]
    )
    check("成本审计: 确定性派生费用不再误报 mismatch",
          audited["checked"] and audited["mismatched"] == [], str(audited))


def test_price_parsing_offline():
    """价格页解析：用缓存 HTML 做结构化断言（有网则抓，无网用本地缓存）"""
    print("[2] 定价页结构化解析 + 代码渲染（官方页）")
    from app import price_verifier as pv

    async def run():
        html = await pv._get_pricing_html()
        if not html:
            check("定价页获取", False, "无网且无缓存，跳过")
            return
        check("定价页获取", True)
        rows = pv._parse_pricing_rows(html)
        check(f"解析出行数 > 200（实际 {len(rows)}）", len(rows) > 200)
        regions = {r["region"] for r in rows}
        check("包含 Singapore 分表", "Singapore" in regions)
        check("包含 China (Beijing) 分表", "China (Beijing)" in regions)

        # 代码渲染表格：默认只出 Singapore，显式北京才出 Beijing。
        ds_block = pv._model_evidence(rows, "deepseek-v4.1-flash")
        ds_bj = pv._model_evidence(rows, "deepseek-v4.1-flash", "China (Beijing)")[0]
        check("deepseek-v4.1-flash 证据非空", len(ds_block) > 0)
        tb = ds_block[0] if ds_block else ""
        check("deepseek Singapore 忙时 $0.3（region/scope 归属正确）",
              "| Singapore · International · busy hours | $0.3 |" in tb, tb[:160])
        check("deepseek 默认不带 Beijing", "China (Beijing)" not in tb)
        # 2026-12-03：旧断言 "China (Beijing) · Global · busy hours" 是美国节的表被
        # 错挂到北京名下（Global / Virginia 是美国节里的 scope）。北京节自己的表无 scope 列。
        check("deepseek 指定北京忙时 $0.283 且不带 Singapore",
              "China (Beijing) · busy hours | $0.283" in ds_bj
              and "Singapore" not in ds_bj, ds_bj[:200])
        check("deepseek 北京证据不含其他地域 scope（Global / Virginia / United States）",
              not any(s in ds_bj for s in ("Global", "Virginia", "United States")), ds_bj[:200])
        check("deepseek Cache Input 主表未单列填 —（附官方规则）",
              "官方规则节选" in tb)

        # kimi: 默认 Singapore；指定北京后拆缓存列并合并重复表。
        k_tb = pv._model_evidence(rows, "kimi-k3.1-pro")[0]
        k_bj = pv._model_evidence(rows, "kimi-k3.1-pro", "China (Beijing)")[0]
        check("kimi 北京 Cache Input 拆列 $0.184（Global 档）", "| $1.837 | $0.184 |" in k_bj)
        check("kimi US scope 价不挪用（International = $2）",
              "| Singapore · International | $2 | $0.2 |" in k_tb, k_tb[:160])
        check("kimi 默认不带 Beijing", "China (Beijing)" not in k_tb)
        # 2026-12-03：旧断言的「2 行」= 北京真实行 + 一条美国节错挂行；北京只有一张表。
        check("kimi BJ 仅北京真实行，不附带 Singapore / 其他地域 scope",
              sum(1 for l in k_bj.splitlines() if l.startswith("| China (Beijing)")) == 1
              and "Singapore" not in k_bj and "Global" not in k_bj, k_bj[:200])

        # qwen3.8-flash: 显式北京时只出北京真实行
        q_tb = pv._model_evidence(rows, "qwen3.8-flash", "China (Beijing)")[0]
        # 2026-12-03：旧断言的「多行分档」= 香港/欧盟/美国节的行错挂到北京名下。
        check("qwen3.8-flash BJ 仅北京真实行，不含其他地域 scope",
              sum(1 for l in q_tb.splitlines() if l.startswith("| China (Beijing)")) == 1
              and not any(s in q_tb for s in
                          ("Singapore", "Global", "Hong Kong", "European Union", "United States")),
              q_tb[:300])
        check("qwen3.8-flash batch 折扣行整行忽略", "Batch" not in q_tb, q_tb[:300])

        # 2026-11-09 事故：口语 token 作证据标题 → LLM 照抄并断言"模型 ID 是 kimi-k3.1"。
        # 标题与备注必须落到主表官方 ID 上。
        alias_tb = pv._model_evidence(rows, "kimi-k3.1")[0]
        check("口语型号证据标题用官方 ID（kimi-k3.1 → kimi-k3.1-pro）",
              "kimi-k3.1-pro · 官方定价页" in alias_tb, alias_tb[:120])
        check("口语型号附官方 ID 备注", "官方模型 ID：`kimi-k3.1-pro`" in alias_tb)
        ds_alias = pv._model_evidence(rows, "deepseek-v4.1")[0]
        check("裸版本号落到在售型号（deepseek-v4.1 → -flash）",
              "deepseek-v4.1-flash · 官方定价页" in ds_alias, ds_alias[:120])
        exact_tb = pv._model_evidence(rows, "qwen3.8-max")[0]
        check("精确型号不多余附加 ID 备注", "官方模型 ID" not in exact_tb)

    asyncio.run(run())


def test_cache_catalog_and_attribution():
    """缓存单价主源（官方结构化目录）/ 文档页兜底 / 地域归属 / 精确同型行。

    夹具是 2026-12-03 真实文档页与真实目录响应的逐字节选，不是手工构造——
    此前的手工夹具里一直保留着已被官方下线的缓存子表，线上缓存价丢了离线仍全绿
    （当日实测 432 通过 / 0 失败），所以这里必须用真实结构做断言。
    """
    print("[2b] 缓存单价目录主源 / 兜底 / 地域归属 / 精确同型行")
    from app import price_verifier as pv

    assets = Path(__file__).resolve().parent / "e2e" / "assets"
    page = (assets / "pricing_page_20261203_trimmed.html").read_text(encoding="utf-8")
    cat_text = (assets / "qwencloud_catalog_20261203_sample.json").read_text(encoding="utf-8")
    cat = pv._parse_catalog(cat_text)
    cat_bj = pv._parse_catalog(
        (assets / "qwencloud_catalog_20261203_sample_bj.json").read_text(encoding="utf-8")
    )
    rows = pv._parse_pricing_rows(page)

    # ── 地域归属：非目标地域标题截断归属 ──
    bj = [r for r in rows if r["region"] == "China (Beijing)"]
    check("真实页快照: 北京行不含其他地域 scope（Virginia / Global）",
          bool(bj) and all(r["cells"][1] not in ("Virginia", "Global", "United States") for r in bj))
    us = [r for r in rows if r["cells"][1:2] == ["Virginia"]]
    check("真实页快照: 美国节的行不再挂到北京名下",
          bool(us) and all(r["region"] == "" for r in us))
    check("真实页快照: 新加坡 / 北京归属行数正确（各 3 行）",
          sum(1 for r in rows if r["region"] == "Singapore") == 3
          and sum(1 for r in rows if r["region"] == "China (Beijing)") == 3)

    # ── 文档页已无缓存子表 → 兜底口径 ──
    fallback = pv._model_evidence(rows, "qwen4-max")[0]
    check("兜底: 文档页缺缓存价时留 —（不编造）",
          "| Singapore · International | $1.5 | — | $4.5 | — | — |" in fallback, fallback[:300])
    check("兜底: 附官方规则并说明目录也未取到",
          "官方规则节选" in fallback and "未能从官方价格目录取到" in fallback)
    check("兜底: 不出现目录来源行", "缓存单价来源" not in fallback)
    check("兜底: 目录为空字典等价于无目录",
          pv._model_evidence(rows, "qwen4-max", "", {})[0] == fallback)

    # ── 目录补位：主表路径（列位级断言，Cache Input 列不得为 —）──
    sg = pv._model_evidence(rows, "qwen4-max", "Singapore", cat)[0]
    check("目录补位: Singapore Cache Input = $0.075（列位级）",
          "| Singapore · International | $1.5 | $0.075 | $4.5 |" in sg, sg[:300])
    check("目录补位: Cache Write 按 5m/1h 两档", "$1.875 | $3" in sg)
    check("目录补位: 缓存列有值后不再附「未单列」说明", "官方规则节选" not in sg)
    check("目录补位: 证据附目录来源链接（可追溯）",
          "缓存单价来源" in sg and "qwencloud.com/pricing/api?region=ap-southeast-1" in sg)
    check("目录补位: 文档页来源链接仍在", "model-studio/model-pricing" in sg)
    bj_blk = pv._model_evidence(rows, "qwen4-max", "China (Beijing)", cat_bj)[0]
    check("目录补位: Beijing 缓存价取到（Batch calls 徽标行剥离后命中目录）",
          "| China (Beijing) | $1.413 | $0.071 | $4.24 | $1.767 | $2.827 |" in bj_blk,
          bj_blk[:300])
    check("目录补位: 北京目录来源指向 cn-beijing",
          "qwencloud.com/pricing/api?region=cn-beijing" in bj_blk)
    check("目录补位: 新加坡证据不带北京缓存价", "$0.071" not in sg)

    # ── 显式读取价 ≠ 隐式命中价 → 进备注 ──
    m = pv._model_evidence(rows, "qwen3.8-max", "Singapore", cat)[0]
    check("目录补位: 显式读取价与命中价不同时进备注",
          "| Singapore · International | $2 | $0.25 | $6 | $2.5 | — | 显式缓存读取 $0.17 |" in m, m[:300])

    # ── 峰谷双价：按行时段取档，不跨档 ──
    ds_rows = [{
        "region": "Singapore", "model_id": "deepseek-v4.1-flash",
        "cells": ["deepseek-v4.1-flash", "International",
                  "Busy hours: $0.3 Idle hours: $0.15", "Busy hours: $1.2 Idle hours: $0.6"],
        "header_cells": ["Model ID", "Service Deployment Scope",
                         "Input unit price (per million tokens)",
                         "Output unit price (per million tokens)"],
        "header": "x",
    }]
    ds = pv._model_evidence(ds_rows, "deepseek-v4.1-flash", "Singapore", cat)[0]
    check("峰谷: 忙时行取 peak 档缓存价",
          "| Singapore · International · busy hours | $0.3 | $0.006 | $1.2 |" in ds, ds[:300])
    check("峰谷: 闲时行取 offpeak 档缓存价",
          "| Singapore · International · idle hours | $0.15 | $0.003 | $0.6 |" in ds, ds[:300])

    # ── 详情页路径：缓存创建子行不补位 / 无变化不计来源 / 不产生空单元格 ──
    pricing = {"Singapore": {
        "input": "$2", "output": "$10", "input(implicit cache)": "$0.2",
        "explicit cache creation|5 min": "$2", "explicit cache creation|1 hour": "$4",
    }}
    d_cat = pv._detail_evidence("kimi-k3.1-pro", "https://example.com", pricing, "", cat)[0]
    check("详情页: 缓存创建子行（5 min / 1 hour）不被补成主行",
          "| Singapore · 5 min | — | — | — | $2 |" in d_cat
          and "| Singapore · 1 hour | — | — | — | $4 |" in d_cat, d_cat[:400])
    check("详情页: 主行创建价由目录补成 5m/1h 两档",
          "| Singapore | $2 | $0.2 | $10 | $2 | $4 |" in d_cat, d_cat[:300])
    g = pv._detail_evidence(
        "glm-5.3", "https://example.com", {"Singapore": {"input": "$1.4", "output": "$4.4"}},
        "", cat
    )[0]
    check("详情页: 目录无创建价时 Cache Write 保持 —（不是空单元格）",
          "| Singapore | $1.4 | $0.28 | $4.4 | — | — |" in g, g[:300])
    check("详情页: 目录无可补位项时不标来源行",
          "缓存单价来源" not in pv._detail_evidence(
              "glm-5.3", "https://example.com",
              {"Singapore": {"input": "$1.4", "output": "$4.4", "input(implicit cache)": "$0.28"}},
              "", cat
          )[0])

    # ── 目录解析健壮性 ──
    check("目录解析: 网关报错体 → 空字典", pv._parse_catalog('{"code":"400","data":null}') == {})
    check("目录解析: 空串 / 非 JSON → 空字典",
          pv._parse_catalog("") == {} and pv._parse_catalog("<html>") == {})
    check("目录解析: 空价格条目不入库", bool(cat) and all(v for v in cat.values()))
    check("金额格式化: 去尾零",
          pv._usd("1.650") == "$1.65" and pv._usd("3") == "$3" and pv._usd("0.075") == "$0.075")

    # ── 精确同型行优先（防相邻型号价格行混入）──
    check("精确同型: 相邻型号不算同款",
          not pv._exact_row("qwen3.8-omni-flash", "qwen3.8-flash")
          and not pv._exact_row("qwen3.8-livetranslate-flash-realtime", "qwen3.8-flash"))
    check("精确同型: 徽标剥离后相等 / 日期快照后缀算同款",
          pv._exact_row("qwen4-max Batch calls at half price Context cache enjoys a discount", "qwen4-max")
          and pv._exact_row("qwen3.8-flash-2026-08-26", "qwen3.8-flash")
          and pv._exact_row("deepseek-v4-pro-0813", "deepseek-v4-pro"))
    check("精确同型: 家族别名不算同款", not pv._exact_row("kimi-k3.1-pro", "kimi-k3.1"))
    hdr = ["Model ID", "Service Deployment Scope",
           "Input unit price (per million tokens)", "Output unit price (per million tokens)"]

    def mk(mid, ip, op):
        return {"region": "Singapore", "model_id": mid, "cells": [mid, "International", ip, op],
                "header_cells": hdr, "header": "x"}

    mix = [mk("qwen3.8-flash", "$0.15", "$0.47"), mk("qwen3.8-omni-flash", "$0.15", "$0.47"),
           mk("qwen3.8-livetranslate-flash-realtime", "$7.5", "$0.55")]
    mix_blk = pv._model_evidence(mix, "qwen3.8-flash", "Singapore", cat)[0]
    check("精确同型优先: qwen3.8-flash 证据表不含 omni / livetranslate 行",
          sum(1 for l in mix_blk.splitlines() if l.startswith("| Singapore")) == 1
          and "7.5" not in mix_blk, mix_blk[:300])
    alias_blk = pv._model_evidence(
        [mk("kimi-k3.1-pro", "$2", "$10")], "kimi-k3.1", "Singapore", cat
    )[0]
    check("精确同型优先: 无精确行时仍退回宽松匹配（别名 → 在售型号）",
          "kimi-k3.1-pro · 官方定价页" in alias_blk
          and "| Singapore · International | $2 | $0.2 | $10 | $2 | $4 |" in alias_blk,
          alias_blk[:300])

    # ── 接线：目录为主信源 / 目录不可达退回文档页（不碰真实缓存目录）──
    # 负缓存与强制刷新标记都是进程内的：进入前清空、退出时还原，免得上一个用例留下的
    # 标记影响本用例，也免得本用例的标记影响后续用例。
    saved_failed = pv._CATALOG_FAILED_AT
    saved_refreshed = pv._CATALOG_REFRESHED_AT
    pv._CATALOG_FAILED_AT = {}
    pv._CATALOG_REFRESHED_AT = {}
    real_cached_fetch = pv._cached_fetch
    with tempfile.TemporaryDirectory() as tmp:
        calls: list[str] = []
        page_calls: list[int] = []  # 文档页抓取次数（信源优先级断言）

        async def fake_pricing():
            page_calls.append(1)
            return page

        async def fake_fetch(key, url, fetch=None, **kwargs):
            calls.append(key)
            return cat_text if key.startswith("catalog_") else ""   # 详情页不可达

        orig = (pv.get_cache_dir, pv._get_pricing_html, pv._cached_fetch)
        pv.get_cache_dir, pv._get_pricing_html, pv._cached_fetch = (
            lambda: Path(tmp), fake_pricing, fake_fetch)
        try:
            ev = asyncio.run(pv.verify_price_for("qwen4-max", "", "Singapore"))
        except Exception:
            pv.get_cache_dir, pv._get_pricing_html, pv._cached_fetch = orig
            pv._CATALOG_FAILED_AT, pv._CATALOG_REFRESHED_AT = saved_failed, saved_refreshed
            raise
        check("接线: verify_price 状态 official 且整表由目录渲染（主信源）",
              ev["status"] == "official"
              and "| Singapore | $1.5 | $0.075 | $4.5 | $1.875 | $3 | — |" in ev["evidence_md"],
              ev["evidence_md"][-300:])
        check("接线: 目录给得出证据时不碰文档页（定价页/详情页均未抓取）",
              not page_calls and all(k.startswith("catalog_") for k in calls), str(calls))
        check("接线: 来源面板只有官方模型广场单模型页",
              [s["url"] for s in ev["sources"]] == ["https://www.qwencloud.com/models/qwen4-max?region=ap-southeast-1"]
              and ev["sources"][0]["kind"] == "official", str(ev["sources"])[:300])
        check("接线: 证据不再附文档页链接", "alibabacloud.com" not in ev["evidence_md"])
        check("接线: 官方白名单含缓存金额（输出审计不误报）",
              "$0.075" in ev["official_md"] and "$1.875" in ev["official_md"])

        async def fake_fetch_down(key, url, fetch=None, **kwargs):
            calls.append(key)
            return ""

        # get_cache_dir 保持指向临时目录（整个用例共用），只换抓取函数
        page_calls.clear()
        pv._cached_fetch = fake_fetch_down
        try:
            down1 = asyncio.run(pv.verify_price_for("qwen4-max", "", "Singapore"))
            down2 = asyncio.run(pv.verify_price_for("qwen4-max", "", "Singapore"))
        finally:
            pv.get_cache_dir, pv._get_pricing_html, pv._cached_fetch = orig
            pv._CATALOG_FAILED_AT, pv._CATALOG_REFRESHED_AT = saved_failed, saved_refreshed
        check("接线兜底: 目录不可达仍 official，缓存列留 — 并附说明",
              down1["status"] == "official"
              and "| Singapore · International | $1.5 | — | $4.5 | — |" in down1["evidence_md"]
              and "未能从官方价格目录取到" in down1["evidence_md"], down1["evidence_md"][-300:])
        check("接线兜底: 目录不可达时才退回文档页且来源为文档页",
              page_calls and any("model-studio/model-pricing" in s["url"] for s in down1["sources"]))
        check("接线兜底: 目录不可达时来源不含目录页",
              not any("qwencloud.com" in s["url"] for s in down1["sources"]))
        n_cat = sum(1 for k in calls if k.startswith("catalog_"))
        check("接线兜底: 目录失败后进程内负缓存，静默期内不重复请求（共 3 次核价）",
              n_cat == 2, str(calls))
        check("接线兜底: 负缓存不落盘（临时缓存目录内无 catalog 标记文件）",
              not list(Path(tmp).glob("catalog_*.json")), str(list(Path(tmp).iterdir())))

        # ── 过期缓存上限：源站持续不可达/页面下线后，不再拿陈旧快照当官方价 ──
        stale = Path(tmp) / "stale"
        stale.with_suffix(".html").write_text("old-snapshot", encoding="utf-8")

        async def fail_fetch():
            return ""

        def set_stale_age(hours: float):
            stale.with_suffix(".json").write_text(
                json.dumps({"fetched_at": time.time() - hours * 3600, "url": "u"}),
                encoding="utf-8",
            )

        set_stale_age(10)  # 超过 TTL 但在上限内：短时抖动由过期缓存兜底
        pv.get_cache_dir = lambda: Path(tmp)  # 缓存目录仍指向临时目录
        try:
            within = asyncio.run(real_cached_fetch("stale", "u", fail_fetch))
            set_stale_age(pv.PRICE_STALE_MAX_HOURS + 1)
            beyond = asyncio.run(real_cached_fetch("stale", "u", fail_fetch))
        finally:
            pv.get_cache_dir = orig[0]
        check("过期缓存上限: 上限内抓取失败仍沿用过期缓存", within == "old-snapshot", within[:60])
        check("过期缓存上限: 超过上限且抓取失败则返回空（不拿陈旧快照报价）", beyond == "", beyond[:60])

    # ── 真实编码链路：只替换网络层（MockTransport），让 _fetch_catalog 走 httpx 真实的
    # 请求体编码。2026-12-03 踩中：data 传 [(k, v), ...] 列表时 httpx 0.28 编码成同步流，
    # AsyncClient 直接抛 "Attempted to send an sync request"；上面的桩替换了
    # _cached_fetch 整段，离线全绿而线上目录恒不可用。
    import httpx as _hx
    from urllib.parse import parse_qs

    seen: dict = {}

    def _capture(request):
        seen["body"] = request.content.decode("utf-8")
        return _hx.Response(200, text=cat_text)

    real_client = pv.httpx.AsyncClient
    pv.httpx.AsyncClient = lambda **kw: real_client(transport=_hx.MockTransport(_capture), **kw)

    def _post(region: str) -> tuple[str, dict]:
        seen.clear()
        raw = asyncio.run(pv._fetch_catalog(region))
        # keep_blank_values：sec_token 是空串，默认会被 parse_qs 丢掉
        return raw, {k: v[0] for k, v in parse_qs(seen.get("body", ""), keep_blank_values=True).items()}

    try:
        raw, form = _post("Singapore")
        raw_bj, form_bj = _post("China (Beijing)")
    finally:
        pv.httpx.AsyncClient = real_client
    check("真实编码链路: AsyncClient 能发出目录请求（data 须为 dict）",
          raw == cat_text, raw[:200])
    check("真实编码链路: 表单字段与地域参数正确",
          form.get("action") == "ListModelSeries" and form.get("region") == "ap-southeast-1"
          and form.get("sec_token") == ""
          and json.loads(form.get("params", "{}")).get("modelRegion") == "ap-southeast-1",
          str(form)[:200])
    check("真实编码链路: 北京地域的 region / modelRegion 同步切换",
          raw_bj == cat_text and form_bj.get("region") == "cn-beijing"
          and json.loads(form_bj.get("params", "{}")).get("modelRegion") == "cn-beijing",
          str(form_bj)[:200])

    # ── 2026-12-09 官方页徽标改文案：Context cache enjoys discounts ──
    # 放在本函数末尾：解析会重置模块级的 _CACHE_RULE_POS，插在前面的文档页
    # 断言之间会让「目录为空等价于无目录」拿到另一份规则节选（当日实测误报 1 条）。
    page2 = (assets / "pricing_page_20261209_badge_trimmed.html").read_text(encoding="utf-8")
    rows2 = pv._parse_pricing_rows(page2)
    check("真实页快照(12-09): 新徽标文案不进 model_id",
          bool(rows2) and all(not pv._CACHE_BADGE_RE.search(r["model_id"]) for r in rows2),
          str([r["model_id"] for r in rows2]))
    check("真实页快照(12-09): 新徽标仍识别为缓存折扣行（依据原始单元格）",
          bool(rows2) and all(pv._CACHE_BADGE_RE.search(r["cells"][0]) for r in rows2))
    exact2 = pv._model_evidence(rows2, "qwen3.8-max")[0]
    check("真实页快照(12-09): 精确型号标题不带徽标、不多余附加 ID 备注",
          exact2.startswith("**qwen3.8-max · 官方定价页") and "官方模型 ID" not in exact2,
          exact2[:160])
    check("真实页快照(12-09): 缺缓存单价时附官方规则节选",
          "官方规则节选" in exact2, exact2[-200:])


def test_catalog_primary_source():
    """官方模型广场目录为价格主信源（用户 2026-12-04 指定），文档页降为第二信源。

    夹具是 2026-12-04 真实目录响应（新加坡 / 北京）的逐字段选，不是手工构造；
    事故回归：qwen4-35b-a3b 当日 02:00 UTC 上线，目录已有完整单价，而 alibabacloud.com
    定价页与型号文档页缺行，问答站报「未能联网核实」并改报 qwen4-max。
    """
    print("[2c] 官方模型广场目录主信源 / 文档页第二信源")
    from app import price_verifier as pv, prompts, share_card, tools, tpm_calc

    assets = Path(__file__).resolve().parent / "e2e" / "assets"
    cat_text = (assets / "qwencloud_catalog_20261204_sample.json").read_text(encoding="utf-8")
    cat_bj_text = (assets / "qwencloud_catalog_20261204_sample_bj.json").read_text(encoding="utf-8")
    page = (assets / "pricing_page_20261203_trimmed.html").read_text(encoding="utf-8")
    cat = pv._parse_catalog(cat_text)
    cat_bj = pv._parse_catalog(cat_bj_text)

    # ── 型号裁决：实时目录优先，文档页缺行不影响 ──
    ids = list(cat)
    check("目录裁决: 文档页缺行的新型号 Qwen4-35B-A3B 直接命中官方 ID",
          pv._resolve_official_ids("Qwen4-35B-A3B", [], ids) == ["qwen4-35b-a3b"])
    check("目录裁决: 汉字噪声不影响（qwen4-35b-a3b多少钱）",
          pv._resolve_official_ids("qwen4-35b-a3b多少钱", [], ids) == ["qwen4-35b-a3b"])
    check("目录裁决: 目录与文档页行目录并集裁决（.0 别名）",
          pv._resolve_official_ids("qwen4.0-max", pv._parse_pricing_rows(page), ids) == ["qwen4-max"])
    check("目录裁决: 目录未收录的存量型号由文档页行目录补裁决",
          pv._resolve_official_ids(
              "qwen3-vl-embedding", [{"model_id": "qwen3-vl-embedding"}], ids
          ) == ["qwen3-vl-embedding"])
    check("目录裁决: 省略后缀收敛到在售型号（含目录独有的 prime 档）",
          pv._resolve_official_ids("kimi-k3.1", [], ids) == ["kimi-k3.1-pro", "kimi-k3.1-pro-prime"])
    check("目录裁决: 裸版本号 qwen4 召回 Qwen4 系两款在售型号",
          pv._resolve_official_ids("qwen4", [], ids) == ["qwen4-35b-a3b", "qwen4-max"])
    check("目录裁决: 全串精确命中时不被更长型号削掉（wan2.6-r2v ≠ wan2.6-r2v-flash）",
          pv._resolve_official_ids("wan2.6-r2v", [], ids) == ["wan2.6-r2v"])
    check("目录裁决: 新加坡目录未收录的型号保留原词（交由北京目录回退）",
          pv._resolve_official_ids("wan2.6-t2v", [], ids) == ["wan2.6-t2v"])

    # ── 标准 token 价：七列表由目录渲染（列位级断言）──
    blk = pv._catalog_evidence("qwen4-35b-a3b", cat["qwen4-35b-a3b"], "Singapore")[0]
    check("目录证据: 上线当日新型号整表由目录渲染（含缓存读写价）",
          "| Singapore | $0.06 | $0.003 | $0.36 | $0.075 | $0.12 | — |" in blk, blk[:400])
    check("目录证据: 表头列序与文档页证据一致",
          pv._TABLE_HEADER in blk and pv._TABLE_SEP in blk)
    check("目录证据: 标题落官方 ID（评测硬门按标题行定位型号）",
          "**qwen4-35b-a3b · QwenCloud 官方模型广场定价（每 1M tokens USD · 权威）**" in blk)
    check("目录证据: 来源链接为单模型页、不附文档页链接",
          "https://www.qwencloud.com/models/qwen4-35b-a3b?region=ap-southeast-1" in blk
          and "alibabacloud.com" not in blk)
    check("目录证据: 行标签只写节点（目录无 scope 维度，不臆造 International）",
          "| Singapore |" in blk and "· International" not in blk)
    check("审计兼容: 目录证据表照抄输出不触发价格审计误报",
          pv.audit_answer_prices(
              "\n".join(l for l in blk.splitlines() if l.startswith("|")), blk
          ) == {"checked": True, "mismatched": []})

    # ── 峰谷 / 显式读取价 / 语音前缀计费项 / 忽略 Batch ──
    ds = pv._catalog_evidence("deepseek-v4.1-flash", cat["deepseek-v4.1-flash"], "Singapore")[0]
    check("峰谷: 忙时行在前，缓存价取 peak 档",
          "| Singapore · busy hours | $0.3 | $0.006 | $1.2 | — | — |" in ds, ds[:400])
    check("峰谷: 闲时行取 offpeak 档",
          "| Singapore · idle hours | $0.15 | $0.003 | $0.6 | — | — |" in ds)
    m = pv._catalog_evidence("qwen3.8-max", cat["qwen3.8-max"], "Singapore")[0]
    check("显式读取价与命中价不同时进备注；无 1h 档只出 5m；Batch 档忽略",
          "| Singapore | $2 | $0.25 | $6 | $2.5 | — | 显式缓存读取 $0.17 |" in m
          and "$1" not in m.split("|")[1] and "batch" not in m.lower(), m[:400])
    asr = pv._catalog_evidence("qwen-audio-3.1-asr-flash", cat["qwen-audio-3.1-asr-flash"], "Singapore")[0]
    check("语音模型: asr 前缀的 Input/Output 落标准列",
          "| Singapore | $0.15 | — | $0.47 | — | — |" in asr, asr[:400])
    bj = pv._catalog_evidence("qwen4-35b-a3b", cat_bj["qwen4-35b-a3b"], "China (Beijing)")[0]
    check("北京节点: 目录按节点取价，含 Batch chat 档的条目仍可渲染",
          "| China (Beijing) | $0.057 | $0.003 | $0.339 | $0.071 | $0.113 | — |" in bj
          and "region=cn-beijing" in bj, bj[:400])

    # ── 按秒/按张计费 ──
    vid = pv._catalog_evidence("wan3.0-video-prime", cat["wan3.0-video-prime"], "Singapore")[0]
    check("视频: 横排（分辨率各占一列），不套 token 列",
          "| 模型 (Model ID) | Region | Video Generation<br>(480P) | Video Generation<br>(720P) "
          "| Video Generation<br>(1080P) | 备注 |\n|---|---|---|---|---|---|" in vid
          and "| wan3.0-video-prime | Singapore | $0.068/秒 | $0.14/秒 | $0.28/秒 | — |" in vid
          and "输入价格" not in vid, vid[:400])
    img = pv._catalog_evidence("qwen-image-3.0-pro", cat["qwen-image-3.0-pro"], "Singapore")[0]
    check("生图: 输入图价与输出图价各占一列（横排），备注不再承载输入价",
          "| qwen-image-3.0-pro | Singapore | $0.003/张 | $0.04/张 | $0.003/张 | $0.075/张 | — |" in img
          and "Image Input<br>(1K)" in img and "输入图 $" not in img,
          img[:400])
    zi = pv._catalog_evidence("z-image-turbo", cat["z-image-turbo"], "Singapore")[0]
    check("横排备注: 各档独有的输入图价带分辨率前缀；超过 6 档退回竖排",
          pv._media_wide_table([
              ("m", "Singapore", "1K", "$0.04/张", "输入图 $0.003/张", "Image Generation"),
              ("m", "Singapore", "2K", "$0.075/张", "输入图 $0.004/张", "Image Generation"),
          ]).endswith("| $0.04/张 | $0.075/张 | 1K 输入图 $0.003/张；2K 输入图 $0.004/张 |")
          and pv._media_wide_table(
              [("m", "Singapore", f"{i}P", "$0.1/秒", "—", "") for i in range(7)]) is None)
    check("生图: 同档分辨率两个价（标准/思考）套不进横排，保持竖排",
          "| 模型 (Model ID) | Region | 分辨率 | 单价 | 备注 |" in zi, zi[:200])
    check("生图: 计费项带限定词（标准/思考模式）时原名进备注，不混淆两行",
          "| — | $0.015/张 | Image Generation (Standard) |" in zi
          and "| — | $0.03/张 | Image Generation (Thinking) |" in zi, zi[:400])

    # ── 套不进标准表 → 不渲染，交文档页；文档页也没有则用目录通用计费项表 ──
    check("不套标准表: 多模态按模态拆分 / embedding / 空价格条目均不渲染",
          pv._catalog_evidence("qwen3.5-omni-flash", cat["qwen3.5-omni-flash"], "Singapore") == []
          and pv._catalog_evidence("qwen3.7-text-embedding", cat["qwen3.7-text-embedding"], "Singapore") == []
          and pv._catalog_evidence("qwen3.7-flash", cat.get("qwen3.7-flash", []), "Singapore") == [])
    gen = pv._catalog_generic_evidence(
        "qwen3.7-text-embedding", cat["qwen3.7-text-embedding"], "Singapore"
    )[0]
    check("目录通用兜底: 计费项 × 单价原样列出",
          "| qwen3.7-text-embedding | Singapore | Text Input | $0.07/1M tokens |" in gen, gen[:300])
    gen_omni = pv._catalog_generic_evidence(
        "qwen3.5-omni-flash", cat["qwen3.5-omni-flash"], "Singapore"
    )[0]
    check("目录通用兜底: 多模态分项逐条列出（不丢任何计费项）",
          "| Input: Audio | $3/1M tokens |" in gen_omni
          and "| Output: Text | $2.2/1M tokens |" in gen_omni, gen_omni[:400])

    # ── 对外兜底链接：文档页可能下线，统一指向官方模型广场 ──
    check("对外链接: 核不到价时的引导页指向官方模型广场",
          prompts.OFFICIAL_PRICING_URL == "https://www.qwencloud.com/models?region=ap-southeast-1"
          and "model-pricing" not in prompts.ANSWER_SYSTEM_PROMPT)
    verify_tool = next(t for t in tools.TOOLS if t["function"]["name"] == "verify_price")
    check("对外链接: verify_price 工具描述写明信源顺序",
          "QwenCloud 官方模型广场" in verify_tool["function"]["description"])

    # ── 接线：verify_price_for 全链路（不碰真实缓存目录）──
    saved_failed, saved_refreshed = pv._CATALOG_FAILED_AT, pv._CATALOG_REFRESHED_AT
    pv._CATALOG_FAILED_AT, pv._CATALOG_REFRESHED_AT = {}, {}
    real_get_catalog = pv._get_catalog
    with tempfile.TemporaryDirectory() as tmp:
        calls: list[tuple] = []
        page_calls: list[int] = []
        page_holder: dict = {"html": page}

        async def fake_pricing():
            page_calls.append(1)
            return page_holder["html"]  # 文档页快照：无 qwen4-35b-a3b 行

        async def fake_fetch(key, url, fetch=None, force=False, **kwargs):
            calls.append((key, force))
            if key == "catalog_ap-southeast-1":
                return cat_text
            if key == "catalog_cn-beijing":
                return cat_bj_text
            return ""  # 详情页不可达

        orig = (pv.get_cache_dir, pv._get_pricing_html, pv._cached_fetch)
        pv.get_cache_dir, pv._get_pricing_html, pv._cached_fetch = (
            lambda: Path(tmp), fake_pricing, fake_fetch)
        try:
            ev = asyncio.run(pv.verify_price_for("Qwen4-35B-A3B"))
            calls_a = list(calls)  # 截图原题这一问的全部网络取数
            pages_a = len(page_calls)
            ev_bj = asyncio.run(pv.verify_price_for("qwen4-35b-a3b", "", "China (Beijing)"))
            ev_fb = asyncio.run(pv.verify_price_for("wan2.6-t2v"))
            ev_alias = asyncio.run(pv.verify_price_for("kimi-k3.1", "", "Singapore"))
            # 忙闲分时：目录有价但无时段定义，取文档页的定义句整句
            peak_note = ("Off-peak hours are 22:00 to 8:00 the next day in UTC+8, "
                         "and all other hours are peak hours, based on the billing time.")
            page_holder["html"] = f"<p>Note</p><p>{peak_note}</p>"
            ev_ds = asyncio.run(pv.verify_price_for("deepseek-v4.1-flash"))
            ev_wan = asyncio.run(pv.verify_price_for("wan3.0 prime"))
            page_holder["html"] = page
        finally:
            pv.get_cache_dir, pv._get_pricing_html, pv._cached_fetch = orig
            pv._CATALOG_FAILED_AT, pv._CATALOG_REFRESHED_AT = saved_failed, saved_refreshed

        check("主信源接线: 截图原题 Qwen4-35B-A3B → official（文档页缺行也能报价）",
              ev["status"] == "official" and ev["models"] == ["qwen4-35b-a3b"], str(ev)[:300])
        check("主信源接线: 全程未抓文档页，只取了一次目录",
              pages_a == 0 and calls_a == [("catalog_ap-southeast-1", False)], str(calls_a))
        check("主信源接线: 证据表与来源",
              "| Singapore | $0.06 | $0.003 | $0.36 | $0.075 | $0.12 | — |" in ev["evidence_md"]
              and [s["url"] for s in ev["sources"]] == [
                  "https://www.qwencloud.com/models/qwen4-35b-a3b?region=ap-southeast-1"],
              ev["evidence_md"][-300:])
        check("主信源接线: 大小写别名不附加 ID 说明（归一后同型）",
              "官方模型 ID：" not in ev["evidence_md"])
        card = share_card.render_price_card(["qwen4-35b-a3b"], ev["official_md"], "")
        check("分享卡片: 目录证据可渲染，来源文案改中性表述",
              "来源：<a href=\"https://www.qwencloud.com/models/qwen4-35b-a3b?region=ap-southeast-1\"" in card
              and "来源链接（" not in card and "alibabacloud.com" not in card)
        check("显式北京: 北京目录取价，不带 Singapore",
              ev_bj["status"] == "official" and ev_bj["region"] == "China (Beijing)"
              and "| China (Beijing) | $0.057 | $0.003 | $0.339 | $0.071 | $0.113 | — |" in ev_bj["evidence_md"]
              and "Singapore" not in ev_bj["evidence_md"], ev_bj["evidence_md"][-300:])
        check("地域回退: 新加坡目录未收录、北京目录有价 → 自动回退北京（目录取数）",
              ev_fb["status"] == "official" and ev_fb["region_fallback"]
              and ev_fb["region"] == "China (Beijing)" and ev_fb["models"] == ["wan2.6-t2v"]
              and "| wan2.6-t2v | China (Beijing) | $0.086012/秒 | $0.143353/秒 | — |" in ev_fb["evidence_md"]
              and "已自动回退 China (Beijing)" in ev_fb["evidence_md"]
              and "region=cn-beijing" in ev_fb["evidence_md"], ev_fb["evidence_md"][-300:])
        check("别名说明: 口语型号落到在售官方 ID 并注明同族另有型号",
              "官方模型 ID：`kimi-k3.1-pro`（问题里的 `kimi-k3.1` 对应此型号" in ev_alias["evidence_md"]
              and "同族另有：`kimi-k3.1-pro-prime`" in ev_alias["evidence_md"], ev_alias["evidence_md"][-400:])

        # ── 忙闲分时：目录有价但无时段定义，取文档页的定义句整句 ──
        # 定价页现行文案忙闲定义在同一句，只从 "peak hours are" 起截会落在
        # "off-peak hours are" 的子串上（实测把 22:00-8:00 闲时段当成了忙时）
        check("忙闲定义: 现行文案整句截取（不以 peak hours are 22:00 开头）",
              pv._peak_hours_snippet("Note Some models. " + peak_note + " Model ID Price")
              == peak_note)
        check("忙闲定义: 旧版 Peak hours are from 文案同样可用",
              pv._peak_hours_snippet(
                  "Note. Peak hours are from 08:00 to 22:00 (UTC+8), and "
                  "off-peak hours are from 22:00 to 08:00 the next day (UTC+8). Rate limits"
              ).startswith("Peak hours are from 08:00 to 22:00"))
        check("忙闲定义: 页面无定义句时不附", pv._peak_hours_snippet("nothing here") == "")
        check("忙闲接线: 目录峰谷价附文档页定义句，价格仍取目录",
              "| Singapore · busy hours | $0.3 | $0.006 | $1.2 |" in ev_ds["evidence_md"]
              and "【忙/闲时段官方定义】" + peak_note in ev_ds["evidence_md"]
              and not ev_ds["evidence_md"].count("【忙/闲时段官方定义】peak hours are"),
              str([l for l in ev_ds["evidence_md"].splitlines() if "时段" in l or "busy hours |" in l]))
        check("别名说明: 「同族另有」不把口语型号自己列进去",
              "**wan3.0-video-prime · QwenCloud 官方模型广场定价" in ev_wan["evidence_md"]
              and "同族另有：`wan3.0-prime`" not in ev_wan["evidence_md"],
              str(ev_wan["models"]) + str([s["url"] for s in ev_wan["sources"]]))

        # ── 新型号刚上架：TTL 内的缓存目录还没有它 → 绕过 TTL 强制刷新一次 ──
        old_cat_text = (assets / "qwencloud_catalog_20261203_sample.json").read_text(
            encoding="utf-8"
        )
        pv._CATALOG_FAILED_AT, pv._CATALOG_REFRESHED_AT = {}, {}
        forces: list[bool] = []

        async def fake_stale(key, url, fetch=None, force=False, **kwargs):
            forces.append(force)
            return cat_text if force else old_cat_text  # 非 force 读到 TTL 内的旧缓存

        async def fake_get_catalog(region, force=False):
            return pv._parse_catalog(await fake_stale(
                f"catalog_{pv._CATALOG_REGION[region]}", "", force=force
            ))

        pv._get_catalog = fake_get_catalog
        try:
            fresh = asyncio.run(pv.verify_price_for("Qwen4-35B-A3B", "", "Singapore"))
            again = asyncio.run(pv._freshen_catalog("Singapore"))
        finally:
            pv._get_catalog = real_get_catalog
            pv._CATALOG_FAILED_AT, pv._CATALOG_REFRESHED_AT = saved_failed, saved_refreshed
        check("强制刷新: 缓存目录未命中新型号 → 绕过 TTL 重取后报价成功",
              forces[:2] == [False, True] and fresh["status"] == "official"
              and fresh["models"] == ["qwen4-35b-a3b"], str(forces))
        check("强制刷新: 限频期内不重复请求", again == {} and forces == [False, True], str(forces))

    # ── 第二信源接线：目录给不出标准价 → 退回文档页，缓存列仍由目录补位 ──
    pv._CATALOG_FAILED_AT, pv._CATALOG_REFRESHED_AT = {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        async def fake_pricing():
            return page

        async def fake_down(key, url, fetch=None, **kwargs):
            return ""

        async def cache_only(region, force=False):
            # 目录只给了缓存计费项（无输入/输出价）→ 套不进标准表
            return {"qwen4-max": [e for e in cat["qwen4-max"] if "cache" in e["type"]]}

        orig = (pv.get_cache_dir, pv._get_pricing_html, pv._cached_fetch, pv._get_catalog)
        pv.get_cache_dir, pv._get_pricing_html, pv._cached_fetch, pv._get_catalog = (
            lambda: Path(tmp), fake_pricing, fake_down, cache_only)
        try:
            ev_doc = asyncio.run(pv.verify_price_for("qwen4-max", "", "Singapore"))
        finally:
            (pv.get_cache_dir, pv._get_pricing_html, pv._cached_fetch, pv._get_catalog) = orig
            pv._CATALOG_FAILED_AT, pv._CATALOG_REFRESHED_AT = saved_failed, saved_refreshed
        check("第二信源接线: 目录无标准价时退回文档页，缓存列由目录补位",
              ev_doc["status"] == "official"
              and "| Singapore · International | $1.5 | $0.075 | $4.5 | $1.875 | $3 | — |" in ev_doc["evidence_md"],
              ev_doc["evidence_md"][-300:])
        check("第二信源接线: 来源面板含文档页与缓存单价目录页",
              any("model-studio/model-pricing" in s["url"] for s in ev_doc["sources"])
              and any("qwencloud.com/pricing/api" in s["url"] for s in ev_doc["sources"]),
              str(ev_doc["sources"])[:300])

    # ── TPM 测算：同一信源顺序 ──
    async def fake_catalog(region, force=False):
        return cat if region == "Singapore" else {}

    real_get_catalog = pv._get_catalog
    pv._get_catalog = fake_catalog
    try:
        flat = asyncio.run(tpm_calc.get_sg_prices("qwen4-max"))
        peak = asyncio.run(tpm_calc.get_sg_prices("deepseek-v4.1-flash"))
    finally:
        pv._get_catalog = real_get_catalog
    check("TPM 测算: 标准价取自目录（与报价同源）",
          flat["input"] == 1.5 and flat["cache"] == 0.075 and flat["output"] == 4.5
          and flat["url"].startswith("https://www.qwencloud.com/models/qwen4-max"))
    check("TPM 测算: 忙闲分时按 14h/10h 加权",
          peak["busy"] and peak["busy_input"] == 0.3 and peak["idle_input"] == 0.15
          and abs(peak["input"] - (0.3 * 14 / 24 + 0.15 * 10 / 24)) < 1e-9
          and abs(peak["cache"] - (0.006 * 14 / 24 + 0.003 * 10 / 24)) < 1e-9)


def test_knowledge_retrieval():
    """知识库检索：模型名命中 / 主题检索 / 边界容错"""
    print("[3] BM25 知识检索")
    from app import knowledge

    n = knowledge.build_default_index()
    check(f"索引构建（{n} 片段 > 500）", n > 500)

    def top_hit(q):
        hits = knowledge.get_index().search(q, top_k=1)
        return hits[0]["relpath"] if hits else ""

    check("qwen3.8-max 查询命中 maas/qwen.md", "maas/qwen.md" in top_hit("qwen3.8-max 的价格是多少"),
          top_hit("qwen3.8-max 的价格是多少"))
    # 2026-12-09：Wan 线文档已归并到 happywan.md（12-08 提交），maas/wan.md 不再存在。
    check("wan3.0 查询命中 maas/happywan.md", "maas/happywan.md" in top_hit("Wan3.0-Video 支持哪些分辨率"),
          top_hit("Wan3.0-Video 支持哪些分辨率"))
    # 2026-12-03：原样本 cosyvoice 已退役（改名 cosyvoice-retired.md），换为在售 TTS 主推型号。
    check("qwen-audio-3.1-tts-flash 查询命中 maas/qwen-audio-tts.md",
          "maas/qwen-audio-tts.md" in top_hit("qwen-audio-3.1-tts-flash 语音合成怎么用"),
          top_hit("qwen-audio-3.1-tts-flash 语音合成怎么用"))
    check("中文主题检索（Harness）命中 ai-general-notes",
          "ai-general-notes" in top_hit("什么是 Harness 评估闭环"), top_hit("什么是 Harness 评估闭环"))
    # 边界
    check("空查询不抛异常", isinstance(knowledge.get_index().search("", top_k=3), list))
    check("乱码查询不抛异常", isinstance(knowledge.get_index().search("?!@#$", top_k=3), list))

    # 2026-11-10 事故：对比题整题 BM25 被单一品牌权威文档占满（top8 全是 qwen.md），
    # 另一型号的权威文档挤不进 top-k，模型只能凭记忆写规格（把 1M 上下文答成
    # “官方未明确披露”、CED 串成 V3.2 时代的 DSA）。修复：SPARSE_DIRS 收录 knowledge/
    # 全目录 + search_with_models 按型号补检。
    check("索引含 deepseek 权威文档（knowledge/deepseek/）",
          any("knowledge/deepseek/" in c["relpath"] for c in knowledge.get_index().chunks))
    cmp_q = "qwen3.8-max 和 deepseek-v4.1-flash 哪个更适合长文本 RAG 场景？"
    base = [c["relpath"] for c in knowledge.get_index().search(cmp_q, top_k=6)]
    check("事故复现：整题检索确实被单品牌占满", all("qwen" in r for r in base), str(base[:3]))
    out = knowledge.search_with_models(cmp_q, ["deepseek-v4.1-flash", "qwen3.8-max"], top_k=6)
    check("补检后覆盖两个家族文档",
          any("deepseek" in c["relpath"] for c in out) and any("qwen" in c["relpath"] for c in out))
    check("补检条数受控（≤9）", len(out) <= 9)
    check("单型号题不重复补检（仍 6 条）",
          len(knowledge.search_with_models("qwen3.8-max 多少钱", ["qwen3.8-max"], top_k=6)) == 6)
    check("无型号题不补检",
          len(knowledge.search_with_models("你好", [], top_k=6)) <= 6)
    kimi_q = "kimi-k3.1-pro 和 qwen3.8-max 哪个适合写代码？"
    kimi_out = knowledge.search_with_models(kimi_q, ["kimi-k3.1-pro", "qwen3.8-max"], top_k=6)
    check("kimi 对比题补检命中 kimi-k-series",
          any("kimi-k-series" in c["relpath"] for c in kimi_out))


def test_store():
    """存储层：独立临时库，落库/反馈覆盖/统计/过滤/导出"""
    print("[4] SQLite 交付记录层（临时库）")
    from app import store, config

    with tempfile.TemporaryDirectory() as td:
        # patch store 内已绑定的名字（from .config import 是值绑定，patch config 无效）
        orig = store.get_db_path
        store.get_db_path = lambda: Path(td) / "t.db"
        try:
            store.init_db()
            a1 = store.insert_answer("s1", "Q1价格问题?", "A1回答", [], "official", "m", 100)
            a2 = store.insert_answer("s2", "Q2一般问题?", "A2回答", [], "", "m", 200)
            check("落库返回递增 id", a2 == a1 + 1)

            check("点赞写入", store.add_feedback(a1, "up", ""))
            check("点踩覆盖点赞（可更正）", store.add_feedback(a1, "down", "价格不对/过期"))
            check("非法 rating 拒绝", not store.add_feedback(a2, "bad", ""))

            s = store.stats()
            check("统计 total=2", s["total"] == 2, str(s))
            check("统计 down=1", s["down"] == 1)
            check("统计 official=1", s["price_official_verified"] == 1)

            downs = store.list_answers(rating="down")
            check("过滤点踩记录", len(downs) == 1 and downs[0]["feedback_reason"] == "价格不对/过期")
            ups = store.list_answers(rating="up")
            check("点赞过滤为空（已被覆盖）", len(ups) == 0)
            kw = store.list_answers(q="价格问题")
            check("关键词过滤", len(kw) == 1 and kw[0]["question"].startswith("Q1"))

            csv_text = store.export_csv()
            check("CSV 导出含全部字段", all(k in csv_text for k in ("Q1价格问题", "价格不对/过期", "official")))
        finally:
            store.get_db_path = orig


def test_guide_lookup():
    """售前指南定位：文件名日期会滚动，必须取最新一版而非硬编码。"""
    from app import guide as gd

    hit = gd.latest_guide()
    check("售前指南: 能在知识库中找到指南 HTML", hit is not None, str(gd.guide_dir()))
    if hit:
        check(
            "售前指南: 命中标准命名 <品牌>-api-sales-guide-<YYYYMMDD>.html",
            hit.name.startswith(("QwenCloud-api-sales-guide-", "ModelStudio-api-sales-guide-"))
            and hit.suffix == ".html",
            hit.name,
        )

    # 用临时目录模拟新旧版本共存 + 改名前后两种标准名 + 非 HTML 干扰项，验证取的是日期最新那个
    tmp = Path(tempfile.mkdtemp())
    d = tmp / gd.GUIDE_DIR
    d.mkdir(parents=True)
    for n in (
        "QwenCloud-api-sales-guide-20260101.html",
        "QwenCloud-api-sales-guide-20261230.html",
        "ModelStudio-api-sales-guide-20261230.html",
        "QwenCloud-api-sales-guide-20261230.png",
    ):
        (d / n).write_text("x", encoding="utf-8")
    orig = gd.knowledge.resolve_source_root
    gd.knowledge.resolve_source_root = lambda: ("local", tmp)
    try:
        pick = gd.latest_guide()
        check(
            "售前指南: 多版本共存时取文件名日期最新的",
            pick is not None and pick.name.endswith("20261230.html"),
            pick.name if pick else "None",
        )
        # 改名前的 ModelStudio 旧版与现行命名同日期共存时，不能退回旧版
        check(
            "售前指南: 新旧标准名共存时取现行 QwenCloud 命名",
            pick is not None and pick.name == "QwenCloud-api-sales-guide-20261230.html",
            pick.name if pick else "None",
        )
        # 空目录 → 返回 None（路由层会退成友好提示页）
        for p in d.glob("*"):
            p.unlink()
        check("售前指南: 目录为空时返回 None 而不是报错", gd.latest_guide() is None)
    finally:
        gd.knowledge.resolve_source_root = orig


def test_model_clarify():
    """缺型号时必须反问，不能算“无证据”直接拒答（后台点踩 id=210）。"""
    from app import price_verifier as pv, prompts

    check("澄清: 只问价格没给型号 → 需要反问", pv.needs_model_clarify("新加坡节点模型价格是多少"))
    check("澄清: “给我报个价”无型号 → 需要反问", pv.needs_model_clarify("给我报个价"))
    check("澄清: 已给型号 → 不反问", not pv.needs_model_clarify("qwen3.8-max 多少钱"))
    check("澄清: 视频型号 → 不反问", not pv.needs_model_clarify("wan3.0 video 每秒多少钱"))
    check("澄清: 家族词概览 → 不反问", not pv.needs_model_clarify("qwen 多少钱"))
    check("澄清: 产品订阅价 → 不反问（交知识库）", not pv.needs_model_clarify("Qoder 多少钱"))
    check("澄清: 列举式问法 → 不反问", not pv.needs_model_clarify("百炼都有哪些模型，价格多少"))
    check(
        "澄清: 追问沿用历史型号 → 不反问",
        not pv.needs_model_clarify("这个多少钱", [{"role": "user", "content": "qwen3.8-max 多少钱"}]),
    )
    check("澄清: 非价格问题 → 不反问", not pv.needs_model_clarify("百炼支持多 Agent 协作吗"))
    check(
        "澄清话术: 不含拒答话术且给出型号格式示例",
        "暂未能联网核实" not in prompts.MODEL_CLARIFY_TEXT and "多少钱" in prompts.MODEL_CLARIFY_TEXT,
    )


def test_price_audit():
    """输出侧价格审计：回答表格里的 $ 金额必须都来自官方证据（防抄错/臆造）。"""
    print("[5] 输出侧价格审计")
    from app import price_verifier as pv

    official = (
        "#### qwen3.8-max · 模型详情页定价（每 1M tokens USD · 权威）\n"
        "| Region | 输入价格<br>(Input) | 缓存输入价格<br>(Cache Input) | 输出价格<br>(Output) | 显式缓存创建 5m<br>(Cache Write) | 显式缓存创建 1h<br>(Cache Write) | 备注 |\n"
        "|---|---|---|---|---|---|\n"
        "| Singapore | $2 | $0.25 | $6 | $2.5 | — |\n"
        "| China (Beijing) | $1.65 | $0.2 | $4.951 | — | — |\n"
    )

    # 数字归一
    check("金额归一: 0.040→0.04", pv._norm_amount("0.040") == "0.04")
    check("金额归一: 2.00→2", pv._norm_amount("2.00") == "2")
    check("金额归一: 整数 100 不被削尾零", pv._norm_amount("100") == "100")
    check("金额归一: 1.650→1.65", pv._norm_amount("1.650") == "1.65")

    # 逐字照抄官方表 → 通过
    ok = pv.audit_answer_prices("价格如下：\n" + official, official)
    check("审计: 逐字照抄官方表 → checked 且无 mismatch",
          ok["checked"] and ok["mismatched"] == [], str(ok))

    # 抄错一个数字（$6 写成 $82）→ mismatch
    bad = official.replace("| $6 |", "| $82 |")
    r = pv.audit_answer_prices(bad, official)
    check("审计: 抄错的价格被揪出", r["checked"] and "82" in r["mismatched"], str(r))
    check("审计: 合法价格不误报", "2" not in r["mismatched"] and "6" not in r["mismatched"], str(r))

    # 归一后相等不算 mismatch（$2 vs $2.00）
    r2 = pv.audit_answer_prices(official.replace("| $2 |", "| $2.00 |"), official)
    check("审计: 尾零差异不误报", r2["checked"] and r2["mismatched"] == [], str(r2))

    # 没有表格价格 → 无从比对（拒答/纯文字场景）
    r3 = pv.audit_answer_prices("该价格暂未能联网核实，请以官方定价页为准。", official)
    check("审计: 回答无表格价格 → 未审计", not r3["checked"], str(r3))

    # 正文里的成本测算/人民币换算不是表格单价，不应误报
    prose = (
        "按官方单价测算：\n" + official +
        "\n\n若调用 100 万次输入，约 $2 × 100 = $200；折合 ¥1334.24（汇率 6.6712）。"
    )
    r4 = pv.audit_answer_prices(prose, official)
    check("审计: 正文成本测算($200)与人民币(¥)不误报",
          r4["checked"] and r4["mismatched"] == [], str(r4))

    # 多模型成本题：显式加法小计与总计是合法派生值，不是新的官方单价。
    # 总计行允许引用前面已验证的小计；没有算式或算错仍必须报 mismatch。
    cost_official = official + "| kimi-k3.1-pro | China (Beijing) | $1.837 | $0.184 | $9.611 | — | — |\n"
    cost_answer = cost_official + (
        "| qwen3.8-max | $1.65 + $4.951 | **$6.601** |\n"
        "| kimi-k3.1-pro | $1.837 + $9.611 | **$11.448** |\n"
        "| 合计 | $6.601 + $11.448 | **$18.049** |"
    )
    r_sum = pv.audit_answer_prices(cost_answer, cost_official)
    check("审计: 显式加法小计与多模型总计不误报",
          r_sum["checked"] and r_sum["mismatched"] == [], str(r_sum))
    r_sum_bad = pv.audit_answer_prices(cost_answer.replace("$18.049", "$18.06"), cost_official)
    check("审计: 加法算错仍被揪出", "18.06" in r_sum_bad["mismatched"], str(r_sum_bad))
    r_no_formula = pv.audit_answer_prices(official + "| 合计 | **$18.049** |", cost_official)
    check("审计: 无算式的陌生合计仍被揪出",
          "18.049" in r_no_formula["mismatched"], str(r_no_formula))

    # web 旁证价不作数：只喂官方证据，回答里的 web 价应被揪出
    r5 = pv.audit_answer_prices("| Singapore | $9.99 | — | — | — | — |", official)
    check("审计: 官方证据外的价格(疑似 web/臆造)被揪出",
          r5["checked"] and "9.99" in r5["mismatched"], str(r5))

    # 媒体按秒计费表同样受审
    media_off = (
        "| 模型 (Model ID) | Region | 分辨率 | 单价 | 备注 |\n"
        "|---|---|---|---|---|\n"
        "| wan3.0-video | Singapore | 1080P | $0.28/秒 | — |\n"
    )
    rm = pv.audit_answer_prices(media_off, media_off)

    # 2026-11-10 id 72 事故：①多模型问题连调 verify_price 时 official_md 被
    # 覆盖只剩末次证据（修复在 pipeline 累加，这里断审计函数本身对累加后的
    # 多模型证据能一次通过）；②用户要求算 5.5 折时派生值被误判 mismatch。
    check("折扣率抽取: 5.5折/55%/6折", pv._discount_rates("5.5折 55% 6折") == {0.55, 0.6})
    check("折扣率抽取: 120% 越界不收", 1.2 not in pv._discount_rates("120%"))
    multi_off = (
        "| qwen-image-3.0-pro | Singapore | 1K | $0.04/张 | 输入图 $0.003/张 |\n"
        "| qwen-image-3.0-pro | China (Beijing) | 2K | $0.068761/张 | 输入图 $0.00275/张 |\n"
        "| qwen-image-2.1-pro | Singapore | 1K | $0.045/张 | — |\n"
        "| qwen-image-2.1-pro | China (Beijing) | 2K | $0.064242/张 | — |\n"
    )
    q72 = "qwen-image-3.0-pro-北京/新加坡-5.5折 qwen-image-2.1-pro 5.5折"
    a72 = (
        "| qwen-image-3.0-pro | Singapore | 1K | $0.04/张 | 输入图 $0.003/张 |\n"
        "| qwen-image-3.0-pro | Singapore | 1K | 5.5折 $0.024754/张 | — |\n"
        "| qwen-image-3.0-pro | China (Beijing) | 2K | $0.068761/张 | 输入图 $0.00275/张 |\n"
        "| qwen-image-2.1-pro | Beijing | 5.5折 $0.035333/张 | — |\n"
    )
    r72 = pv.audit_answer_prices(a72, multi_off, "", q72)
    check("审计: 多模型证据+折扣派生值不再误报（id 72）",
          r72["checked"] and r72["mismatched"] == [], str(r72))
    r72b = pv.audit_answer_prices(
        a72.replace("5.5折 ", ""), multi_off, "", "qwen-image 价格")
    check("审计: 问答均无折扣标记时派生值仍报 mismatch（保守）",
          r72b["checked"] and "0.024754" in r72b["mismatched"], str(r72b))
    r72c = pv.audit_answer_prices(
        "| m | Singapore | 5.5折 $9.9/张 |", multi_off, "", "算下5.5折")
    check("审计: 折扣场景下真错价仍被揪出",
          r72c["checked"] and "9.9" in r72c["mismatched"], str(r72c))
    check("审计: 视频按秒价照抄 → 通过", rm["checked"] and rm["mismatched"] == [], str(rm))
    rm2 = pv.audit_answer_prices(media_off.replace("$0.28", "$0.82"), media_off)
    check("审计: 视频价抄错被揪出", rm2["checked"] and "0.82" in rm2["mismatched"], str(rm2))

    # 2026-11-20 P0：官方表行级完整性审计（#197 漏 Text 行事故）
    check("用量截图题: 带图问总费用命中",
          pv.is_usage_cost_question("看看多少钱", [], has_images=True))
    check("用量截图题: 无图不命中",
          not pv.is_usage_cost_question("看看多少钱", [], has_images=False))
    check("用量截图题: 追问某一列不命中",
          not pv.is_usage_cost_question("输入价格是多少", [], has_images=True))
    # 2026-11-22 事故：“kimi-k3.1，多少钱”+用量截图被“多少钱”歧义词判成
    # 成本题，硬闸门把模型已写好的单价表替换成澄清话术（答非所问）。
    check("用量截图题: 带型号名只问单价不命中（事故复现）",
          not pv.is_usage_cost_question("kimi-k3.1，多少钱", [], has_images=True))
    check("用量截图题: 带型号名问价格不命中",
          not pv.is_usage_cost_question("kimi-k3.1-pro 价格", [], has_images=True))
    check("用量截图题: 型号名+token 数量仍命中",
          pv.is_usage_cost_question(
              "kimi-k3.1-pro 输入100万tokens、输出100万tokens，一共多少钱？",
              [], has_images=True))
    check("用量截图题: 型号名+裸 token 数量仍命中",
          pv.is_usage_cost_question(
              "kimi-k3.1-pro 100万 tokens 多少钱", [], has_images=True))
    check("用量截图题: 型号名+账单/花了仍命中",
          pv.is_usage_cost_question(
              "kimi-k3.1-pro 这个月账单花了多少钱", [], has_images=True))
    check("用量截图题: 无型号名的成本题仍命中（模型名只在图里）",
          pv.is_usage_cost_question("帮我算下这张账单的总成本", [], has_images=True))
    check("用量截图题: 当前句单价意图不被历史成本题污染",
          not pv.is_usage_cost_question(
              "kimi-k3.1，多少钱",
              [{"role": "user", "content": "帮我算下账单总成本"}], has_images=True))
    # 2026-11-23 事故："wan3.0 API查询任务的RPM或者并发是多少"在带图成本
    # 会话后被历史成本词继承判成成本题→工具被裁剪+闸门替换正文。
    # 修复：当前问句必须自带成本语义，历史命中不再单独触发。
    hist_cost = [{"role": "user", "content": "帮我看看这张用量截图，算一下总成本多少钱"}]
    check("用量截图题: 历史带图带成本词，当前问RPM/并发不命中（事故复现）",
          not pv.is_usage_cost_question(
              "wan3.0 API查询任务的RPM或者并发是多少", hist_cost, has_images=True))
    check("用量截图题: 历史带图带成本词，当前问限速/能力类不命中",
          not pv.is_usage_cost_question("wan3.0 支持哪些分辨率", hist_cost, has_images=True))
    check("用量截图题: 历史成本题后省略式追问仍命中",
          pv.is_usage_cost_question("帮我算一下", hist_cost, has_images=True))
    check("用量截图题: 历史成本题后当前句自带成本词仍命中",
          pv.is_usage_cost_question("那总共花了多少钱", hist_cost, has_images=True))
    # 2026-12-04 事故（#539）：带图的“17台机器…月底汇总价格”命中“汇总”被判成
    # token 成本题→get_ecs_price 被裁掉、正文替换成澄清话术。闸门只服务
    # calculate_token_cost，成本对象是 ECS/机器且无模型用量信号时必须放行。
    check("用量截图题: ECS 机器月度汇总带图不命中（事故复现）",
          not pv.is_usage_cost_question(
              "这些马来西亚柔佛的一些机器，17台，我需要你给我列出机器型号规格信息，"
              "月度价格，以及最终17台机器的月底汇总价格。", [], has_images=True))
    check("用量截图题: ECS 实例规格包月价带图不命中",
          not pv.is_usage_cost_question(
              "这台 ecs.g8i.4xlarge 一个月多少钱", [], has_images=True))
    check("用量截图题: 历史成本会话后问机器汇总不命中",
          not pv.is_usage_cost_question(
              "那 17 台机器月底汇总多少钱", hist_cost, has_images=True))
    # 守卫不得误伤真正的 token 成本题（正负成对）
    check("用量截图题: “机器学习模型”的用量账单仍命中",
          pv.is_usage_cost_question(
              "这张机器学习模型的用量账单总共多少钱", [], has_images=True))
    check("用量截图题: 机器 + 型号名 + token 数量仍命中",
          pv.is_usage_cost_question(
              "这台机器上跑的 qwen4-max 输入 100万 tokens，一共多少钱？", [], has_images=True))
    check("用量截图题: 无型号名的 token 用量汇总仍命中",
          pv.is_usage_cost_question(
              "这个月 token 用量总共多少钱", [], has_images=True))
    official_two = (
        "| Region | 输入价格<br>(Input) | 缓存输入价格<br>(Cache Input) | 输出价格<br>(Output) | 显式缓存创建 5m<br>(Cache Write) | 显式缓存创建 1h<br>(Cache Write) | 备注 |\n"
        "|---|---|---|---|---|---|\n"
        "| China (Beijing) · Image/Video | $0.258 | — | — | — | — |\n"
        "| China (Beijing) · Text | $0.1 | — | — | — | — |\n"
    )
    answer_one = (
        "| Region | 输入价格<br>(Input) | 缓存输入价格<br>(Cache Input) | 输出价格<br>(Output) | 显式缓存创建 5m<br>(Cache Write) | 显式缓存创建 1h<br>(Cache Write) | 备注 |\n"
        "|---|---|---|---|---|---|\n"
        "| China (Beijing) · Image/Video | $0.258 | — | — | — | — |\n"
    )
    missing = pv.audit_price_completeness(
        answer_one, official_two, "qwen3-vl-embedding 北京节点多少钱"
    )
    check("完整性审计: 漏 Text 行被揪出",
          missing["checked"] and any("Text" in row[0] for row in missing["missing_rows"]),
          str(missing))
    complete = pv.audit_price_completeness(
        official_two, official_two, "qwen3-vl-embedding 北京节点多少钱"
    )
    check("完整性审计: 全行覆盖通过",
          complete["checked"] and complete["missing_rows"] == [], str(complete))
    field_q = pv.audit_price_completeness(
        answer_one, official_two, "qwen3-vl-embedding 输入价格是多少"
    )
    check("完整性审计: 字段追问不判漏行", not field_q["checked"], str(field_q))


def test_followup_anchor_and_competitor():
    """工具循环版：竞品证据抽取/打标纯函数回归（is_table_followup/competitor_of
    已随正则路由退役，追问与竞品点名由 LLM 调 verify_price 工具时显式传参）。
    """
    print("[9] 竞品证据抽取与打标（工具循环版）")
    from app import price_verifier as pv

    # verify_price_for 归一：工具入参是模型原话，归一失败时原词直接当 token
    check("工具入参归一: 口语 'kimi k3.1 pro'",
          pv.extract_model_names("kimi k3.1 pro") == ["kimi-k3.1-pro"])
    check("工具入参归一: 非模型词原词入参不炸",
          isinstance(pv.extract_model_names("百炼"), list))

    check(
        "竞品国际站定价页已登记（腾讯云 TokenHub USD 文档）",
        any(
            "tencentcloud.com" in u
            for u in pv._COMPETITOR_OFFICIAL_PAGES.get("腾讯云混元", ())
        ),
        str(pv._COMPETITOR_OFFICIAL_PAGES),
    )
    check(
        "竞品英文检索名映射完整（工具搜索回退用）",
        set(pv._COMPETITOR_EN) == {"腾讯云混元", "火山引擎豆包", "百度智能云文心",
                                    "AWS Bedrock", "OpenAI", "Anthropic Claude",
                                    "Google Gemini", "DeepSeek 官方"},
        str(sorted(pv._COMPETITOR_EN)),
    )

    # 竞品定价表混着「对方自研」与「对方平台上架的第三方模型」，必须分账标清
    html = (
        "<table><tr><td>Model Name</td><td>Input (USD / million tokens)</td></tr>"
        "<tr><td>Hy3</td><td>$0.132</td></tr>"
        "<tr><td>DeepSeek-V4.1-Flash</td><td>$0.14</td></tr>"
        "<tr><td>GLM-5.2</td><td>$1.4</td></tr></table>"
    )
    same, other = pv._tag_and_split_rows(html, "腾讯云混元", ["deepseek-v4.1-flash"])
    check("竞品表格: 同款模型（腾讯也卖 DS）进同款组", len(same) == 1 and "同款" in same[0], str(same))
    check(
        "竞品表格: 同款行仍标明“第三方模型·对方平台价”",
        "[第三方模型·对方平台价]" in same[0],
        str(same),
    )
    check("竞品表格: 对方自研行标 [自研]", any("[自研]" in r for r in other), str(other))
    check(
        "竞品表格: 他人家模型不误标自研",
        any("GLM" in r and "[第三方模型·对方平台价]" in r for r in other),
        str(other),
    )
    same2, _ = pv._tag_and_split_rows(html, "腾讯云混元", ["qwen3.8-max"])
    check("竞品表格: 非同款→不进同款组", same2 == [], str(same2))

    # 竞品价写进回答表格，不应被判为“抄错价”
    official = "| Singapore | $2 | $0.25 | $6 | — | — |"
    competitor = "| 腾讯云混元 | $0.5 | — | $2 | — | — |"
    r_ok = pv.audit_answer_prices(competitor, official, competitor)
    check("审计: 竞品价在白名单内不误报", r_ok["checked"] and r_ok["mismatched"] == [], str(r_ok))
    r_bad = pv.audit_answer_prices(competitor, official)
    check("审计: 不传竞品白名单时竞品价被揪出", "0.5" in r_bad["mismatched"], str(r_bad))

    # 腾讯云风格的纯数字价（单位在表头），回答补 $ 后不应被判 mismatch
    tc_md = "| [第三方模型·对方平台价][同款] | DeepSeek-V4.1-Flash | - | OFF-PEAK | 0.15 | 0.6 | 0.003 | - | - |"
    r_dec = pv.audit_answer_prices("| 腾讯云 | $0.003 |", "", tc_md)
    check("审计: 竞品纯数字价补 $ 后不误报", r_dec["checked"] and r_dec["mismatched"] == [], str(r_dec))


def test_source_visibility():
    """知识库仓库公开可核对：KB 引用也对客户展示，按可信度排序。"""
    print("[6] 来源可见性与排序")
    from app import pipeline

    sources = [
        {"title": "kb", "url": "https://github.com/x/blob/main/maas/qwen.md", "kind": "knowledge"},
        {"title": "off", "url": "https://www.alibabacloud.com/help/en/model-studio/model-pricing", "kind": "official"},
        {"title": "web", "url": "https://example.com/a", "kind": "web"},
    ]
    out = pipeline.order_sources(sources)
    kinds = [s["kind"] for s in out]
    check("来源: 知识库引用不再被过滤（对客户可见）", "knowledge" in kinds, str(kinds))
    check("来源: 排序 官方 > 搜索 > 知识库",
          kinds == ["official", "web", "knowledge"], str(kinds))
    check("来源: 空列表安全", pipeline.order_sources([]) == [])
    check("来源: limit 截断", len(pipeline.order_sources(sources, limit=2)) == 2)
    # 展示上限 3（2026-11-10 用户需求）：多条来源时前端最多显示 3 条，
    # 按可信度官方>搜索>知识取前 3；落库仍是全量不受影响。
    many = [
        {"title": f"w{i}", "url": f"https://e.com/{i}", "kind": "web"} for i in range(6)
    ] + [{"title": "off", "url": "https://off.com", "kind": "official"}]
    out3 = pipeline.order_sources(many)
    check("来源: 展示上限 3 条", len(out3) == 3, str(len(out3)))
    check("来源: 官方优先占位", out3[0]["kind"] == "official", str(out3))
    # 未知 kind 排最后且不丢弃
    out2 = pipeline.order_sources([{"kind": "mystery", "url": "u"}, {"kind": "official", "url": "u2"}])
    check("来源: 未知 kind 兜底排末尾",
          [s["kind"] for s in out2] == ["official", "mystery"], str(out2))


def test_domain_gate():
    """2026-11-10 实测事故：出界题（爱情/股票）BM25 靠高频单字召出 5~6 条无关片段
    并展示为参考来源（"伊斯坦布尔有爱情么"→ 我/的/爱/斯/坦/尔 匹配 Memory-ReAct.md
    score 51，与业务题 45~103 区间重叠，分数阈值无法区分）。修法：域门控。"""
    print("[7] 出界题不检索（域门控）")
    from app import pipeline

    out_of_domain = [
        "我说的是，伊斯坦布尔有爱情么",
        "我喜欢上一个人但不敢表白，怎么办？",
        "现在A股哪些股票值得买？",
        "帮我分析下贵州茅台现在能不能抄底",
        "巴菲特的DCF估值怎么算？",
        "你好",
        "测试",
    ]
    for q in out_of_domain:
        check(f"出界不检索: {q[:16]}", not pipeline.is_domain_question(q))
    in_domain = [
        "qwen3.8-max 的价格是多少",
        "wan3.0-video 支持哪些分辨率",
        "百炼平台上怎么搭建一个多 Agent 协作的应用？",
        "qoder是怎么计费的",
        "帮我算下 100 美元是多少人民币",
        "并发能扛多少",
    ]
    for q in in_domain:
        check(f"业务题仍检索: {q[:16]}", pipeline.is_domain_question(q))
    h_price = [{"role": "user", "content": "qwen3.8-max 的价格是多少"}]
    check("追问无领域词但历史有业务题 → 检索",
          pipeline.is_domain_question("它支持视觉吗", h_price))
    h_love = [{"role": "user", "content": "我喜欢上一个人但不敢表白"}]
    check("爱情历史不误判为业务 → 不检索",
          not pipeline.is_domain_question("那工作呢", h_love))
    # 2026-11-10 追加：股票语境优先于领域关键词——“腾讯和阿里股价”里的“阿里”
    # 是公司不是阿里云，不检索本地 AI 资料，直接交工具循环联网（用户指示）。
    check("股价题含阿里关键词仍不检索", not pipeline.is_domain_question("分析下腾讯和阿里股价"))
    check("投资对比题不检索", not pipeline.is_domain_question("腾讯和阿里的股价对比，哪个更值得投资"))
    check("含型号名的投资题仍检索（AI 话题）",
          pipeline.is_domain_question("qwen3.8-max 值得投资吗"))
    check("混元话题进领域词", pipeline.is_domain_question("混元 Hy4 正式版发布了吗"))


def test_price_kb_gate():
    """2026-12-04 用户指示：定价相关不需要搜索知识库。价格数字只能来自
    verify_price 联网证据；资料片段的定价段常不含所问型号，只白耗 token 并挂一条
    无关引用。混合题 / 产品订阅价 / 无具体型号的问法仍检索。"""
    print("[7b] 纯模型询价题不检索（定价门控）")
    from app import pipeline as pl

    h_price = [{"role": "user", "content": "qwen3.8-omni-flash 价格"},
               {"role": "assistant", "content": "| Singapore | $0.15 |"}]
    for q in ["qwen3.8-omni-flash 价格", "qwen4-max 怎么收费",
              "wan3.0-video 1080P 每秒多少钱", "qwen4-max 和 qwen4-plus 价格对比"]:
        check(f"定价门控: 纯询价不检索: {q[:20]}", pl.is_model_price_only(q))
    check("定价门控: 省略追问不检索（价格。）",
          pl.is_model_price_only("价格。", h_price))
    check("定价门控: 节点追问不检索（新加坡呢）",
          pl.is_model_price_only("新加坡呢", h_price))
    # 仍检索：混合题（知识库要答价格之外的另一半）
    for q in ["qwen4-max 和 qwen4-plus 哪个好，价格多少",
              "qwen4-max 支持缓存吗，缓存价格多少",
              "qwen4-max 价格和限流是多少"]:
        check(f"定价门控: 混合题仍检索: {q[:20]}", not pl.is_model_price_only(q))
    # 仍检索：产品订阅价没有联网工具，只能靠资料片段
    for q in ["qoder多少钱", "qoder 和 kimi k3.1 pro 多少钱"]:
        check(f"定价门控: 产品订阅价仍检索: {q[:20]}", not pl.is_model_price_only(q))
    check("定价门控: 产品名在上一轮仍检索",
          not pl.is_model_price_only("那 kimi-k3.1-pro 呢",
                                     [{"role": "user", "content": "qoder 多少钱"}]))
    # 仍检索：没有具体型号（家族词 / 列举式），资料片段提供在售型号清单
    for q in ["qwen 多少钱", "kimi 最新款价格", "都有哪些模型，价格多少"]:
        check(f"定价门控: 无具体型号仍检索: {q[:20]}", not pl.is_model_price_only(q))
    # 追问窗口只在价格会话内生效：上一轮不是询价时不检索门控不触发
    h_cap = [{"role": "user", "content": "qwen3.8-max 支持哪些地域"}]
    check("定价门控: 非价格会话的追问仍检索",
          not pl.is_model_price_only("新加坡呢", h_cap))
    check("定价门控: 能力追问仍检索",
          not pl.is_model_price_only("它支持视觉吗", h_price))
    # 能力题照旧检索（同域门控口径）
    check("定价门控: 能力题仍检索",
          not pl.is_model_price_only("wan3.0-video 支持哪些分辨率"))


def test_rate_limit_lookup():
    """视频/生图官方限流：HTML 解析、型号归一、类别与地域筛选（离线）。"""
    print("[8] 官方限流查询（视频/生图）")
    from app import rate_limits as rl, tools

    html = """
    <h2>图像与视频生成</h2>
    <h3>千问（Qwen-Image）</h3>
    <div id="panel-新加坡">
      <table>
        <thead>
          <tr><th>模型名称</th><th colspan="2">限流条件</th></tr>
          <tr><th>任务下发接口调用限制</th><th>同时处理中任务数量（并发数）</th></tr>
        </thead>
        <tbody>
          <tr><td>qwen-image-3.0-pro</td><td>5 次/分钟</td><td>同步接口无限制 / 异步接口 10</td></tr>
        </tbody>
      </table>
    </div>
    <div id="panel-华北2-北京">
      <table>
        <thead>
          <tr><th>模型名称</th><th colspan="2">限流条件</th></tr>
          <tr><th>任务下发接口调用限制</th><th>同时处理中任务数量（并发数）</th></tr>
        </thead>
        <tbody>
          <tr><td>qwen-image-3.0</td><td>20 次/分钟</td><td>同步接口无限制 / 异步接口 10</td></tr>
        </tbody>
      </table>
    </div>
    <h3>万相系列</h3>
    <div id="panel-新加坡">
      <table>
        <thead>
          <tr><th>模型名称</th><th colspan="2">限流条件</th></tr>
          <tr><th>每秒钟调用次数（RPS）</th><th>同时处理中任务数量（并发数）</th></tr>
        </thead>
        <tbody>
          <tr><td>wan3.0-video-prime</td><td>5</td><td>5</td></tr>
          <tr><td>wan3.0-video</td><td>5</td><td>5</td></tr>
        </tbody>
      </table>
    </div>
    """

    rows = rl.parse_rate_limit_html(html)
    check("限流解析: 4 条数据行", len(rows) == 4, str(rows))
    check("限流解析: 地域来自 tab panel",
          {r["region"] for r in rows} == {"新加坡", "华北2（北京）"},
          str({r["region"] for r in rows}))

    img = rl.lookup_rate_limits(rows, model="qwen image 3.0 pro")
    check("限流型号归一: qwen image 3.0 pro",
          img["matched_models"] == ["qwen-image-3.0-pro"], str(img["matched_models"]))
    img_md = rl.format_evidence(img, "https://example.com/rate-limit", "2026-11-10 20:00")
    check("限流证据: 生图 RPM 与异步并发原样保留",
          "任务下发接口调用限制 | 5 次/分钟" in img_md
          and "同步接口无限制 / 异步接口 10" in img_md, img_md)

    video = rl.lookup_rate_limits(rows, model="wan3.0 prime")
    check("限流型号归一: wan3.0 prime → wan3.0-video-prime",
          video["matched_models"] == ["wan3.0-video-prime"], str(video["matched_models"]))
    bare = rl.lookup_rate_limits(rows, model="wan3.0")
    check("限流泛型号: 裸 wan3.0 同时返回标准版与 Prime",
          {r["model"] for r in bare["rows"]} == {"wan3.0-video", "wan3.0-video-prime"},
          str(bare["matched_models"]))
    video_md = rl.format_evidence(video, "https://example.com/rate-limit", "2026-11-10 20:00")
    check("限流证据: 视频 RPS 与并发两项都在",
          "每秒钟调用次数（RPS） | 5" in video_md
          and "同时处理中任务数量（并发数） | 5" in video_md, video_md)
    check("限流证据: 不套用 LLM 默认额度",
          "3,000 万 TPM" not in video_md and "20,000 万 RPM" not in video_md, video_md)

    beijing = rl.lookup_rate_limits(rows, model="qwen-image-3.0", region="北京")
    check("限流地域筛选: 北京",
          bool(beijing["rows"]) and {r["region"] for r in beijing["rows"]} == {"华北2（北京）"},
          str(beijing["rows"]))

    generic = rl.lookup_rate_limits(rows, category="video")
    check("限流泛问: 未指定型号时按官方页结果返回",
          {r["model"] for r in generic["rows"]} == {"wan3.0-video", "wan3.0-video-prime"},
          str(generic["matched_models"]))
    check("限流无命中: 不编造数字，返回未找到说明",
          "官方限流页未找到" in rl.lookup_rate_limits(rows, model="not-a-model")["note"])

    names = [t["function"]["name"] for t in tools.TOOLS]
    check("限流工具已注册到 function calling", "get_model_rate_limit" in names, str(names))
    schema = next(t for t in tools.TOOLS if t["function"]["name"] == "get_model_rate_limit")
    check("限流工具: category 枚举 video/image",
          schema["function"]["parameters"]["properties"]["category"]["enum"] == ["video", "image"])


def test_asr():
    """ASR 语音识别（qwen-audio-3.1-asr-flash）：payload 构造与端点推导。"""
    print("[8] ASR payload 与端点推导")
    from app import asr

    check("ASR: 主模型 3.1 优先", asr.ASR_MODELS[0] == "qwen-audio-3.1-asr-flash")
    check("ASR: 兜底 3.0", asr.ASR_MODELS[1] == "qwen-audio-3.0-asr-flash")

    p0 = asr.build_payload("qwen-audio-3.1-asr-flash", "QUJD")
    check("ASR: 无上下文仅一条 user 音频消息", len(p0["input"]["messages"]) == 1)
    check("ASR: 音频 data URI 前缀",
          p0["input"]["messages"][0]["content"][0]["input_audio"]["data"]
          == "data:audio/wav;base64,QUJD")
    check("ASR: format/sample_rate 参数",
          p0["parameters"] == {"format": "wav", "sample_rate": 16000})

    p1 = asr.build_payload("qwen-audio-3.1-asr-flash", "QUJD", context="上一段文本")
    check("ASR: 上下文作为 assistant 消息置首",
          p1["input"]["messages"][0]["role"] == "assistant"
          and p1["input"]["messages"][0]["content"][0]["text"] == "上一段文本")
    check("ASR: 含音频的 user 消息置末",
          p1["input"]["messages"][-1]["content"][0].get("input_audio") is not None)
    # 上下文截断到 400 字符（qwen-audio 上下文增强协议限制）
    p2 = asr.build_payload("m", "QUJD", context="字" * 500)
    check("ASR: 上下文截断 400 字",
          len(p2["input"]["messages"][0]["content"][0]["text"]) == 400)

    import os
    os.environ["DASHSCOPE_BASE_URL"] = "https://llm-xxx.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
    check("ASR: workspace 端点推导",
          asr._generation_endpoint().endswith("/api/v1/services/aigc/multimodal-generation/generation")
          and "/compatible-mode" not in asr._generation_endpoint())
    os.environ["DASHSCOPE_BASE_URL"] = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    check("ASR: 标准域名端点推导",
          asr._generation_endpoint().startswith("https://dashscope.aliyuncs.com/api/v1/"))
    del os.environ["DASHSCOPE_BASE_URL"]


def test_pipeline_wiring():
    """端到端（mock LLM/工具/检索）：工具循环两轮接线、审计与落库一致。

    v3：mock stream_chat 第一轮产出 verify_price 工具调用，第二轮产出正文；
    mock tools.execute_tool 返回官方证据。验证：工具被执行、消息正确回填、
    done.price_audit 与落库一致、sources 同时含 knowledge 与 official。
    """
    print("[8] 管线端到端接线（mock 工具循环）")
    import types
    from app import pipeline, tools

    official = (
        "| Region | 输入价格<br>(Input) | 缓存输入价格<br>(Cache Input) | 输出价格<br>(Output) | 显式缓存创建 5m<br>(Cache Write) | 显式缓存创建 1h<br>(Cache Write) | 备注 |\n"
        "|---|---|---|---|---|---|\n"
        "| Singapore | $2 | $0.25 | $6 | $2.5 | — |\n"
    )

    class FakeIdx:
        def search(self, q, top_k=6):
            return [{"text": "x", "title": "qwen", "relpath": "maas/qwen.md"}]

    tool_calls_seen: list[dict] = []

    async def fake_execute_tool(name, arguments):
        tool_calls_seen.append({"name": name, "arguments": arguments})
        return {
            "content": "### 官方定价页证据（权威）\n" + official,
            "sources": [{"title": "off", "url": "https://www.alibabacloud.com/x", "kind": "official"}],
            "price_status": "official",
            "official_md": official,
            "competitor_md": "",
        }

    captured = {}

    def fake_insert(**kw):
        captured.clear()
        captured.update(kw)
        return 1

    async def drive(answer_text):
        """首轮（带工具）产出 tool_calls；拿证据后的轮次产出正文。"""
        call_args_seen: list[list[dict]] = []

        async def fake_stream(messages, tools=None, **kw):
            call_args_seen.append([dict(m) for m in messages])
            if tools and len(call_args_seen) == 1:
                yield ("think", "需要查价")
                yield (
                    "tool_calls",
                    [{"id": "call_0", "name": "verify_price",
                      "arguments": '{"model": "qwen3.8-max"}'}],
                )
            else:
                yield ("text", answer_text)

        pipeline.stream_chat = fake_stream
        evs = []
        async for ev in pipeline.stream_answer("qwen3.8-max 价格", [], "s1"):
            evs.append(ev)
        return evs, call_args_seen

    saved = {k: getattr(pipeline, k) for k in
             ("get_index", "stream_chat", "is_price_question",
              "needs_model_clarify", "store", "fx")}
    saved_tool = tools.execute_tool
    pipeline.get_index = lambda: FakeIdx()
    pipeline.is_price_question = lambda q, h=None: True
    pipeline.needs_model_clarify = lambda q, h=None: False
    pipeline.store = types.SimpleNamespace(insert_answer=fake_insert)
    pipeline.fx = types.SimpleNamespace(
        is_fx_question=lambda q: False, is_pure_rate_query=lambda q: False
    )

    async def no_unlisted(m, competitor="", region="", search_web=True):
        return {"unlisted": [], "sources_ok": True}  # 未上架预判不联网

    saved["verify_price_for"] = pipeline.verify_price_for
    pipeline.verify_price_for = no_unlisted
    tools.execute_tool = fake_execute_tool
    try:
        # 照抄官方表 → 工具被调、审计 ok、落库一致
        evs, call_args = asyncio.run(drive("价格如下：\n" + official))
        done = next(e for e in evs if e["type"] == "done")
        srcs = [e for e in evs if e["type"] == "sources"]
        check("接线: verify_price 工具被调用",
              tool_calls_seen and tool_calls_seen[0]["name"] == "verify_price",
              str(tool_calls_seen))
        check("接线: 共两轮 LLM 调用（工具轮+收尾轮）", len(call_args) == 2, str(len(call_args)))
        check("接线: 第二轮消息含 assistant(tool_calls) 与 role:tool 回填",
              any(m.get("role") == "tool" for m in call_args[1])
              and any(m.get("tool_calls") for m in call_args[1]),
              str([m.get("role") for m in call_args[1]]))
        check("接线: 最后一轮不带 tools（强制收尾，tools=None）",
              len(call_args) == 2, "fake_stream 靠 tools 分流，若第三轮仍带工具会再发起调用")
        check("接线: 照抄 → done.price_audit=ok", done.get("price_audit") == "ok", str(done))
        check("接线: done.price_status=official", done.get("price_status") == "official", str(done))
        check("接线: 落库 price_audit 与 done 一致", captured.get("price_audit") == "ok")
        all_src = [s for e in srcs for s in e["sources"]]
        # 纯模型询价题不检索知识库（2026-12-04）：价格只走 verify_price 联网证据
        check("接线: 纯价格题不注入知识库引用",
              not any(s["kind"] == "knowledge" for s in all_src), str(all_src))
        check("接线: 工具来源随第二次 sources 事件下发",
              any(s["kind"] == "official" for s in all_src))
        tool_status = [e for e in evs if e.get("stage") == "tool"]
        check("接线: 工具执行推送 status 事件", len(tool_status) == 1, str(tool_status))

        # 抄错价格 → done.price_audit=mismatch:82
        tool_calls_seen.clear()
        evs2, _ = asyncio.run(drive(official.replace("| $6 |", "| $82 |")))
        done2 = next(e for e in evs2 if e["type"] == "done")
        check("接线: 抄错 → done.price_audit=mismatch",
              done2.get("price_audit") == "mismatch:82", str(done2))
        check("接线: mismatch 落库一致", captured.get("price_audit") == "mismatch:82")
    finally:
        for k, v in saved.items():
            setattr(pipeline, k, v)
        tools.execute_tool = saved_tool


def test_pipeline_usage_cost_gate():
    """用量截图成本题：只开放核价/计算/汇率，必须走到 calculate_token_cost。

    mock 第一轮 verify_price、第二轮 calculate_token_cost；拿到 calculated_md 后
    应提前收尾，不再进入自由文本生成轮，最终答案由代码直接输出成品表。
    """
    print("[8b] 用量截图成本题硬闸门（mock 工具循环）")
    import types
    from app import pipeline, tools

    official = (
        "| Region | 输入价格<br>(Input) | 缓存输入价格<br>(Cache Input) | 输出价格<br>(Output) | 显式缓存创建 5m<br>(Cache Write) | 显式缓存创建 1h<br>(Cache Write) | 备注 |\n"
        "|---|---|---|---|---|---|\n"
        "| Singapore | $1.5 | $0.075 | $4.5 | $1.875 | $3 | — |"
    )
    calculated = (
        "### Token 成本测算（Singapore · 确定性计算）\n\n"
        "| 模型 | 非缓存输入 tokens | 缓存输入 tokens | 输出 tokens | 非缓存输入费用 (USD) |"
        " 缓存输入费用 (USD) | 输出费用 (USD) | 小计 (USD) |\n"
        "|---|---:|---:|---:|---:|---:|---:|---:|\n"
        "| qwen4-max | 465,468,500 | 23,953,611,124 | 344,621,570 |"
        " $698.20 | $1,796.52 | $1,550.80 | $4,045.52 |"
    )

    class FakeIdx:
        def search(self, q, top_k=6):
            return [{"text": "x", "title": "qwen", "relpath": "maas/qwen.md"}]

    stream_calls: list[dict] = []
    captured: dict = {}

    async def fake_stream(messages, tools=None, **kw):
        stream_calls.append({"messages": [dict(m) for m in messages], "tools": tools})
        if len(stream_calls) == 1:
            yield ("think", "先核价")
            yield (
                "tool_calls",
                [{"id": "call_0", "name": "verify_price",
                  "arguments": '{"model": "qwen4-max"}'}],
            )
        elif len(stream_calls) == 2:
            yield ("think", "再计算")
            yield (
                "tool_calls",
                [{"id": "call_1", "name": "calculate_token_cost",
                  "arguments": '{"region": "Singapore", "items": []}'}],
            )
        else:
            yield ("text", "不应到达的自由文本")

    async def fake_execute_tool(name, arguments):
        if name == "verify_price":
            return {
                "content": "### 官方定价页证据（权威）\n" + official,
                "sources": [{"title": "off", "url": "https://x", "kind": "official"}],
                "price_status": "official",
                "official_md": official,
                "competitor_md": "",
            }
        if name == "calculate_token_cost":
            return {"content": calculated, "calculated_md": calculated}
        return {"content": ""}

    def fake_insert(**kw):
        captured.clear()
        captured.update(kw)
        return 1

    saved = {k: getattr(pipeline, k) for k in ("get_index", "stream_chat", "store")}
    saved_tool = tools.execute_tool
    pipeline.get_index = lambda: FakeIdx()
    pipeline.stream_chat = fake_stream
    pipeline.store = types.SimpleNamespace(insert_answer=fake_insert)
    tools.execute_tool = fake_execute_tool
    async def drive():
        evs = []
        async for ev in pipeline.stream_answer(
            "看看多少钱", [], "cost-session",
            images=["data:image/png;base64,xxx"],
        ):
            evs.append(ev)
        return evs

    try:
        evs = asyncio.run(drive())
    finally:
        for k, v in saved.items():
            setattr(pipeline, k, v)
        tools.execute_tool = saved_tool

    deltas = "".join(e["text"] for e in evs if e["type"] == "delta")
    done = next(e for e in evs if e["type"] == "done")
    tool_names = {
        t["function"]["name"]
        for t in (stream_calls[0]["tools"] or [])
    }
    trace_names = [t["name"] for t in captured.get("tool_trace", [])]

    check("成本闸门: system prompt 附加硬约束",
          "用量截图测算" in stream_calls[0]["messages"][0]["content"],
          stream_calls[0]["messages"][0]["content"][:200])
    check("成本闸门: 只开放核价/计算/汇率工具",
          tool_names == {"verify_price", "calculate_token_cost", "get_fx_rate"},
          str(tool_names))
    check("成本闸门: 必须走到 calculate_token_cost",
          trace_names == ["verify_price", "calculate_token_cost"], str(trace_names))
    check("成本闸门: 拿到成品表后提前收尾（不进自由文本轮）",
          len(stream_calls) == 2, str(len(stream_calls)))
    check("成本闸门: 最终答案由代码直接渲染成品表",
          "按官方单价与原始整数 tokens 计算" in deltas and "$4,045.52" in deltas,
          deltas[:300])
    check("成本闸门: 不输出自由文本成本",
          "不应到达的自由文本" not in deltas and "不应到达的自由文本" not in captured.get("answer", ""),
          captured.get("answer", "")[:300])
    check("成本闸门: image_count 落库", captured.get("image_count") == 1)
    check("成本闸门: done 仍携带审计状态", done.get("price_status") == "official", str(done))


def test_store_price_audit():
    """price_audit 列：新库写入、老库自动迁移、统计/导出。"""
    print("[7] price_audit 存储与迁移")
    import sqlite3
    from app import store

    with tempfile.TemporaryDirectory() as td:
        orig = store.get_db_path
        store.get_db_path = lambda: Path(td) / "t.db"
        try:
            store.init_db()
            a1 = store.insert_answer("s1", "Q1", "A1", [], "official", "m", 100,
                                     price_audit="mismatch:0.82")
            store.insert_answer("s2", "Q2", "A2", [], "official", "m", 100,
                                price_audit="ok")
            store.insert_answer("s3", "Q3", "A3", [], "", "m", 100)
            trace = [{"name": "calculate_token_cost", "arguments": "{}",
                      "status": "ok", "latency_ms": 12}]
            hist = [{"role": "user", "content": "看看多少钱"}]
            a4 = store.insert_answer("s4", "Q4", "A4", [], "official", "m", 100,
                                     tool_trace=trace, history=hist, image_count=1)
            s = store.stats()
            check("price_audit: 统计 mismatch 计数=1", s.get("price_audit_mismatch") == 1, str(s))
            items = {it["id"]: it for it in store.list_answers()}
            check("price_audit: 落库值可回读", items[a1]["price_audit"] == "mismatch:0.82")
            check("price_audit: 未审计默认空串", items[a1 + 2]["price_audit"] == "")
            check("审计列: tool_trace_json 可回读",
                  json.loads(items[a4]["tool_trace_json"])[0]["name"] == "calculate_token_cost",
                  str(items[a4].get("tool_trace_json")))
            check("审计列: history_json 可回读",
                  json.loads(items[a4]["history_json"])[0]["content"] == "看看多少钱",
                  str(items[a4].get("history_json")))
            check("审计列: image_count 可回读", items[a4]["image_count"] == 1)
            csv_text = store.export_csv()
            check("price_audit: CSV 含表头与值",
                  "price_audit" in csv_text and "mismatch:0.82" in csv_text)
            check("审计列: CSV 含工具轨迹与图片数",
                  "tool_trace" in csv_text and "image_count" in csv_text
                  and "calculate_token_cost" in csv_text)
        finally:
            store.get_db_path = orig

    # 老库（无 price_audit 列）→ init_db 自动 ALTER TABLE 补列
    with tempfile.TemporaryDirectory() as td:
        dbp = Path(td) / "old.db"
        conn = sqlite3.connect(dbp)
        conn.execute(
            "CREATE TABLE answers (id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " session_id TEXT, question TEXT, answer TEXT, sources_json TEXT,"
            " price_status TEXT, llm_model TEXT, latency_ms INTEGER, created_at TEXT,"
            " feedback TEXT, feedback_reason TEXT, feedback_at TEXT)"
        )
        conn.commit()
        conn.close()
        orig = store.get_db_path
        store.get_db_path = lambda: dbp
        try:
            store.init_db()  # 应补 price_audit / thinking / client_ip / 审计列等
            aid = store.insert_answer("s", "Q", "A", [], "official", "m", 1,
                                      price_audit="mismatch:1.23")
            row = store.list_answers()[0]
            check("price_audit: 老库迁移后可写可读",
                  row["id"] == aid and row["price_audit"] == "mismatch:1.23", str(row))
            check("审计列: 老库迁移后默认值",
                  row["tool_trace_json"] == "[]" and row["history_json"] == "[]"
                  and row["image_count"] == 0, str(row))
        finally:
            store.get_db_path = orig


def test_usage_capture():
    """模型用量与结束原因采集：流解析 → 管线跨轮累加 → 落库/老库迁移。

    这是模型评测（单题成本、任务是否真正完成）的采集点；全程离线。"""
    import os
    import sqlite3
    import types
    from app import llm, pipeline, store, tools

    print("[17] token 用量与 finish_reason 采集")

    # ── 1. llm.stream_chat：usage 块（choices 为空）在空块跳过之前读取；
    #       末块 delta=null 也要读到 finish_reason ──
    def chunk(choices=(), usage=None):
        return types.SimpleNamespace(choices=choices, usage=usage)

    def choice(delta=None, finish_reason=None):
        return types.SimpleNamespace(delta=delta, finish_reason=finish_reason)

    usage_obj = types.SimpleNamespace(
        prompt_tokens=1200, completion_tokens=300, total_tokens=1500,
        prompt_tokens_details=types.SimpleNamespace(cached_tokens=800),
        completion_tokens_details=types.SimpleNamespace(reasoning_tokens=200),
    )
    seen_kwargs: dict = {}

    class FakeCompletions:
        async def create(self, **kw):
            seen_kwargs.update(kw)

            async def gen():
                yield chunk(choices=(choice(types.SimpleNamespace(
                    content="你好", reasoning_content=None, tool_calls=None)),))
                yield chunk(choices=(choice(None, "length"),))
                yield chunk(usage=usage_obj)
            return gen()

    saved_client, saved_cfg = llm._client, llm.get_llm_config
    llm._client = types.SimpleNamespace(
        chat=types.SimpleNamespace(completions=FakeCompletions()))
    # 配置也打桩：stream_chat 先校验 key，不能依赖运行环境里恰好有密钥
    llm.get_llm_config = lambda: {"api_key": "offline-placeholder", "base_url": "", "model": "m"}
    try:
        kinds = asyncio.run(_drain(llm.stream_chat([{"role": "user", "content": "hi"}])))
    finally:
        llm._client, llm.get_llm_config = saved_client, saved_cfg

    check("流解析: 请求带 stream_options.include_usage",
          seen_kwargs.get("stream_options") == {"include_usage": True}, str(seen_kwargs.get("stream_options")))
    check("流解析: 正文增量照常产出", ("text", "你好") in kinds, str(kinds))
    check("流解析: choices 为空的 usage 块被采集",
          ("usage", {"prompt_tokens": 1200, "cached_tokens": 800,
                     "completion_tokens": 300, "reasoning_tokens": 200}) in kinds, str(kinds))
    check("流解析: delta=null 的末块仍读到 finish_reason", kinds[-1] == ("finish", "length"), str(kinds[-1]))

    # ── 2. pipeline：工具循环各轮用量累加；任一轮 length 即标截断；快路径无用量 ──
    official = ("| Region | 输入价格<br>(Input) | 缓存输入价格<br>(Cache Input) | 输出价格<br>(Output) "
                 "| 显式缓存创建 5m<br>(Cache Write) | 显式缓存创建 1h<br>(Cache Write) | 备注 |\n"
                 "|---|---|---|---|---|---|---|\n"
                 "| Singapore | $1.00 | $0.10 | $4.00 | $0.20 | - |\n")
    rounds = []
    captured: dict = {}

    async def fake_execute_tool(name, arguments):
        return {
            "content": "### 官方定价页证据（权威）\n" + official,
            "sources": [{"title": "off", "url": "https://www.alibabacloud.com/x", "kind": "official"}],
            "price_status": "official",
            "official_md": official,
            "competitor_md": "",
        }

    def make_stream(first_finish: str):
        async def fake_stream(messages, tools=None, **kw):
            rounds.append(1)
            if len(rounds) == 1:
                yield ("usage", {"prompt_tokens": 1000, "cached_tokens": 100,
                                "completion_tokens": 50, "reasoning_tokens": 40})
                yield ("finish", first_finish)
                yield ("tool_calls", [{"id": "call_0", "name": "verify_price",
                                     "arguments": '{"model": "qwen3.8-max"}'}])
            else:
                yield ("text", "价格如下：\n" + official)
                yield ("usage", {"prompt_tokens": 1500, "cached_tokens": 0,
                                "completion_tokens": 200, "reasoning_tokens": 150})
                yield ("finish", "stop")
        return fake_stream

    def fake_insert(**kw):
        captured.clear()
        captured.update(kw)
        return 1

    class FakeIdx:
        def search(self, q, top_k=6):
            return []

    saved = {k: getattr(pipeline, k) for k in
             ("get_index", "stream_chat", "is_price_question",
              "needs_model_clarify", "store", "fx")}
    saved_tool = tools.execute_tool
    pipeline.get_index = lambda: FakeIdx()
    pipeline.is_price_question = lambda q, h=None: True
    pipeline.needs_model_clarify = lambda q, h=None: False
    pipeline.store = types.SimpleNamespace(insert_answer=fake_insert)
    pipeline.fx = types.SimpleNamespace(
        is_fx_question=lambda q: False, is_pure_rate_query=lambda q: False
    )

    async def no_unlisted(m, competitor="", region="", search_web=True):
        return {"unlisted": [], "sources_ok": True}  # 未上架预判不联网

    saved["verify_price_for"] = pipeline.verify_price_for
    pipeline.verify_price_for = no_unlisted
    tools.execute_tool = fake_execute_tool
    # 桩必须先于任何 drive 装好：否则走真实客户端（离线套件不得打 API）
    pipeline.stream_chat = make_stream("tool_calls")

    async def drive(question):
        evs = []
        async for ev in pipeline.stream_answer(question, [], "usage-session"):
            evs.append(ev)
        return evs

    try:
        # 正常收尾：两轮用量相加，finish_reason 取末轮
        rounds.clear()
        evs = asyncio.run(drive("qwen3.8-max 价格"))
        done = next(e for e in evs if e["type"] == "done")
        want = {"prompt_tokens": 2500, "cached_tokens": 100,
                "completion_tokens": 250, "reasoning_tokens": 190}
        check("管线: 工具循环各轮用量累加（落库）",
              captured.get("usage") == want, str(captured.get("usage")))
        check("管线: done 事件携带同样的用量", done.get("usage") == want, str(done.get("usage")))
        check("管线: 正常收尾 finish_reason=stop", done.get("finish_reason") == "stop"
              and captured.get("finish_reason") == "stop", str(done.get("finish_reason")))

        # 中间轮被截断：末轮 stop 也要保持 length（任务未完成不能当正常回答）
        rounds.clear()
        pipeline.stream_chat = make_stream("length")
        evs = asyncio.run(drive("qwen3.8-max 价格"))
        done = next(e for e in evs if e["type"] == "done")
        check("管线: 任一轮截断即标 finish_reason=length",
              done.get("finish_reason") == "length" and captured.get("finish_reason") == "length",
              str(done.get("finish_reason")))

        # 快路径（缺型号反问）不经 LLM：不伪造用量，保持 NULL / ''
        rounds.clear()
        pipeline.stream_chat = make_stream("tool_calls")
        pipeline.needs_model_clarify = lambda q, h=None: True
        evs = asyncio.run(drive("多少钱"))
        done = next(e for e in evs if e["type"] == "done")
        check("管线: 快路径未经 LLM 不调模型且无用量",
              not rounds and "usage" not in done and captured.get("usage") is None
              and captured.get("finish_reason") == "", str(captured.get("usage")))
    finally:
        for k, v in saved.items():
            setattr(pipeline, k, v)
        tools.execute_tool = saved_tool

    # ── 3. store：老库迁移补列后用量可写可读；未采到为 NULL；导出带新列 ──
    with tempfile.TemporaryDirectory() as td:
        dbp = Path(td) / "old.db"
        conn = sqlite3.connect(dbp)
        conn.execute(
            "CREATE TABLE answers (id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " session_id TEXT, question TEXT, answer TEXT, sources_json TEXT,"
            " price_status TEXT, llm_model TEXT, latency_ms INTEGER, created_at TEXT,"
            " feedback TEXT, feedback_reason TEXT, feedback_at TEXT)"
        )
        conn.commit()
        conn.close()
        orig = store.get_db_path
        store.get_db_path = lambda: dbp
        try:
            store.init_db()  # 应补 token / finish_reason 列
            store.insert_answer("s", "Q", "A", [], "official", "m", 1,
                                usage={"prompt_tokens": 2500, "cached_tokens": 100,
                                       "completion_tokens": 250, "reasoning_tokens": 190},
                                finish_reason="stop")
            store.insert_answer("s", "Q2", "A2", [], "", "m", 1)
            row, row2 = store.list_answers()[1], store.list_answers()[0]
            check("用量落库: 老库迁移后可写可读",
                  (row["prompt_tokens"], row["cached_tokens"],
                   row["completion_tokens"], row["reasoning_tokens"], row["finish_reason"])
                  == (2500, 100, 250, 190, "stop"), str(row))
            check("用量落库: 未采到保持 NULL 而非 0（0 会被当成零成本）",
                  row2["prompt_tokens"] is None and row2["finish_reason"] == "", str(row2))
            csv_text = store.export_csv()
            check("用量落库: CSV 导出含 token 列",
                  all(k in csv_text.splitlines()[0] for k in
                      ("prompt_tokens", "cached_tokens", "completion_tokens",
                       "reasoning_tokens", "finish_reason")), csv_text.splitlines()[0])
        finally:
            store.get_db_path = orig


def _drain(agen):
    async def inner():
        return [x async for x in agen]
    return inner()


def test_fx():
    """实时汇率：解析、意图识别、用户自报优先（踩记录 id=225~230）。"""
    from app import fx

    sina = 'var hq_str_USDCNY="17:49:00,6.6711,6.6713,6.6722,40,6.6700,6.6720,6.6680,6.6713,人民币,2026-11-06";'
    fxrate = 'var hq_str_fx_susdcny="17:49:00,6.6711,6.6713,6.6680,40.0,6.6700,6.6720";'
    check("汇率解析: 新浪 USDCNY 取买卖中间价", abs((fx.parse_sina(sina) or 0) - 6.6712) < 1e-6, str(fx.parse_sina(sina)))
    check("汇率解析: 新浪 fx_susdcny 同格式", abs((fx.parse_sina(fxrate) or 0) - 6.6712) < 1e-6)
    check("汇率解析: 非报价响应返回 None", fx.parse_sina('v_pv_none_match="1";') is None)
    qq = 'v_whUSDCNY="310~人民币~USDCNY~6.6710~0~20261106210926~6.6680~6.6700";'
    check("汇率解析: 腾讯 whUSDCNY 取当前价", abs((fx.parse_qq(qq) or 0) - 6.671) < 1e-6, str(fx.parse_qq(qq)))
    check("汇率解析: 腾讯非报价响应返回 None", fx.parse_qq('v_pv_none_match="1";') is None)
    check(
        "汇率解析: CFETS 中间价取 records[0]",
        abs((fx.parse_chinamoney({"records": [{"date": "2026-11-06", "values": ["6.7168"]}]}) or 0) - 6.7168) < 1e-6,
    )
    check("汇率解析: 超区间值被丢弃", fx.parse_sina('var hq_str_USDCNY="1,240,240,1";') is None)
    check(
        "汇率兜底源: exchangerate-api JSON",
        abs((fx.parse_exchangerate_api({"rates": {"CNY": 7.0712}}) or 0) - 7.0712) < 1e-6,
    )
    check("汇率意图: 查询实时汇率命中", fx.is_fx_question("查询下实时汇率"))
    check("汇率意图: 兑人民币命中", fx.is_fx_question("1.65 美金兑人民币多少"))
    check("汇率意图: 普通价格题不误触", not fx.is_fx_question("qwen3.8-max 多少钱"))
    check(
        "汇率意图: 币种共现但无“汇率”字样也要触发",
        fx.is_fx_question("北京的1.65美金相当于12RMB*0.45的几折？"),
    )
    check("汇率意图: 只提美元不算汇率题", not fx.is_fx_question("qwen3.8-max 的美元价格"))
    check("纯查汇率: 能走直接回答", fx.is_pure_rate_query("查询下实时汇率"))
    check("纯查汇率: 带计算不定为纯查询", not fx.is_pure_rate_query("1.65 美金按汇率是多少人民币 12 元打几折"))
    # v3：用户自报汇率交工具循环处理（模型按 prompt 规则以用户为准），
    # user_given_rate 已删；这里验证快路径不会把带计算的问法当成纯查询直答
    check("纯查汇率: 自报汇率+计算不走快路径",
          not fx.is_pure_rate_query("实时汇率是6.6704，1.65美元是多少人民币"))
    ev = fx.evidence_md({"rate": 6.6712, "source": "新浪财经", "at": "2026-11-06T17:49:00+08:00"})
    check("汇率证据: 含汇率与换算规则", "6.6712" in ev and "换算规则" in ev)
    check("汇率直接回答: 给出汇率与来源", "6.6712" in fx.direct_answer({"rate": 6.6712, "source": "新浪财经", "at": "2026-11-06T17:49:00+08:00"}))


def test_vendor_report():
    """供应商报告解析器：阻塞判定/证据提取/非阻塞排除/消息组装（离线合成 fixture）"""
    from app import vendor_report as vr

    fixture = (
        '<div class="overview-item"><span class="overview-label">模型 ID</span>'
        '<span class="overview-value">test-model</span></div>'
        '<div class="overview-item"><span class="overview-label">平台 / 供应商</span>'
        '<span class="overview-value">Aliyun(hk)</span></div>'
        '<summary class="template-group-heading"><strong>标准模版</strong>'
        '<span class="status bad">阻塞性 · 必须全部通过</span><span>通过 1 / 2</span></summary>'
        '<div class="case-group-heading"><strong>缓存检测</strong><span>2 个用例</span></div>'
        '<details class="case"><span class="name">用例A缓存</span>'
        '<span class="status bad">未通过 · 通过率 0%</span>'
        '<h5>请求体</h5><pre>{&quot;model&quot;:&quot;test-model&quot;,'
        '&quot;prompt_cache_options&quot;:{&quot;ttl&quot;:&quot;1H&quot;}}</pre>'
        '<h5>响应体</h5><pre>{&quot;usage&quot;:{&quot;prompt_tokens_details&quot;:{&quot;cached_tokens&quot;:0}}}</pre>'
        '<h5>断言</h5><ul class="asserts"><li class="bad">[失败] cache_write_tokens 缺失</li></ul>'
        '</details>'
        '<details class="case"><span class="name">用例B通过</span>'
        '<span class="status ok">通过 · 通过率 100%</span>'
        '<h5>断言</h5><ul class="asserts"><li class="ok">[通过] http_status 200</li></ul>'
        '</details>'
        '<summary class="template-group-heading"><strong>思考开关</strong>'
        '<span class="status ok">拓展能力 · 仅统计</span><span>通过 0 / 1</span></summary>'
        '<details class="case"><span class="name">非阻塞思考</span>'
        '<span class="status bad">未通过</span>'
        '<h5>断言</h5><ul class="asserts"><li class="bad">[失败] reasoning_content 意外存在</li></ul>'
        '</details>'
    )
    p = vr.parse_report(fixture)
    check("报告解析: meta 模型ID", p["meta"].get("模型 ID") == "test-model")
    check("报告解析: meta 平台", p["meta"].get("平台 / 供应商") == "Aliyun(hk)")
    check("报告解析: 阻塞组计数 1/2", p["stats"]["blocking_passed"] == 1 and p["stats"]["blocking_total"] == 2)
    check("报告解析: 仅阻塞组失败计入", p["stats"]["failure_count"] == 1)
    check("报告解析: 失败用例名", p["blocking_failures"][0]["name"] == "用例A缓存")
    check("报告解析: 非阻塞失败被排除", all(f["name"] != "非阻塞思考" for f in p["blocking_failures"]))
    check("报告解析: 失败断言原文", "cache_write_tokens" in p["blocking_failures"][0]["failed_assertions"][0])
    check("报告解析: 请求保留关键参数", "1H" in p["blocking_failures"][0]["request"] and "prompt_cache_options" in p["blocking_failures"][0]["request"])
    check("报告解析: 响应保留 usage", "cached_tokens" in p["blocking_failures"][0]["response"])
    bg = {g["name"]: g["blocking"] for g in p["groups"]}
    check("报告解析: 阻塞标志正确", bg.get("标准模版") is True and bg.get("思考开关") is False)
    check("报告解析: 概览含模型与计数", "test-model" in vr.summary_text(p) and "1/2" in vr.summary_text(p))
    msgs = vr.build_messages(p)
    check("报告解析: 消息组装 system+user", len(msgs) == 2 and msgs[0]["role"] == "system" and msgs[1]["role"] == "user")
    check("报告解析: 方法论入 system", "三层核对" in msgs[0]["content"])
    check("报告解析: 证据入 user", "用例A缓存" in msgs[1]["content"])
    check("报告解析: 空报告零失败", vr.parse_report("")["stats"]["failure_count"] == 0)
    only_nb = fixture.split('<summary class="template-group-heading"><strong>思考开关')[1]
    only_nb = '<summary class="template-group-heading"><strong>思考开关' + only_nb
    check("报告解析: 纯非阻塞报告零失败", vr.parse_report(only_nb)["stats"]["failure_count"] == 0)


def test_vendor_report_generality():
    """通用性加固：请求保留所有顶层参数(新模型 novel 参数不丢)+知识卡分厂商覆盖+格式守卫"""
    from app import vendor_report as vr
    # 含旧白名单外的新模型参数（Qwen enable_search / GLM do_sample / top_p / 自定义）
    req = ('{"model":"qwen4.0","enable_search":true,"do_sample":false,"top_p":0.8,'
           '"custom_flag":"x","messages":[{"role":"user","content":"hi"}],'
           '"tools":[{"function":{"name":"f1"}},{"function":{"name":"f2"}}]}')
    comp = vr._compact_request(req)
    check("通用: 保留 enable_search", "enable_search" in comp)
    check("通用: 保留 do_sample", "do_sample" in comp)
    check("通用: 保留 top_p", "top_p" in comp)
    check("通用: 保留 novel custom_flag", "custom_flag" in comp)
    check("通用: tools 收敛计数+名称", "tools_count" in comp and "f1" in comp)
    check("通用: messages 仍预览", "user" in comp)
    # 超长字符串值截断（避免单个大参数挤占上下文）
    lc = vr._compact_request('{"model":"m","big":"' + ("A" * 500) + '"}')
    check("通用: 超长字符串截断", len(lc) < 400 and "…" in lc)
    # 知识卡分厂商覆盖 + 通用方法论声明
    sp = vr.REPORT_SYSTEM_PROMPT
    check("知识卡: 含 Qwen 段", "Qwen" in sp and "enable_search" in sp)
    check("知识卡: 含 GLM 段", "GLM" in sp and "finish_reason" in sp)
    check("知识卡: 含 DeepSeek 段", "DeepSeek" in sp)
    check("知识卡: 非穷举+厂商识别声明", "非穷举" in sp and "厂商识别" in sp)
    # 格式守卫：含标记但无有效分组 → groups 空（server 据此提示格式不识别）
    check("格式守卫: 残缺报告 groups 空", vr.parse_report('<summary class="template-group-heading">残缺</summary>')["groups"] == [])
    # focus：用户随报告上传的补充关注点注入 user 消息
    pmin = {"meta": {"模型 ID": "m"}, "stats": {"blocking_passed": 0, "blocking_total": 1, "failure_count": 1},
            "blocking_failures": [{"name": "c", "top_group": "g", "sub_group": "s",
                                   "failed_assertions": [], "request": "", "response": ""}], "groups": []}
    mf = vr.build_messages(pmin, "重点看缓存命中")
    check("focus: 注入用户关注点", "重点看缓存命中" in mf[1]["content"] and "用户补充关注点" in mf[1]["content"])
    check("focus: 空 focus 不注入", "用户补充关注点" not in vr.build_messages(pmin)[1]["content"])


def test_ecs_price():
    """ECS 服务器询价：归一/请求结构/证据渲染/快路径排除（不联网）"""
    print("[19] ECS 服务器询价")
    from app import ecs_price as ep
    from app import price_verifier as pv
    from app import tools

    # 型号/地域归一
    check("ECS 型号归一: 补 ecs. 前缀", ep.normalize_instance("g9i.large") == "ecs.g9i.large")
    check("ECS 型号归一: 大写/裸金属", ep.normalize_instance("ECS.EBMG9AE.48XLARGE") == "ecs.ebmg9ae.48xlarge")
    check("ECS 型号归一: 缺规格段拒绝", ep.normalize_instance("g9i") is None)
    check("ECS 地域归一: 乌兰察布", ep.normalize_region("乌兰察布") == ("cn-wulanchabu", "华北6（乌兰察布）"))
    check("ECS 地域归一: 香港/HK/id", ep.normalize_region("HK")[0] == "cn-hongkong" and ep.normalize_region("cn-hongkong")[0] == "cn-hongkong")
    check("ECS 地域归一: 未知拒绝", ep.normalize_region("火星") is None)

    # 地域动态兜底：纯函数匹配 + mock 拉取（不联网）
    entries = [("ap-southeast-8", "马来西亚（柔佛州）"),
               ("ap-southeast-3", "马来西亚（吉隆坡）"),
               ("ap-southeast-7", "泰国（曼谷）")]
    check("ECS 动态地域: id 精确命中", ep._match_region("ap-southeast-7", entries) == ("ap-southeast-7", "泰国（曼谷）"))
    check("ECS 动态地域: 包含匹配 曼谷", ep._match_region("曼谷", entries) == ("ap-southeast-7", "泰国（曼谷）"))
    check("ECS 动态地域: 多命中返候选不猜", ep._match_region("马来西亚", entries) == entries[:2])
    check("ECS 动态地域: 未命中返 None", ep._match_region("火星", entries) is None)

    # getCommodity 地域表解析：POC/单测地域过滤
    sample = {"data": {"components": {"vm_region_no": {"vm_region_no": [
        {"value": "ap-southeast-8", "text": "马来西亚（柔佛州）"},
        {"value": "cn-wulanchabu-acdr-ut-1", "text": "China (Ulanqab) POC"},
        {"value": "ap-southeast-7-oxs", "text": "Thailand (Bangkok) OXS"},
        {"value": "", "text": "脏数据"},
    ]}}}}
    check("ECS 地域解析: 正常抽取+POC/OXS/脏数据过滤",
          ep._parse_region_entries(sample) == [("ap-southeast-8", "马来西亚（柔佛州）")])
    check("ECS 地域解析: 空响应不炸", ep._parse_region_entries({}) == [])

    fetch_calls = []

    async def fake_fetch(client):
        fetch_calls.append(1)
        return entries
    orig_fetch = ep._fetch_region_entries
    ep._fetch_region_entries = fake_fetch
    ep._region_entries, ep._region_cache_ts = [], 0.0
    try:
        async def resolve(raw):
            return await ep._resolve_region_dynamic(raw, None)
        check("ECS 动态兜底: 静态未命中→拉取匹配", asyncio.run(resolve("曼谷")) == ("ap-southeast-7", "泰国（曼谷）"))
        check("ECS 动态兜底: 缓存生效不重拉", asyncio.run(resolve("柔佛州"))[0] == "ap-southeast-8" and len(fetch_calls) == 1)
        try:
            asyncio.run(resolve("马来西亚"))
            check("ECS 动态兜底: 多命中招 LookupError", False)
        except LookupError as e:
            check("ECS 动态兜底: 多命中招 LookupError", "吉隆坡" in str(e) and "柔佛" in str(e))
        try:
            asyncio.run(resolve("火星"))
            check("ECS 动态兜底: 真不存在招 LookupError", False)
        except LookupError as e:
            check("ECS 动态兜底: 真不存在招 LookupError", "未找到" in str(e))
    finally:
        ep._fetch_region_entries = orig_fetch
        ep._region_entries, ep._region_cache_ts = [], 0.0

    # 请求结构两个必踩坑：family 属性 + vm_os 组件
    body = ep._build_body("ecs.g9i.large", "cn-wulanchabu", 1, 0)
    comps = {c["componentCode"]: c for c in body["configurations"][0]["components"]}
    it_props = {p["code"]: p["value"] for p in comps["instance_type"]["instanceProperty"]}
    check("ECS 请求: instance_type_family 必带", it_props.get("instance_type_family") == "ecs.g9i")
    check("ECS 请求: vm_os 组件必带", "vm_os" in comps)
    check("ECS 请求: 默认无盘", "systemdisk" not in comps)
    check("ECS 请求: 含盘时带 systemdisk",
          "systemdisk" in {c["componentCode"] for c in ep._build_body("ecs.g9i.large", "cn-wulanchabu", 1, 40)["configurations"][0]["components"]})

    # 证据渲染（mock 询价与规格目录，不联网）：数字与审计白名单闭环
    async def fake_query(client, instance, region_id, duration, disk_gib):
        base = {"instance_type": 32.29 if duration == 1 else 271.25}
        if disk_gib:
            base["systemdisk"] = 6.69 if duration == 1 else 74.28
        return base

    async def fake_catalog(client):
        return {"ecs.g9i.large": {"cpuCoreCount": 2, "memorySize": "8",
                                   "physicalProcessorModel": "Intel(R) Xeon(R) 6982P-C"}}
    orig, orig_cat = ep._query_one, ep._fetch_spec_catalog
    ep._query_one, ep._fetch_spec_catalog = fake_query, fake_catalog
    try:
        r = asyncio.run(ep.query_ecs_price("g9i.large", "乌兰察布"))
        md = r.get("evidence_md", "")
        check("ECS 证据: 月度刊例价 $32.29 两位小数", "$32.29" in md and "$32.290" not in md)
        check("ECS 证据: 年度成本×12 代码预算", "$387.48" in md)
        check("ECS 证据: 配置列换行 vCPU/内存+CPU型号", "2 vCPU / 8 GiB<br>Intel Xeon 6982P-C" in md)
        check("ECS 证据: 规格与地域换行", "ecs.g9i.large<br>华北6（乌兰察布）" in md)
        check("ECS 证据: 四列表头", "| 规格 · 地域 | 配置 | 月度刊例价 | 年度成本（×12） |" in md)
        check("ECS 证据: 包年实付与折合月价入说明", "$271.25" in md and "$22.60" in md)
        check("ECS 证据: 附计算器链接", ep.CALCULATOR_URL in md)
        check("ECS 证据: sources 为 official", r["sources"][0]["kind"] == "official")
        audit = pv.audit_answer_prices(md, md)
        check("ECS 审计: 逐字搬运无 mismatch", audit["checked"] and not audit["mismatched"])
        r_disk = asyncio.run(ep.query_ecs_price("ecs.g9i.large", "乌兰察布", 40))
        check("ECS 证据: 含盘合计代码预算", "$38.98" in r_disk["evidence_md"])
    finally:
        ep._query_one, ep._fetch_spec_catalog = orig, orig_cat
    # 配置列：目录优先，缺失时后缀降级，判不出不猜
    amd = {"cpuCoreCount": 8, "memorySize": "16", "physicalProcessorModel": "AMD EPYC 9T95 192-Core"}
    check("ECS 配置列: 目录含 AMD 型号换行", ep._spec_cell("ecs.c9ae.2xlarge", amd) == "8 vCPU / 16 GiB<br>AMD EPYC 9T95 192-Core")
    check("ECS 配置列: 小数内存去尾零", ep._spec_cell("ecs.t1.xsmall", {"cpuCoreCount": 1, "memorySize": "0.5"}).startswith("1 vCPU / 0.5 GiB"))
    check("ECS 配置列: 目录缺失降级倚天", "倚天" in ep._spec_cell("ecs.c8y.4xlarge", None))
    check("ECS 配置列: 未知后缀不猜厂商", ep._spec_cell("ecs.sn1ne.large", None) == "—")
    err = asyncio.run(ep.query_ecs_price("bad-spec", "乌兰察布"))
    check("ECS 错误路径: 非法型号不联网直接引导", "error" in err)

    # 快路径排除守卫（正负例成对：ECS 题不被缺型号反问劫持，本职反问不受影响）
    check("ECS 守卫: 入口 chip 问法不反问", not pv.needs_model_clarify("乌兰察布 ecs.g9i.large 服务器包月多少钱？"))
    check("ECS 守卫: 裸规格口语不反问", not pv.needs_model_clarify("g9i.large 乌兰察布多少钱"))
    check("ECS 守卫: 泛问服务器不反问", not pv.needs_model_clarify("阿里云服务器多少钱"))
    check("分享守卫: 报价出链接不反问", not pv.needs_model_clarify("把刚才两个报价生成一个可转发的链接，方便我发给客户"))
    check("ECS 守卫: 模型缺型号仍反问", pv.needs_model_clarify("新加坡节点模型价格是多少"))
    check("ECS 守卫: 百炼计费仍反问", pv.needs_model_clarify("百炼怎么收费"))

    # 检索门控：纯 ECS 询价不检索 maas（无关引用噪声），混合题/新话题仍检索
    from app import pipeline as pl
    h_ecs = [{"role": "user", "content": "乌兰察布 ecs.g9i.large 服务器包月多少钱？"},
             {"role": "assistant", "content": "$32.29/月"}]
    check("ECS 门控: 裸规格询价不检索", pl.is_ecs_price_only("g9i.4xlarge 新加坡多少钱"))
    check("ECS 门控: chip 问法不检索", pl.is_ecs_price_only("乌兰察布 ecs.g9i.large 服务器包月多少钱？"))
    check("ECS 门控: 省略追问不检索", pl.is_ecs_price_only("那香港的 ebmg9ae.48xlarge 呢？", h_ecs))
    check("ECS 门控: 报价出链接不检索", pl.is_ecs_price_only("把刚才两个报价生成一个可转发的链接", h_ecs))
    check("ECS 门控: 模型价格仍检索", not pl.is_ecs_price_only("qwen3.8-max 多少钱", h_ecs))
    check("ECS 门控: 模型话题仍检索", not pl.is_ecs_price_only("视频模型多少钱", h_ecs))
    check("ECS 门控: 混合题仍检索", not pl.is_ecs_price_only("ECS 上部署大模型怎么选，多少钱"))
    check("ECS 门控: 非价格 ECS 题仍检索", not pl.is_ecs_price_only("ecs.g9i 支持哪些地域"))

    # 工具注册
    names = {t["function"]["name"] for t in tools.TOOLS}
    check("ECS 工具: schema 已注册", "get_ecs_price" in names)
    schema = next(t["function"] for t in tools.TOOLS if t["function"]["name"] == "get_ecs_price")
    check("ECS 工具: 必填 instance_type+region", set(schema["parameters"]["required"]) == {"instance_type", "region"})
    check("ECS 工具: 状态提示已配", "ECS" in tools.status_of("get_ecs_price"))

    # ECS 分享卡片：汇总计算/换行渲染/全链路 mock（不联网不传 OSS）
    from app import share_card as sc
    mk = lambda inst, label, c1, c12, qty: {
        "ok": True, "instance": inst, "region_label": label,
        "spec": "2 vCPU / 8 GiB<br>Intel", "compute1": c1, "compute12": c12,
        "avg12": round(c12 / 12, 2), "disk1": 0.0, "disk_gib": 0, "quantity": qty}
    quote = sc.build_ecs_quote_md([mk("ecs.a.large", "柔佛", 100.0, 800.0, 17),
                                   mk("ecs.b.large", "乌兰察布", 50.0, 400.0, 12)])
    check("ECS 卡片: 月度总计代码计算", "$2,300.00" in quote)
    check("ECS 卡片: 年度总计×12", "$27,600.00" in quote)
    check("ECS 卡片: 台数总计", "**29**" in quote)
    check("ECS 卡片: 包年实付汇总入说明", "$18,400.00" in quote)
    card = sc.render_ecs_card(quote, "2026-11-18 12:00")
    check("ECS 卡片: <br> 还原为真换行", "<br>Intel" in card and "&lt;br&gt;" not in card)
    check("ECS 卡片: 不附模型限流备注", "TPM" not in card)

    async def fake_struct(it, reg, disk=0):
        if it == "bad":
            return {"ok": False, "error": "规格无法识别"}
        return mk(it, "柔佛", 100.0, 800.0, 1)
    orig_struct = ep.query_ecs_price_struct
    orig_cfg, orig_put = sc.get_oss_config, sc._put_and_sign
    ep.query_ecs_price_struct = fake_struct
    sc.get_oss_config = lambda: {"key_id": "x", "key_secret": "y", "prefix": "t/",
                                 "bucket": "b", "endpoint": "e"}
    sc._put_and_sign = lambda cfg, key, h: ("https://example.com/card", "2026-11-19 12:00")
    try:
        r = asyncio.run(sc.make_ecs_share_link([
            {"instance_type": "ecs.a.large", "region": "柔佛", "quantity": 17}]))
        check("ECS 卡片链路: 返回 url 与条目", r.get("url") == "https://example.com/card"
              and "×17" in r["items"][0])
        r2 = asyncio.run(sc.make_ecs_share_link([
            {"instance_type": "ecs.a.large", "region": "柔佛"},
            {"instance_type": "bad", "region": "柔佛"}]))
        check("ECS 卡片链路: 任一条失败整体不出卡", "error" in r2 and "未生成卡片" in r2["error"])
    finally:
        ep.query_ecs_price_struct = orig_struct
        sc.get_oss_config, sc._put_and_sign = orig_cfg, orig_put
    share_schema = next(t["function"] for t in tools.TOOLS
                        if t["function"]["name"] == "make_price_share_link")
    check("ECS 卡片工具: ecs_items 已注册且不强制 model",
          "ecs_items" in share_schema["parameters"]["properties"]
          and "required" not in share_schema["parameters"])

    # git 超时降级守卫：TimeoutExpired 不得穿透 ensure_knowledge 跳过索引构建
    # （线上 kb_chunks=0 事故回归）
    from app import knowledge as kn
    import subprocess as sp
    orig_run = kn.subprocess.run
    def raise_timeout(*a, **kw):
        raise sp.TimeoutExpired(cmd="git pull", timeout=180)
    kn.subprocess.run = raise_timeout
    try:
        r = kn._run_git(["pull", "--ff-only"])
        check("git 守卫: 超时转普通失败不抛异常", r.returncode == 124 and "超时" in r.stderr)
    finally:
        kn.subprocess.run = orig_run
    def raise_oserr(*a, **kw):
        raise OSError("git not found")
    kn.subprocess.run = raise_oserr
    try:
        check("git 守卫: OSError 转普通失败", kn._run_git(["status"]).returncode == 127)
    finally:
        kn.subprocess.run = orig_run


def main():
    print("=" * 56)
    print("阿里小可爱AI问答助手 — 离线自测套件")
    print("=" * 56)
    test_price_verifier_units()
    test_media_main_page_rows()
    test_catalog_media_res_from_type()
    test_table_render_and_followup()
    test_region_fallback_and_usage_cost()
    test_price_parsing_offline()
    test_cache_catalog_and_attribution()
    test_catalog_primary_source()
    test_knowledge_retrieval()
    test_store()
    test_guide_lookup()
    test_model_clarify()
    test_price_audit()
    test_followup_anchor_and_competitor()
    test_source_visibility()
    test_domain_gate()
    test_price_kb_gate()
    test_rate_limit_lookup()
    test_asr()
    test_pipeline_wiring()
    test_pipeline_usage_cost_gate()
    test_store_price_audit()
    test_usage_capture()
    test_fx()
    test_vendor_report()
    test_vendor_report_generality()
    test_ecs_price()
    print("-" * 56)
    print(f"结果: {PASS} 通过 / {FAIL} 失败")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
