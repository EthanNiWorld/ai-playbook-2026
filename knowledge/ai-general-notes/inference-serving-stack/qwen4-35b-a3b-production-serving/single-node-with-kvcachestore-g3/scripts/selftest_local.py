#!/usr/bin/env python3
"""Local self-test of the offline tools (log parser, summarizer, config builder).

Needs no GPU node, no G3 and no vLLM. Run: python3 selftest_local.py
"""
import json
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent


def run(*args, json_output=True):
    p = subprocess.run([sys.executable, *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise AssertionError(p.stderr)
    return json.loads(p.stdout) if json_output else None


def build_config(gib, socket, key_prefix, arm):
    """Same statements as the inline block in deploy_vllm_arm.sh."""
    tiers = [] if arm == "host" else [{
        "type": "kvcs", "efc_socket": socket, "key_prefix": key_prefix,
        "max_keys_per_batch": 256, "max_pending_jobs": 64,
    }]
    return {"kv_connector": "OffloadingConnector", "kv_role": "kv_both",
            "kv_connector_extra_config": {"spec_name": "KvcsTieringSpec",
                                          "spec_module_path": "kvcs.integrations.vllm.tiering",
                                          "cpu_bytes_to_use": int(gib) * 1024 ** 3,
                                          "secondary_tiers": tiers}}


def main():
    checks = []
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        log = root / "w2-pass2.vllm.log"
        log.write_text("\n".join([
            "INFO [KvcsSecondaryTierManager] stored 10/10 EFC blocks",
            "INFO \x1b[32m[KvcsSecondaryTierManager] loaded 7/8 EFC blocks\x1b[0m",
            "INFO External prefix cache hit rate: 87.5%",
            "ERROR [KvcsSecondaryTierManager] write timeout",
        ]) + "\n")
        ext = run(str(HERE / "parse_kvcs_log.py"), str(log), "--block-size", "16")
        checks += [
            ("parser sums stored", (ext["stored_blocks"], ext["stored_total"]) == (10, 10)),
            ("parser sums loaded", (ext["loaded_blocks"], ext["loaded_total"]) == (7, 8)),
            ("parser estimates tokens", ext["external_hit_tokens_est"] == 112),
            ("parser reads the rate", ext["external_hit_rate_pct"] == 87.5),
            ("parser counts errors", ext["error_lines"] == 1),
        ]
        empty = run(str(HERE / "parse_kvcs_log.py"), str(root / "missing.log"))
        checks.append(("missing log gives null, not zero", empty["loaded_blocks"] is None))

        arm = root / "kvcs"
        arm.mkdir()
        (arm / "w2-pass2.json").write_text(json.dumps({
            "completed": 8, "output_throughput": 100.5, "total_token_throughput": 2000.0,
            "median_ttft_ms": 12.5, "p90_ttft_ms": 20.0, "p99_ttft_ms": 30.0, "median_tpot_ms": 6.0}))
        (arm / "w2-pass2.ext.json").write_text(json.dumps(ext))
        (arm / "w2-pass2.cache").write_text("1000 2000\n")
        (arm / "kv-transfer-config.json").write_text(json.dumps(build_config(44, "s", "k", "kvcs")))
        run(str(HERE / "summarize_arms.py"), str(root), json_output=False)
        rows = list(csv_rows(root / "comparison.csv"))
        checks += [
            ("summarizer emits one round", len(rows) == 1),
            ("summarizer computes the hit rate", rows[0]["cache_hit_rate_pct"] == "50.0"),
            ("summarizer skips the config file", rows[0]["workload"] == "w2-pass2"),
            ("summarizer carries the storage hit", rows[0]["loaded_blocks"] == "7"),
        ]

        host = build_config(44, "s", "k", "host")["kv_connector_extra_config"]
        kvcs = build_config(44, "s", "k", "kvcs")["kv_connector_extra_config"]
        checks += [
            ("host arm has no storage tier", host["secondary_tiers"] == []),
            ("kvcs arm has one storage tier", len(kvcs["secondary_tiers"]) == 1),
            ("DRAM tier size is in bytes", kvcs["cpu_bytes_to_use"] == 44 * 1024 ** 3),
        ]

    failed = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(("PASS" if ok else "FAIL") + ": " + name)
    print(f"{len(checks) - len(failed)}/{len(checks)} passed")
    return 1 if failed else 0


def csv_rows(path):
    import csv
    with path.open() as fh:
        return list(csv.DictReader(fh))


if __name__ == "__main__":
    sys.exit(main())
