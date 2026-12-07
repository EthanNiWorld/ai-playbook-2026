#!/usr/bin/env bash
# Read-only probe: does this node have an RDMA NIC, and can GPU memory be DMA-registered (GDR)?
# Usage: bash gdr_probe.sh   (run inside the instance, e.g. via Cloud Assistant)
echo "===== HOST ====="
hostname; uname -r; date -u +%FT%TZ

echo "===== GPU ====="
nvidia-smi --query-gpu=index,name,driver_version,memory.total --format=csv,noheader 2>&1 | head

echo "===== GPU-NIC TOPO ====="
nvidia-smi topo -m 2>&1 | head -30

echo "===== RDMA ====="
echo "-- /sys/class/infiniband:"; ls /sys/class/infiniband 2>&1
echo "-- /dev/infiniband:"; ls /dev/infiniband 2>&1
echo "-- rdma link:"; (command -v rdma >/dev/null && rdma link) 2>&1 || echo "no rdma cli"
echo "-- ibv_devices:"; (command -v ibv_devices >/dev/null && ibv_devices) 2>&1 || echo "no ibv_devices"
echo "-- modules:"; lsmod | grep -E "nvidia_peermem|ib_uverbs|mlx5_core|mlx5_ib|irdma" || echo "none of peermem/ib/mlx loaded"

echo "===== NIC ====="
ip -br link 2>&1 | head -20
lspci 2>/dev/null | grep -iE "network|ethernet|infiniband" | head -20

echo "===== ENV ====="
ls /data 2>&1 | head
ls /data/qwen4-env/bin 2>/dev/null | grep -iE "^python|ucx|nixl|vllm" | head
command -v ucx_info || echo "no ucx_info in PATH"

echo "===== CUDA HEADER ATTRS ====="
for h in /usr/local/cuda/include/cuda.h /usr/local/cuda*/include/cuda.h; do
  [ -f "$h" ] && echo "found $h" && grep -nE "CU_DEVICE_ATTRIBUTE_(GPU_DIRECT_RDMA|DMA_BUF)[A-Z_]*" "$h" | head -10
done
find /data/qwen4-env -maxdepth 7 -name cuda.h 2>/dev/null | head -5

echo "===== PY PROBE: DMA-BUF / GDR ATTRS ====="
PY_BIN=/data/qwen4-env/bin/python
[ -x "$PY_BIN" ] || PY_BIN=$(command -v python3)
echo "using $PY_BIN"
"$PY_BIN" - <<'PY'
import ctypes, glob, re, sys
print("python:", sys.version.split()[0])
try:
    lib = ctypes.CDLL("libcuda.so.1")
except OSError as e:
    print("libcuda load fail:", e); sys.exit(0)
lib.cuInit.restype = ctypes.c_int
lib.cuInit.argtypes = [ctypes.c_uint]
print("cuInit rc=", lib.cuInit(0))
dev = ctypes.c_int()
lib.cuDeviceGet.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int]
lib.cuDeviceGet.restype = ctypes.c_int
print("cuDeviceGet rc=", lib.cuDeviceGet(ctypes.byref(dev), 0))
ctx = ctypes.c_void_p()
lib.cuDevicePrimaryCtxRetain.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_int]
lib.cuDevicePrimaryCtxRetain.restype = ctypes.c_int
print("primary ctx retain rc=", lib.cuDevicePrimaryCtxRetain(ctypes.byref(ctx), dev))
lib.cuCtxSetCurrent.argtypes = [ctypes.c_void_p]
lib.cuCtxSetCurrent.restype = ctypes.c_int
lib.cuCtxSetCurrent(ctx)

hdrs = glob.glob('/usr/local/cuda*/include/cuda.h') + \
       glob.glob('/data/qwen4-env/lib/python*/site-packages/nvidia/*/include/cuda.h')
attrs = {}
NAMES = ("CU_DEVICE_ATTRIBUTE_GPU_DIRECT_RDMA_SUPPORTED",
         "CU_DEVICE_ATTRIBUTE_GPU_DIRECT_RDMA_WRITES_ORDERING",
         "CU_DEVICE_ATTRIBUTE_GPU_DIRECT_RDMA_FLUSH_WRITES_OPTIONS",
         "CU_DEVICE_ATTRIBUTE_DMA_BUF_SUPPORTED")
for h in hdrs:
    try:
        src = open(h, errors='ignore').read()
    except Exception:
        continue
    for name in NAMES:
        m = re.search(name + r"\s*=\s*(\d+)", src)
        if m and name not in attrs:
            attrs[name] = (int(m.group(1)), h)
if not attrs:
    print("cuda.h not found; attribute probe skipped")
val = ctypes.c_int()
lib.cuDeviceGetAttribute.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int, ctypes.c_int]
lib.cuDeviceGetAttribute.restype = ctypes.c_int
for name, (num, h) in attrs.items():
    rc = lib.cuDeviceGetAttribute(ctypes.byref(val), num, dev)
    print(f"{name} (enum={num}) rc={rc} value={val.value}")

dptr = ctypes.c_ulonglong()
lib.cuMemAlloc_v2.argtypes = [ctypes.POINTER(ctypes.c_ulonglong), ctypes.c_size_t]
lib.cuMemAlloc_v2.restype = ctypes.c_int
rc = lib.cuMemAlloc_v2(ctypes.byref(dptr), ctypes.c_size_t(1 << 22))
print("cuMemAlloc rc=", rc)
if rc == 0:
    fd = ctypes.c_int(-1)
    lib.cuMemGetHandleForAddressRange.argtypes = [ctypes.c_void_p, ctypes.c_ulonglong,
                                                  ctypes.c_size_t, ctypes.c_int, ctypes.c_ulonglong]
    lib.cuMemGetHandleForAddressRange.restype = ctypes.c_int
    rc2 = lib.cuMemGetHandleForAddressRange(ctypes.byref(fd), dptr, ctypes.c_size_t(1 << 22), 1, 0)
    print("cuMemGetHandleForAddressRange(DMA_BUF_FD=1) rc=", rc2,
          "(801 = CUDA_ERROR_NOT_SUPPORTED) fd=", fd.value)
    lib.cuMemFree_v2.argtypes = [ctypes.c_ulonglong]
    lib.cuMemFree_v2(dptr)
PY

echo "===== NIXL AGENT ====="
"$PY_BIN" - <<'PY'
try:
    import nixl
    print("nixl pkg:", nixl.__file__)
    from nixl._api import nixl_agent
    ag = nixl_agent("probe")
    print("agent methods:", [x for x in dir(ag) if not x.startswith('_')][:40])
except Exception as e:
    print("nixl probe fail:", type(e).__name__, e)
PY
echo "===== DONE ====="
