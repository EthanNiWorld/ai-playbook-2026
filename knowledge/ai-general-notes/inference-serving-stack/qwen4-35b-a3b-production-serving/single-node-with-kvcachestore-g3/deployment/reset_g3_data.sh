#!/usr/bin/env bash
# Empty the G3 data directory to reclaim disk space. Old cache epochs stay on
# disk until the pool reclaims them, and a full data disk also stops vLLM
# from writing logs and results.
# The directory is the only thing removed: the path must equal the configured
# fs backend directory, sit under /data, not be a mount point, and be named
# again in CONFIRM_FS_DIR.
# Usage: CONFIRM_FS_DIR=/data/kvcs-g3/fs0 bash reset_g3_data.sh
set -euo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

DIR=$KVCS_ROOT/fs0
[ "${CONFIRM_FS_DIR:-}" = "$DIR" ] || { echo "set CONFIRM_FS_DIR=$DIR to confirm" >&2; exit 1; }
case "$DIR" in /data/*/fs0) ;; *) echo "unexpected data directory $DIR" >&2; exit 1 ;; esac
mountpoint -q "$DIR" && { echo "$DIR is a mount point" >&2; exit 1; }
[ -d "$DIR" ] || { echo "$DIR does not exist" >&2; exit 1; }

systemctl stop kvcs-node-manager kvcs-efc
find "$DIR" -mindepth 1 -delete
systemctl start kvcs-efc kvcs-node-manager
sleep 15
systemctl is-active kvcs-efc kvcs-node-manager
df -h /data
echo "G3 data directory emptied"
