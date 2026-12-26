"""happywan-prime 文生视频：《南京啊》90 秒分两段（2×45s）生成。

分段依据 happyshrimp20_nanjing_v2_meta.json 的逐句时间戳：
- 段1（0–45s）：前奏 0–12.5 / Verse1 12.5–27.5 / Chorus1 27.5–45（41.5 唱完进间奏）
- 段2（45–90s）：Verse2 49.9–62.4 / Final Chorus 62.4–80.5 / Outro 念白 80.5–90
切点落在间奏，避免在唱句中段换段。每段 prompt 内写清秒级镜头顺序以对齐音乐。

要点：
- 仅异步：POST /api/v1/services/aigc/video-generation/video-synthesis（X-DashScope-Async: enable），
  再 GET /api/v1/tasks/{task_id}；两段并行提交、统一轮询；
- 任务 ID 落盘 temp_file/happywan_nanjing_seg{N}_meta.json，重跑脚本自动续查，不重复计费；
- 密钥与 workspace 端点脱敏；视频链接 24h 有效，下载到本地 temp_file/。

用法：
  python test_happywan_prime_nanjing.py            # 两段并行生成 + 下载
  python test_happywan_prime_nanjing.py --segment 2  # 只处理第 2 段
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import requests
from dotenv import dotenv_values

MODEL = "happywan-prime"
CREATE_PATH = "/api/v1/services/aigc/video-generation/video-synthesis"
TASK_PATH = "/api/v1/tasks/{task_id}"
SCRIPT_DIR = Path(__file__).resolve().parent
OUT_DIR = SCRIPT_DIR / "temp_file"
RESOLUTION = "1080P"  # 官方默认档；prime 输出 $0.28/s，两段 90s 约 $25（720P 约 $12.6）
DURATION = 45

STYLE = (
    "写实电影感，暖金色调，画面细腻，镜头缓慢稳定，横版16:9，"
    "全片不要出现任何字幕、文字、水印或logo，人物不要直视镜头。"
)
SEGMENTS = {
    1: (
        "南京城市叙事MV第一段，配华语民谣前奏与主歌副歌。" + STYLE +
        "按时间顺序安排镜头："
        "0-12秒纯音乐前奏：清晨的南京仙林，薄雾笼罩校园与梧桐树，随后切到江边暮色微风；"
        "12-16秒：晨雾中的大学校园小路；16-18秒：一扇写着1701的旧木门虚掩；"
        "18-21秒：夏日山阴路，梧桐树影斑驳；21-25秒：老教室里一位老师放下粉笔，"
        "毕业的学生们起身告别，二十出头的年轻人眼神明亮；"
        "27-31秒：中山陵长长的石阶，年轻人拾级而上；31-34秒：玄武湖湖面涟漪，游船缓行；"
        "34-37秒：夜晚夫子庙灯火与秦淮河倒影；37-41秒：老门东青石巷细雨，行人撑伞；"
        "41-45秒间奏：南京城市天际线由近及远缓缓拉远，收在温柔的暮色里。"
    ),
    2: (
        "南京城市叙事MV第二段，从旅行漂泊回到故乡与亲情。" + STYLE +
        "人物以背影、远景或侧面为主，不出现面部特写。"
        "按时间顺序安排镜头："
        "45-50秒间奏：桌面上一本护照被翻开，褪色出入境章特写，旅途明信片快速闪过；"
        "50-53秒：非洲雨季，红土路上旅人撑伞的背影；"
        "53-56秒：热带草原烈日与热浪，旅人远眺；"
        "56-60秒：东南亚城市夜晚车流与霓虹，随后切到海湾海浪拍打沙滩；"
        "60-62秒：中年旅人坐在异乡路边长椅上，神情平和，淡淡微笑；"
        "62-67秒：远景中孩子仰头问父亲问题，父亲蹲下轻声回答；"
        "67-75秒：父亲牵着孩子的手走回南京，沿梧桐街慢慢走，背影；"
        "75-80秒：父子并肩站在南京老城区，城市风貌依旧，画面温暖安定；"
        "80-90秒念白尾声：南京小吃店里，两碗鸭血粉丝汤被端上桌，"
        "一碗放在父亲面前，一碗放在孩子面前，热气升起，画面渐渐变暗收尾。"
    ),
}


def find_env() -> Path:
    for parent in Path(__file__).resolve().parents:
        candidate = parent / ".env"
        if candidate.is_file():
            return candidate
    raise SystemExit("未找到 .env")


def mask_url(url: str) -> str:
    return re.sub(r"^(https?://)[^.]+(\.)", r"\1<workspace-id>\2", url or "")


def meta_path(seg: int) -> Path:
    return OUT_DIR / f"happywan_nanjing_seg{seg}_meta.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--key-env", default="DASHSCOPE_API_KEY_CN_TEST")
    parser.add_argument("--url-env", default="DASHSCOPE_API_KEY_CN_URL")
    parser.add_argument("--segment", type=int, choices=[1, 2], default=0, help="只处理某一段，默认两段")
    parser.add_argument("--max-wait", type=int, default=3600)
    args = parser.parse_args()

    env = dotenv_values(find_env())
    api_key = env.get(args.key_env) or ""
    ws_url = env.get(args.url_env) or ""
    if not api_key or not ws_url:
        raise SystemExit(f"缺少 {args.key_env} 或 {args.url_env}")
    base = re.match(r"^(https?://[^/]+)", ws_url).group(1)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-DashScope-Async": "enable",
    }
    auth = {"Authorization": f"Bearer {api_key}"}
    print(f"Host : {mask_url(base)} | Model: {MODEL} | {RESOLUTION} | 每段 {DURATION}s")
    OUT_DIR.mkdir(exist_ok=True)

    wanted = [args.segment] if args.segment else sorted(SEGMENTS)
    tasks = {}
    for seg in wanted:
        mp = meta_path(seg)
        if mp.is_file():
            meta = json.loads(mp.read_text(encoding="utf-8"))
            if meta.get("downloaded") and (OUT_DIR / f"happywan_nanjing_seg{seg}.mp4").is_file():
                print(f"段{seg}: 已下载，跳过（如需重生成请删除该 meta 与 mp4）")
                continue
            if meta.get("task_id"):
                tasks[seg] = meta["task_id"]
                print(f"段{seg}: 续查已有任务 {meta['task_id']}")
                continue
        payload = {
            "model": MODEL,
            "input": {"prompt": SEGMENTS[seg]},
            "parameters": {
                "resolution": RESOLUTION,
                "ratio": "16:9",
                "duration": DURATION,
                "audio": False,  # 成品音轨后期统一贴 HappyShrimp 歌曲，不用模型自动配乐
                "watermark": False,
                "prompt_extend": False,  # 关掉自动扩写，避免冲淡秒级镜头顺序指令
            },
        }
        resp = requests.post(base + CREATE_PATH, headers=headers, json=payload, timeout=120)
        print(f"段{seg}: 创建 HTTP {resp.status_code}")
        body = resp.json()
        if resp.status_code != 200 or "output" not in body:
            print(json.dumps(body, ensure_ascii=False)[:800])
            raise SystemExit(1)
        task_id = body["output"]["task_id"]
        tasks[seg] = task_id
        mp.write_text(json.dumps({"task_id": task_id, "model": MODEL, "duration": DURATION,
                                  "resolution": RESOLUTION, "downloaded": False},
                                 ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"段{seg}: task_id={task_id}（已落盘，重跑自动续查）")

    if not tasks:
        print("无待处理任务")
        return

    deadline = time.time() + args.max_wait
    done = set()
    while tasks and time.time() < deadline:
        time.sleep(30)
        for seg, task_id in list(tasks.items()):
            if seg in done:
                continue
            try:
                r = requests.get(base + TASK_PATH.format(task_id=task_id), headers=auth, timeout=60)
            except requests.RequestException as exc:
                # DNS 抖动 / 临时断网不视为任务失败，下轮继续查
                print(f"段{seg}: 查询网络异常（{type(exc).__name__}），30s 后重试")
                continue
            if r.status_code != 200:
                print(f"段{seg}: 查询 HTTP {r.status_code}")
                continue
            data = r.json()
            out = data.get("output", {})
            status = out.get("task_status")
            print(f"  [{time.strftime('%H:%M:%S')}] 段{seg}: {status}")
            if status == "SUCCEEDED":
                video_url = out.get("video_url")
                try:
                    video = requests.get(video_url, timeout=600)
                    video.raise_for_status()
                except requests.RequestException as exc:
                    print(f"段{seg}: 下载异常（{type(exc).__name__}），下轮重试")
                    continue
                target = OUT_DIR / f"happywan_nanjing_seg{seg}.mp4"
                target.write_bytes(video.content)
                mp = meta_path(seg)
                meta = json.loads(mp.read_text(encoding="utf-8"))
                meta.update({"downloaded": True, "usage": data.get("usage"),
                             "submit_time": out.get("submit_time"), "end_time": out.get("end_time")})
                mp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"段{seg}: 已下载 {target.name}  {len(video.content)/1024/1024:.1f} MB")
                done.add(seg)
            elif status in ("FAILED", "CANCELED", "UNKNOWN"):
                print(f"段{seg} 失败: {json.dumps(out, ensure_ascii=False)[:600]}")
                done.add(seg)
        if len(done) == len(tasks):
            break
    missing = [s for s in tasks if s not in done]
    if missing:
        raise SystemExit(f"轮询超时，段 {missing} 可重跑本脚本续查")


if __name__ == "__main__":
    main()
