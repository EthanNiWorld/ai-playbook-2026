"""AI 安全护栏商品开通 — BSS 查询 / 开通（中国站）

背景（2026-12-02）：中国站账号调用 query_guard_pro_ec / response_guard_pro_ec 报
  408 you haven't activated the commodity:lvwang_guardrail_public_intl
  而同账号同接入点下 _pro / _hp 返回 200，说明 _pro_ec 归属另一商品。

阶段：
  check     只读：DescribePricingModule 查询指定 ProductType 的审核类型（moderationType）组件清单
  activate  开通：CreateInstance 按量付费开通指定 ProductType（开通免费，调用才计费）

用法：
  python activate_guardrail_commodity.py check  [ProductType ...]   默认查 cn 与 intl 两个
  python activate_guardrail_commodity.py activate <ProductType> [moderationType=text_guard_advanced]

凭证从工作区根 .env 读取（Aliyun-AccessKey-ID / Aliyun-AccessKey-Secret），禁止硬编码；
该 AK 需具备 bss:* 相关权限（如 AliyunBSSOrderAccess）。输出不打印密钥、UID、实例 ID。
接入点可用环境变量 BSS_ENDPOINT 覆盖（如 business.ap-southeast-1.aliyuncs.com 国际站 BSS）；
密钥变量名可用 GUARDRAIL_AK_ENV / GUARDRAIL_SK_ENV 覆盖（默认 Aliyun-AccessKey-ID / -Secret）。

2026-12-02 实测（中国站 BSS）：lvwang_guardrail_public_cn 可查到 39 个审核类型，无任何
「入华」类组件；lvwang_guardrail_public_intl 返回 ProductNotFind，即国内站商品目录中不存在，
*_guard_pro_ec 无法在国内站开通，详见 probe_pro_ec_chatid_results_20261202.md。

同日国际站 BSS 复测：lvwang_guardrail_public_intl 可查到（仅按量，组件 Region / log_analysis），
但 CreateInstance 返回 InvalidParameter "CommodityCode is not supported"，即该商品不能用 API 开通，
需走国际站购买页；本脚本的 activate 阶段对它无效，仅对 lvwang_guardrail_public_cn 有效。
"""
import os
import sys

from alibabacloud_bssopenapi20171214.client import Client as BssClient
from alibabacloud_bssopenapi20171214 import models as bss_models
from alibabacloud_tea_openapi.models import Config

ENV_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")
if os.path.exists(ENV_PATH):
    with open(ENV_PATH) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ[k.strip()] = v.strip()

AK = os.getenv(os.getenv("GUARDRAIL_AK_ENV", "Aliyun-AccessKey-ID"), "").strip()
SK = os.getenv(os.getenv("GUARDRAIL_SK_ENV", "Aliyun-AccessKey-Secret"), "").strip()

ENDPOINT = os.getenv("BSS_ENDPOINT", "business.aliyuncs.com")  # 中国站 BSS 接入点
PRODUCT_CODE = "lvwang"
PRODUCT_TYPES = ["lvwang_guardrail_public_cn", "lvwang_guardrail_public_intl"]
DEFAULT_TYPES = list(PRODUCT_TYPES)

bss = BssClient(Config(access_key_id=AK, access_key_secret=SK, endpoint=ENDPOINT))


def phase_check(types, only_mod_type=True):
    """只读：列出各 ProductType 的审核类型（moderationType 取值），对比 cn 与 intl 是否都可订

    only_mod_type=False 时同时打印其余属性（日志分析、检测用量）与 ModuleList。
    """
    for pt in types:
        print(f"\n{'=' * 20} DescribePricingModule ProductType={pt} ({ENDPOINT}) {'=' * 20}")
        try:
            r = bss.describe_pricing_module(bss_models.DescribePricingModuleRequest(
                product_code=PRODUCT_CODE, product_type=pt, subscription_type="PayAsYouGo"))
            body = r.body.to_map()
        except Exception as e:
            print(f"  ❌ {type(e).__name__}: code={getattr(e, 'code', '?')} "
                  f"msg={str(getattr(e, 'message', e))[:200]}")
            continue
        print(f"  Code={body.get('Code')} Success={body.get('Success')} Message={body.get('Message')}")
        data = body.get("Data") or {}
        attrs = (data.get("AttributeList") or {}).get("Attribute") or []
        for attr in attrs:
            code = attr.get("Code") or "?"
            if only_mod_type and code != "moderationType":
                continue
            vals = (attr.get("Values") or {}).get("AttributeValue") or []
            print(f"  [{code}] {attr.get('Name')}  共 {len(vals)} 项")
            if code == "moderationType":
                for v in vals:
                    flag = "" if "cb" in (v.get("Value") or "") else "  ← 国内（非出海）"
                    print(f"     {v.get('Value', '?'):<42s} {v.get('Name', '')}{flag}")
            else:
                for v in vals:
                    print(f"     {v.get('Value', '?')}  {v.get('Type', '')}")
        if not only_mod_type:
            mods = (data.get("ModuleList") or {}).get("Module") or []
            for m in mods:
                print(f"  Module {m.get('ModuleCode')} ({m.get('ModuleName')}) {m.get('Currency')} "
                      f"配置={((m.get('ConfigList') or {}).get('ConfigList'))}")


def phase_activate(pt, kv_params):
    """开通：按量付费开通指定 ProductType（开通免费）

    kv_params: 组件列表 ["code=value", ...]；为空时用国内站默认组件
    moderationType=text_guard_advanced + totalCount=1。
    """
    param_cls = getattr(bss_models, "CreateInstanceRequestParameter", None)
    if param_cls is None:
        raise SystemExit("❌ 当前 SDK 无 CreateInstanceRequestParameter，需升级 alibabacloud-bssopenapi")
    kvs = list(kv_params) or ["moderationType=text_guard_advanced", "totalCount=1"]
    param = []
    for kv in kvs:
        code, _, value = kv.partition("=")
        if not code or not value:
            raise SystemExit(f"❌ 组件参数格式应为 code=value，收到: {kv}")
        param.append(param_cls(code=code, value=value))
    shown = ", ".join(kvs)
    print(f"\n{'=' * 20} CreateInstance ProductType={pt} [{shown}] ({ENDPOINT}) {'=' * 20}")
    try:
        r = bss.create_instance(bss_models.CreateInstanceRequest(
            product_code=PRODUCT_CODE, product_type=pt, subscription_type="PayAsYouGo",
            period=1, parameter=param))
        body = r.body.to_map()
    except Exception as e:
        print(f"  ❌ {type(e).__name__}: code={getattr(e, 'code', '?')} "
              f"msg={str(getattr(e, 'message', e))[:300]}")
        return
    data = body.get("Data") or {}
    print(f"  Code={body.get('Code')} Success={body.get('Success')} Message={body.get('Message')}")
    # 不打印 InstanceId / OrderId 等账号资源标识，只打印是否成功
    print(f"  是否返回实例: {'是' if data.get('InstanceId') else '否'}  "
          f"是否返回订单: {'是' if data.get('OrderId') else '否'}")


if __name__ == "__main__":
    if not AK or not SK:
        print(f"❌ .env 缺少 {os.getenv('GUARDRAIL_AK_ENV', 'Aliyun-AccessKey-ID')} / "
              f"{os.getenv('GUARDRAIL_SK_ENV', 'Aliyun-AccessKey-Secret')}（或对应值为空）")
        raise SystemExit(1)
    print(f"BSS 接入点: {ENDPOINT}")
    phase = sys.argv[1] if len(sys.argv) > 1 else "check"
    if phase == "check":
        types = sys.argv[2:] or DEFAULT_TYPES
        phase_check(types)
    elif phase == "check-all":
        types = sys.argv[2:] or DEFAULT_TYPES
        phase_check(types, only_mod_type=False)
    elif phase == "activate":
        if len(sys.argv) < 3:
            raise SystemExit("用法: activate <ProductType> [code=value ...]")
        phase_activate(sys.argv[2], sys.argv[3:])
    else:
        raise SystemExit(f"未知阶段: {phase}，可选: check/check-all/activate")
