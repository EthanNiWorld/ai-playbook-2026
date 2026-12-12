#!/usr/bin/env python3
"""汇总 happywan_crossregion 实测结果，输出四段耗时对比表。

读取：
  results/submit_*.jsonl   提交阶段零成本矩阵（400/404 探测，不计费）
  results/oss.jsonl        素材链路（跨洋下载 / 同地域上传）
  results/task.jsonl       真实任务四段计时（计费）

用法：python3 analyze.py --dir <results 目录>
"""
import argparse
import collections
import json
import os
import statistics
import time


def _parse_ts(s):
    """DashScope 时间戳两种形态：'2026-12-12T18:17:09.106Z' / '2026-12-12 18:49:21.274'。"""
    s = s.replace("T", " ").replace("Z", "").strip()
    base, _, frac = s.partition(".")
    t = time.mktime(time.strptime(base, "%Y-%m-%d %H:%M:%S"))
    return t + (float("0." + frac) if frac else 0.0)


def ts_diff(a, b):
    if not a or not b:
        return None
    try:
        return round(_parse_ts(a) - _parse_ts(b), 3)
    except Exception:
        return None


def load(path):
    if not os.path.exists(path):
        return []
    rows = []
    for line in open(path):
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


def med(vals):
    vals = [v for v in vals if isinstance(v, (int, float))]
    return round(statistics.median(vals), 3) if vals else None


def p90(vals):
    vals = sorted(v for v in vals if isinstance(v, (int, float)))
    if not vals:
        return None
    return round(vals[min(len(vals) - 1, int(len(vals) * 0.9))], 3)


def fmt(v, w=7):
    return ("%s" % v).rjust(w) if v is not None else "-".rjust(w)


def _size_label(size):
    if not size:
        return "0（仅 prompt）"
    if size >= 1e6:
        return "%gMB" % (size / 1e6)
    return "%gKB" % (size / 1e3)


def submit_table(rows, out):
    if not rows:
        return
    g = collections.defaultdict(list)
    for r in rows:
        g[(r.get("target"), r.get("size"))].append(r)
    out.append("## 提交阶段（零成本探测，body 大小 × 端点）")
    out.append("")
    out.append("| 端点 | body | n | T1 上传(s) | 吞吐(Mbps) | T2 等待(s) | 总提交(s) | P90 总(s) |")
    out.append("|---|---|---|---|---|---|---|---|")
    for (tgt, size) in sorted(g, key=lambda x: (x[0] or "", x[1] or 0)):
        rs = g[(tgt, size)]
        # t_end 是相对请求开始的秒数（http_timing 口径），即「提交合计」
        tot = [r.get("t_end") for r in rs]
        out.append("| %s | %s | %d | %s | %s | %s | %s | %s |" % (
            tgt, _size_label(size), len(rs),
            fmt(med([r.get("upload_sec") for r in rs])),
            fmt(med([r.get("upload_mbps") for r in rs])),
            fmt(med([r.get("wait_sec") for r in rs])),
            fmt(med(tot)), fmt(p90(tot))))
    out.append("")


def oss_table(rows, out):
    if not rows:
        return
    out.append("## 素材链路 T0（URL 方式特有）")
    out.append("")
    out.append("| 操作 | 地域 | 文件 | 大小 | 耗时(s) | 吞吐(Mbps) |")
    out.append("|---|---|---|---|---|---|")
    for r in rows:
        region = r.get("endpoint", "").split(".")[0].replace("oss-", "")
        out.append("| %s | %s | %s | %.1fMB | %.2f | %.2f |" % (
            r.get("op"), region, os.path.basename(r.get("key", "")),
            r.get("bytes", 0) / 1e6, r.get("sec", 0), r.get("mbps", 0)))
    out.append("")


def task_table(rows, out):
    if not rows:
        return
    out.append("## 真实任务四段计时")
    out.append("")
    out.append("| case | 端点 | 场景 | 素材 | body | T1 上传 | T2 受理 | T3 响应 | 提交合计 | "
               "T4a 排队 | T4b 执行 | T4c 下载 | 状态 |")
    out.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        dl = r.get("T4c_download") or {}
        # T4a/T4b 优先用采集时算好的值，缺失时从原始时间戳补算
        q = r.get("T4a_queue_sec")
        if q is None:
            q = ts_diff(r.get("scheduled_time"), r.get("submit_time"))
        e = r.get("T4b_exec_sec")
        if e is None:
            e = ts_diff(r.get("end_time"), r.get("scheduled_time"))
        out.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r.get("id"), r.get("target"), r.get("scene"), r.get("media") or "-",
            _size_label(r.get("body_bytes")),
            fmt(r.get("T1_upload_sec")), fmt(r.get("T2_server_recv_sec")),
            fmt(r.get("T3_resp_body_sec")), fmt(r.get("submit_total_sec")),
            fmt(q), fmt(e),
            fmt(dl.get("sec")), r.get("task_status") or r.get("result")))
    out.append("")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results")
    args = ap.parse_args()

    out = []
    submit_rows = []
    if os.path.isdir(args.dir):
        for name in sorted(os.listdir(args.dir)):
            if name.startswith("submit_") and name.endswith(".jsonl"):
                submit_rows += load(os.path.join(args.dir, name))
    submit_table(submit_rows, out)
    oss_table(load(os.path.join(args.dir, "oss.jsonl")), out)
    task_table(load(os.path.join(args.dir, "task.jsonl")), out)

    print("\n".join(out))


if __name__ == "__main__":
    main()
