"""人物一致性向量区分度标定：qwen3-vl-embedding 能否当确定性硬门。

判据（沿用 presale eval-based-loop 的口径）：只有当「同一人不同场景」与
「不同人 / 无人场景」之间存在稳定且足够大的间隔，才允许把余弦相似度当硬门；
否则只能作信息项，人物一致性交由 VLM judge 判。

运行：.venv/bin/python -u scripts/probe_identity_calib.py
"""
import base64
import io
import json
import os
import subprocess
import sys

import requests
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402

OUT = config.RUNS_DIR
R5 = os.path.join(OUT, "run_005_20261209_112149")
R14 = os.path.join(OUT, "run_014_20261208_010510")
R3 = os.path.join(OUT, "run_003_20261209_100128")
R15 = os.path.join(OUT, "run_015_20261208_010510")
PROBE = os.path.join(config.PROBES_DIR, "oneshot_20261209_111325")
ORG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "org_file")
TMP = "/tmp/sdp_calib"
NATIVE = config.NATIVE_BASE_URL.rstrip("/")
H = {"Authorization": f"Bearer {config.API_KEY}"}
MODEL = os.getenv("EMBED_MODEL", "qwen3-vl-embedding")

os.makedirs(TMP, exist_ok=True)


def norm_img(path, max_side=512):
    """统一转 ≤512px JPEG，避免 mime/尺寸差异污染相似度。"""
    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=88)
    return base64.b64encode(buf.getvalue()).decode()


def grab(video, ts, tag):
    """从视频抽单帧（不是拼图，避免拼图级语义主导向量）。"""
    dst = os.path.join(TMP, f"{tag}.jpg")
    subprocess.run(["ffmpeg", "-y", "-ss", str(ts), "-i", video, "-frames:v", "1",
                    "-vf", "scale=512:-2", "-q:v", "3", dst],
                   capture_output=True, check=True)
    return dst


def embed(path):
    body = {"model": MODEL, "input": {"contents": [{"image": f"data:image/jpeg;base64,{norm_img(path)}"}]}}
    r = requests.post(f"{NATIVE}/services/embeddings/multimodal-embedding/multimodal-embedding",
                      headers=H, json=body, timeout=120)
    out = r.json()
    embs = (out.get("output") or {}).get("embeddings") or []
    if r.status_code != 200 or not embs:
        raise RuntimeError(f"embed fail HTTP {r.status_code}: {str(out.get('message'))[:150]}")
    return embs[0]["embedding"]


def cos(a, b):
    import math
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


# 素材分组：label -> (期望关系, 路径)
v5 = os.path.join(R5, "scene_1_take0.mp4")
items = [
    ("A_anchor", "anchor", os.path.join(R5, config.CHARREF_GENERATED)),
    # 同一人（run_005 角色）不同场景/构图
    ("A_f01", "same", grab(v5, 1, "a_f01")),
    ("A_f05", "same", grab(v5, 5, "a_f05")),
    ("A_f10", "same", grab(v5, 10, "a_f10")),
    ("A_f15", "same", grab(v5, 15, "a_f15")),
    ("A_f20", "same", grab(v5, 20, "a_f20")),
    ("A_last", "same", os.path.join(R5, config.WORK_SUBDIR, "scene_1_lastframe.jpg")),
    ("A_poster", "same", os.path.join(R5, "poster.png")),
    # 不同人（run_014 Tina 一组）
    ("T_ref", "diff", os.path.join(R14, config.CHARREF_UPLOADED)),
    ("T_org", "diff", os.path.join(ORG, "female_lead_tina.png")),
    ("T_s1", "diff", os.path.join(R14, f"scene_1_shot1{config.STILL_LEAD_SUFFIX}")),
    ("T_s2", "diff", os.path.join(R14, f"scene_2_shot2{config.STILL_LEAD_SUFFIX}")),
    ("T_s3", "diff", os.path.join(R14, f"scene_3_shot3{config.STILL_LEAD_SUFFIX}")),
    ("T_s4", "diff", os.path.join(R14, f"scene_4_shot4{config.STILL_LEAD_SUFFIX}")),
    # 其他不同人
    ("C_301", "diff", os.path.join(R3, "custom_01.jpg")),
    ("C_302", "diff", os.path.join(R3, "custom_02.jpg")),
    ("C_1501", "diff", os.path.join(R15, "custom_01.jpg")),
    # 无人场景 / 道具
    ("N_ref2", "noperson", os.path.join(PROBE, "ref_2.png")),
    ("N_img", "noperson", os.path.join(ORG, "image.png")),
]

print(f"model={MODEL}  素材 {len(items)} 张")
vecs, meta = {}, []
for name, rel, path in items:
    if not os.path.isfile(path):
        print(f"  跳过 {name}: 缺 {path}")
        continue
    try:
        vecs[name] = embed(path)
        meta.append((name, rel, path))
    except Exception as e:
        print(f"  失败 {name}: {type(e).__name__} {str(e)[:120]}")

anchor = vecs.get("A_anchor")
rows = []
for name, rel, path in meta:
    if name == "A_anchor":
        continue
    rows.append((cos(anchor, vecs[name]), name, rel))
rows.sort(reverse=True)

print(f"\n== anchor=run_005/{config.CHARREF_GENERATED} 的余弦相似度（降序）==")
print(f"{'sim':>7}  {'name':<10} {'expect':<9}")
for sim, name, rel in rows:
    print(f"{sim:7.4f}  {name:<10} {rel:<9}")

by = {}
for sim, name, rel in rows:
    by.setdefault(rel, []).append(sim)
print("\n== 分组统计 ==")
for rel, vals in by.items():
    print(f"{rel:<9} n={len(vals)} min={min(vals):.4f} max={max(vals):.4f} mean={sum(vals) / len(vals):.4f}")
same = by.get("same", [])
diff = by.get("diff", [])
if same and diff:
    gap = min(same) - max(diff)
    print(f"\n间隔（same 最小 - diff 最大）= {gap:+.4f}")
    print("结论：" + ("可作硬门（存在正间隔）" if gap > 0 else "不可作硬门（无间隔/重叠）→ 仅作信息项"))
    print(f"建议阈值（若可作硬门）：{(min(same) + max(diff)) / 2:.4f}")

json.dump({"model": MODEL,
           "rows": [{"name": n, "expect": r, "sim": round(s, 4)} for s, n, r in rows],
           "stats": {k: {"n": len(v), "min": round(min(v), 4), "max": round(max(v), 4),
                         "mean": round(sum(v) / len(v), 4)} for k, v in by.items()}},
          open(os.path.join(TMP, "identity_calib.json"), "w"), ensure_ascii=False, indent=2)
print(f"\n明细已写 {TMP}/identity_calib.json")
