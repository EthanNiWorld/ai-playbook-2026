#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mooncake GPU / RDMA 能力探针。

回答一个问题：这台机器的 KV cache 传输能走哪条路径？

    GDR 零拷贝   GPU 显存 -> NIC -> 对端 GPU 显存     最优，Mooncake 默认模式
    host-staged  GPU -> pinned CPU -> RDMA -> ...     需 MOONCAKE_RDMA_HOST_ONLY=1
    TCP          走内核协议栈                          带宽掉一个量级

判定依据按可信度排序：

    1. Mooncake TransferEngine 自身的 rdma 初始化结果（决定性，端到端实测）
    2. CUDA 设备属性位 + DMA-BUF 导出实测（解释为什么）
    3. nvidia-peermem 模块 / RDMA 设备 / 拓扑亲和（定位瓶颈）

任何一步失败都不中断后续检查，最后统一汇总并给出退出码。

用法：
    python3 mooncake_gpu_probe.py                 # 基础探测
    python3 mooncake_gpu_probe.py --deep          # 额外实测 GPU 显存注册（可能崩）
    python3 mooncake_gpu_probe.py --json          # 末尾追加 JSON 汇总
    python3 mooncake_gpu_probe.py --try-rdma      # 尝试 rdma 初始化（默认也做，见下）

退出码：
    0  GDR 可用，Mooncake 默认模式即可
    1  GDR 不可用，但 host RDMA 可用，需 MOONCAKE_RDMA_HOST_ONLY=1
    2  无可用 RDMA，只能走 TCP
    3  环境不满足或无法判定

注意：本脚本只读系统状态并打印报告，不修改任何配置、不写入任何文件。
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field, asdict
from typing import Any

# --------------------------------------------------------------------------
# 结果模型
# --------------------------------------------------------------------------


@dataclass
class Check:
    name: str
    status: str  # OK / FAIL / WARN / SKIP / INFO
    detail: str
    data: dict = field(default_factory=dict)


@dataclass
class Report:
    checks: list[Check] = field(default_factory=list)
    is_linux: bool = False
    gpu_model: str | None = None
    gdr_capable: bool | None = None  # None = 未判定
    host_rdma_ok: bool = False
    mooncake_rdma_ok: bool | None = None
    mooncake_tcp_ok: bool | None = None

    def add(self, name: str, status: str, detail: str, **data: Any) -> None:
        self.checks.append(Check(name, status, detail, data))


ICON = {"OK": "[ OK ]", "FAIL": "[FAIL]", "WARN": "[WARN]", "SKIP": "[SKIP]", "INFO": "[INFO]"}


def section(title: str) -> None:
    print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")


def emit(rep: Report) -> None:
    for c in rep.checks:
        print(f"{ICON.get(c.status, '[????]')} {c.name}")
        for line in c.detail.strip().splitlines():
            print(f"       {line}")


def run_cmd(cmd: list[str], timeout: int = 20) -> tuple[int, str]:
    """执行外部命令，返回 (returncode, 合并输出)。命令不存在时返回 (127, '')。"""
    if not shutil.which(cmd[0]):
        return 127, ""
    try:
        p = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, check=False
        )
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"<timeout after {timeout}s>"
    except OSError as e:  # 权限、exec 格式等
        return 126, f"<oserror: {e}>"


def read_text(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return None


# --------------------------------------------------------------------------
# 1. 基础环境
# --------------------------------------------------------------------------


def check_host(rep: Report) -> None:
    section("1. 基础环境")
    rep.add(
        "主机信息",
        "INFO",
        f"platform : {platform.system()} {platform.release()} ({platform.machine()})\n"
        f"python   : {sys.version.split()[0]}  ({sys.executable})",
    )
    if platform.system() != "Linux":
        rep.add(
            "非 Linux 平台",
            "SKIP",
            "Mooncake 的 RDMA / GPUDirect 路径依赖 Linux（rdma-core、ibverbs、"
            "nvidia-peermem、DMA-BUF）。本机不是 Linux，后续检查大部分会被跳过，"
            "最终判定为「无法判定」而非「不支持」。",
        )
    else:
        rep.is_linux = True


# --------------------------------------------------------------------------
# 2. CUDA / GPU
# --------------------------------------------------------------------------


def check_cuda(rep: Report) -> None:
    section("2. CUDA 与 GPU 基础信息")

    rc, out = run_cmd(["nvidia-smi", "--query-gpu=index,name,driver_version,memory.total,pci.bus_id",
                       "--format=csv,noheader"])
    if rc != 0 or not out.strip():
        rep.add("nvidia-smi", "SKIP", "未找到 nvidia-smi 或无 NVIDIA GPU；"
                                     "若使用国产加速卡，请直接看第 5 节 Mooncake 实测。")
        return

    rows = [r.strip() for r in out.strip().splitlines() if r.strip()]
    rep.gpu_model = rows[0].split(",")[1].strip() if rows else None
    rep.add("nvidia-smi", "OK", "\n".join(rows))

    # open kernel module vs proprietary：/proc/driver/nvidia/version 里带 "open" 即 open 模块
    rc, ver = run_cmd(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"])
    driver = ver.strip().splitlines()[0] if rc == 0 and ver.strip() else "unknown"
    nvrm = read_text("/proc/driver/nvidia/version") or ""
    is_open = "open" in nvrm.lower()
    rep.add(
        "驱动版本",
        "INFO",
        f"driver   : {driver}\n"
        f"内核模块 : {'open kernel module' if is_open else 'proprietary 或未确认'}\n"
        f"NVRM     : {nvrm.splitlines()[0] if nvrm else '<读不到 /proc/driver/nvidia/version>'}\n"
        "判读：DMA-BUF 路径要求 open kernel module 驱动（且 kernel >= 5.12、CUDA >= 11.7）；\n"
        "legacy nvidia-peermem 路径对驱动类型无要求。",
    )

    # CUDA runtime（来自 torch，可选）
    try:
        import torch  # noqa: PLC0415

        if torch.cuda.is_available():
            cap = torch.cuda.get_device_capability(0)
            rep.add(
                "torch CUDA",
                "OK",
                f"torch        : {torch.__version__}\n"
                f"torch.version.cuda : {torch.version.cuda}\n"
                f"device 0     : {torch.cuda.get_device_name(0)}\n"
                f"capability   : sm{cap[0]}{cap[1]}",
            )
        else:
            rep.add("torch CUDA", "WARN", "torch 已安装但 torch.cuda.is_available() 为 False")
    except ImportError:
        rep.add("torch CUDA", "SKIP", "未安装 torch（仅影响 --deep 显存注册实测）")


def check_gpu_direct_attrs(rep: Report) -> None:
    """查 CUDA 设备属性位。这三个是 Mooncake RDMA transport 的准入门槛。"""
    section("3. GPUDirect RDMA / DMA-BUF 能力位")

    try:
        from cuda import cuda, cudart  # noqa: PLC0415
    except ImportError:
        rep.add(
            "CUDA 设备属性",
            "SKIP",
            "未安装 cuda-python，无法查询设备属性位。\n"
            "安装：pip install cuda-python\n"
            "不影响最终判定——第 5 节的 Mooncake rdma 初始化实测是决定性证据。",
        )
        return

    attrs = [
        "CU_DEVICE_ATTRIBUTE_DMA_BUF_SUPPORTED",
        "CU_DEVICE_ATTRIBUTE_GPU_DIRECT_RDMA_SUPPORTED",
        "CU_DEVICE_ATTRIBUTE_GPU_DIRECT_RDMA_WITH_CUDA_VMM_SUPPORTED",
    ]
    err, count = cuda.cuDeviceGetCount()
    if err != cuda.CUresult.CUDA_SUCCESS or count == 0:
        rep.add("CUDA 设备枚举", "FAIL", f"cuDeviceGetCount 失败：{err}")
        return

    all_true = True
    lines = []
    for i in range(count):
        err, dev = cuda.cuDeviceGet(i)
        if err != cuda.CUresult.CUDA_SUCCESS:
            continue
        err, name = cuda.cuDeviceGetName(64, dev)
        name = name.decode() if isinstance(name, bytes) else str(name)
        vals = []
        for a in attrs:
            enum = getattr(cuda.CUdevice_attribute, a, None)
            if enum is None:
                vals.append(f"{a}=<枚举不存在，cuda-python 版本偏旧>")
                all_true = False
                continue
            err, v = cuda.cuDeviceGetAttribute(enum, dev)
            if err != cuda.CUresult.CUDA_SUCCESS:
                vals.append(f"{a}=<查询失败 {err}>")
                all_true = False
            else:
                vals.append(f"{a}={v}")
                if v != 1:
                    all_true = False
        lines.append(f"GPU {i}  {name}\n       " + "\n       ".join(vals))

    rep.add(
        "CUDA 设备属性",
        "OK" if all_true else "WARN",
        "\n".join(lines)
        + (
            "\n全部为 1：该卡具备 GDR 能力，可继续做 DMA-BUF 导出实测。"
            if all_true
            else "\n任一项为 0：该卡不具备 GDR 能力（消费级 GeForce 的典型表现，"
                 "属软件市场分割而非硬件限制）。"
        ),
    )
    if not all_true:
        rep.gdr_capable = False

    # DMA-BUF 导出实测：比属性位更硬的证据
    probe_dmabuf_export(rep, cuda, cudart, count)


def probe_dmabuf_export(rep: Report, cuda: Any, cudart: Any, count: int) -> None:
    """尝试把一段显存导出成 DMA-BUF fd。失败即等价于 GDR 不可用。"""
    err, ctx = cuda.cuDevicePrimaryCtxRetain(0)
    if err != cuda.CUresult.CUDA_SUCCESS:
        rep.add("DMA-BUF 导出实测", "SKIP", f"无法获取 primary context：{err}")
        return
    cuda.cuCtxSetCurrent(ctx)

    err, dptr = cuda.cuMemAlloc(4 << 20)
    if err != cuda.CUresult.CUDA_SUCCESS:
        rep.add("DMA-BUF 导出实测", "SKIP", f"cuMemAlloc 失败：{err}")
        cuda.cuDevicePrimaryCtxRelease(0)
        return

    handle_type = getattr(
        cuda.CUmemRangeHandleType, "CU_MEM_RANGE_HANDLE_TYPE_DMA_BUF_FD", None
    )
    if handle_type is None:
        rep.add("DMA-BUF 导出实测", "SKIP",
                "cuda-python 中无 CU_MEM_RANGE_HANDLE_TYPE_DMA_BUF_FD 枚举，版本偏旧。")
    else:
        err, fd = cuda.cuMemGetHandleForAddressRange(dptr, 4 << 20, handle_type, 0)
        if err == cuda.CUresult.CUDA_SUCCESS:
            rep.add("DMA-BUF 导出实测", "OK",
                    f"cuMemGetHandleForAddressRange 成功，fd={fd}")
            if rep.gdr_capable is None:
                rep.gdr_capable = True
        else:
            rep.add("DMA-BUF 导出实测", "FAIL",
                    f"cuMemGetHandleForAddressRange 失败：{err}\n"
                    "（CUDA_ERROR_NOT_SUPPORTED = 801 即 GDR 不可用的确证）")
            rep.gdr_capable = False

    cuda.cuMemFree(dptr)
    cuda.cuDevicePrimaryCtxRelease(0)


# --------------------------------------------------------------------------
# 4. 内核模块 / RDMA 设备 / 拓扑
# --------------------------------------------------------------------------


def check_peermem(rep: Report) -> None:
    section("4. nvidia-peermem / RDMA 设备 / 拓扑")

    if not rep.is_linux:
        rep.add("nvidia_peermem", "SKIP", "非 Linux，无 /proc/modules 可读")
        rep.add("RDMA 设备", "SKIP", "非 Linux，无 /sys/class/infiniband 可读")
        return

    modules = read_text("/proc/modules") or ""
    loaded = any(m.split()[0] == "nvidia_peermem" for m in modules.splitlines())
    rep.add(
        "nvidia_peermem",
        "OK" if loaded else "WARN",
        "已加载" if loaded else
        "未加载。\n"
        "说明：peermem 是 legacy 路径；DMA-BUF 路径不需要它。\n"
        "云上 ECS 若 RDMA 设备列表为空，先确认是否需要加载辅助 ERI / peermem 模块，\n"
        "「看不到 RDMA 设备」不等于「这台机器不支持」。",
    )

    # RDMA 设备（sysfs，不依赖 ibv_devinfo）
    devs = sorted(glob.glob("/sys/class/infiniband/*"))
    if not devs:
        rep.add("RDMA 设备", "FAIL",
                "/sys/class/infiniband 下无设备 -> 无 RDMA 可用，Mooncake 只能走 TCP。\n"
                "排查：lsmod | grep -E 'mlx5|ib_uverbs'；云上确认辅助 ERI 是否已挂载。")
        return

    rep.host_rdma_ok = True
    lines = []
    for d in devs:
        name = os.path.basename(d)
        fw = read_text(f"{d}/fw_ver") or "?"
        board = read_text(f"{d}/board_id") or "?"
        numa = read_text(f"{d}/device/numa_node") or "?"
        lines.append(f"{name}  fw={fw}  board={board}  numa_node={numa}")
        for p in sorted(glob.glob(f"{d}/ports/*")):
            state = read_text(f"{p}/state") or "?"
            layer = read_text(f"{p}/link_layer") or "?"
            rate = read_text(f"{p}/rate") or "?"
            pno = os.path.basename(p)
            lines.append(f"    port {pno}: state={state}  link_layer={layer}  rate={rate}")
            gids = sorted(glob.glob(f"{p}/gids/*"))
            if gids:
                idxs = []
                for g in gids:
                    i = os.path.basename(g)
                    t = read_text(f"{p}/gid_attrs/types/{i}")
                    v = read_text(g)
                    if t and v and v != "0000:0000:0000:0000:0000:0000:0000:0000":
                        # 只打印 index 与 type，不打印 GID 值本身（可能可还原出 IP）
                        idxs.append(f"{i}:{t}")
                if idxs:
                    lines.append(f"      可用 GID（index:type）: {', '.join(idxs)}")
    rep.add("RDMA 设备", "OK", "\n".join(lines))
    rep.add(
        "GID 提示",
        "INFO",
        "RoCE v2 场景需显式指定 GID index，例如 export MC_GID_INDEX=3（IPv4 RoCE v2）。\n"
        "选错 GID 会导致 RDMA 建链失败。",
    )

    # 拓扑亲和
    rc, topo = run_cmd(["nvidia-smi", "topo", "-m"])
    if rc == 0 and topo.strip():
        rep.add("GPU-NIC 拓扑亲和", "INFO",
                topo.strip() +
                "\n\n判读：PIX / PXB / PHB = 亲和良好；SYS = 跨 NUMA 走 UPI，带宽与延迟劣化。\n"
                "Mooncake 依赖拓扑做 NIC 选择，应让 GPU 与其 tier-1 NIC 位于同一 PCIe Root Complex。")
    else:
        rep.add("GPU-NIC 拓扑亲和", "SKIP", "nvidia-smi topo -m 不可用")

    # PCIe P2P
    rc, p2p = run_cmd(["nvidia-smi", "topo", "-p2p", "r"])
    if rc == 0 and p2p.strip():
        disabled = p2p.count("Disabled")
        rep.add(
            "PCIe P2P（GPU<->GPU）",
            "WARN" if disabled else "OK",
            p2p.strip() +
            ("\n\n存在 Disabled：同节点 GPU 直传走不通，会退回 host 内存中转。"
             "消费级 GeForce 的 PCIe P2P 常被驱动禁用。"
             if disabled else "\n\n未发现 Disabled。"),
        )
    else:
        rep.add("PCIe P2P（GPU<->GPU）", "SKIP", "nvidia-smi topo -p2p r 不可用（驱动版本较旧）")


# --------------------------------------------------------------------------
# 5. Mooncake 实测（决定性证据）
# --------------------------------------------------------------------------


def check_mooncake(rep: Report, deep: bool) -> None:
    section("5. Mooncake TransferEngine 实测（决定性证据）")

    try:
        import mooncake  # noqa: PLC0415
    except ImportError:
        rep.add(
            "mooncake 安装状态",
            "FAIL",
            "未安装 mooncake。\n"
            "CUDA 12.1-12.9 : pip install mooncake-transfer-engine\n"
            "CUDA 13.0/13.1 : pip install mooncake-transfer-engine-cuda13\n"
            "无 CUDA / 仅 host 内存 : pip install mooncake-transfer-engine-non-cuda\n"
            "昇腾 NPU : pip install mooncake-transfer-engine-npu（需 CANN，"
            "推荐 Ascend Direct ADXL/HIXL）\n"
            "ROCm / MUSA / MLU / MACA / DCU / CoreX / SUPA 见官方 Quick Start",
        )
        return

    ver = getattr(mooncake, "__version__", "unknown")
    rep.add("mooncake 安装状态", "OK", f"mooncake {ver}  ({mooncake.__file__})")

    try:
        from mooncake.engine import TransferEngine  # noqa: PLC0415
    except ImportError as e:
        rep.add("TransferEngine 导入", "FAIL", f"导入失败：{e}")
        return

    rdma_devs = [os.path.basename(d) for d in sorted(glob.glob("/sys/class/infiniband/*"))]
    dev_arg = rdma_devs[0] if rdma_devs else ""

    # --- TCP ---
    rep.mooncake_tcp_ok = _try_init(
        rep, TransferEngine, "tcp", "", "TransferEngine 初始化 [tcp]"
    )

    # --- RDMA ---
    if not rdma_devs:
        rep.add("TransferEngine 初始化 [rdma]", "SKIP", "无可用 RDMA 设备，跳过")
    else:
        rep.mooncake_rdma_ok = _try_init(
            rep, TransferEngine, "rdma", dev_arg,
            f"TransferEngine 初始化 [rdma, dev={dev_arg}]"
        )
        # host-only 模式：GDR 不可用时的降级验证
        if rep.mooncake_rdma_ok is False:
            os.environ["MOONCAKE_RDMA_HOST_ONLY"] = "1"
            rep.add(
                "host-only 降级模式",
                "INFO",
                "设置 MOONCAKE_RDMA_HOST_ONLY=1 后重试（子进程语义，此处仅演示开关存在）：\n"
                "该模式只注册 pinned host 内存，GPU 显存注册会显式报错而不是整张 NIC 被丢弃。\n"
                "数据路径：GPU -> pinned CPU -> RDMA -> pinned CPU -> GPU（多一次 PCIe 往返）。",
            )
            _try_init(rep, TransferEngine, "rdma", dev_arg,
                      "TransferEngine 初始化 [rdma + MOONCAKE_RDMA_HOST_ONLY=1]")

    if deep:
        _deep_gpu_register(rep)


def _try_init(rep: Report, TransferEngine: Any, protocol: str, dev: str, label: str) -> bool:
    """兼容不同版本 initialize 的返回形态。"""
    try:
        te = TransferEngine()
    except Exception as e:  # noqa: BLE001
        rep.add(label, "FAIL", f"构造 TransferEngine 失败：{type(e).__name__}: {e}")
        return False

    try:
        ret = te.initialize("localhost", "P2PHANDSHAKE", protocol, dev)
    except TypeError:
        # 新版本签名可能变化，尝试关键字形式
        try:
            ret = te.initialize(
                local_hostname="localhost",
                metadata_server="P2PHANDSHAKE",
                protocol=protocol,
                device_name=dev,
            )
        except Exception as e:  # noqa: BLE001
            rep.add(label, "FAIL",
                    f"initialize 调用失败（签名不兼容）：{type(e).__name__}: {e}")
            return False
    except Exception as e:  # noqa: BLE001
        rep.add(label, "FAIL", f"initialize 抛异常：{type(e).__name__}: {e}")
        return False

    ok = ret == 0 or ret is None
    msg = ""
    if isinstance(ret, tuple) and len(ret) >= 2:
        ok = ret[0] == 0
        msg = f"\n返回消息：{ret[1]}"
    if ok:
        rep.add(label, "OK", f"初始化成功（local_hostname=localhost）{msg}")
        return True
    rep.add(label, "FAIL",
            f"初始化返回 {ret}{msg}\n"
            "典型失败串：「DMA BUF supported required…」→「No available RNIC」\n"
            "= 该卡既无 nvidia-peermem 也无 DMA-BUF，RDMA 路径整体不可用。")
    return False


def _deep_gpu_register(rep: Report) -> None:
    """--deep：真的拿一段显存去注册。最硬的证据，但可能崩。"""
    section("5b. 深度验证：GPU 显存 RDMA 注册（--deep）")
    try:
        import torch  # noqa: PLC0415
        from mooncake.engine import TransferEngine  # noqa: PLC0415
    except ImportError as e:
        rep.add("显存注册实测", "SKIP", f"缺少依赖：{e}")
        return

    if not torch.cuda.is_available():
        rep.add("显存注册实测", "SKIP", "torch.cuda 不可用")
        return

    rdma_devs = [os.path.basename(d) for d in sorted(glob.glob("/sys/class/infiniband/*"))]
    if not rdma_devs:
        rep.add("显存注册实测", "SKIP", "无 RDMA 设备")
        return

    try:
        te = TransferEngine()
        ret = te.initialize("localhost", "P2PHANDSHAKE", "rdma", rdma_devs[0])
        if ret != 0 and ret is not None:
            rep.add("显存注册实测", "SKIP", f"rdma 初始化已失败（ret={ret}），无需继续")
            return
        buf = torch.empty(16 << 20, dtype=torch.uint8, device="cuda")
        try:
            r = te.registerMemory(buf.data_ptr(), buf.numel())
        except TypeError:
            r = te.register_memory(buf.data_ptr(), buf.numel())
        ok = r == 0 or (isinstance(r, tuple) and r[0] == 0)
        rep.add(
            "显存注册实测",
            "OK" if ok else "FAIL",
            "registerMemory(GPU 显存) 成功 -> GDR 零拷贝路径可用。"
            if ok else
            f"registerMemory 失败：{r}\n"
            "= 无法把显存注册给 NIC，必须走 host-staged 或 TCP。\n"
            "注：host-only 模式下此处会立即返回明确错误而非挂起，属预期行为。",
        )
    except Exception as e:  # noqa: BLE001
        rep.add("显存注册实测", "FAIL", f"实测抛异常：{type(e).__name__}: {e}")


# --------------------------------------------------------------------------
# 6. 结论
# --------------------------------------------------------------------------


def verdict(rep: Report) -> int:
    section("结论与建议")

    gdr = rep.gdr_capable

    # 判定以 Mooncake 端到端实测为准，能力位只作解释性证据
    if not rep.is_linux:
        path, code = "无法判定（本机非 Linux）", 3
        advice = (
            "本机不是 Linux，RDMA / GPUDirect / DMA-BUF 全部无从检查。\n"
            "请把脚本拷到目标 Linux GPU 机器上再跑。\n"
            "注意：不要把「本机没 RDMA」当成「目标卡不支持 Mooncake」。"
        )
    elif rep.mooncake_rdma_ok is True:
        path, code = "GDR 零拷贝（Mooncake 默认模式）", 0
        advice = (
            "Mooncake rdma 初始化成功，显存可被 NIC 直接 DMA，默认配置即可跑零拷贝。\n"
            "下一步：确认 GPU 与 NIC 拓扑亲和（PIX/PXB 优于 SYS）；\n"
            "RoCE v2 记得设 MC_GID_INDEX；多卡场景再确认 PCIe P2P 未被禁用。"
        )
        if gdr is False:
            path = "GDR 零拷贝（实测可用，但与能力位矛盾，建议复核）"
    elif rep.mooncake_rdma_ok is False and rep.host_rdma_ok:
        path, code = "host-staged RDMA（需 MOONCAKE_RDMA_HOST_ONLY=1）", 1
        advice = (
            "该卡显存无法注册给 NIC，但 host 内存 RDMA 可用。\n"
            "启动前设置：export MOONCAKE_RDMA_HOST_ONLY=1\n"
            "数据路径：GPU -> pinned CPU -> RDMA -> pinned CPU -> GPU，多一次 PCIe 往返。\n"
            "参考实测：RDMA 约 14 GB/s vs TCP 1-4 GB/s；DGX Spark 上 SGLang HiCache\n"
            "8k/32k 场景 TTFT 0.18s/0.21s（RDMA）vs 0.14s/0.26s（TCP）。"
        )
    elif rep.mooncake_rdma_ok is False and not rep.host_rdma_ok:
        path, code = "TCP", 2
        advice = (
            "RDMA 路径不可用且未检出 RDMA 设备，Mooncake 只能走 protocol=\"tcp\"。\n"
            "排查顺序：lsmod | grep -E 'mlx5|ib_uverbs' -> 云上辅助 ERI 是否挂载 ->\n"
            "nvidia-smi topo -m 是否能看到 NIC。\n"
            "「看不到 RDMA 设备」不等于「这台机器不支持」，先确认模块与挂载状态。"
        )
    elif rep.host_rdma_ok:
        # 有 RDMA 设备但没装 mooncake，缺决定性证据
        path, code = "无法判定（需装 mooncake 实测）", 3
        advice = (
            "已检出 RDMA 设备，但未安装 mooncake，缺少决定性的端到端实测。\n"
            "装上再跑一次：pip install mooncake-transfer-engine\n"
            f"能力位旁证：{'具备 GDR 能力' if gdr else '不具备 GDR 能力（属性位为 0）' if gdr is False else '未知'}。"
        )
    else:
        path, code = "无法判定", 3
        advice = (
            "未检出 NVIDIA GPU、未检出 RDMA 设备、未安装 mooncake，证据不足以判定。\n"
            "若目标是国产加速卡（昇腾 / 真武 PPU / MUSA / MLU / MACA / DCU / CoreX / SUPA），\n"
            "应直接看 Mooncake 官方 Quick Start 的对应平台章节与 wheel，而不是套用 CUDA 判据。"
        )

    print(f"可用路径 : {path}")
    print(f"GPU      : {rep.gpu_model or '未检出 NVIDIA GPU'}")
    print(f"退出码   : {code}\n")
    print(advice)

    if code == 1:
        print("\n补充：若显存注册会「成功但传输静默失败」，宁可显式报错。\n"
              "不要用 WITH_NVIDIA_PEERMEM=1 绕过准入检查——"
              "它只跳过检查，不让显存注册真正可用。")

    print("\n注意：传输层支持 ≠ 引擎侧支持。\n"
          "Mooncake 只是 KV 数据面，上层 vLLM/SGLang 的 attention kernel "
          "是否适配该卡是另一件事。")
    return code


# --------------------------------------------------------------------------


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Mooncake GPU / RDMA 能力探针",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--deep", action="store_true",
                    help="额外实测 GPU 显存 RDMA 注册（最硬的证据，可能崩溃）")
    ap.add_argument("--json", action="store_true", help="末尾追加 JSON 汇总")
    args = ap.parse_args()

    rep = Report()
    print("Mooncake GPU / RDMA 能力探针")
    print("只读系统状态，不修改配置、不写入文件")

    check_host(rep)
    check_cuda(rep)
    check_gpu_direct_attrs(rep)
    check_peermem(rep)
    check_mooncake(rep, args.deep)

    section("检查明细")
    emit(rep)

    code = verdict(rep)

    if args.json:
        print("\n" + "=" * 70)
        print(json.dumps(
            {
                "exit_code": code,
                "gpu_model": rep.gpu_model,
                "gdr_capable": rep.gdr_capable,
                "host_rdma_ok": rep.host_rdma_ok,
                "mooncake_rdma_ok": rep.mooncake_rdma_ok,
                "mooncake_tcp_ok": rep.mooncake_tcp_ok,
                "checks": [asdict(c) for c in rep.checks],
            },
            ensure_ascii=False,
            indent=2,
        ))

    return code


if __name__ == "__main__":
    sys.exit(main())
