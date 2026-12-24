set -euo pipefail
df -h / | tail -n 1
docker system df
echo "=== pier image cleanup options ==="
grep -rn "image prune\|remove_image\|prune\|image_cleanup\|keep_image\|delete_image" /opt/deepswe/.venv/lib/python3.14/site-packages/pier --include="*.py" | head -n 30 || true
echo "=== environment config fields ==="
grep -rn "class .*EnvironmentConfig\|delete:" /opt/deepswe/.venv/lib/python3.14/site-packages/pier/environments/*.py | head -n 20 || true
