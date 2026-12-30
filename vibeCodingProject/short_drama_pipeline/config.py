"""环境与凭证配置：从仓库根目录 .env 读取（禁止硬编码密钥）。

北京节点（cn-beijing）使用 workspace 专属端点：
- OpenAI 兼容模式（qwen4-max 文本/多模态）：DASHSCOPE_API_KEY_CN_URL（.../compatible-mode/v1）
- DashScope 原生异步任务（图像/视频生成）：由 compatible-mode URL 推导出 .../api/v1

Key 与端点必须成对使用（sk-ws- 前缀 Key 打到非配套端点会 401/403）。
"""
import glob
import os
import re

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ENV_FILE = os.path.join(PROJECT_DIR, "..", "..", ".env")


def load_repo_env():
    """加载仓库根 .env（python-dotenv），已设置的环境变量不覆盖。

    本模块只读 DASHSCOPE_API_KEY_CN_TEST / DASHSCOPE_API_KEY_CN_URL 两个键名
    无空格的变量，仓库 .env 中键名含空格的行读不到也不影响本项目。"""
    try:
        from dotenv import load_dotenv
    except ImportError:  # 依赖缺失时退回手写解析，避免整条流水线起不来
        if not os.path.exists(REPO_ENV_FILE):
            return
        with open(REPO_ENV_FILE) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
        return
    load_dotenv(REPO_ENV_FILE)


load_repo_env()

# 北京节点 workspace Key（按量计费测试 Key）
API_KEY = os.getenv("DASHSCOPE_API_KEY_CN_TEST", "").strip()
# OpenAI 兼容端点（chat/completions）
OPENAI_BASE_URL = os.getenv("DASHSCOPE_API_KEY_CN_URL", "").strip()
# DashScope 原生 API 端点：.../compatible-mode/v1 -> .../api/v1
NATIVE_BASE_URL = (
    OPENAI_BASE_URL.replace("/compatible-mode/v1", "/api/v1")
    if OPENAI_BASE_URL
    else "https://dashscope.aliyuncs.com/api/v1"
)

# 主模型（可通过环境变量覆盖，便于探测不同候选）
LLM_MODEL = os.getenv("SDP_LLM_MODEL", "qwen4-max")
# 2026-12-30 起默认 qwen-image-3.5（上线当日切换；生成+编辑一体，最多 10 张参考图，
# 新加坡按张计费 1K $0.012 / 2K $0.024，约为 3.0-pro 的 1/3 价）
IMAGE_MODEL = os.getenv("SDP_IMAGE_MODEL", "qwen-image-3.5")
# 限流降级链：3.5 → 3.0（同系列降一档，额度独立）
IMAGE_MODEL_FALLBACKS = ["qwen-image-3.0"]
# 2026-12-08 起默认 happywan-prime（HappyWan All-in-One 优速版，2026-12-07 上线，
# 最长 45s；新加坡列表价 480P 输出 $0.068/s，输入视频另计 $0.0408/s），
# wan3.0 系（上一代 All-in-One，30s 上限）转为降级链
VIDEO_MODEL = os.getenv("SDP_VIDEO_MODEL", "happywan-prime")
VIDEO_MODEL_FALLBACKS = ["wan3.0-video-prime", "wan3.0-video", "wan2.7-i2v", "wan2.7-t2v"]
# 生成式编辑：2026-12-08 起默认 happywan-prime（reference_task_type=edit + type=
# reference_video + 编辑意图提示词；输入视频按秒计费，wan3.0 系不计），
# wan3.0 All-in-One 编辑路由（实测 prime 60-80s/条）与 wan2.7 老格式作降级
VIDEOEDIT_MODEL = os.getenv("SDP_VIDEOEDIT_MODEL", "happywan-prime")
VIDEOEDIT_MODEL_FALLBACKS = ["wan3.0-video-prime", "wan3.0-video", "wan2.7-videoedit"]
# 口型镜头：2026-12-08 起默认 happywan-prime 语音带入（reference_image+reference_audio，
# reference_task_type=reference）；wan3.0 同路线（实测 prime 91s/条、ASR 92%）与
# wan2.7-i2v first_frame+driving_audio 作降级
LIPSYNC_MODEL = os.getenv("SDP_LIPSYNC_MODEL", "happywan-prime")
LIPSYNC_MODEL_FALLBACKS = ["wan3.0-video-prime", "wan3.0-video", "wan2.7-i2v", "wan2.7-i2v-2026-06-12"]

OUTPUT_DIR = os.path.join(PROJECT_DIR, "output")

# ---------- output 分区 ----------
# output/ 按产物类型分区，避免正式产出、探测产物、日志平铺在一起：
#   runs/    正式流水线产出，run_{序号:03d}_{时间戳}/
#   probes/  探测脚本产出，{脚本用途}_{时间戳}/（每次运行独立目录，不再互相覆盖）
#   logs/    全部日志（含服务、探测、重跑）
#   uploads/ 用户上传（客户图 / 角色参考图 / 音色样本）
# /files/ 挂载 OUTPUT_DIR，server.py 用 relpath(x, OUTPUT_DIR) 生成直链，
# 所以分区后直链自动带前缀，前端拼接逻辑无需改动。
RUNS_DIR = os.path.join(OUTPUT_DIR, "runs")
PROBES_DIR = os.path.join(OUTPUT_DIR, "probes")
LOGS_DIR = os.path.join(OUTPUT_DIR, "logs")
UPLOADS_DIR = os.path.join(OUTPUT_DIR, "uploads")
# run 目录内的中间产物子目录：配音分轨、字幕图、拼接清单、背景音乐。
# checkpoint.json 只引用 custom_*（相对 run 根），不引用这些中间产物，
# 故归到子目录不影响断点续跑。
WORK_SUBDIR = "work"

# ---------- run 内产物命名 ----------
# 角色参考图有两张，语义相反但旧名几乎同名（char_ref.png / character_ref.png），
# 极易误用：一张是用户上传的女主真人照片（流水线输入），一张是 AI 生成的角色
# 锚定图（流水线产出）。拆成 uploaded / generated 两个自解释的名字。
CHARREF_UPLOADED = "charref_uploaded.png"    # 用户上传的真人照片
CHARREF_GENERATED = "charref_generated.png"  # AI 生成的角色锚定图
# 读取侧候选：新名优先，旧名兜底（兼容存量 run 与漏改的脚本）；生成侧只写新名。
CHARREF_CANDIDATES = (CHARREF_GENERATED, CHARREF_UPLOADED,
                      "character_ref.png", "char_ref.png")

# 镜头首帧静帧有两种来源，共用 scene_{场景}_shot{镜头} 前缀便于归拢排序，
# 尾缀标来源：_still.png 为 AI 文生图，_still_lead.png 为客户图 + 参考图重制
# （换女主角，旧名 lead_s{sid}_shot{shid}.png 与 _still.png 是两套命名）。
STILL_SUFFIX = "_still.png"
STILL_LEAD_SUFFIX = "_still_lead.png"

# 多镜头复跑产生的 take：take_id 为 None 表示复跑（不是某个具体 take），
# 旧名用单字母 r（拼出 _taker.mp4）看不出含义。接在 scene_{场景}_shot{镜头}_ 之后。
RETAKE_NAME = "retake"


def next_run_seq() -> int:
    """下一个 run 序号：现有最大序号 + 1。

    不能用「现有 run 数 + 1」——删除旧 run 后会回退并复用已被占用的序号：
    实测删掉 run_004 后新 run 拿到 seq=5，与已有 run_005 同序号；pipeline 的
    while 碰撞兜底只防同秒同序号（跨时间戳不触发），于是出现两个 run_005_*，
    「NNN = 第几次生产」失信。目录名形如 run_{序号:03d}_{时间戳}，只取序号
    部分；不匹配该形态的目录（如手工建的 run_test）忽略。
    """
    seqs = []
    for d in glob.glob(os.path.join(RUNS_DIR, "run_*")):
        if not os.path.isdir(d):
            continue
        m = re.match(r"^run_(\d+)_", os.path.basename(d))
        if m:
            seqs.append(int(m.group(1)))
    return max(seqs) + 1 if seqs else 1

# ---------- 整场一镜（one-shot per scene）模式 ----------
# 2026-12-09 起默认开启：每个场景只调一次 happywan-prime，用多参考（角色锚定图
# + 客户图）+ 场景级多镜头叙事 prompt 一次出整场成片（最长 45s），模型原生生成
# 台词语音与口型；取消逐镜头首帧生图、双 take 挑优、生成式编辑三段串行环节。
# SDP_ONESHOT=0 退回逐镜头 legacy 流程（镜头级精确控制 / 口型链路 / 克隆音色）。
ONESHOT_MODE = os.getenv("SDP_ONESHOT", "1") == "1"
# 分辨率档位：HappyWan 的 720P 是像素预算档位（3:4 → 834×1112），实际宽高随
# ratio 变化；legacy 流程视频步硬编码 480P（560×752），像素量仅为其 1/2.2。
ONESHOT_RESOLUTION = os.getenv("SDP_ONESHOT_RESOLUTION", "720P")
# 竖屏短剧画幅；显式指定而非 adaptive，保证各场景同规格 → 全片拼接零转码
ONESHOT_RATIO = os.getenv("SDP_ONESHOT_RATIO", "3:4")
# 原生音频：台词写进 prompt 由模型生成语音并与口型同步，省掉后期 TTS 混音
ONESHOT_AUDIO = os.getenv("SDP_ONESHOT_AUDIO", "1") == "1"
# 返回尾帧 JPEG：用于跨场景首尾一致性核对与存档。尾帧可直接作下一场的 first_frame，
# 但 first_frame 与 reference_* 互斥（不能与人物参考图混用），见下方 ONESHOT_CHAIN
ONESHOT_RETURN_LAST_FRAME = os.getenv("SDP_ONESHOT_LAST_FRAME", "1") == "1"
# 场间接续：上一场尾帧作下一场首帧（first_frame），场次改为逐场串行（不再并行）。
# 首帧与人物参考图互斥，接续的场景只传首帧、不传参考图，人物以首帧画面为准；
# 这类场景须在分镜里另写 chain_prompt（不引用图号），下一场的首镜紧接上一场的结尾画面
ONESHOT_CHAIN = os.getenv("SDP_ONESHOT_CHAIN", "0") == "1"
# 每场景 take 数：整场一镜靠多参考提升一次成功率，默认单 take（legacy 为双 take）
ONESHOT_TAKES = int(os.getenv("SDP_ONESHOT_TAKES", "1"))
# 配音字幕版（final_dubbed.mp4）：默认不输出，显式要求时才生成（CLI --dubbed /
# 环境变量 SDP_DUBBED=1 / Web 端勾选）。整场一镜的台词已在原生音轨里，无字幕的
# final_cut.mp4 就是完整成片；烧字幕必须重新编码画面，默认不为了字幕多压一遍。
# 逐镜头 legacy 流程不受此开关影响：它的台词靠后期 TTS 配音，配音字幕版必出
DUBBED_FINAL = os.getenv("SDP_DUBBED", "0") == "1"
# 单场景时长上限（HappyWan 单次 2-45s）
ONESHOT_MAX_DURATION = 45
# 轮询目标 QPS（百炼任务查询接口默认 RPS 20）
POLL_QPS = float(os.getenv("SDP_POLL_QPS", "15"))

# ---------- pre-flight 闸门（提交视频前的可行性检查） ----------
# L1 本地确定性检查（台词字数 vs 时长、镜头数 vs 时长、服饰关键词）可 block；
# L2 VLM 语义检查（年代冲突/服饰不完整/道具缺失/人数矛盾）一律只 warn——
# eval 实测 L2 会误杀（15s/3 镜头被判动作过密 block，而该分镜实际出片成功）。
# 图库模式有本地参考图 → L1+L2；AI 生图模式参考图是公网 URL → 只跑 L1。
PREFLIGHT = os.getenv("SDP_PREFLIGHT", "1") == "1"
PREFLIGHT_VLM = os.getenv("SDP_PREFLIGHT_VLM", "1") == "1"

# ---------- prompt 模板增强（P0，2026-12-14） ----------
# 抽取自 HappyWan 官方示例中「模型能力继续迭代后依然成立」的三类机制：
#   1) 剧集级不变量集中声明一次，场景 prompt 只写本场变化；
#   2) 每张参考图写明职责与「不继承什么」（官方示例：参考翅形配色但不带入白底与静态姿势）；
#   3) 场景级禁止项写成可判定的现象（黑场/白闪/叠化、续写、凭空增减）。
# 外加第 4 项：分镜自带验收清单（must_contain/must_avoid/focus），与 judge 同源。
# 默认关：改动未经 A/B 验证前不影响现有产出；验证后置 SDP_PROMPT_V2=1。
# 分镜 JSON 因此多出 invariants / ref_roles / scenes[].checklist 三个可选字段，
# 老分镜缺字段时全部走缺省，存量 run 与预置分镜不受影响。
PROMPT_V2 = os.getenv("SDP_PROMPT_V2", "0") == "1"

# 参考图是否压缩后上传（缩到最长边 1024px + JPEG q85）。
# 默认 0 = 原样上传（2026-12-14 用户口径：作为生视频输入的图不要压缩）。参考图是人物
# 身份信息进入视频模型的唯一入口，压缩丢掉的人脸像素视频模型补不回来——全身照里的脸
# 本来就只剩几十像素，再缩一次近景脸必然走样。
# 置 1 退回旧行为，仅在原样上传反复 write timeout 时临时用（_post_task 已按请求体体积
# 放宽 timeout，正常不需要开）。
REF_COMPRESS = os.getenv("SDP_REF_COMPRESS", "0") == "1"


def check_credentials() -> bool:
    if not API_KEY:
        print("❌ 未找到环境变量 DASHSCOPE_API_KEY_CN_TEST（北京节点 workspace Key）")
        return False
    if not OPENAI_BASE_URL:
        print("❌ 未找到环境变量 DASHSCOPE_API_KEY_CN_URL（配套 workspace 端点）")
        return False
    return True
