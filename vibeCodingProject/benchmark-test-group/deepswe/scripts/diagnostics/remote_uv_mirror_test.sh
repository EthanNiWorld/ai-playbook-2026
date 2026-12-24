set -euo pipefail
IMG=public.ecr.aws/d3j8x8q7/swe-bench-202605:kh7ezsk4ze1jyjta967ypwnxhh83etpm-v1.1
docker run --rm --entrypoint bash "$IMG" -lc '
export PATH="$PATH:/root/.local/bin"
echo "uv_path=$(command -v uv)"
uv --version
python3 --version
time UV_DEFAULT_INDEX=https://mirrors.aliyun.com/pypi/simple/ UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/ UV_PYTHON_DOWNLOADS=never uv tool install mini-swe-agent==2.2.6
command -v mini-swe-agent
mini-swe-agent --help | head -n 3
'
