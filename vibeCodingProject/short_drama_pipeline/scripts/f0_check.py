"""按时间段估计成片音轨的基频（F0）粗略值，用于客观判断说话人性别/音色是否串。

弱证据：语气会影响基频（热情爽朗会偏高），但男女声差异通常足够大。
用法：.venv/bin/python scripts/f0_check.py <音频或视频路径>
"""
import subprocess
import sys

import numpy as np

SR = 16000


def load(path):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
        capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


def f0_track(x):
    hop, win = int(0.02 * SR), int(0.04 * SR)
    lo, hi = int(SR / 400), int(SR / 70)
    out = []
    for i in range(0, len(x) - win, hop):
        fr = x[i:i + win]
        if np.sqrt((fr ** 2).mean()) < 0.02:
            continue
        fr = fr - fr.mean()
        ac = np.correlate(fr, fr, "full")[win - 1:]
        if ac[0] <= 0:
            continue
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] / ac[0] > 0.45:
            out.append(SR / k)
    return out


def main():
    x = load(sys.argv[1])
    seg = 3 * SR
    for i in range(0, len(x), seg):
        vals = f0_track(x[i:i + seg])
        if vals:
            print(f"{i / SR:5.1f}s  F0中位数={np.median(vals):6.1f}Hz  n={len(vals)}")


if __name__ == "__main__":
    main()
