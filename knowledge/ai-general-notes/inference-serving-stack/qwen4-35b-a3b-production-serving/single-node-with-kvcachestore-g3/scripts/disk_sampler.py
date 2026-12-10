#!/usr/bin/env python3
"""Records the data disk and the KVCacheStore data-plane counters once per second.

Usage: python3 disk_sampler.py /data/kvcs-bench/<run>/disk.csv
Stop it with SIGTERM when the run ends.

Columns: epoch, then the data disk line of /proc/diskstats (sectors read, ms
reading, sectors written, ms writing, ms doing I/O), then the storage
service's cumulative bytes read and written. Deltas between two rows give the
read and write volume and the share of the time the disk was busy.
"""
import re
import sys
import time
import urllib.request

DISK = "nvme1n1"  # data disk on this node; check with lsblk on another node
METRICS = "http://127.0.0.1:9093/metrics"


def counters():
    row = []
    for line in open("/proc/diskstats"):
        p = line.split()
        if p[2] == DISK:
            row += [p[5], p[6], p[9], p[10], p[12]]
    return row


def storage_bytes(text):
    out = []
    for op in ("get", "set"):
        m = re.search(r'^kvcs_efc_data_bytes_total\{backend="fs",op="%s"\} (\S+)' % op, text, re.M)
        out.append(m.group(1) if m else "0")
    return out


def main():
    out = sys.argv[1]
    with open(out, "w", buffering=1) as f:
        f.write("epoch,r_sect,r_ms,w_sect,w_ms,io_ms,g3_get_b,g3_set_b\n")
        while True:
            get_b = set_b = 0
            try:
                text = urllib.request.urlopen(METRICS, timeout=2).read().decode()
                get_b, set_b = storage_bytes(text)
            except Exception:
                pass  # the storage service may be restarting; keep sampling
            f.write(",".join([str(time.time()), *counters(), str(get_b), str(set_b)]) + "\n")
            time.sleep(1)


if __name__ == "__main__":
    main()
