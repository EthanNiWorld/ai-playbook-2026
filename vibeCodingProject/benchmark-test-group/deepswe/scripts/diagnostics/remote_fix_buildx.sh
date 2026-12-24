set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y docker-buildx
docker buildx version
touch /opt/deepswe/DOCKER_BUILDX_OK
echo DOCKER_BUILDX_OK
