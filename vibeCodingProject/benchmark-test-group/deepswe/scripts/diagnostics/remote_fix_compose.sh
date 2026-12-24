set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y docker-compose-v2
docker compose version
touch /opt/deepswe/DOCKER_COMPOSE_OK
echo DOCKER_COMPOSE_OK
