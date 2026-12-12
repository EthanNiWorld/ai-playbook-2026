#!/usr/bin/env python3
"""真实任务四段计时（在 ECS 上运行，**会产生计费**）。

四段口径（与测试方案一致）：
  T1 客户端上传   = body 发完 - header 发完
  T2 服务端收到请求 = 响应首字节 - body 发完（含受理；素材回源若同步发生会计入）
  T3 服务端返回请求 = 响应体读完 - 首字节
  T4 服务端返回结果 = T4a 排队(scheduled-submit) + T4b 执行(end-scheduled) + T4c 客户端下载

环境变量：
  HW_CN_KEY / HW_CN_PUBLIC_HOST      北京（workspace 端点实测 403，只能用公共域名）
  HW_US_KEY / HW_US_HOST / HW_US_PUBLIC_HOST   美国
  HW_URLS   预签名 URL 映射 json（bench_oss.py 产出）
"""
import argparse
import base64
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import http_timing  # noqa: E402

SUBMIT_PATH = "/api/v1/services/aigc/video-generation/video-synthesis"
POLL_SEC = 5
MAX_POLL_SEC = 900

PROMPT_T2V = "一只纸鹤在晨光中缓缓飞过窗台，镜头轻微推进"
PROMPT_I2V = "画面中的景物缓慢流动，镜头轻微推进，光影自然"
PROMPT_EDIT = "把视频1里的背景改成黄昏的海边，整体色调偏暖"


def mask_host(host):
    """回显前抹掉 workspace ID 与 OSS 随机前缀，避免账号资源标识入库。"""
    import re
    host = re.sub(
        r"((?:llm|ws)-[a-z0-9]{4})[a-z0-9]+(\.[a-z0-9-]+\.maas\.aliyuncs\.com)",
        r"\1****\2", host)
    host = re.sub(r"^(dashscope-[a-z0-9]{2})[a-z0-9]+(\.oss-accelerate\.aliyuncs\.com)$",
                  r"\1****\2", host)
    return host


def targets():
    """按需装配：只注入部分地域的环境变量时（如 GA 对照组只给 SG），其余跳过。"""
    spec = [
        ("cn", "HW_CN_KEY", "HW_CN_PUBLIC_HOST", "happywan-prime"),
        ("us", "HW_US_KEY", "HW_US_HOST", "happywan-prime-us"),
        ("us-public", "HW_US_KEY", "HW_US_PUBLIC_HOST", "happywan-prime-us"),
        # 新加坡：文档示例 model 仍为 happywan-prime，靠端点地域区分
        ("sg", "HW_SG_KEY", "HW_SG_HOST", "happywan-prime"),
        ("sg-public", "HW_SG_KEY", "HW_SG_PUBLIC_HOST", "happywan-prime"),
    ]
    out = {}
    for name, key_var, host_var, model in spec:
        k = os.environ.get(key_var)
        h = os.environ.get(host_var)
        if k and h:
            out[name] = {"key": k, "host": h, "model": model}
    return out


def build_body(scene, media_mode, urls, img_path, resolution, duration,
               video_name=None):
    payload = {"model": None, "input": {"prompt": None}, "parameters": {}}
    p = payload["parameters"]
    p["resolution"] = resolution
    p["prompt_extend"] = True
    p["watermark"] = False

    if scene == "t2v":
        payload["input"]["prompt"] = PROMPT_T2V
        p["duration"] = duration
        p["ratio"] = "16:9"
        p["reference_task_type"] = "auto"
        return payload

    if scene == "i2v":
        payload["input"]["prompt"] = PROMPT_I2V
        p["duration"] = duration
        p["reference_task_type"] = "auto"
        if media_mode == "base64":
            with open(img_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            payload["input"]["media"] = [{
                "type": "first_frame",
                "url": "data:image/jpeg;base64," + b64}]
        else:
            payload["input"]["media"] = [{
                "type": "first_frame", "url": urls["img_1080p.jpg"][media_mode]}]
        return payload

    if scene == "edit":
        payload["input"]["prompt"] = PROMPT_EDIT
        p["ratio"] = "adaptive"
        p["duration"] = -1
        p["reference_task_type"] = "edit"
        vid = video_name or ("v8_720p.mp4" if duration <= 10 else "v45_720p.mp4")
        payload["input"]["media"] = [{
            "type": "reference_video", "url": urls[vid][media_mode]}]
        return payload

    raise ValueError(scene)


def download(url, out_path, timeout=900):
    import http.client
    import ssl
    import urllib.parse
    u = urllib.parse.urlsplit(url)
    if u.scheme == "https":
        conn = http.client.HTTPSConnection(u.hostname, 443, timeout=timeout,
                                           context=ssl.create_default_context())
    else:
        conn = http.client.HTTPConnection(u.hostname, 80, timeout=timeout)
    t0 = time.time()
    conn.request("GET", u.path + "?" + u.query)
    resp = conn.getresponse()
    data = resp.read()
    t1 = time.time()
    conn.close()
    if out_path:
        with open(out_path, "wb") as f:
            f.write(data)
    return {"status": resp.status, "bytes": len(data),
            "sec": round(t1 - t0, 3),
            "mbps": round(len(data) * 8 / 1e6 / max(t1 - t0, 1e-6), 3)}


def run_case(case, tg, urls, img_path, out_dir, f):
    tid = case["id"]
    t = tg[case["target"]]
    resolution = case.get("resolution", "480P")
    duration = case.get("duration", 8)
    body_obj = build_body(case["scene"], case.get("media"), urls, img_path,
                          resolution, duration, case.get("video"))
    body_obj["model"] = t["model"]
    body = json.dumps(body_obj, ensure_ascii=False).encode("utf-8")
    headers = {
        "Authorization": "Bearer " + t["key"],
        "Content-Type": "application/json",
        "X-DashScope-Async": "enable",
    }
    url = "https://%s%s" % (t["host"], SUBMIT_PATH)

    rec = {"id": tid, "target": case["target"], "scene": case["scene"],
           "media": case.get("media"), "resolution": resolution,
           "duration": duration, "body_bytes": len(body),
           "host_masked": mask_host(t["host"])}

    r = http_timing.timed_request(url, "POST", headers, body, timeout=1800,
                                  resolve_ip=os.environ.get("HW_RESOLVE_IP") or None)
    rec["submit_status"] = r["status"]
    rec["T1_upload_sec"] = r["upload_sec"]
    rec["T1_upload_mbps"] = r["upload_mbps"]
    rec["T2_server_recv_sec"] = r["wait_sec"]
    # t_end / t_first_byte 均为相对请求开始的秒数（http_timing 口径）
    rec["T3_resp_body_sec"] = round(r["t_end"] - r["t_first_byte"], 3)
    rec["submit_total_sec"] = r["t_end"]
    rec["t_tcp"] = r["t_tcp"]
    rec["t_tls"] = r["t_tls"]
    rec["submit_resp"] = r["body"][:400].decode("utf-8", "replace")

    if r["status"] != 200:
        rec["result"] = "SUBMIT_FAILED"
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        print("[%s] submit FAILED %s %s" % (tid, r["status"], rec["submit_resp"][:120]),
              flush=True)
        return rec

    task_id = json.loads(r["body"])["output"]["task_id"]
    rec["task_id"] = task_id

    t_poll0 = time.time()
    status = None
    polls = 0
    last = None
    while time.time() - t_poll0 < MAX_POLL_SEC:
        time.sleep(POLL_SEC)
        polls += 1
        q = http_timing.timed_request(
            "https://%s/api/v1/tasks/%s" % (t["host"], task_id), "GET",
            {"Authorization": "Bearer " + t["key"]}, None, timeout=120,
            resolve_ip=os.environ.get("HW_RESOLVE_IP") or None)
        if q["status"] != 200:
            rec["poll_error"] = "%s %s" % (
                q["status"], q["body"][:200].decode("utf-8", "replace"))
            break
        data = json.loads(q["body"])
        status = data["output"]["task_status"]
        last = data
        if status in ("SUCCEEDED", "FAILED", "CANCELED"):
            break

    rec["polls"] = polls
    rec["poll_wall_sec"] = round(time.time() - t_poll0, 3)
    rec["task_status"] = status
    if last:
        o = last.get("output", {})
        rec["T4a_queue_sec"] = _diff(o.get("scheduled_time"), o.get("submit_time"))
        rec["T4b_exec_sec"] = _diff(o.get("end_time"), o.get("scheduled_time"))
        rec["submit_time"] = o.get("submit_time")
        rec["scheduled_time"] = o.get("scheduled_time")
        rec["end_time"] = o.get("end_time")
        if status == "FAILED":
            rec["fail_msg"] = json.dumps(o.get("message", o), ensure_ascii=False)[:400]
        if status == "SUCCEEDED":
            vurl = o.get("video_url")
            rec["video_url_host"] = mask_host(vurl.split("/")[2]) if vurl else None
            if vurl:
                d = download(vurl, os.path.join(out_dir, tid + ".mp4"))
                rec["T4c_download"] = d

    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    f.flush()
    print("[%s] %s T1=%.2fs T2=%.2fs T3=%.2fs total=%.2fs | %s in %ss queue=%s exec=%s" % (
        tid, r["status"], rec["T1_upload_sec"], rec["T2_server_recv_sec"],
        rec["T3_resp_body_sec"], rec["submit_total_sec"], status,
        rec["poll_wall_sec"], rec.get("T4a_queue_sec"), rec.get("T4b_exec_sec")),
        flush=True)
    return rec


def _diff(a, b):
    """DashScope 时间戳有两种形态：'2026-12-12T18:17:09.106Z' 与 '2026-12-12 18:49:21.274'。"""
    if not a or not b:
        return None

    def parse(s):
        s = s.replace("T", " ").replace("Z", "").strip()
        base, _, frac = s.partition(".")
        t = time.mktime(time.strptime(base, "%Y-%m-%d %H:%M:%S"))
        return t + (float("0." + frac) if frac else 0.0)

    try:
        return round(parse(a) - parse(b), 3)
    except Exception:
        return None


CASES = [
    # 文生视频：两端基线
    {"id": "t2v_cn", "target": "cn", "scene": "t2v", "duration": 8},
    {"id": "t2v_us", "target": "us", "scene": "t2v", "duration": 8},
    # 图生视频：Base64 内联 vs URL，素材地域 × 推理地域 四象限
    {"id": "i2v_cn_b64", "target": "cn", "scene": "i2v", "media": "base64",
     "duration": 8},
    {"id": "i2v_us_b64", "target": "us", "scene": "i2v", "media": "base64",
     "duration": 8},
    {"id": "i2v_cn_urlcn", "target": "cn", "scene": "i2v", "media": "cn",
     "duration": 8},
    {"id": "i2v_us_urlus", "target": "us", "scene": "i2v", "media": "us",
     "duration": 8},
    {"id": "i2v_us_urlcn", "target": "us", "scene": "i2v", "media": "cn",
     "duration": 8},
    {"id": "i2v_cn_urlus", "target": "cn", "scene": "i2v", "media": "us",
     "duration": 8},
    # 视频编辑 8s：素材地域 × 推理地域 四象限
    {"id": "edit_cn_urlcn", "target": "cn", "scene": "edit", "media": "cn",
     "resolution": "720P", "duration": 8, "video": "v8_720p.mp4"},
    {"id": "edit_us_urlus", "target": "us", "scene": "edit", "media": "us",
     "resolution": "720P", "duration": 8, "video": "v8_720p.mp4"},
    {"id": "edit_us_urlcn", "target": "us", "scene": "edit", "media": "cn",
     "resolution": "720P", "duration": 8, "video": "v8_720p.mp4"},
    {"id": "edit_cn_urlus", "target": "cn", "scene": "edit", "media": "us",
     "resolution": "720P", "duration": 8, "video": "v8_720p.mp4"},
    # 视频编辑 10s：四象限（用户要求用 10s 代替 45s）
    {"id": "edit10_cn_urlcn", "target": "cn", "scene": "edit", "media": "cn",
     "resolution": "720P", "duration": 10, "video": "v10_720p.mp4"},
    {"id": "edit10_us_urlus", "target": "us", "scene": "edit", "media": "us",
     "resolution": "720P", "duration": 10, "video": "v10_720p.mp4"},
    {"id": "edit10_us_urlcn", "target": "us", "scene": "edit", "media": "cn",
     "resolution": "720P", "duration": 10, "video": "v10_720p.mp4"},
    {"id": "edit10_cn_urlus", "target": "cn", "scene": "edit", "media": "us",
     "resolution": "720P", "duration": 10, "video": "v10_720p.mp4"},
    # 新加坡节点对照（验证「美国到新加坡是否比到北京好」）
    {"id": "i2v_sg_b64", "target": "sg", "scene": "i2v", "media": "base64",
     "duration": 8},
    {"id": "i2v_sg_urlsg", "target": "sg", "scene": "i2v", "media": "sg",
     "duration": 8},
    {"id": "edit_sg_urlsg", "target": "sg", "scene": "edit", "media": "sg",
     "resolution": "720P", "duration": 8, "video": "v8_720p.mp4"},
    {"id": "edit_sg_urlcn", "target": "sg", "scene": "edit", "media": "cn",
     "resolution": "720P", "duration": 8, "video": "v8_720p.mp4"},
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/root/hw/results/task.jsonl")
    ap.add_argument("--urls", default=os.environ.get("HW_URLS", "/root/hw/urls.json"))
    ap.add_argument("--img", default="/root/hw/assets/img_1080p.jpg")
    ap.add_argument("--dl-dir", default="/root/hw/dl")
    ap.add_argument("--only", default="", help="逗号分隔的 case id，缺省跑全部")
    args = ap.parse_args()

    tg = targets()
    urls = json.load(open(args.urls))
    if not os.path.isdir(args.dl_dir):
        os.makedirs(args.dl_dir)
    out_dir = os.path.dirname(os.path.abspath(args.out))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    only = set(x for x in args.only.split(",") if x)
    cases = [c for c in CASES if not only or c["id"] in only]
    print("cases: %d" % len(cases), flush=True)

    with open(args.out, "a") as f:
        for c in cases:
            try:
                run_case(c, tg, urls, args.img, args.dl_dir, f)
            except Exception as e:  # 单 case 失败不中断整轮
                print("[%s] EXC %s" % (c["id"], e), flush=True)
                f.write(json.dumps({"id": c["id"], "result": "EXC",
                                    "err": str(e)[:400]}, ensure_ascii=False) + "\n")
                f.flush()
    print("TASK_DONE", flush=True)


if __name__ == "__main__":
    main()
