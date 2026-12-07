#!/usr/bin/env python3
"""推理服务瓶颈探针：判定 GPU 是否跑满 + 瓶颈归因。

三种数据源，各自可选、逐级降级：
  * nvidia-smi    —— 功耗/TDP、SM 时钟、throttle 位掩码、空转占比
  * dcgm-exporter —— PROF_* 硬件计数器（DRAM / Tensor / SM / occupancy）、violation 时长、PCIe 吞吐
  * vLLM /metrics —— 队列、KV 使用率、抢占、prefill/decode/queue 阶段耗时

全部不可见时（只有 URL + key）自动降级为黑盒吞吐拐点判定。

口径提醒：
  * 功耗低于 TDP ≠ 没跑满（decode 是显存带宽瓶颈，算力空闲是正常现象）
  * nvidia-smi 的 utilization.gpu 只表示「采样周期内有 kernel 在跑的时间占比」，与算力饱和无关
  * DCGM profiling 字段需要 dcgm-exporter 自定义 fields 文件，默认字段集不含 PROF_*
"""

import argparse
import csv
import json
import os
import random
import re
import statistics
import subprocess
import threading
import time
import urllib.request
import uuid
from collections import Counter
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# NVML nvmlClocksThrottleReason* 位掩码（nvidia-smi csv 模式下返回十六进制）
THROTTLE_BITS = {
    0x0000000000000001: "GpuIdle",
    0x0000000000000002: "ApplicationsClocksSetting",
    0x0000000000000004: "SwPowerCap",
    0x0000000000000008: "HwSlowdown",
    0x0000000000000010: "SyncBoost",
    0x0000000000000020: "SwThermalSlowdown",
    0x0000000000000040: "HwThermalSlowdown",
    0x0000000000000080: "HwPowerBrakeSlowdown",
    0x0000000000000100: "DisplayClockSetting",
}
POWER_CAP_REASONS = {"SwPowerCap", "HwPowerBrakeSlowdown"}
THERMAL_REASONS = {"SwThermalSlowdown", "HwThermalSlowdown", "HwSlowdown"}

GPU_QUERY = ",".join([
    "index", "utilization.gpu", "utilization.memory",
    "power.draw", "power.limit", "enforced.power.limit",
    "clocks.sm", "clocks.max.sm", "clocks.mem",
    "temperature.gpu", "clocks_throttle_reasons.active",
    "memory.used", "memory.total",
])
GPU_FIELDS = GPU_QUERY.split(",")

# DCGM 字段。PROF_* 需 dcgm-exporter 自定义 fields 文件；VIOLATION 为累计微秒（counter）
DCGM_METRICS = {
    "DCGM_FI_DEV_GPU_UTIL", "DCGM_FI_DEV_MEM_COPY_UTIL",
    "DCGM_FI_DEV_POWER_USAGE", "DCGM_FI_DEV_POWER_MGMT_LIMIT",
    "DCGM_FI_DEV_SM_CLOCK", "DCGM_FI_DEV_MEM_CLOCK", "DCGM_FI_DEV_GPU_TEMP",
    "DCGM_FI_DEV_FB_USED", "DCGM_FI_DEV_FB_FREE",
    "DCGM_FI_DEV_PCIE_TX_THROUGHPUT", "DCGM_FI_DEV_PCIE_RX_THROUGHPUT",
    "DCGM_FI_DEV_NVLINK_BANDWIDTH_TOTAL",
    "DCGM_FI_DEV_POWER_VIOLATION", "DCGM_FI_DEV_THERMAL_VIOLATION",
    "DCGM_FI_PROF_GR_ENGINE_ACTIVE", "DCGM_FI_PROF_SM_ACTIVE",
    "DCGM_FI_PROF_SM_OCCUPANCY", "DCGM_FI_PROF_PIPE_TENSOR_ACTIVE",
    "DCGM_FI_PROF_PIPE_FP32_ACTIVE", "DCGM_FI_PROF_PIPE_FP16_ACTIVE",
    "DCGM_FI_PROF_DRAM_ACTIVE",
}
# vLLM 字段。*_sum / *_count / *_total 为 counter，需差分
VLLM_METRICS = {
    "vllm:num_requests_running", "vllm:num_requests_waiting",
    "vllm:kv_cache_usage_perc", "vllm:gpu_cache_usage_perc",
    "vllm:num_preemptions_total",
    "vllm:prefix_cache_hits_total", "vllm:prefix_cache_queries_total",
    "vllm:prompt_tokens_total", "vllm:generation_tokens_total",
    "vllm:spec_decode_num_accepted_tokens_total", "vllm:spec_decode_num_draft_tokens_total",
    "vllm:request_queue_time_seconds_sum", "vllm:request_queue_time_seconds_count",
    "vllm:request_prefill_time_seconds_sum", "vllm:request_prefill_time_seconds_count",
    "vllm:request_decode_time_seconds_sum", "vllm:request_decode_time_seconds_count",
    "vllm:request_inference_time_seconds_sum",
    "vllm:time_to_first_token_seconds_sum", "vllm:time_to_first_token_seconds_count",
    "vllm:time_per_output_token_seconds_sum", "vllm:time_per_output_token_seconds_count",
}
ALL_METRICS = DCGM_METRICS | VLLM_METRICS

METRIC_LINE = re.compile(r"^([A-Za-z_:][A-Za-z0-9_:]*)(?:\{([^}]*)\})?\s+([-+0-9.eE]+|NaN|[+-]?Inf)\s*$")
LABEL_PAIR = re.compile(r'([A-Za-z_][A-Za-z0-9_]*)="((?:[^"\\]|\\.)*)"')

FILLER_WORDS = (
    "latency throughput bandwidth kernel scheduler tensor memory cache prefix decode prefill "
    "quantization attention pipeline replica topology concurrency batching token embedding "
    "gradient checkpoint inference streaming residency eviction partition"
).split()


# ---------------------------------------------------------------- 通用工具

def pct(values, q):
    """线性插值分位数，q 取 0~100。"""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    pos = (len(ordered) - 1) * q / 100
    low = int(pos)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (pos - low)


def to_float(raw):
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def decode_throttle(raw):
    if raw is None:
        return []
    text = str(raw).strip()
    try:
        mask = int(text, 16) if text.lower().startswith("0x") else int(text)
    except ValueError:
        # [Not Supported] 之类不应污染 throttle 计数
        return []
    return [name for bit, name in THROTTLE_BITS.items() if mask & bit]


def is_counter(name):
    return name.endswith(("_total", "_sum", "_count")) or "VIOLATION" in name


def parse_prometheus(text):
    """解析 Prometheus 文本格式，产出 (name, labels, value)。保留多实例/多卡的多行。"""
    for line in text.splitlines():
        if not line or line[0] == "#":
            continue
        m = METRIC_LINE.match(line)
        if not m:
            continue
        name, raw_labels, raw_value = m.groups()
        labels = dict(LABEL_PAIR.findall(raw_labels or ""))
        value = to_float(raw_value)
        if value is None:
            continue
        yield name, labels, value


# ---------------------------------------------------------------- nvidia-smi 采样

class GpuSampler:
    """后台线程持续采 nvidia-smi，按时间戳切片给每一档压测用。"""

    def __init__(self, interval):
        self.interval = interval
        self.samples = []
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.available = self._probe()

    @staticmethod
    def _probe():
        try:
            subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, timeout=15, check=True)
            return True
        except (OSError, subprocess.SubprocessError):
            return False

    def start(self):
        if self.available:
            self.thread.start()

    def stop(self):
        if self.available:
            self.stop_event.set()
            self.thread.join(timeout=self.interval + 10)

    def _run(self):
        while not self.stop_event.is_set():
            try:
                output = subprocess.check_output(
                    ["nvidia-smi", f"--query-gpu={GPU_QUERY}", "--format=csv,noheader,nounits"],
                    text=True, timeout=30,
                )
            except (OSError, subprocess.SubprocessError):
                self.stop_event.wait(self.interval)
                continue
            stamp = time.time()
            for line in output.strip().splitlines():
                parts = [item.strip() for item in line.split(",")]
                if len(parts) != len(GPU_FIELDS):
                    continue
                row = dict(zip(GPU_FIELDS, parts))
                row["ts"] = stamp
                row["throttle"] = decode_throttle(row["clocks_throttle_reasons.active"])
                self.samples.append(row)
            self.stop_event.wait(self.interval)

    def window(self, start_ts, end_ts):
        return [s for s in self.samples if start_ts <= s["ts"] <= end_ts]


def summarize_gpu(rows):
    """把一个时间窗内的 nvidia-smi 采样聚合成判定所需指标。"""
    result = {}
    for gpu in sorted({r["index"] for r in rows}):
        items = [r for r in rows if r["index"] == gpu]

        def series(field):
            vals = [to_float(r[field]) for r in items]
            return [v for v in vals if v is not None]

        powers, limits = series("power.draw"), []
        for r in items:
            lim = to_float(r["enforced.power.limit"]) or to_float(r["power.limit"])
            if lim:
                limits.append(lim)
        utils, clocks, max_clocks = series("utilization.gpu"), series("clocks.sm"), series("clocks.max.sm")
        temps, mem_used = series("temperature.gpu"), series("memory.used")

        reasons = Counter()
        for r in items:
            reasons.update(r["throttle"])

        power_mean = statistics.fmean(powers) if powers else 0.0
        limit = statistics.fmean(limits) if limits else 0.0
        clock_mean = statistics.fmean(clocks) if clocks else 0.0
        result[gpu] = {
            "samples": len(items),
            "power_mean_w": power_mean,
            "power_max_w": max(powers) if powers else 0.0,
            "power_limit_w": limit,
            "power_ratio": power_mean / limit if limit else 0.0,
            "util_mean": statistics.fmean(utils) if utils else 0.0,
            "idle_frac": sum(1 for u in utils if u < 5) / len(utils) if utils else 0.0,
            "clock_mean_mhz": clock_mean,
            "clock_min_mhz": min(clocks) if clocks else 0.0,
            "clock_ratio": (clock_mean / statistics.fmean(max_clocks)) if clocks and max_clocks else 0.0,
            "temp_max_c": max(temps) if temps else 0.0,
            "mem_used_max_mib": max(mem_used) if mem_used else 0.0,
            "throttle": dict(reasons),
        }
    return result


# ---------------------------------------------------------------- Prometheus 采样（DCGM + vLLM）

class MetricsSampler:
    """后台线程持续抓 Prometheus 端点。gauge 取窗口均值，counter 取窗口内速率。"""

    def __init__(self, urls, interval):
        self.urls = urls
        self.interval = interval
        self.samples = []
        self.errors = {}
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        if self.urls:
            self.thread.start()

    def stop(self):
        if self.urls:
            self.stop_event.set()
            self.thread.join(timeout=self.interval + 15)

    def _run(self):
        while not self.stop_event.is_set():
            for url in self.urls:
                try:
                    with urllib.request.urlopen(url, timeout=10) as resp:
                        text = resp.read().decode(errors="replace")
                except Exception as exc:  # noqa: BLE001 - 端点不可用不应中断压测
                    self.errors[url] = type(exc).__name__
                    continue
                stamp = time.time()
                for name, labels, value in parse_prometheus(text):
                    if name in ALL_METRICS:
                        self.samples.append({"ts": stamp, "url": url, "name": name,
                                             "labels": labels, "value": value})
            self.stop_event.wait(self.interval)


def summarize_metrics(samples, start_ts, end_ts):
    """按 (指标, 实例/卡) 分组聚合。返回 {instance: {metric: {mean,max,min,rate}}}。"""
    grouped = {}
    for s in samples:
        if not (start_ts <= s["ts"] <= end_ts):
            continue
        inst = s["labels"].get("gpu") or s["labels"].get("instance") or "0"
        grouped.setdefault((s["name"], inst), []).append((s["ts"], s["value"]))

    out = {}
    for (name, inst), rows in grouped.items():
        rows.sort()
        values = [v for _, v in rows]
        entry = {"n": len(values), "mean": statistics.fmean(values),
                 "max": max(values), "min": min(values)}
        if is_counter(name) and len(values) >= 2:
            span = rows[-1][0] - rows[0][0]
            if span > 0:
                entry["rate"] = (values[-1] - values[0]) / span
        out.setdefault(inst, {})[name] = entry
    return out


def split_metrics(agg):
    """按指标名前缀拆成 DCGM 与 vLLM 两组；无对应指标的实例不建空组。"""
    dcgm, vllm = {}, {}
    for inst, metrics in agg.items():
        d = {k: v for k, v in metrics.items() if k.startswith("DCGM_")}
        v = {k: v for k, v in metrics.items() if k.startswith("vllm:")}
        if d:
            dcgm[inst] = d
        if v:
            vllm[inst] = v
    return dcgm, vllm


def peak(dcgm, name, field="mean"):
    """跨卡取最大值（饱和判断看最忙那张卡）。无数据返回 None。"""
    vals = [m[name][field] for m in dcgm.values()
            if name in m and m[name].get(field) is not None]
    return max(vals) if vals else None


def vllm_mean(vllm, name):
    """counter 速率 ÷ count 速率 = 平均值（如平均排队耗时）。"""
    sums = [m[name]["rate"] for m in vllm.values() if name in m and m[name].get("rate") is not None]
    counts = [m[name.replace("_sum", "_count")]["rate"] for m in vllm.values()
              if name.replace("_sum", "_count") in m and m[name.replace("_sum", "_count")].get("rate") is not None]
    if not sums or not counts or sum(counts) <= 0:
        return None
    return sum(sums) / sum(counts)


# ---------------------------------------------------------------- host CPU 采样

class HostSampler:
    """Linux /proc/stat 的 CPU 利用率采样；非 Linux 或无权限时静默降级。"""

    def __init__(self, interval):
        self.interval = interval
        self.samples = []
        self.stop_event = threading.Event()
        self.available = Path("/proc/stat").exists()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        if self.available:
            self.thread.start()

    def stop(self):
        if self.available:
            self.stop_event.set()
            self.thread.join(timeout=self.interval + 5)

    @staticmethod
    def _read():
        try:
            parts = Path("/proc/stat").read_text().splitlines()[0].split()
        except (OSError, IndexError):
            return None
        if len(parts) < 5:
            return None
        total = sum(int(x) for x in parts[1:8])
        idle = int(parts[3]) + (int(parts[4]) if len(parts) > 4 else 0)
        return idle, total

    def _run(self):
        while not self.stop_event.is_set():
            snap = self._read()
            if snap:
                self.samples.append((time.time(), *snap))
            self.stop_event.wait(self.interval)

    def window(self, start_ts, end_ts):
        rows = [s for s in self.samples if start_ts <= s[0] <= end_ts]
        if len(rows) < 2:
            return None
        idle_delta = rows[-1][1] - rows[0][1]
        total_delta = rows[-1][2] - rows[0][2]
        if total_delta <= 0:
            return None
        return 1.0 - idle_delta / total_delta


# ---------------------------------------------------------------- 瓶颈归因

def diagnose(stage, cfg):
    """综合 nvidia-smi / DCGM / vLLM / host 给出瓶颈归因。返回 [(code, 说明)]，顺序即优先级。"""
    gpu = stage.get("gpu") or {}
    dcgm = stage.get("dcgm") or {}
    vllm = stage.get("vllm") or {}
    host = stage.get("host")
    out = []

    if not gpu and not dcgm:
        return [("NO_HARDWARE_DATA",
                 "未采到 nvidia-smi 与 DCGM 数据，无法定位硬件瓶颈；饱和与否只能看吞吐曲线")]

    def gmax(field):
        return max((s.get(field, 0.0) or 0.0 for s in gpu.values()), default=0.0)

    # 1. 硬件限频：优先 DCGM violation 时长占比，缺失时退回 nvidia-smi 位掩码
    power_viol = peak(dcgm, "DCGM_FI_DEV_POWER_VIOLATION", "rate")
    thermal_viol = peak(dcgm, "DCGM_FI_DEV_THERMAL_VIOLATION", "rate")
    reasons = set()
    for s in gpu.values():
        reasons.update(s["throttle"])
    # violation 单位是累计微秒，rate 为 µs/s，除以 1e6 得时间占比
    if thermal_viol is not None and thermal_viol / 1e6 > cfg.violation_sat:
        out.append(("THERMAL_WALL", f"温度墙违规占窗口 {thermal_viol / 1e6:.1%}，吞吐被削"))
    elif reasons & THERMAL_REASONS:
        out.append(("THERMAL_WALL", f"nvidia-smi 报 {','.join(sorted(reasons & THERMAL_REASONS))}，吞吐被削"))
    if power_viol is not None and power_viol / 1e6 > cfg.violation_sat:
        out.append(("POWER_WALL", f"功耗墙违规占窗口 {power_viol / 1e6:.1%}，SM 时钟被压低"))
    elif reasons & POWER_CAP_REASONS:
        out.append(("POWER_WALL", f"nvidia-smi 报 {','.join(sorted(reasons & POWER_CAP_REASONS))}，功耗顶满但吞吐未达上限"))

    # 2. 显存容量：抢占是硬证据
    preemption_rate = peak(vllm, "vllm:num_preemptions_total", "rate")
    kv_usage = peak(vllm, "vllm:kv_cache_usage_perc") or peak(vllm, "vllm:gpu_cache_usage_perc")
    if preemption_rate:
        out.append(("KV_CAPACITY", f"发生抢占 {preemption_rate:.2f} 次/秒，KV 容量不足（应扩容 KV 或降并发）"))
    elif kv_usage is not None and kv_usage > cfg.kv_sat:
        out.append(("KV_CAPACITY", f"KV 使用率 {kv_usage:.1%} 已贴近上限，继续加并发会触发抢占"))

    # 3. 服务端排队
    waiting = peak(vllm, "vllm:num_requests_waiting")
    queue_avg = vllm_mean(vllm, "vllm:request_queue_time_seconds_sum")
    if waiting is not None and waiting > 0 and queue_avg is not None and queue_avg > cfg.queue_sat:
        out.append(("QUEUEING", f"等待队列 {waiting:.0f}、平均排队 {queue_avg * 1000:.0f} ms，请求在服务端积压"))

    # 4. GPU 是否真在忙
    idle_frac = gmax("idle_frac")
    gr_active = peak(dcgm, "DCGM_FI_PROF_GR_ENGINE_ACTIVE")
    gpu_busy = (gr_active >= 0.5) if gr_active is not None else (idle_frac < cfg.idle_frac)

    if not gpu_busy:
        pcie_tx = peak(dcgm, "DCGM_FI_DEV_PCIE_TX_THROUGHPUT")
        pcie_rx = peak(dcgm, "DCGM_FI_DEV_PCIE_RX_THROUGHPUT")
        pcie_gbps = max(pcie_tx or 0.0, pcie_rx or 0.0) / 1e6  # DCGM 单位 KB/s
        running = peak(vllm, "vllm:num_requests_running")
        if host is not None and host > cfg.cpu_sat:
            out.append(("HOST_CPU", f"GPU 空闲但 CPU 利用率 {host:.0%}，瓶颈在 host 侧（调度 / tokenize / kernel launch）"))
        elif pcie_gbps > cfg.pcie_sat_gbps:
            out.append(("PCIE_TRANSFER", f"GPU 空闲但 PCIe 吞吐 {pcie_gbps:.1f} GB/s，瓶颈在 host↔device 传输"))
        elif waiting is not None and running is not None and waiting <= 0 and running <= 1:
            out.append(("CLIENT_UNDERSUPPLY", "GPU 空闲且队列为空，压测端发压不足，结论不代表服务容量"))
        else:
            detail = f"{idle_frac:.0%} 采样空闲" if gpu else f"GR_ENGINE_ACTIVE 仅 {gr_active:.0%}"
            out.append(("GPU_IDLE_GAPS", f"{detail}，GPU 之外存在气泡（调度间隙 / 网络 / KV 传输）"))
        return out

    # 5. GPU 忙：区分算力 / 带宽 / launch 开销
    dram = peak(dcgm, "DCGM_FI_PROF_DRAM_ACTIVE")
    tensor = peak(dcgm, "DCGM_FI_PROF_PIPE_TENSOR_ACTIVE")
    sm_active = peak(dcgm, "DCGM_FI_PROF_SM_ACTIVE")
    occupancy = peak(dcgm, "DCGM_FI_PROF_SM_OCCUPANCY")

    if dram is None or tensor is None:
        ratio = gmax("power_ratio")
        util = gmax("util_mean")
        if ratio >= cfg.power_sat:
            out.append(("COMPUTE_BOUND", f"功耗占上限 {ratio:.0%}，判定算力饱和（缺 DCGM PROF 字段，未能交叉验证）"))
        elif util >= 90:
            out.append(("BANDWIDTH_SUSPECTED",
                        f"util {util:.0f}% 但功耗仅占上限 {ratio:.0%}，疑似带宽瓶颈；"
                        "dcgm-exporter 未暴露 PROF_* 字段，需自定义 fields 文件后复测"))
        else:
            out.append(("HEADROOM", f"功耗占上限 {ratio:.0%}、util {util:.0f}%，仍有余量"))
    elif dram >= cfg.dram_sat and tensor >= cfg.tensor_sat:
        out.append(("MIXED_SATURATED", f"DRAM {dram:.0%} 与 Tensor {tensor:.0%} 同时接近上限，高并发长上下文混合瓶颈"))
    elif dram >= cfg.dram_sat:
        out.append(("BANDWIDTH_BOUND", f"DRAM 活跃 {dram:.0%}、Tensor 仅 {tensor:.0%}，显存带宽瓶颈（decode 主导）"))
    elif tensor >= cfg.tensor_sat:
        out.append(("COMPUTE_BOUND", f"Tensor 活跃 {tensor:.0%}、DRAM 仅 {dram:.0%}，算力瓶颈（prefill 主导）"))
    elif sm_active is not None and sm_active >= 0.8 and occupancy is not None and occupancy < cfg.occ_low:
        out.append(("LAUNCH_OVERHEAD",
                    f"SM 活跃 {sm_active:.0%} 但 occupancy 仅 {occupancy:.0%}，每步开销主导"
                    "（kernel launch 间隙 / 依赖等待），加算力或带宽都无效"))
    else:
        out.append(("HEADROOM", f"DRAM {dram:.0%}、Tensor {tensor:.0%} 均未接近上限，仍有余量"))

    # 6. 阶段耗时占比（补充证据）
    prefill_avg = vllm_mean(vllm, "vllm:request_prefill_time_seconds_sum")
    decode_avg = vllm_mean(vllm, "vllm:request_decode_time_seconds_sum")
    if prefill_avg is not None and decode_avg is not None:
        total = prefill_avg + decode_avg + (queue_avg or 0.0)
        if total > 0:
            out.append(("STAGE_SPLIT",
                        f"平均耗时占比：prefill {prefill_avg / total:.0%} / decode {decode_avg / total:.0%}"
                        f" / queue {(queue_avg or 0.0) / total:.0%}"))
    return out


# ---------------------------------------------------------------- 负载生成

def build_prompt(target_tokens, unique_tag):
    """按目标 token 数拼 filler；unique_tag 用来打散前缀，避免污染 prefix cache。"""
    words = max(8, int(target_tokens / 1.3))
    rng = random.Random(unique_tag)
    body = " ".join(rng.choice(FILLER_WORDS) for _ in range(words))
    return f"[trace-{unique_tag}]\n{body}\n\nWrite a detailed technical explanation of the passage above."


def run_stage(args, concurrency, stage_seconds, client, lock, bucket):
    """跑一档并发，把每个请求的结果塞进 bucket。"""
    deadline = time.time() + stage_seconds
    payload_base = {
        "model": args.model,
        "max_tokens": args.output_tokens,
        "temperature": 0.0,
        "stream": True,
        "stream_options": {"include_usage": True},
    }

    def worker():
        while time.time() < deadline:
            tag = uuid.uuid4().hex[:12] if args.cache_mode == "cold" else "shared-prefix"
            payload = dict(payload_base, messages=[{"role": "user", "content": build_prompt(args.input_tokens, tag)}])
            started = time.perf_counter()
            first = last = None
            chunks = 0
            usage = {}
            status = "ok"
            try:
                with client.stream("POST", args.endpoint, json=payload, headers=args.headers) as resp:
                    if resp.status_code != 200:
                        body = resp.read().decode(errors="replace")[:200]
                        status = "rate_limited" if resp.status_code == 429 else f"http_{resp.status_code}"
                        with lock:
                            bucket.append({"status": status, "ttft": None, "tpot": None,
                                           "prompt_tokens": 0, "completion_tokens": 0, "note": body})
                        continue
                    for line in resp.iter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        if chunk.get("usage"):
                            usage = chunk["usage"]
                        choices = chunk.get("choices") or []
                        if not choices:
                            continue
                        if (choices[0].get("delta") or {}).get("content"):
                            now = time.perf_counter()
                            if first is None:
                                first = now
                            last = now
                            chunks += 1
            except (httpx.HTTPError, json.JSONDecodeError) as exc:
                status = f"error:{type(exc).__name__}"

            ended = time.perf_counter()
            with lock:
                bucket.append({
                    "status": status,
                    "ttft": (first - started) * 1000 if first else None,
                    "tpot": ((last - first) / (chunks - 1) * 1000) if chunks and chunks > 1 else None,
                    "prompt_tokens": usage.get("prompt_tokens") or int(len(payload["messages"][0]["content"]) / 4),
                    "completion_tokens": usage.get("completion_tokens") or chunks,
                    "wall_s": ended - started,
                })

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(concurrency)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=stage_seconds + args.request_timeout + 30)


def summarize_stage(bucket, wall_seconds):
    ok = [r for r in bucket if r["status"] == "ok"]
    ttfts = [r["ttft"] for r in ok if r["ttft"] is not None]
    tpots = [r["tpot"] for r in ok if r["tpot"] is not None]
    prompt_total = sum(r["prompt_tokens"] for r in ok)
    completion_total = sum(r["completion_tokens"] for r in ok)
    minutes = wall_seconds / 60 if wall_seconds else 0
    return {
        "requests": len(bucket),
        "ok": len(ok),
        "failed": len(bucket) - len(ok),
        "rate_limited": sum(1 for r in bucket if r["status"] == "rate_limited"),
        "ttft_p50_ms": pct(ttfts, 50),
        "ttft_p90_ms": pct(ttfts, 90),
        "ttft_p99_ms": pct(ttfts, 99),
        "tpot_p50_ms": pct(tpots, 50),
        "prompt_tpm": prompt_total / minutes if minutes else 0.0,
        "output_tpm": completion_total / minutes if minutes else 0.0,
        "total_tpm": (prompt_total + completion_total) / minutes if minutes else 0.0,
        "output_tok_s": completion_total / wall_seconds if wall_seconds else 0.0,
    }


# ---------------------------------------------------------------- 黑盒曲线判定

def classify_curve(stages, sat_eps):
    """只有 URL + key 时的判定：吞吐拐点 + 延迟分化。stages 已按并发升序。"""
    if not stages:
        return "NO_DATA", "没有成功采集到任何一档"
    if all(s["rate_limited"] > 0 and s["ok"] == 0 for s in stages):
        return "RATE_LIMITED", "全部请求被 429 拒绝——这是配额限流，不是 GPU 跑满"
    best = max(stages, key=lambda s: s["total_tpm"])
    saturated_at = overloaded_at = None
    for prev, cur in zip(stages, stages[1:]):
        if prev["total_tpm"] <= 0:
            continue
        growth = (cur["total_tpm"] - prev["total_tpm"]) / prev["total_tpm"]
        if growth < -0.02:
            overloaded_at = cur["concurrency"]
            break
        if growth < sat_eps and saturated_at is None:
            saturated_at = cur["concurrency"]
    tail = stages[-1]
    spread = (tail["ttft_p90_ms"] / tail["ttft_p50_ms"]) if tail["ttft_p50_ms"] else 0.0

    if overloaded_at:
        return "OVERLOADED", (f"并发 {overloaded_at} 起总吞吐反降（峰值 {best['total_tpm']:.0f} TPM @ c{best['concurrency']}），"
                              f"已过载；TTFT P90/P50={spread:.1f}x")
    if saturated_at:
        return "SATURATED", (f"并发 {saturated_at} 起吞吐增幅 < {sat_eps:.0%}，判定已饱和"
                             f"（峰值 {best['total_tpm']:.0f} TPM @ c{best['concurrency']}）；TTFT P90/P50={spread:.1f}x")
    return "NOT_SATURATED", (f"到最大并发 c{tail['concurrency']} 吞吐仍在增长（{tail['total_tpm']:.0f} TPM），"
                             f"服务端仍有余量，建议继续加并发找拐点")


# ---------------------------------------------------------------- main

def parse_args():
    p = argparse.ArgumentParser(description="判定推理服务是否跑满并定位瓶颈")
    p.add_argument("--base-url", required=True, help="如 https://host:port（不要带 /v1）")
    p.add_argument("--model", required=True)
    p.add_argument("--api-key-env", default="BENCH_API_KEY", help="存放 key 的环境变量名，不回显值")
    p.add_argument("--concurrencies", default="1,2,4,8,16,32")
    p.add_argument("--stage-seconds", type=int, default=60)
    p.add_argument("--input-tokens", type=int, default=8000)
    p.add_argument("--output-tokens", type=int, default=256)
    p.add_argument("--cache-mode", choices=["cold", "warm"], default="cold",
                   help="cold=每请求唯一前缀（避免 prefix cache 污染）；warm=共享前缀测缓存命中")
    p.add_argument("--request-timeout", type=float, default=600.0)
    # 数据源
    p.add_argument("--gpu-source", choices=["auto", "local", "none"], default="auto")
    p.add_argument("--gpu-interval", type=float, default=2.0)
    p.add_argument("--dcgm-urls", default="", help="dcgm-exporter 的 /metrics，逗号分隔")
    p.add_argument("--metrics-urls", default="", help="vLLM/SGLang 的 /metrics，逗号分隔")
    p.add_argument("--metrics-interval", type=float, default=5.0)
    p.add_argument("--host-metrics", action="store_true", help="采样本机 CPU（仅 Linux，需与被测服务同机）")
    # 判定阈值
    p.add_argument("--power-sat", type=float, default=0.90, help="功耗/上限 达到该比例视为功耗饱和")
    p.add_argument("--dram-sat", type=float, default=0.70, help="PROF_DRAM_ACTIVE 达到该值视为带宽饱和")
    p.add_argument("--tensor-sat", type=float, default=0.60, help="PROF_PIPE_TENSOR_ACTIVE 达到该值视为算力饱和")
    p.add_argument("--occ-low", type=float, default=0.30, help="SM_OCCUPANCY 低于该值且 SM 活跃视为 launch 开销")
    p.add_argument("--violation-sat", type=float, default=0.05, help="功耗/温度墙违规时间占比超过该值告警")
    p.add_argument("--kv-sat", type=float, default=0.95)
    p.add_argument("--cpu-sat", type=float, default=0.80)
    p.add_argument("--queue-sat", type=float, default=0.5, help="平均排队耗时超过该秒数判为排队瓶颈")
    p.add_argument("--idle-frac", type=float, default=0.30)
    p.add_argument("--pcie-sat-gbps", type=float, default=10.0)
    p.add_argument("--sat-eps", type=float, default=0.05, help="相邻档吞吐增幅低于该值视为饱和")
    p.add_argument("--out-dir", default="saturation-results")
    return p.parse_args()


def main():
    args = parse_args()
    api_key = os.getenv(args.api_key_env)
    if not api_key:
        raise SystemExit(f"环境变量 {args.api_key_env} 未设置（不要把 key 写进命令行或脚本）")

    args.base_url = args.base_url.rstrip("/")
    args.endpoint = f"{args.base_url}/v1/chat/completions"
    args.headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    gpu_sampler = GpuSampler(args.gpu_interval)
    if args.gpu_source == "none":
        gpu_sampler.available = False
    elif args.gpu_source == "local" and not gpu_sampler.available:
        raise SystemExit("指定了 --gpu-source local 但本机没有可用的 nvidia-smi")

    metric_urls = [u.strip() for u in f"{args.dcgm_urls},{args.metrics_urls}".split(",") if u.strip()]
    metrics_sampler = MetricsSampler(metric_urls, args.metrics_interval)
    host_sampler = HostSampler(args.metrics_interval) if args.host_metrics else None

    sources = ["API"]
    if gpu_sampler.available:
        sources.insert(0, "nvidia-smi")
    if args.dcgm_urls:
        sources.append("dcgm-exporter")
    if args.metrics_urls:
        sources.append("vLLM-metrics")
    if host_sampler and host_sampler.available:
        sources.append("host-cpu")
    print(f"数据源: {', '.join(sources)}", flush=True)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stages = []
    gpu_sampler.start()
    metrics_sampler.start()
    if host_sampler:
        host_sampler.start()

    try:
        with httpx.Client(timeout=args.request_timeout) as client:
            for concurrency in [int(c) for c in args.concurrencies.split(",")]:
                bucket, lock = [], threading.Lock()
                start_ts = time.time()
                run_stage(args, concurrency, args.stage_seconds, client, lock, bucket)
                end_ts = time.time()

                row = summarize_stage(bucket, end_ts - start_ts)
                row["concurrency"] = concurrency
                if gpu_sampler.available:
                    row["gpu"] = summarize_gpu(gpu_sampler.window(start_ts, end_ts))
                if metric_urls:
                    dcgm, vllm = split_metrics(summarize_metrics(metrics_sampler.samples, start_ts, end_ts))
                    row["dcgm"], row["vllm"] = dcgm, vllm
                if host_sampler:
                    row["host"] = host_sampler.window(start_ts, end_ts)
                row["diagnosis"] = diagnose(row, args)
                stages.append(row)

                print(f"c{concurrency:<3} total_tpm={row['total_tpm']:>10,.0f} out_tok/s={row['output_tok_s']:>7.1f} "
                      f"ttft_p50={row['ttft_p50_ms']:>8.0f}ms ttft_p90={row['ttft_p90_ms']:>8.0f}ms "
                      f"tpot_p50={row['tpot_p50_ms']:>6.1f}ms ok={row['ok']}/{row['requests']} 429={row['rate_limited']}",
                      flush=True)
                for gpu, s in row.get("gpu", {}).items():
                    print(f"     nvidia-smi gpu{gpu} power={s['power_mean_w']:.0f}/{s['power_limit_w']:.0f}W "
                          f"({s['power_ratio']:.0%}) util={s['util_mean']:.0f}% idle={s['idle_frac']:.0%} "
                          f"clock={s['clock_mean_mhz']:.0f}MHz throttle={s['throttle'] or '{}'}", flush=True)
                for code, why in row["diagnosis"]:
                    print(f"     → {code}: {why}", flush=True)
    finally:
        gpu_sampler.stop()
        metrics_sampler.stop()
        if host_sampler:
            host_sampler.stop()

    verdict, reason = classify_curve(stages, args.sat_eps)
    print("\n=== 结论 ===")
    print(f"[吞吐曲线] {verdict}: {reason}")
    if stages:
        # 瓶颈归因看吞吐峰值那一档：全量或低并发档会把结论拉得偏保守
        peak_stage = max(stages, key=lambda s: s["total_tpm"])
        print(f"[瓶颈归因 @ c{peak_stage['concurrency']}]")
        for code, why in peak_stage["diagnosis"]:
            print(f"  {code}: {why}")
    if metric_urls and metrics_sampler.errors:
        print(f"[告警] 指标端点抓取失败：{metrics_sampler.errors}（结论已按缺失降级）")

    (out_dir / "stages.json").write_text(json.dumps(stages, indent=2, ensure_ascii=False, default=str))
    if gpu_sampler.available:
        with (out_dir / "gpu_trace.csv").open("w", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["ts", *GPU_FIELDS, "throttle"])
            for s in gpu_sampler.samples:
                writer.writerow([s["ts"], *[s[f] for f in GPU_FIELDS], "|".join(s["throttle"])])
    if metric_urls:
        with (out_dir / "metrics_trace.csv").open("w", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["ts", "url", "name", "instance", "value"])
            for s in metrics_sampler.samples:
                inst = s["labels"].get("gpu") or s["labels"].get("instance") or "0"
                writer.writerow([s["ts"], s["url"], s["name"], inst, s["value"]])
    print(f"\n明细已写入 {out_dir}/")


if __name__ == "__main__":
    main()
