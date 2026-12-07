#!/usr/bin/env bash
# Copy a Docker image between nodes of one VPC, so only one node pulls from the registry.
# Run under nohup on both nodes; each mode returns when its own step is finished.
#   source node: copy_image.sh save <image[,image...]> <dir>  wait for `docker pull`, then docker save
#   source node: copy_image.sh serve <dir>               serve <dir> on the private IP, port 18081
#   other nodes: copy_image.sh load <dir> <source-url>   wait for the archive, then docker load
# The archive is <dir>/<images with / : , replaced by _>.tar.gz; progress is in <dir>/image.status.
# Several images that share layers (a base image and one derived from it) go in one archive.
set -euo pipefail

MODE=${1:?save, serve or load}

private_ip() { hostname -I | cut -d" " -f1; }

case "$MODE" in
  save)
    IMAGES=${2:?image[,image...]}; DIR=${3:?directory}
    NAME=$(echo "$IMAGES" | tr '/:,' '___'); OUT="$DIR/$NAME.tar.gz"
    mkdir -p "$DIR"
    echo "WAITING: $IMAGES" > "$DIR/image.status"
    # docker pull only has to be running for the first image; the others must already exist.
    until docker image inspect $IMAGES >/dev/null 2>&1; do
      if ! pgrep -f "docker pull ${IMAGES%%,*}" >/dev/null; then
        echo "FAILED: no image $IMAGES and no docker pull running" > "$DIR/image.status"; exit 1
      fi
      sleep 15
    done
    echo "SAVING $OUT" > "$DIR/image.status"
    # pigz keeps up with the intranet link where a single gzip thread may not.
    if command -v pigz >/dev/null; then COMP="pigz -1"; else COMP="gzip -1"; fi
    docker save $IMAGES | $COMP > "$OUT"
    echo "DONE $OUT $(du -h "$OUT" | cut -f1)" > "$DIR/image.status"
    ;;
  serve)
    DIR=${2:?directory}
    [ -f "$DIR/image.status" ] || touch "$DIR/image.status"
    python3 -m http.server 18081 --directory "$DIR" --bind "$(private_ip)"
    ;;
  load)
    DIR=${2:?directory}; SRC=${3:?source url, http://<private ip>:18081}
    mkdir -p "$DIR"
    until grep -q '^DONE' "$DIR/peer.status" 2>/dev/null; do
      if curl -sf --max-time 20 "$SRC/image.status" -o "$DIR/peer.status.tmp"; then
        grep -q '^FAILED' "$DIR/peer.status.tmp" && { cat "$DIR/peer.status.tmp"; exit 1; }
        mv "$DIR/peer.status.tmp" "$DIR/peer.status"
      fi
      sleep 15
    done
    ARCHIVE=$(awk '{print $2}' "$DIR/peer.status")
    echo "LOADING $ARCHIVE" > "$DIR/image.status"
    curl -sf "$SRC/$(basename "$ARCHIVE")" | gunzip | docker load \
      || { echo "FAILED: loading $ARCHIVE" > "$DIR/image.status"; exit 1; }
    echo "LOADED $ARCHIVE" > "$DIR/image.status"
    ;;
  *) echo "unknown mode $MODE" >&2; exit 1 ;;
esac
