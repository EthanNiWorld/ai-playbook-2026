"""年代感统一：把现代照片改造为与老照片一致的 1990 年代胶片感。

⚠️ 这是**跨年代场景的兜底工具，不是默认步骤**。默认路径是原图直传——素材年代/风格
与剧情一致时直接 `--custom-images` 喂原图，不做任何图片编辑（编辑会连带改掉人物属性，
且视频模型只能「保持」不能「恢复」输入里没有的信息）。优先改分镜的年代设定去适配
素材，其次才考虑改造素材。改造幅度越大失真风险越高，故默认建议先试最小改造变体 M。

⛔ **保脸优先的场景不要用本脚本**（2026-12-14 用户口径：人物脸庞优先于年代感）。
图片编辑是整图重绘，改背景/服饰/画风会连带改脸；而 compare 闸门对脸是**漏检为主**——
脸型项四个变体仅 C 检出 2/3、年龄项四个变体全 0/3（系统性盲区），护不住脸。这类场景
直接 `--custom-images` 喂原图，接受年代感不协调；改造后也只能靠抽帧目视核对脸。

背景：两组素材年代感不一致——图 A（org_file/example_a.jpg）是 1990 年代乡村石桥上的
三个小孩（褪色彩色胶片），图 B（org_file/example_b.jpg）是现代城市广场上的两个
小孩（现代双肩包、数码高清）。直接混用会出"穿越"画面，故以老照片为年代基准，
用 qwen-image-3.0-pro 多图编辑把图 B 的服饰/场景/成像风格改造到同一年代，
人物面容发型年龄保持不变。

产出（output/probes/era_unify/，output/ 已被 .gitignore 忽略）：
- old_bridge.jpg      老照片去相纸白边后的画面内容（作参考图）
- old_heads.jpg       老照片三个小孩的头部近照（补人脸像素，见 README 要点 12）
- modern_src.jpg      现代照片缩小版（改造输入）
- modern_90s_<变体>.jpg  改造结果（M=最小改造 / A=站姿全身 / B=保留原坐姿 / E=强锁发型）
- modern_heads.jpg    选定变体后的头部近照

用法：
  .venv/bin/python scripts/era_unify.py --variants M   # 最小改造（推荐先试）
  .venv/bin/python scripts/era_unify.py --variants E   # 全量改造 + 强锁发型
  .venv/bin/python scripts/era_unify.py --heads M --heads-box x1,y1,x2,y2
  .venv/bin/python scripts/era_unify.py --variants M --no-gate   # 跳过同一性闸门
"""
import argparse
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageOps

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
from bailian_client import BailianAsyncClient
from llm_client import Qwen4MaxClient
from preflight_faces import compare

OLD_SRC = os.path.join(config.PROJECT_DIR, "org_file", "example_a.jpg")
MODERN_SRC = os.path.join(config.PROJECT_DIR, "org_file",
                          "example_b.jpg")
OUT_DIR = os.path.join(config.PROBES_DIR, "era_unify")

# 老照片：裁掉扫描件四周的相纸白边与左侧漏光带，只留画面内容
OLD_CONTENT_BOX = (70, 30, 950, 1275)
# 老照片三个小孩的头部近照（原图像素坐标，含完整的第 3 个小孩的脸）
OLD_HEADS_BOX = (230, 140, 730, 575)

# 改造指令：图1 = 现代照片（定人物），图2 = 老照片（定年代感/场景/成像风格）
BASE_PROMPT = (
    "把第一张图中的两个小孩改造为与第二张图完全相同的1990年代中国乡村的年代感。"
    "必须保持两个孩子的面容、脸型、五官、发型、年龄、身高与神态不变，"
    "不得把两人画成别的孩子，也不得改变两人的性别与人数。"
    "发型必须与第一张图完全一致，这是硬性要求：保持原有的束发方式与长度，"
    "严禁把扎起或束起的头发放下来披散，严禁改成中分或偏分，严禁增加原图没有的齐刘海。"
    "服饰改造：女孩穿1990年代常见的白色碎花无袖连衣裙、白色塑料凉鞋，去掉现代双肩包与发卡；"
    "男孩穿1990年代常见的旧白色背心、蓝色短裤、白色塑料凉鞋，去掉现代双肩包。"
    "场景改造：背景换成与第二张图一致的1990年代乡村石桥——水泥栏杆、红砖瓦房、"
    "木电线杆与电线、河水与岸边杂草；画面中不得出现任何现代物品（玻璃幕墙、"
    "现代雕塑、塑料游乐设施、现代广告牌、数码设备）。"
    "成像风格与第二张图完全一致：1990年代彩色胶片照片，色彩褪色偏黄偏灰、饱和度低、"
    "有轻微颗粒与划痕、柔和的日光曝光、略微过曝的天空。竖构图，写实摄影，非插画。"
)

# 最小改造指令：只去穿帮的现代物品 + 换背景 + 调成像风格，**不重新设计服饰**。
# 改造幅度越小，人物属性被连带改掉的概率越低（A/B/C/D 四变体实测发式全走样）。
# 适用：原图服饰本身已接近目标年代，只需解决现代物品/场景/成像风格的穿帮。
MINIMAL_PROMPT = (
    "把第一张图中的两个小孩改造为与第二张图一致的1990年代中国乡村场景与成像风格，"
    "只做三处最小改动，其余一律保持原样："
    "一、去掉两人身上与手里的所有现代物品（双肩包、发卡、冰淇淋、盒子、书本等），"
    "让两人的双手自然空着；"
    "二、背景换成与第二张图一致的1990年代乡村石桥——水泥栏杆、红砖瓦房、"
    "木电线杆与电线、河水与岸边杂草；画面中不得出现任何现代物品（玻璃幕墙、"
    "现代雕塑、塑料游乐设施、现代广告牌、数码设备）；"
    "三、成像风格与第二张图一致：1990年代彩色胶片照片，色彩褪色偏黄偏灰、"
    "饱和度低、有轻微颗粒、柔和的日光曝光。"
    "必须保持两个孩子的面容、脸型、五官、年龄、身高、神态与人数不变，"
    "不得把两人画成别的孩子，不得改变两人的性别。"
    "发型必须与第一张图完全一致，这是硬性要求：保持原有的束发方式与长度，"
    "严禁把扎起或束起的头发放下来披散，严禁改成中分或偏分，严禁增加原图没有的齐刘海。"
    "服饰尽量保持第一张图原有的款式与颜色，只去掉现代元素，不要重新设计服装。"
    "竖构图，写实摄影，非插画。"
)
MINIMAL_VARIANTS = {
    # M：最小改造 + 保留原构图（默认推荐先试）
    "M": "构图：保留第一张图中两人的姿势与相对位置，全身入画，其余构图不变。",
}
VARIANTS = {
    # A：全身站姿，便于成片里走跑
    "A": "构图：两个小孩并肩站在石桥上，正面面向镜头，全身入画，自然站姿，"
         "女孩在左、男孩在右。",
    # B：保留原图坐姿，身份保持更稳（但会带进原图手里的冰淇淋盒等现代道具）
    "B": "构图：保留第一张图中两人的坐姿与相对位置（女孩在左、男孩在右），"
         "坐在石桥的水泥栏杆上，全身入画。",
    # C：站姿全身 + 锁发型 + 清空道具（A 的发型被改成齐刘海、B 带进现代道具）
    "C": "构图：两个小孩并肩站在石桥上，正面面向镜头，全身入画，自然站姿，"
         "女孩在左、男孩在右；两人双手空空，不拿任何东西，不要冰淇淋、盒子、书本等任何道具。"
         "发型必须与第一张图完全一致：女孩头发在脑后梳起、额前只有几缕碎发、没有齐刘海；"
         "男孩为短寸头。",
    # E：保留原坐姿 + 强锁发型 + 清空道具（一次到位，省掉 B→D 的二次编辑）
    # 实测：A/B/C/D 四个变体的女孩发型全部走样（compare 闸门 3/3 判走样，目视核实
    # 确为扎发+碎刘海 → 披发+中分），故把发型约束写成硬性禁止项。
    "E": "构图：保留第一张图中两人的坐姿与相对位置（女孩在左、男孩在右），"
         "坐在石桥的水泥栏杆上，全身入画。"
         "发型必须与第一张图完全一致，这是硬性要求：女孩的头发全部向后梳起、"
         "在脑后扎成一个低马尾或辫子，额前只保留原图那几缕稀疏的碎发；"
         "严禁把头发放下来披散，严禁改成中分或偏分，严禁增加齐刘海。"
         "保留女孩头上的黑色发卡。男孩为短寸头。"
         "两人双手空空，不拿任何东西，不要冰淇淋、盒子、书本等任何道具。",
}


def prep():
    """预处理：老照片去白边 + 头部近照；现代照片缩小。"""
    os.makedirs(OUT_DIR, exist_ok=True)
    old = ImageOps.exif_transpose(Image.open(OLD_SRC)).convert("RGB")
    old.crop(OLD_CONTENT_BOX).save(os.path.join(OUT_DIR, "old_bridge.jpg"), quality=93)
    heads = old.crop(OLD_HEADS_BOX)
    heads = heads.resize((heads.width * 2, heads.height * 2), Image.LANCZOS)
    heads.save(os.path.join(OUT_DIR, "old_heads.jpg"), quality=93)

    modern = ImageOps.exif_transpose(Image.open(MODERN_SRC)).convert("RGB")
    modern.thumbnail((1280, 1280))
    modern.save(os.path.join(OUT_DIR, "modern_src.jpg"), quality=93)
    print(f"预处理完成 → {OUT_DIR}")


def restyle(variant, gate=True):
    """单变体改造：qwen-image 多图编辑（图1 现代照片 + 图2 老照片）。

    variant 在 MINIMAL_VARIANTS 里时走 MINIMAL_PROMPT（最小改造，不动服饰），
    否则走 BASE_PROMPT（全量改造，含服饰）。改造完成后自动过 compare 同一性闸门
    （gate=False 跳过）——图片阶段重生成代价远低于视频阶段，这里必须卡住。
    """
    llm = Qwen4MaxClient()
    gen = BailianAsyncClient()
    uris = []
    for name in ("modern_src.jpg", "old_bridge.jpg"):
        b64, mime = llm._encode_image(os.path.join(OUT_DIR, name), max_side=1280)
        uris.append(f"data:{mime};base64,{b64}")
    prompt = (MINIMAL_PROMPT if variant in MINIMAL_VARIANTS else BASE_PROMPT) \
        + (MINIMAL_VARIANTS.get(variant) or VARIANTS[variant])
    t0 = time.time()
    url, model = gen.ref_image2image(
        prompt, uris,
        [config.IMAGE_MODEL] + config.IMAGE_MODEL_FALLBACKS,
        size="1728*2368")
    out = os.path.join(OUT_DIR, f"modern_90s_{variant}.jpg")
    gen.download(url, out)
    print(f"✅ 变体{variant} 改造完成（{model}，{time.time() - t0:.0f}s）→ {out}")
    if gate:
        print(f"—— 闸门：变体{variant} 改造前后同一性 ——")
        v = compare(os.path.join(OUT_DIR, "modern_src.jpg"), out)
        if v and not v.get("same"):
            print(f"⛔ 变体{variant} 未过同一性闸门，不要直接用于出片；"
                  f"换变体，或对已有改造图用 --drop-props 做最小定向编辑")
    return out


def edit(src_name, out_name, prompt, gate=True):
    """对已有改造图做定向编辑（单图输入），用于「只改某处、其余不动」的收尾。

    实测：变体 B 人物最像但带进现代道具，直接改 prompt 重生成会同时改掉长相，
    故改为对 B 做一次只删道具的编辑。定向编辑也不是绝对安全，改完必须过同一性闸门。"""
    llm = Qwen4MaxClient()
    gen = BailianAsyncClient()
    b64, mime = llm._encode_image(os.path.join(OUT_DIR, src_name), max_side=1280)
    t0 = time.time()
    url, model = gen.ref_image2image(
        prompt, [f"data:{mime};base64,{b64}"],
        [config.IMAGE_MODEL] + config.IMAGE_MODEL_FALLBACKS,
        size="1728*2368")
    out = os.path.join(OUT_DIR, out_name)
    gen.download(url, out)
    print(f"✅ 编辑完成（{model}，{time.time() - t0:.0f}s）→ {out}")
    if gate:
        print("—— 闸门：定向编辑前后同一性 ——")
        v = compare(os.path.join(OUT_DIR, src_name), out)
        if v and not v.get("same"):
            print("⛔ 定向编辑未过同一性闸门，不要直接用于出片；抽图目视复核后再决定")
    return out


def heads(variant, box):
    """从选定变体裁头部近照。box 为该变体输出图上的像素坐标。"""
    im = Image.open(os.path.join(OUT_DIR, f"modern_90s_{variant}.jpg")).convert("RGB")
    h = im.crop(tuple(box))
    h.save(os.path.join(OUT_DIR, "modern_heads.jpg"), quality=93)
    print(f"✅ 头部近照 → {os.path.join(OUT_DIR, 'modern_heads.jpg')}（{h.size}）")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default="A,B", help="要生成的变体，逗号分隔；空串=只做预处理；M=最小改造")
    ap.add_argument("--no-gate", action="store_true",
                    help="跳过改造后的 compare 同一性闸门（默认自动跑）")
    ap.add_argument("--heads", default=None, help="选定变体后裁头部近照，如 A")
    ap.add_argument("--heads-box", default=None, help="头部近照裁切框 x1,y1,x2,y2（变体图坐标）")
    ap.add_argument("--drop-props", action="store_true",
                    help="对 modern_90s_B.jpg 做只删道具的定向编辑，产出 modern_90s_D.jpg")
    args = ap.parse_args()

    if not config.check_credentials():
        return 1
    if args.drop_props:
        edit("modern_90s_B.jpg", "modern_90s_D.jpg",
             "保持图中两个小孩的面容、脸型、发型、年龄、服饰、坐姿、相对位置、"
             "背景场景与1990年代褪色胶片成像风格完全不变，只做一处修改："
             "去掉两人手里拿着的所有物品（女孩手里的冰淇淋和红色小盒子、男孩手里的绿色本子），"
             "让两人的双手自然空着放在腿上或水泥栏杆上；不得改变人物长相，不得添加任何新物品。",
             gate=not args.no_gate)
        return 0
    if args.heads:
        box = [int(v) for v in args.heads_box.split(",")] if args.heads_box else None
        if not box:
            print("❌ --heads 需要同时给 --heads-box")
            return 1
        heads(args.heads, box)
        return 0

    prep()
    variants = [v.strip().upper() for v in args.variants.split(",") if v.strip()]
    unknown = [v for v in variants if v not in VARIANTS and v not in MINIMAL_VARIANTS]
    if unknown:
        print(f"❌ 未知变体 {unknown}（可用：{sorted(set(VARIANTS) | set(MINIMAL_VARIANTS))}）")
        return 1
    if not variants:
        return 0
    with ThreadPoolExecutor(max_workers=len(variants)) as pool:
        list(pool.map(lambda v: restyle(v, gate=not args.no_gate), variants))
    return 0


if __name__ == "__main__":
    sys.exit(main())