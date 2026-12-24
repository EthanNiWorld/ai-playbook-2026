#!/usr/bin/env python3
"""Scan DeepSWE deliverables and report only file names and finding categories."""
import ipaddress
import json
import re
from pathlib import Path

from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parents[1]
ROOT = BASE_DIR.parents[2]
ENV_FILE = ROOT / ".env"
SECRET_NAMES = (
    "DASHSCOPE_API_KEY_CN_TEST",
    "Aliyun-AccessKey-ID",
    "Aliyun-AccessKey-Secret",
)
PATTERNS = {
    "api_key_prefix": re.compile(r"\b(?:sk|ak)-[A-Za-z0-9._-]{12,}|\bLTAI[A-Za-z0-9]{8,}"),
    "local_user_path": re.compile(r"/Users/[^/\s]+"),
    "workspace_endpoint": re.compile(r"\b(?:llm|ws)-[A-Za-z0-9-]+\.[a-z-]+-[0-9]\.maas\.aliyuncs\.com"),
    "cloud_instance_id": re.compile(r"\bi-[A-Za-z0-9]{8,}\b"),
}
IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")


def candidates():
    roots = [BASE_DIR / "README.md", BASE_DIR / "requirements.txt"]
    for name in ("configs", "scripts"):
        roots.extend(path for path in (BASE_DIR / name).rglob("*") if path.is_file() and "__pycache__" not in path.parts)
    roots.extend(path for path in (BASE_DIR / "results").glob("*") if path.is_file())
    return sorted(set(roots) - {Path(__file__)})


def public_ip_values(text):
    findings = []
    for match in IPV4.finditer(text):
        value = match.group()
        try:
            address = ipaddress.ip_address(value)
        except ValueError:
            continue
        if not (address.is_private or address.is_loopback or address.is_link_local or address.is_multicast or address.is_reserved or address.is_unspecified):
            findings.append(match.start())
    return findings


def main():
    values = dotenv_values(ENV_FILE)
    secrets = {name: values.get(name) for name in SECRET_NAMES if values.get(name)}
    findings = []
    for path in candidates():
        try:
            text = path.read_text()
        except (UnicodeDecodeError, OSError):
            continue
        relative = str(path.relative_to(BASE_DIR))
        for name, secret in secrets.items():
            if secret in text:
                findings.append({"file": relative, "category": "exact_secret", "variable": name})
        for category, pattern in PATTERNS.items():
            if pattern.search(text):
                findings.append({"file": relative, "category": category})
        if public_ip_values(text):
            findings.append({"file": relative, "category": "public_ipv4"})
    print(json.dumps({"scanned_files": len(candidates()), "finding_count": len(findings), "findings": findings}, ensure_ascii=False, indent=2))
    raise SystemExit(1 if findings else 0)


if __name__ == "__main__":
    main()
