#!/usr/bin/env bash
# Mount a data disk restored from a snapshot, by its UUID, and make the mount
# survive reboots. Never formats: a disk without a filesystem, or more than one
# candidate disk, is an error. Run before node_init.sh.
# Usage: SIZE_G=500 MNT=/data bash mount_snapshot_disk.sh
set -euo pipefail
SIZE_G=${SIZE_G:-500}
MNT=${MNT:-/data}

if mountpoint -q "$MNT"; then
  echo "$MNT is already mounted: $(findmnt -no SOURCE "$MNT")"
  exit 0
fi
ROOT_DISK=$(basename "$(lsblk -ndo PKNAME "$(findmnt -no SOURCE /)" | head -1)")
# Candidate: a whole disk of the expected size that is not the system disk.
MAP=$(lsblk -nrdo NAME,SIZE,TYPE,FSTYPE | awk -v gb="$SIZE_G" -v root="$ROOT_DISK" \
  '$3 == "disk" && $1 != root && $2 ~ ("^" gb "G") {print $1, $4}')
[ "$(printf '%s\n' "$MAP" | grep -c .)" = "1" ] || {
  echo "expected exactly one unmounted ${SIZE_G}G data disk, found:"; echo "$MAP"; exit 1; }
read -r DEV FSTYPE <<< "$MAP"
[ -n "$FSTYPE" ] || { echo "/dev/$DEV has no filesystem; refusing to format it" >&2; exit 1; }
UUID=$(blkid -s UUID -o value "/dev/$DEV")
[ -n "$UUID" ] || { echo "no UUID on /dev/$DEV" >&2; exit 1; }

# Drop entries that name a device for this mount point: the device name changes
# with the zone. nofail keeps the node bootable if the disk is ever missing.
cp -a /etc/fstab /etc/fstab.before-snapshot-mount
sed -i '\#[[:space:]]'"$MNT"'[[:space:]].*#d' /etc/fstab
echo "UUID=$UUID $MNT $FSTYPE defaults,nofail 0 2" >> /etc/fstab
mkdir -p "$MNT"
mount "$MNT"
findmnt "$MNT"
df -h "$MNT"
ls "$MNT"
