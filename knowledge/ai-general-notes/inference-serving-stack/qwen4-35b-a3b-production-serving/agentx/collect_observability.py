#!/usr/bin/env python3
"""Passive observability sampler for AgentX; never sends benchmark traffic."""
import argparse
import json
import os
import pathlib
import signal
import subprocess
import time
import urllib.request

GPU_FIELDS = [
    "utilization.gpu", "power.draw", "power.limit", "clocks.sm",
    "memory.used", "temperature.gpu",
]
SCALARS = {
    "vllm:num_requests_running", "vllm:num_requests_waiting",
    "vllm:num_requests_kv_fetch_by_stage", "vllm:kv_cache_usage_perc",
    "vllm:gpu_cache_usage_perc", "vllm:prefix_cache_queries_total",
    "vllm:prefix_cache_hits_total", "vllm:num_preemptions_total",
    "vllm:request_success_total", "vllm:mooncake_num_failed_transfers",
    "vllm:mooncake_num_failed_recvs", "vllm:mooncake_num_kv_expired_reqs",
    "sglang:num_running_reqs",
    "sglang:num_queue_reqs", "sglang:num_prealloc_reqs",
    "sglang:num_transfer_reqs", "sglang:token_usage", "sglang:cache_hit_rate",
}
HISTOGRAMS = [
    "vllm:request_queue_time_seconds",
    "vllm:request_prefill_time_seconds",
    "vllm:request_decode_time_seconds",
    "vllm:request_inference_time_seconds",
    "vllm:time_to_first_token_seconds",
    "vllm:request_time_per_output_token_seconds",
    "vllm:mooncake_xfer_time_seconds",
    "vllm:mooncake_bytes_transferred",
    "vllm:mooncake_num_descriptors",
]


def pct(values, q):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int((len(ordered) - 1) * q))]


def stats(values):
    values = [float(v) for v in values if v is not None]
    if not values:
        return None
    return {
        "mean": round(sum(values) / len(values), 4),
        "p95": round(pct(values, 0.95), 4),
        "max": round(max(values), 4),
    }


def scrape(url, dcgm=False):
    lines = urllib.request.urlopen(url, timeout=5).read().decode().splitlines()
    scalars, histograms, profiling = {}, {}, {}
    for line in lines:
        if not line or line.startswith("#") or " " not in line:
            continue
        # Label values can contain spaces (e.g. modelName="NVIDIA RTX PRO 5000
        # 72GB Blackwell"), so the value must be split off the end of the line.
        name, _, value = line.rpartition(" ")
        if not name:
            continue
        base = name.split("{", 1)[0]
        try:
            number = float(value)
        except ValueError:
            continue
        if dcgm and base.startswith("DCGM_FI_PROF_"):
            profiling[name] = number
        if base in SCALARS:
            scalars[name] = number
        kind = base.rsplit("_", 1)[-1]
        clean_base = base[: -(len(kind) + 1)]
        if clean_base in HISTOGRAMS and kind in {"bucket", "sum", "count"}:
            entry = histograms.setdefault(clean_base, {"buckets": {}, "sum": 0.0, "count": 0.0})
            if kind == "bucket":
                labels = name.split("{", 1)[1].rsplit("}", 1)[0]
                le = next((x.split('="', 1)[1].rstrip('"') for x in labels.split(",")
                           if x.strip().startswith("le=")), None)
                if le is not None:
                    entry["buckets"][le] = number
            elif kind in {"sum", "count"}:
                entry[kind] = number
    return {"scalars": scalars, "histograms": histograms, "profiling": profiling}


def host_snapshot():
    result = {"loadavg": None, "mem_available_kb": None, "cpu": None}
    try:
        result["loadavg"] = float(pathlib.Path("/proc/loadavg").read_text().split()[0])
        for line in pathlib.Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                result["mem_available_kb"] = int(line.split()[1])
        fields = pathlib.Path("/proc/stat").read_text().splitlines()[0].split()[1:]
        values = [int(x) for x in fields]
        idle = values[3] + values[4]
        result["cpu"] = {"total": sum(values), "idle": idle}
    except (OSError, ValueError, IndexError):
        pass
    return result


def gpu_snapshot():
    query = "--query-gpu=index," + ",".join(GPU_FIELDS)
    output = subprocess.check_output(
        ["nvidia-smi", query, "--format=csv,noheader,nounits"], text=True, timeout=10,
    )
    gpus = {}
    for line in output.strip().splitlines():
        values = [x.strip() for x in line.split(",")]
        if len(values) != len(GPU_FIELDS) + 1:
            continue
        try:
            gpu = {key: float(values[i + 1]) for i, key in enumerate(GPU_FIELDS)}
            gpus[values[0]] = gpu
        except ValueError:
            continue
    return gpus


def quantile_from_buckets(buckets, total, q):
    if total <= 0:
        return None
    target = total * q
    cumulative = 0.0
    for upper, count in sorted(buckets.items(), key=lambda x: float(x[0])):
        cumulative += max(0.0, count)
        if upper != "+Inf" and cumulative >= target:
            return float(upper)
    return None


def histogram_summary(first, last):
    count = last["count"] - first["count"]
    if count <= 0:
        return None
    buckets = {}
    for key, value in last["buckets"].items():
        buckets[key] = value - first["buckets"].get(key, 0.0)
    total = last["sum"] - first["sum"]
    return {
        "count": round(count),
        "mean_s": round(total / count, 6),
        "p50_upper_s": quantile_from_buckets(buckets, count, 0.5),
        "p90_upper_s": quantile_from_buckets(buckets, count, 0.9),
        "p99_upper_s": quantile_from_buckets(buckets, count, 0.99),
    }


def summarize_samples(samples, role):
    gpu = {}
    for index in sorted({key for s in samples for key in s.get("gpu", {})}):
        gpu[index] = {
            field: stats([s.get("gpu", {}).get(index, {}).get(field) for s in samples])
            for field in GPU_FIELDS
        }
    cpu_values, previous = [], None
    for sample in samples:
        cpu = sample.get("host", {}).get("cpu")
        if not cpu:
            continue
        if previous:
            total = cpu["total"] - previous["total"]
            idle = cpu["idle"] - previous["idle"]
            if total > 0:
                cpu_values.append(100 * (total - idle) / total)
        previous = cpu
    host = {
        "cpu_busy_pct": stats(cpu_values),
        "loadavg": stats([s.get("host", {}).get("loadavg") for s in samples]),
        "mem_available_kb_min": min(
            (s.get("host", {}).get("mem_available_kb") for s in samples
             if s.get("host", {}).get("mem_available_kb") is not None), default=None,
        ),
    }
    metrics, dcgm = {}, {}
    for name in sorted({key for s in samples for key in s.get("metrics", {})}):
        source = [s["metrics"][name] for s in samples if name in s.get("metrics", {})]
        entry = {"scalars": {}, "histograms": {}}
        for metric in sorted({key for item in source for key in item["scalars"]}):
            entry["scalars"][metric] = stats([x["scalars"].get(metric) for x in source])
        for metric in sorted({key for item in source for key in item["histograms"]}):
            present = [x["histograms"][metric] for x in source if metric in x["histograms"]]
            entry["histograms"][metric] = histogram_summary(present[0], present[-1])
        metrics[name] = entry
    for name in sorted({key for s in samples for key in s.get("dcgm", {})}):
        # scrape(dcgm=True) nests the PROF_* series under "profiling".
        source = [s["dcgm"][name].get("profiling", {}) for s in samples if name in s.get("dcgm", {})]
        dcgm[name] = {
            metric: stats([x.get(metric) for x in source])
            for metric in sorted({key for item in source for key in item})
        }
    return {
        "role": role, "samples": len(samples),
        "duration_s": round(samples[-1]["ts"] - samples[0]["ts"], 3) if len(samples) > 1 else 0,
        "errors": sum(s.get("errors", 0) for s in samples),
        "gpu": gpu, "host": host, "metrics": metrics, "dcgm": dcgm,
    }


def metric_value(summary, metric, field="p95", histogram=False):
    for source in summary.get("metrics", {}).values():
        if histogram:
            value = source["histograms"].get(metric, {})
        else:
            for name, stat in source["scalars"].items():
                if name == metric or name.startswith(metric + "{"):
                    if stat.get(field) is not None:
                        return stat[field]
            value = {}
        if value and value.get(field) is not None:
            return value[field]
    return None


def gpu_value(summary, index, field):
    return summary.get("gpu", {}).get(index, {}).get(field, {}).get("mean")


def dcgm_value(summary, prefix, field="p95"):
    for values in summary.get("dcgm", {}).values():
        for name, stat in values.items():
            if name.startswith(prefix) and stat.get(field) is not None:
                return stat[field]
    return None


def diagnose(summary, performance=None):
    if not summary or not summary.get("samples"):
        return {"primary": "NOT_COLLECTED", "confidence": "none", "evidence": {}, "recommendations": []}
    performance = performance or {}
    role = summary["role"]
    evidence = {
        "ttft_p90_s": (performance.get("ttft_ms") or {}).get("p90"),
        "queue_p90_upper_s": metric_value(summary, "vllm:request_queue_time_seconds", histogram=True),
        "prefill_p90_upper_s": metric_value(summary, "vllm:request_prefill_time_seconds", histogram=True),
        "mooncake_transfer_p90_upper_s": metric_value(summary, "vllm:mooncake_xfer_time_seconds", histogram=True),
        "mooncake_transfer_mean_s": metric_value(summary, "vllm:mooncake_xfer_time_seconds", "mean_s", histogram=True),
        "mooncake_transfer_count": metric_value(summary, "vllm:mooncake_xfer_time_seconds", "count", histogram=True),
        "mooncake_transfer_mean_bytes": metric_value(summary, "vllm:mooncake_bytes_transferred", "mean_s", histogram=True),
        "mooncake_descriptors_mean": metric_value(summary, "vllm:mooncake_num_descriptors", "mean_s", histogram=True),
        "kv_usage_max_pct": metric_value(summary, "vllm:kv_cache_usage_perc", "max"),
        "host_cpu_busy_p95_pct": (summary.get("host", {}).get("cpu_busy_pct") or {}).get("p95"),
    }
    if evidence["ttft_p90_s"] is not None:
        evidence["ttft_p90_s"] = round(evidence["ttft_p90_s"] / 1000, 3)
    if evidence["mooncake_transfer_mean_bytes"] and evidence["mooncake_transfer_mean_s"]:
        evidence["mooncake_effective_MBps_estimate"] = round(evidence["mooncake_transfer_mean_bytes"] / 1e6 / evidence["mooncake_transfer_mean_s"], 2)
    tensor = dcgm_value(summary, "DCGM_FI_PROF_PIPE_TENSOR_ACTIVE")
    dram = dcgm_value(summary, "DCGM_FI_PROF_DRAM_ACTIVE")
    power_ratio = None
    for gpu in summary.get("gpu", {}).values():
        if gpu.get("power.draw") and gpu.get("power.limit"):
            power_ratio = gpu["power.draw"]["mean"] / gpu["power.limit"]["mean"]
    evidence.update({"tensor_active_p95": tensor, "dram_active_p95": dram,
                      "power_limit_ratio_mean": round(power_ratio, 3) if power_ratio else None})
    primary, recommendations = "NO_SATURATION_OBSERVED", []
    queue = evidence["queue_p90_upper_s"] or metric_value(summary, "vllm:request_queue_time_seconds", "mean_s", histogram=True) or 0
    prefill = evidence["prefill_p90_upper_s"] or metric_value(summary, "vllm:request_prefill_time_seconds", "mean_s", histogram=True) or 0
    transfer = evidence["mooncake_transfer_p90_upper_s"] or evidence["mooncake_transfer_mean_s"] or 0
    if evidence["kv_usage_max_pct"] is not None and evidence["kv_usage_max_pct"] >= 95:
        primary = "KV_CAPACITY"
        recommendations = ["核对实际 KV dtype 与容量，减少同时驻留的长上下文或增加 KV 容量。"]
    elif role in {"prefill", "decode"} and transfer >= 5 and (prefill == 0 or transfer >= prefill):
        primary = "KV_TRANSFER_BOTTLENECK"
        recommendations = ["Mooncake 逐次传输耗时占主导，继续检查有效 MB/s、descriptor 数、QP 与 host staging；不要只扩 Prefill 算力。"]
    elif role == "prefill" and tensor is not None and tensor >= 0.8 and (power_ratio or 0) >= 0.85:
        primary = "PREFILL_COMPUTE_SATURATED"
        recommendations = ["提高缓存复用、减少新增 Prefill tokens；若仍饱和，再评估增加 Prefill 算力。"]
    elif role == "decode" and dram is not None and dram >= 0.85 and (tensor or 0) < 0.8:
        primary = "DECODE_MEMORY_BANDWIDTH_BOUND"
        recommendations = ["检查 Decode batch 与 KV 工作集，验证显存带宽限制后再决定扩容。"]
    elif role == "decode" and tensor is not None and tensor >= 0.85:
        primary = "DECODE_COMPUTE_SATURATED"
        recommendations = ["Decode 算力饱和，继续增加 Decode 节点前先核对单步 kernel 与调度开销。"]
    elif queue >= 5:
        primary = "QUEUEING"
        recommendations = ["先定位排队发生在 P、传输还是 D 准入；降低准入并发可保护 TTFT，但不会提高总吞吐。"]
    elif role == "prefill" and prefill >= 5:
        primary = "PREFILL_BOTTLENECK_SUSPECTED" if evidence["mooncake_transfer_mean_s"] is not None else "PREFILL_OR_TRANSFER_BOTTLENECK"
        recommendations = ["结合 Mooncake 逐请求传输耗时拆分 Prefill 计算与 KV 传输，不能仅凭 TTFT 判定。"]
    elif (evidence["host_cpu_busy_p95_pct"] or 0) >= 90:
        primary = "HOST_CPU_SATURATED"
        recommendations = ["检查 host CPU、N-gram 主机查表与进程争用。"]
    elif tensor is None and dram is None:
        primary = "INSUFFICIENT_HARDWARE_DATA"
        recommendations = ["接入含 PROF_* 字段的 DCGM 后才能区分 Prefill 算力、Decode 带宽与主机调度。"]
    return {
        "primary": primary,
        "confidence": "medium" if tensor is not None or dram is not None else "low",
        "evidence": evidence,
        "recommendations": recommendations or ["未观察到单一资源饱和；继续检查客户端供给、传输与观测覆盖。"],
        "limits": "直方图分位返回桶上界；缺少 DCGM 或逐请求传输耗时时不得排除相应瓶颈。",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=["single", "prefill", "decode"], required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--metrics-url", action="append", default=[], help="NAME=URL；可重复")
    parser.add_argument("--dcgm-url", action="append", default=[], help="NAME=URL；可重复")
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--duration", type=float, default=0, help="0 表示直到 SIGTERM")
    parser.add_argument("--require-dcgm", action="store_true", help="缺少 PROF_* 时返回非零退出码")
    args = parser.parse_args()
    output = pathlib.Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    metrics = dict(x.split("=", 1) for x in args.metrics_url)
    dcgm = dict(x.split("=", 1) for x in args.dcgm_url)
    stopped = False

    def stop(*_):
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    samples = []
    with (output / "samples.jsonl").open("w") as raw:
        while not stopped:
            sample = {"ts": time.time(), "role": args.role, "errors": 0}
            for key, function in [("gpu", gpu_snapshot), ("host", host_snapshot)]:
                try:
                    sample[key] = function()
                except (OSError, ValueError, subprocess.SubprocessError):
                    sample["errors"] += 1
            for key, sources in [("metrics", metrics), ("dcgm", dcgm)]:
                sample[key] = {}
                for name, url in sources.items():
                    try:
                        sample[key][name] = scrape(url, key == "dcgm")
                    except (OSError, ValueError, IndexError):
                        sample["errors"] += 1
            samples.append(sample)
            raw.write(json.dumps(sample) + "\n")
            raw.flush()
            if args.duration and time.time() - samples[0]["ts"] >= args.duration:
                break
            time.sleep(max(0.1, args.interval))
    summary = summarize_samples(samples, args.role)
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"output": str(output), **diagnose(summary)}, indent=2))
    if args.require_dcgm:
        tensor = dcgm_value(summary, "DCGM_FI_PROF_PIPE_TENSOR_ACTIVE")
        dram = dcgm_value(summary, "DCGM_FI_PROF_DRAM_ACTIVE")
        missing = (args.role == "prefill" and tensor is None) or (args.role == "decode" and dram is None) or (args.role == "single" and (tensor is None or dram is None))
        if missing:
            raise SystemExit("Required role-specific DCGM PROF_* metrics were not collected; check exporter fields and profiler exclusivity.")


if __name__ == "__main__":
    main()
