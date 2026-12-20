#!/bin/sh
# Removes NeurAiWave. Your encrypted data stays unless you add --delete-data.
set -eu

usage() {
  cat <<'U'
Usage: ./uninstall.sh [--delete-data]

  --delete-data   also delete your encrypted records, your key and the AI model.
                  This cannot be undone.
U
}

delete=''
for a in "$@"; do
  case $a in
    --delete-data) delete=1 ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Unknown option: $a" >&2; usage >&2; exit 2 ;;
  esac
done
[ "$(id -u)" -ne 0 ] || { echo "Run this as yourself, not as root." >&2; exit 1; }
if command -v sudo >/dev/null 2>&1; then root=sudo
elif command -v doas >/dev/null 2>&1; then root=doas
else echo "sudo or doas is needed." >&2; exit 1; fi

prefix=/usr
if [ -r /etc/neuraiwave/install.conf ]; then
  case $(sed -n 's/^PREFIX=//p' /etc/neuraiwave/install.conf) in
    /usr/local) prefix=/usr/local ;;
  esac
fi

$root true || { echo "Administrator rights are needed. Nothing was removed." >&2; exit 1; }
if [ -d /run/systemd/system ]; then
  systemctl --user disable --now neuraiwave-agent.service 2>/dev/null || true
  $root systemctl --global disable neuraiwave-agent.service 2>/dev/null || true
  $root systemctl disable --now neuraiwave-capture.service 2>/dev/null || true
else
  pkill -TERM -u "$(id -u)" -f "$prefix/lib/neuraiwave/.*run.py agent" 2>/dev/null || true
  if command -v rc-service >/dev/null 2>&1; then
    $root rc-service neuraiwave-capture stop 2>/dev/null || true
    $root rc-update del neuraiwave-capture default 2>/dev/null || true
  fi
  if id neuraiwave >/dev/null 2>&1; then
    if command -v userdel >/dev/null 2>&1; then $root userdel neuraiwave || true
    else $root deluser neuraiwave || true; fi
  fi
fi
$root rm -rf "$prefix/lib/neuraiwave" "$prefix/lib/neuraiwave.old" "$prefix/share/doc/neuraiwave" /etc/neuraiwave
$root rm -f "$prefix/bin/neuraiwave" /etc/systemd/system/neuraiwave-capture.service \
  /etc/systemd/user/neuraiwave-agent.service /etc/init.d/neuraiwave-capture \
  /etc/xdg/autostart/neuraiwave-agent.desktop /var/log/neuraiwave-capture.log \
  "$prefix/share/applications/org.neuraiwave.Dashboard.desktop" \
  "$prefix/share/icons/hicolor/scalable/apps/org.neuraiwave.Dashboard.svg"
if [ -d /run/systemd/system ]; then
  $root systemctl daemon-reload
  systemctl --user daemon-reload 2>/dev/null || true
fi

data=${XDG_DATA_HOME:-${HOME:?}/.local/share}
if [ -n "$delete" ]; then
  rm -f "${data:?}/neuraiwave/key.json" "${data:?}/neuraiwave/key.json.new" \
    "${data:?}/neuraiwave/records.db" "${data:?}/neuraiwave/records.db-journal" \
    "${data:?}/neuraiwave/pet.json" "${data:?}/neuraiwave/pet.json.new"
  rm -f "${data:?}/neuraiwave-models/medpsy-4b-q4_k_m-imat.gguf" "${data:?}/neuraiwave-models/medpsy-4b-q4_k_m-imat.gguf.part"
  rmdir "${data:?}/neuraiwave" "${data:?}/neuraiwave-models" 2>/dev/null || true
  echo "NeurAiWave, its data and its model are gone."
else
  echo "NeurAiWave is removed."
  if [ -d "$data/neuraiwave" ]; then
    echo "Your encrypted data is still in $data/neuraiwave"
    echo "Delete it too with: ./uninstall.sh --delete-data"
  fi
fi
