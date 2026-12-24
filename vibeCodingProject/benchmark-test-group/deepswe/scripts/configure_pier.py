#!/usr/bin/env python3
"""Apply network-only build adaptations to the installed Pier package."""
from pathlib import Path

import pier.agents.installed.mini_swe_agent as mini_module
import pier.environments.agent_setup as setup_module

APT_PROXY = "http://172.17.0.1:18081"
REGISTRY_MIRROR = "docker.m.daocloud.io/library/ubuntu:24.04"
PYPI_MIRROR = "https://mirrors.aliyun.com/pypi/simple/"


def patch_agent_setup():
    path = Path(setup_module.__file__)
    text = path.read_text()
    original = '"FROM ubuntu:24.04"'
    mirrored = f'"FROM {REGISTRY_MIRROR}"'
    if original in text:
        assert text.count(original) == 1
        text = text.replace(original, mirrored)
    proxy_line = f'                "ENV http_proxy={APT_PROXY} HTTP_PROXY={APT_PROXY}",\n'
    if proxy_line not in text:
        anchor = f"                {mirrored},\n"
        assert text.count(anchor) == 1
        text = text.replace(anchor, anchor + proxy_line)
    cleanup_line = '                "ENV http_proxy= HTTP_PROXY=",\n'
    if cleanup_line not in text:
        anchor = '                "rm -rf /var/lib/apt/lists/*",\n'
        assert text.count(anchor) == 1
        text = text.replace(anchor, anchor + cleanup_line)
    path.write_text(text)


def patch_mini_swe_agent():
    path = Path(mini_module.__file__)
    text = path.read_text()
    proxy_prefix = f'            "export http_proxy={APT_PROXY} HTTP_PROXY={APT_PROXY}; "\n'
    if proxy_prefix not in text:
        anchor = '        root_run = (\n            "if command -v apt-get &>/dev/null; then"'
        replacement = '        root_run = (\n' + proxy_prefix + '            "if command -v apt-get &>/dev/null; then"'
        assert text.count(anchor) == 1
        text = text.replace(anchor, replacement)
    old_install = '''set -euo pipefail
curl -LsSf https://astral.sh/uv/0.7.13/install.sh | sh
if ! grep -q 'export PATH="$HOME/.local/bin:$PATH"' "$HOME/.bashrc" 2>/dev/null; then
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"
fi
source "$HOME/.local/bin/env"
uv tool install mini-swe-agent{version_spec}
'''
    new_install = f'''set -euo pipefail
# deepswe-build-mirror: reuse image uv, install via aliyun pypi mirror
export PATH="$HOME/.local/bin:/usr/local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/0.7.13/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
if ! grep -q 'export PATH="$HOME/.local/bin:$PATH"' "$HOME/.bashrc" 2>/dev/null; then
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"
fi
if [ -f "$HOME/.local/bin/env" ]; then source "$HOME/.local/bin/env"; fi
export UV_DEFAULT_INDEX={PYPI_MIRROR}
export UV_INDEX_URL={PYPI_MIRROR}
export UV_PYTHON_DOWNLOADS=never
uv tool install mini-swe-agent{{version_spec}}
'''
    if "deepswe-build-mirror" not in text:
        assert text.count(old_install) == 1
        text = text.replace(old_install, new_install)
    apt_guard_marker = "deepswe-build-mirror: build tools already present"
    if apt_guard_marker not in text:
        apt_anchor = '            "if command -v apt-get &>/dev/null; then"'
        assert text.count(apt_anchor) == 1
        guarded = (
            '            "if command -v curl >/dev/null 2>&1 && command -v git >/dev/null 2>&1 && '
            '(command -v gcc >/dev/null 2>&1 || command -v cc >/dev/null 2>&1); then"\n'
            '            "  echo \'deepswe-build-mirror: build tools already present, skip apt\';"\n'
            '            " elif command -v apt-get &>/dev/null; then"'
        )
        text = text.replace(apt_anchor, guarded)
    if "deepswe-build-mirror: skip liteLLM cost map refresh" not in text:
        start_marker = 'python_bin="$(head -n 1 "$(command -v mini-swe-agent)" | sed \'s/^#!//\')"\n'
        end_marker = "PY\n\nmini-swe-agent --help"
        assert text.count(start_marker) == 1
        start = text.index(start_marker)
        end = text.index(end_marker, start) + len("PY\n\n")
        text = (
            text[:start]
            + "# deepswe-build-mirror: skip liteLLM cost map refresh (LITELLM_LOCAL_MODEL_COST_MAP=true)\n"
            + text[end:]
        )
    path.write_text(text)


if __name__ == "__main__":
    patch_agent_setup()
    patch_mini_swe_agent()
    print("PIER_BUILD_NETWORK_CONFIG_OK")
