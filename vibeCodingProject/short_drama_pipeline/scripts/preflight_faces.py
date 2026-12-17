"""参考图 pre-flight（人物一致性前置检查）。

为什么不用人脸检测库：本项目依赖只有 requests / pillow / fastapi / uvicorn /
python-dotenv，没有 numpy / opencv。引入 opencv / mediapipe / insightface 会带来
几十 MB 依赖与模型文件，而 pre-flight 需要的只是「几张脸、大致在哪、能不能看清」，
用已有的 qwen4-max 多模态看图出结构化 JSON 即可；裁剪对坐标精度宽容（按脸框
中心 + 固定倍数外扩成头肩构图），坐标偏差几个百分点不影响可用性。

两个子命令：
  scan    IMG [IMG ...]   人数 / 人脸框 / 正脸 / 清晰 / 遮挡 / 全身服饰 → 报告
                          --crop 时按所有脸框的并集裁一张头部近照（补人脸像素，
                          见 README 要点 12）；--verify 时把近照再数一次人数，
                          不符即告警（防切脸或带进邻座半张脸）
                          --expect N 时校验人数，不符即判不通过
  compare BEFORE AFTER    改造前后是否同一人（VLM 主观粗筛，抓明显走样）
                          逐项判发型/年龄/脸型，默认采样 3 次投票（单次实测会漏检）
  complete IMG --spec "..." --out OUT.jpg
                          遮挡部位补全：把参考图里看不见的部位补成指定样式并锁定，
                          补全后自动过 compare 闸门（补全不得改变长相）
  scene   分镜.json --images 图1 图2 ...
                          提交视频前的场景可实现性闸门：L1 本地确定性检查
                          （台词时长 / 镜头密度 / 服饰关键词）+ L2 VLM 语义检查
                          （年代冲突 / 服饰不完整 / 道具缺失 / 人数矛盾）

局限（必须知道）：
- VLM 给的坐标不精确、可能漏检或幻觉，故裁剪用宽容外扩，且人数与 --expect 不符
  时只拦下转人工，不自动放行。
- compare 只能抓明显走样（换发型、改年龄、换脸），不能替代人脸 embedding 度量。
- 清晰度/正脸是 VLM 主观判断，非标定过的客观指标。

用法：
  .venv/bin/python scripts/preflight_faces.py scan org_file/example_a.jpg --crop
  .venv/bin/python scripts/preflight_faces.py scan a.jpg b.jpg --expect 3
  .venv/bin/python scripts/preflight_faces.py compare modern_90s_B.jpg modern_90s_A.jpg
"""
import argparse
import json
import os
import re
import sys

from PIL import Image, ImageOps

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from bailian_client import BailianAsyncClient
from llm_client import Qwen4MaxClient

OUT_DIR = os.path.join(config.PROBES_DIR, "preflight")

SCAN_QUESTION = (
    "这是一张短剧参考图。请数清画面中有几个清晰可辨的人脸，并逐人给出信息，"
    "输出严格 JSON（不要 markdown 代码块、不要多余文字），结构如下：\n"
    '{"count": 人数, "faces": [{"bbox": [x1, y1, x2, y2], "frontal": true/false, '
    '"clear": true/false, "occluded": true/false, "hair": "发型发色", '
    '"top": "上衣", "bottom": "下装", "shoes": "鞋", "visible": "全身/半身/仅头部"}]}\n'
    "要求：\n"
    "1) bbox 是【整个头部（含头发与下巴）】的外接框，坐标为相对整张图的归一化整数，"
    "取值范围 0-1000，原点在左上角，x 向右、y 向下；不要包含肩膀以下。\n"
    "2) clear 表示面部清晰（不模糊、不因运动或失焦糊掉）；occluded 表示脸部被手、"
    "物体或其他人遮挡；frontal 表示正面或接近正面（侧脸/低头/仰头为 false）。\n"
    "3) 服饰只描述图里看得见的部分，看不见的写「未可见」，不要猜测。\n"
    "4) 人数只算人脸清晰可辨的人；背景里模糊的人影不计入。"
)

COMPARE_QUESTION = (
    "第一张图与第二张图是同一组人物的改造前后对照（第二张由第一张经 AI 改造而来）。"
    "请逐人逐项判断第二张图里的人是否仍是第一张图里的同一个人，输出严格 JSON：\n"
    '{"count_before": 人数, "count_after": 人数, "people": [{'
    '"before": "图1中的位置描述", "after": "图2中的位置描述", '
    '"hair_style_same": true/false, "hair_style_diff": "发式差异（一致则填空串）", '
    '"bangs_same": true/false, "bangs_diff": "刘海差异（一致则填空串）", '
    '"age_before": "约N岁", "age_after": "约N岁", "age_same": true/false, '
    '"face_same": true/false, "face_diff": "脸型五官差异（一致则填空串）", '
    '"same_person": true/false, "diff": "一句话差异"}], "summary": "一句话结论"}\n'
    "逐项判据（四项独立判，不要因为一项差就整体否定或整体放过）：\n"
    "1) hair_style_same：发式是否一致——指头发的束放方式与长度"
    "（扎起/披散/马尾/辫子/寸头/长短）。改造允许改服饰与背景，但发式不应变。硬性项。\n"
    "2) bangs_same：刘海的形状与覆盖度是否一致（有无刘海、齐刘海/碎发/中分）。"
    "刘海多寡的轻微变化不算走样，只作提醒。\n"
    "3) age_same：估计两人年龄感，相差 2 岁以上即 false。\n"
    "4) face_same：脸型、五官比例是否一致。\n"
    "5) same_person：hair_style_same、age_same、face_same 三项都 true 才 true；"
    "任一项 false 则 false。bangs_same 不参与 same_person。\n"
    "服饰与背景的差异是改造的预期结果，不算走样——不要因为服饰/背景变化判 false。\n"
    "单纯的表情变化（如大笑变严肃）本身不算走样，"
    "但若同时伴随年龄感或脸型变化，对应项必须判 false。\n"
    "人数变化时如实填 count_before / count_after，不要强行配对。"
)

# 改造/编辑副作用闸门的逐项特征（用于多次采样投票）。
# 第三位 blocking：是否压 same 判定。发式/年龄/脸型变了才是走样；
# 刘海多寡的轻微变化只提醒——2026-12-13 实测 E 变体被 2/3 判走样，
# 抽图目视实为扎低马尾+碎发+发卡，与原图一致，属「刘海多寡」与「发式变化」
# 混在同一项造成的误杀。
_WALK_KEYS = (("发式", "hair_style_same", "hair_same", True),
              ("刘海", "bangs_same", None, False),
              ("年龄", "age_same", None, True),
              ("脸型", "face_same", None, True))


def _load(path):
    """读图并做 EXIF 方向校正（与流水线其它环节同口径）。"""
    return ImageOps.exif_transpose(Image.open(path)).convert("RGB")


def _px(bbox, w, h):
    """归一化 0-1000 坐标 → 像素坐标，并 clamp 到图内。"""
    x1, y1, x2, y2 = bbox
    return (max(0, int(x1 / 1000 * w)), max(0, int(y1 / 1000 * h)),
            min(w, int(x2 / 1000 * w)), min(h, int(y2 / 1000 * h)))


def crop_heads(img, bboxes, out_path, fill=0.78, shift_down=0.06):
    """按所有脸框的并集裁一张头部近照（补人脸像素，见 README 要点 12）。

    多人合影时逐人裁会切进邻座的半张脸，模型容易把人脸拼错或误判人数，
    故把同一张图里的所有头部一起裁（与人工裁法一致）；单人参考图时并集
    即单个脸框，等价于个人头肩照。fill 是并集占裁剪框的比例，取 0.78 让脸
    占画面大半；shift_down 把框心略微下移，给肩膀留一点位置。"""
    w, h = img.size
    boxes = [_px(b, w, h) for b in bboxes
             if isinstance(b, (list, tuple)) and len(b) == 4]
    if not boxes:
        return None
    ux1 = min(b[0] for b in boxes)
    uy1 = min(b[1] for b in boxes)
    ux2 = max(b[2] for b in boxes)
    uy2 = max(b[3] for b in boxes)
    uw, uh = max(1, ux2 - ux1), max(1, uy2 - uy1)
    side_w, side_h = uw / fill, uh / fill
    cx = (ux1 + ux2) / 2
    cy = (uy1 + uy2) / 2 + uh * shift_down
    box = [int(cx - side_w / 2), int(cy - side_h / 2),
           int(cx + side_w / 2), int(cy + side_h / 2)]
    box = [max(0, box[0]), max(0, box[1]), min(w, box[2]), min(h, box[3])]
    # clamp 后不得切掉任何一张脸：框比并集小就扩回并集
    box = [min(box[0], ux1), min(box[1], uy1), max(box[2], ux2), max(box[3], uy2)]
    if box[2] - box[0] < 32 or box[3] - box[1] < 32:
        return None
    img.crop(tuple(box)).save(out_path, quality=93)
    return out_path


def verify_count(llm, crop_path):
    """把裁出来的近照再数一次人数，返回 (count, error)。"""
    try:
        data = llm._extract_json(llm.chat_with_image(SCAN_QUESTION, crop_path, max_tokens=800))
    except ValueError as e:
        return None, f"输出无法解析（{e}）"
    return data.get("count"), None


def scan(paths, crop=False, expect=None, verify=False):
    llm = Qwen4MaxClient()
    os.makedirs(OUT_DIR, exist_ok=True)
    reports = []
    for p in paths:
        img = _load(p)
        raw = llm.chat_with_image(SCAN_QUESTION, p, max_tokens=1200)
        try:
            data = llm._extract_json(raw)
        except ValueError as e:
            print(f"❌ {os.path.basename(p)}: VLM 输出无法解析为 JSON（{e}）")
            reports.append({"image": p, "ok": False, "error": "bad_json"})
            continue
        faces = data.get("faces") or []
        count = data.get("count", len(faces))
        name = os.path.splitext(os.path.basename(p))[0]
        entry = {"image": p, "size": list(img.size), "count": count,
                 "faces": faces, "ok": True, "problems": []}
        if len(faces) != count:
            entry["problems"].append(f"count={count} 与 faces 条数 {len(faces)} 不一致，疑似漏检/幻觉")
        if expect is not None and count != expect:
            entry["problems"].append(f"人数 {count} 与预期 {expect} 不符")
        for i, f in enumerate(faces, 1):
            if not f.get("clear"):
                entry["problems"].append(f"人脸{i} 不清晰")
            if f.get("occluded"):
                entry["problems"].append(f"人脸{i} 被遮挡")
            if not f.get("frontal"):
                entry["problems"].append(f"人脸{i} 非正面")
        if crop:
            # 群体裁剪：同一张图里的所有头部一起裁，避免逐人裁切进邻座半张脸
            out = os.path.join(OUT_DIR, f"{name}_heads.jpg")
            got = crop_heads(img, [f.get("bbox") for f in faces], out)
            if not got:
                entry["problems"].append("头部近照裁剪失败（脸框无效）")
            else:
                entry["head_crop"] = got
                if verify:
                    n2, err = verify_count(llm, got)
                    entry["head_crop_count"] = n2
                    if err:
                        entry["problems"].append(f"近照复核失败：{err}")
                    elif n2 != count:
                        entry["problems"].append(
                            f"近照复核人数 {n2} 与原图 {count} 不符（切脸或带进邻座），建议人工调整")
        entry["ok"] = not entry["problems"]
        reports.append(entry)
        flag = "✅" if entry["ok"] else "⚠️"
        print(f"{flag} {os.path.basename(p)}：{count} 人")
        for i, f in enumerate(faces, 1):
            print(f"    人脸{i}: bbox={f.get('bbox')} 正面={f.get('frontal')} "
                  f"清晰={f.get('clear')} 遮挡={f.get('occluded')} "
                  f"可见={f.get('visible')} 发型={f.get('hair')} "
                  f"上装={f.get('top')} 下装={f.get('bottom')} 鞋={f.get('shoes')}")
        if entry.get("head_crop"):
            print(f"    近照 → {os.path.basename(entry['head_crop'])}"
                  + (f"（复核 {entry.get('head_crop_count')} 人）"
                     if entry.get("head_crop_count") is not None else ""))
        for pr in entry["problems"]:
            print(f"    ⚠️ {pr}")
    with open(os.path.join(OUT_DIR, "scan_report.json"), "w") as f:
        json.dump(reports, f, ensure_ascii=False, indent=2)
    return reports


def _vote(runs):
    """多次采样聚合：只聚整体指标，不做跨次逐人对齐。

    每次 VLM 生成的 before/after 位置描述措辞不同，强行按描述或顺序对齐会把不同人
    配到一起；因此逐人明细保留在 runs 里，聚合只看「有几项特征被多数采样判走样」。"""
    n = len(runs)
    need = (n + 1) // 2  # 过半即判走样

    def _mode(vals, default=None):
        vals = [v for v in vals if isinstance(v, int)]
        if not vals:
            return default
        return max(set(vals), key=vals.count)

    cb = _mode([r.get("count_before") for r in runs])
    ca = _mode([r.get("count_after") for r in runs])
    walked = {}
    for label, key, fallback, blocking in _WALK_KEYS:
        votes = sum(1 for r in runs
                    if any(p.get(key) is False
                           or (p.get(key) is None and fallback and p.get(fallback) is False)
                           for p in (r.get("people") or [])))
        walked[label] = {"votes": votes, "of": n, "walked": votes >= need,
                         "blocking": blocking}
    same = not (cb is not None and ca is not None and cb != ca) \
        and not any(v["walked"] for v in walked.values() if v["blocking"])
    return {"same": same, "repeat": n, "count_before": cb, "count_after": ca,
            "features": walked,
            "soft_walked": [k for k, v in walked.items()
                            if v["walked"] and not v["blocking"]],
            "n_walk_people": _mode([sum(1 for p in (r.get("people") or [])
                                        if p.get("same_person") is False) for r in runs], 0)}


def compare(before, after, repeat=3):
    """改造/编辑副作用闸门：多次采样 + 逐项特征投票。

    为什么多次采样：单次 VLM 同一性判断实测会漏检（eval N7：B→C 男孩年龄明显变小
    仍判同一人），而图片阶段重新生成的代价远低于视频阶段，故这里允许严格 block。
    人数变化是确定性信号，直接判走样。"""
    llm = Qwen4MaxClient()
    content = [{"type": "text", "text": COMPARE_QUESTION}]
    for p in (before, after):
        b64, mime = llm._encode_image(p)
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
    runs = []
    for _ in range(max(1, repeat)):
        try:
            runs.append(llm._extract_json(
                llm.chat([{"role": "user", "content": content}],
                         temperature=0.2, max_tokens=1400)))
        except ValueError:
            continue
    if not runs:
        print("❌ 评审输出全部无法解析为 JSON")
        return None
    v = _vote(runs)
    v["before"], v["after"], v["runs"] = before, after, runs
    print(f"{'✅' if v['same'] else '⛔'} 同一性：{v['same']}"
          f"（采样 {v['repeat']} 次，人数 {v['count_before']} → {v['count_after']}，"
          f"走样 {v['n_walk_people']} 人）")
    for label, f in v["features"].items():
        mark = "⛔" if (f["walked"] and f["blocking"]) else ("⚠️" if f["walked"] else "✅")
        tail = "" if f["blocking"] else "（仅提醒，不压判定）"
        print(f"    {mark} {label}：{f['votes']}/{f['of']} 次判走样{tail}")
    if v.get("soft_walked"):
        print(f"    ⚠️ 轻微差异（不判走样）：{'、'.join(v['soft_walked'])}"
              f"——建议抽图目视确认，不要直接当不通过")
    last = runs[-1]
    for p in last.get("people") or []:
        if p.get("same_person") is False:
            print(f"    ⚠️ {p.get('before')} → {p.get('after')}："
                  f"{p.get('diff')}（{p.get('age_before')}→{p.get('age_after')}）")
    print(f"    结论：{last.get('summary', '')}")
    return v


SCENE_QUESTION = (
    "你是短剧生成流水线的 pre-flight 审查员。提交视频生成（按秒计费）之前，"
    "请审查下面这场戏的提示词与参考图是否可实现。\n"
    "参考图（按顺序编号，图N 与提示词里的「图N」对应）：共 {n_refs} 张。\n"
    "本场时长：{dur} 秒；提示词：\n{prompt}\n"
    "请输出严格 JSON（不要 markdown）：\n"
    '{{"ok": true/false, "issues": [{{"type": "年代冲突|服饰不完整|动作过密|道具缺失|人数矛盾|台词超时|其它", '
    '"severity": "block|warn", "detail": "具体在哪里、什么现象"}}]}}\n'
    "审查项：\n"
    "1) 年代冲突：参考图里的物品/建筑/服饰/成像风格与提示词声明的年代是否矛盾"
    "（例如参考图里有现代双肩包、数码设备、塑料游乐设施、现代广告牌，而提示词要求 1990 年代）。\n"
    "2) 服饰不完整：提示词是否为每个出场人物写全了全身服饰（上衣/下装/鞋）；"
    "参考图里被遮挡看不见的部位是否有明确交代——没交代会让模型各自编造，造成跨场不一致。\n"
    "3) 动作过密：单场时长内安排的镜头数与动作量是否过多（每镜头平均不足 3 秒算过密）。\n"
    "4) 道具缺失：提示词要求的道具在参考图里没有、也没说明来源。\n"
    "5) 人数矛盾：提示词声明的人数与参考图人数是否对不上；提示词是否已说明"
    "哪些图只是头部近照、不是另外的人。\n"
    "6) 台词超时：全部台词按每秒约 4.5 个字估算，语音时长加动作时间是否超过本场时长。\n"
    "只报真问题；不确定的不报；同一问题只报一条。"
)

# L1 服饰关键词：提示词里是否至少出现下装与鞋的描述（粗筛，判 warn）
_BOTTOM_WORDS = ("裤", "裙", "短裤", "长裤", "裤裙")
_SHOE_WORDS = ("鞋", "凉鞋", "拖鞋", "靴")
_CN_NUM = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
           "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def _cn_int(s):
    """中文数字或阿拉伯数字 → int；解析不了返回 None。"""
    s = s.strip()
    if s.isdigit():
        return int(s)
    return _CN_NUM.get(s)


def local_checks(sc):
    """L1：本地确定性检查（零成本、无模型噪声）。返回 issues 列表。"""
    issues = []
    prompt = (sc.get("scene_prompt") or "").strip()
    dur = sc.get("scene_duration") or 0
    if not prompt:
        return [{"scene": sc.get("id"), "type": "其它", "severity": "block",
                 "detail": "scene_prompt 为空"}]
    lines = re.findall(r"“([^”]{2,})”", prompt)
    chars = sum(len(x) for x in lines)
    speech = chars / 4.5  # 中文语音约 4.5 字/秒
    shots = len(set(re.findall(r"镜头\s*(\d+)", prompt))) or 1
    if dur and speech > dur * 0.8:
        issues.append({"scene": sc.get("id"), "type": "台词超时", "severity": "block",
                       "source": "local",
                       "detail": f"{len(lines)} 句共 {chars} 字，语音约需 {speech:.1f}s，"
                                 f"本场仅 {dur}s，动作时间不足"})
    if dur and dur / shots < 3:
        issues.append({"scene": sc.get("id"), "type": "动作过密", "severity": "warn",
                       "source": "local",
                       "detail": f"{shots} 个镜头挤在 {dur}s，平均 {dur / shots:.1f}s/镜"})
    if not any(w in prompt for w in _BOTTOM_WORDS) or \
            not any(w in prompt for w in _SHOE_WORDS):
        issues.append({"scene": sc.get("id"), "type": "服饰不完整", "severity": "warn",
                       "source": "local",
                       "detail": "提示词里没写全下装或鞋（跨场易各自编造）"})
    return issues


def review_scene(sc, images, llm=None):
    """单场景可行性审查：L1 本地确定性检查 + L2 VLM 语义检查（llm=None 时只跑 L1）。

    pipeline 逐场景调用本函数；只有 L1 的 block 会拦下提交，L2 一律 warn。"""
    issues = local_checks(sc)
    if llm is None:
        return issues
    content = [{"type": "text", "text": SCENE_QUESTION.format(
        n_refs=len(images), dur=sc.get("scene_duration") or "未指定",
        prompt=sc.get("scene_prompt") or "")}]
    for p in images:
        b64, mime = llm._encode_image(p)
        content.append({"type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{b64}"}})
    try:
        data = llm._extract_json(
            llm.chat([{"role": "user", "content": content}],
                     temperature=0.2, max_tokens=1500))
    except ValueError as e:
        issues.append({"scene": sc.get("id"), "type": "其它", "severity": "warn",
                       "source": "vlm", "detail": f"VLM 审查输出无法解析（{e}）"})
        return issues
    # L2 是 VLM 主观判断，一律降为 warn：只有 L1 确定性检查能 block。
    # 实测（eval 第一轮）：L2 把「15s/3 镜头 + 两句对白」判成动作过密 block，
    # 而该分镜实际出片成功（ASR 回验 97%），属误杀；VLM 给的 severity 不采信。
    for it in data.get("issues") or []:
        issues.append({"scene": sc.get("id"),
                       "type": it.get("type", "其它"),
                       "severity": "warn",
                       "source": "vlm",
                       "detail": it.get("detail", "")})
    return issues


def scene_check(board_path, images, use_vlm=True):
    """整份分镜的可行性闸门：逐场景调 review_scene。返回 issues 列表。"""
    with open(board_path) as f:
        board = json.load(f)
    llm = Qwen4MaxClient() if use_vlm else None
    all_issues = []
    for sc in board.get("scenes", []):
        all_issues += review_scene(sc, images, llm)
    for it in all_issues:
        flag = "⛔" if it["severity"] == "block" else "⚠️"
        print(f"{flag} 场景{it['scene']} [{it['type']}] {it['detail']}")
    if not all_issues:
        print("✅ 未发现问题")
    with open(os.path.join(OUT_DIR, "scene_report.json"), "w") as f:
        json.dump(all_issues, f, ensure_ascii=False, indent=2)
    return all_issues


COMPLETE_PROMPT = (
    "保持图中所有人物的面容、脸型、五官、发型、年龄、服饰、姿势、相对位置、"
    "背景场景与成像风格完全不变，只做一处修改：{spec}。"
    "不得改变人物长相，不得改变人数，不得添加任何新物品，不得改变画面构图与光线。"
)


def complete(img_path, spec, out_path, repeat=3):
    """遮挡部位补全：把参考图里看不见的部位补成指定样式并锁定。

    目的不是还原真实，而是把随机变成确定：被遮挡部位如果不进参考图，视频模型
    每场会各自编造（run_023 实测：老照片里腿部被挡的姐姐，第一场编卡其裤、第二场
    编红裤）。补全后强制过 compare 闸门——补全不得连带改掉长相。"""
    llm = Qwen4MaxClient()
    gen = BailianAsyncClient()
    b64, mime = llm._encode_image(img_path, max_side=1280)
    url, model = gen.ref_image2image(
        COMPLETE_PROMPT.format(spec=spec), [f"data:{mime};base64,{b64}"],
        [config.IMAGE_MODEL] + config.IMAGE_MODEL_FALLBACKS, size="1728*2368")
    gen.download(url, out_path)
    print(f"✅ 补全完成（{model}）→ {out_path}")
    print("—— 闸门：补全前后同一性（补全不得改长相）——")
    v = compare(img_path, out_path, repeat=repeat)
    return out_path, v


def main():
    ap = argparse.ArgumentParser(description="参考图 pre-flight（人数 / 人脸框 / 服饰 / 同一性）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="扫描参考图")
    s.add_argument("images", nargs="+")
    s.add_argument("--crop", action="store_true", help="按脸框裁头肩近照")
    s.add_argument("--expect", type=int, default=None, help="预期人数，不符判不通过")
    s.add_argument("--verify", action="store_true", help="裁剪后复核近照人数")
    c = sub.add_parser("compare", help="改造前后同一性闸门（逐项 + 多次采样投票）")
    c.add_argument("before")
    c.add_argument("after")
    c.add_argument("--repeat", type=int, default=3,
                   help="采样次数；单次 VLM 判断实测会漏检年龄变化，默认 3")
    cp = sub.add_parser("complete", help="遮挡部位补全（补全后自动过同一性闸门）")
    cp.add_argument("image")
    cp.add_argument("--spec", required=True, help="要补成什么样，如「后排最高的女孩穿卡其色长裤」")
    cp.add_argument("--out", required=True)
    cp.add_argument("--repeat", type=int, default=3)
    sc_p = sub.add_parser("scene", help="提交视频前的场景可实现性闸门")
    sc_p.add_argument("storyboard", help="分镜 JSON 路径")
    sc_p.add_argument("--images", nargs="+", required=True,
                      help="参考图，顺序须与分镜里的「图N」一致")
    sc_p.add_argument("--no-vlm", action="store_true", help="只跑 L1 本地确定性检查")
    args = ap.parse_args()

    if not config.check_credentials():
        return 1
    if args.cmd == "scan":
        reports = scan(args.images, crop=args.crop, expect=args.expect, verify=args.verify)
        return 0 if all(r.get("ok") for r in reports) else 1
    if args.cmd == "scene":
        issues = scene_check(args.storyboard, args.images, use_vlm=not args.no_vlm)
        return 0 if not any(i["severity"] == "block" for i in issues) else 1
    if args.cmd == "compare":
        data = compare(args.before, args.after, repeat=args.repeat)
        return 0 if (data and data.get("same")) else 1
    if args.cmd == "complete":
        _, v = complete(args.image, args.spec, args.out, repeat=args.repeat)
        return 0 if (v and v.get("same")) else 1


if __name__ == "__main__":
    sys.exit(main())