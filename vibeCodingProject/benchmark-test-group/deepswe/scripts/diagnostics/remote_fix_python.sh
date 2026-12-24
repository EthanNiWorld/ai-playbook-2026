set -euo pipefail
cd /opt/deepswe
.venv/bin/python -m pip install uv==0.14.0
.venv/bin/uv venv --python 3.14.11 --seed .venv-stable
VERSION=$(.venv-stable/bin/python -c "import platform; print(platform.python_version())")
[ "$VERSION" = "3.14.11" ]
mv .venv .venv-3.14.0b2
mv .venv-stable .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -VV
.venv/bin/pier --version
touch PYTHON_STABLE_OK
echo PYTHON_STABLE_OK
