#!/bin/sh
# Installs NeurAiWave for the person who runs it.
# Plain sh on purpose, because some distributions have no bash.
set -eu

usage() {
  cat <<'U'
Usage: ./install.sh [options]

  --with-ai    also install llama.cpp, for explanations written by a local AI
  --no-deps    do not install packages, only check that they are there
  --yes        do not ask before installing packages
  --dry-run    show what would happen and change nothing
  --help       show this text

Run it as yourself, not as root. It asks for your password when needed.
To update, get the new version and run this again. Your data is kept.
U
}

say() { printf '%s\n' "$*"; }
warn() { printf 'Note: %s\n' "$*" >&2; }
die() { printf '\nError: %s\n' "$*" >&2; exit 1; }

with_ai='' no_deps='' yes='' dry=''
for a in "$@"; do
  case $a in
    --with-ai) with_ai=1 ;;
    --no-deps) no_deps=1 ;;
    --yes|-y) yes=1 ;;
    --dry-run) dry=1 ;;
    --help|-h) usage; exit 0 ;;
    *) say "Unknown option: $a" >&2; usage >&2; exit 2 ;;
  esac
done

cd "$(dirname "$(readlink -f "$0")")"
for f in run.py neuraiwave/agent.py neuraiwave/ui/app.py packaging/neuraiwave-agent.service docs README.md LICENSE; do
  [ -e "$f" ] || die "$f is missing. Download NeurAiWave again and keep its files together."
done
[ "$(uname -s)" = Linux ] || die "NeurAiWave only runs on Linux."

# ---- which system is this? ------------------------------------------------
os_file=${NEURAIWAVE_OS_RELEASE:-/etc/os-release}
ID=unknown ID_LIKE='' PRETTY_NAME=''
# shellcheck disable=SC1090
[ ! -r "$os_file" ] || . "$os_file"
family=''
for i in $ID $ID_LIKE; do
  case $i in
    debian|ubuntu) family=debian ;;
    fedora|rhel|centos) family=fedora ;;
    arch|archlinux) family=arch ;;
    opensuse*|suse|sles) family=suse ;;
    alpine|postmarketos) family=alpine ;;
    void) family=void ;;
    nixos|guix) family=$i ;;
  esac
  [ -z "$family" ] || break
done
case $family in
  nixos|guix) die "NixOS and Guix do not allow installing this way. You can still try the demo: see docs/INSTALL.md." ;;
esac
image=''
[ ! -e /run/ostree-booted ] || [ -n "${NEURAIWAVE_OS_RELEASE:-}" ] || image=1

prefix=/usr
if [ -n "$image" ] || [ ! -d /usr/bin ]; then prefix=/usr/local; fi
systemd=''
[ ! -d /run/systemd/system ] || systemd=1

case $family in
  debian) base="python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 python3-cryptography libnotify-bin"
          ai="llama.cpp-tools libggml0-backend-vulkan" ;;
  fedora) base="python3 python3-gobject gtk4 libadwaita python3-cryptography libnotify"; ai="llama-cpp" ;;
  arch)   base="python python-gobject gtk4 libadwaita python-cryptography libnotify"; ai="llama-cpp" ;;
  suse)   base="python3 python3-gobject python3-gobject-Gdk typelib-1_0-Gtk-4_0 typelib-1_0-Adw-1 python3-cryptography libnotify-tools"
          ai="llamacpp" ;;
  alpine) base="python3 py3-gobject3 py3-cryptography gtk4.0 libadwaita adwaita-icon-theme libnotify"; ai="llama.cpp-server" ;;
  void)   base="python3 python3-gobject gtk4 libadwaita python3-cryptography libnotify"; ai="" ;;
  *)      base="" ai="" ;;
esac

if [ -n "$dry" ]; then
  say "System: ${PRETTY_NAME:-$ID} (handled as: ${family:-unknown})"
  if [ -n "$base" ]; then say "Packages, if missing: $base"
  else say "Install these yourself first: Python 3.12+, PyGObject, GTK 4.14+, libadwaita 1.5+, Python cryptography, notify-send"; fi
  [ -z "$with_ai" ] || say "For the AI: ${ai:-install llama.cpp yourself, see docs/INSTALL.md}"
  say "Program: $prefix/lib/neuraiwave and $prefix/bin/neuraiwave"
  if [ -n "$systemd" ]; then say "Services: systemd (neuraiwave-capture for the keyboard, neuraiwave-agent for you)"
  else say "Services: OpenRC if present, otherwise instructions to start it yourself"; fi
  say "Nothing was changed."
  exit 0
fi

[ "$(id -u)" -ne 0 ] || die "Run this as yourself, not as root or with sudo. It asks for your password when needed."
if command -v sudo >/dev/null 2>&1; then root=sudo
elif command -v doas >/dev/null 2>&1; then root=doas
else die "sudo or doas is needed to install system files. Install one of them, and allow your user to use it."; fi

# ---- packages --------------------------------------------------------------
# /usr/bin/python3 because that is the one the app uses, not one from conda, pyenv or a venv
py=/usr/bin/python3
ready() { [ -x $py ] && $py -I run.py doctor --needs >/dev/null 2>&1 && command -v notify-send >/dev/null 2>&1; }

install_packages() {
  case $family in
    debian) $root apt-get update || warn "The package list could not be refreshed. Trying with the old one."
            # shellcheck disable=SC2086
            $root env DEBIAN_FRONTEND=noninteractive apt-get install -y "$@" ;;
    fedora) $root dnf install -y "$@" ;;
    arch)   $root pacman -S --needed --noconfirm "$@" || {
              warn "If the packages were not found, update your system first with: sudo pacman -Syu"; return 1; } ;;
    suse)   $root zypper --non-interactive install --no-recommends "$@" ;;
    alpine) $root apk add "$@" ;;
    void)   $root xbps-install -Sy "$@" ;;
    *)      return 1 ;;
  esac
}

agree() {
  [ -z "$yes" ] || return 0
  [ -t 0 ] || die "Cannot ask for your OK here. Run again with --yes to allow installing packages."
  printf '%s [Y/n] ' "$1"
  read -r answer || answer=n
  case $answer in ''|y|Y|yes|Yes) return 0 ;; *) return 1 ;; esac
}

if ! ready && [ -z "$no_deps" ]; then
  if [ -n "$image" ]; then
    die "Packages are missing, and this system adds them in its own way. Run this, restart, then run me again:
  sudo rpm-ostree install --idempotent python3-gobject libadwaita python3-cryptography libnotify"
  elif [ -n "$base" ]; then
    say "NeurAiWave needs these packages: $base"
    agree "Install what is missing?" || die "Stopped. Nothing was changed."
    # shellcheck disable=SC2086
    install_packages $base || die "The packages could not be installed. The message above says why. Nothing else was changed."
  fi
fi
[ -x $py ] || die "Python 3 is missing at $py. Install it, then run this again."
if ! $py -I run.py doctor --needs; then
  die "This system cannot run NeurAiWave yet. Fix the lines marked FAIL. Nothing else was changed."
fi

if [ -n "$with_ai" ] && ! command -v llama-server >/dev/null 2>&1; then
  # Optional, so a failure here never stops the install
  if [ -z "$ai" ] || [ -n "$image" ]; then
    warn "Install llama.cpp yourself to use the AI. See docs/INSTALL.md."
  else
    say "The AI needs: $ai"
    # shellcheck disable=SC2086
    if agree "Install it?" && ! install_packages $ai; then
      warn "llama.cpp could not be installed from your distribution. Everything else works without it. See docs/INSTALL.md."
    fi
  fi
fi

# ---- prepare everything before touching the system ---------------------------
stage=$(mktemp -d)
changed=''
finish() {
  code=$?
  trap - EXIT
  rm -rf "${stage:?}"
  if [ "$code" -ne 0 ] && [ -n "$changed" ]; then
    if [ -d "$prefix/lib/neuraiwave.old" ]; then
      $root rm -rf "$prefix/lib/neuraiwave"
      $root mv "$prefix/lib/neuraiwave.old" "$prefix/lib/neuraiwave"
      [ -z "$systemd" ] || $root systemctl restart neuraiwave-capture.service || true
      [ -z "$systemd" ] || { systemctl --user daemon-reload; systemctl --user restart neuraiwave-agent.service; } || true
      if [ -z "$systemd" ] && command -v rc-service >/dev/null 2>&1; then
        $root rc-service neuraiwave-capture restart || true
      fi
      say "The install failed, so the earlier version was put back." >&2
    else
      say "The install did not finish. Run ./uninstall.sh to remove what was added, or fix the problem and run this again." >&2
    fi
  fi
  exit "$code"
}
trap finish EXIT
trap 'exit 130' INT TERM HUP

umask 022
app=$stage/neuraiwave
mkdir -p "$app/neuraiwave/ui" "$stage/packaging"
cp run.py "$app/"
cp neuraiwave/*.py "$app/neuraiwave/"
cp neuraiwave/ui/*.py "$app/neuraiwave/ui/"
for f in packaging/*; do sed "s|@PREFIX@|$prefix|g" "$f" > "$stage/$f"; done
chmod 755 "$app/run.py"
$py -I "$app/run.py" version >/dev/null || die "The program files are damaged. Download NeurAiWave again."

# ---- install ---------------------------------------------------------------
say "Installing NeurAiWave. The keyboard service will serve only: $(id -un)"
$root true || die "Administrator rights are needed. If your user may not use $root, ask whoever runs this computer."
if [ -d "$prefix/lib/neuraiwave" ]; then
  $root rm -rf "$prefix/lib/neuraiwave.old"
  $root cp -a "$prefix/lib/neuraiwave" "$prefix/lib/neuraiwave.old"
fi
changed=1
put() { # mode, file, target
  $root mkdir -p "$(dirname "$3")"
  $root install -m "$1" "$2" "$3"
}
lib=$prefix/lib/neuraiwave
share=$prefix/share
$root rm -rf "$lib"
$root mkdir -p "$lib/neuraiwave/ui" "$share/doc/neuraiwave" "$prefix/bin" /etc/neuraiwave
$root install -m 755 "$app/run.py" "$lib/"
$root install -m 644 "$app"/neuraiwave/*.py "$lib/neuraiwave/"
$root install -m 644 "$app"/neuraiwave/ui/*.py "$lib/neuraiwave/ui/"
$root $py -I -m compileall -q "$lib"
$root ln -sfn "$lib/run.py" "$prefix/bin/neuraiwave"
$root install -m 644 README.md LICENSE docs/*.md "$share/doc/neuraiwave/"
printf 'NEURAIWAVE_UID=%s\n' "$(id -u)" > "$stage/capture.conf"
printf 'PREFIX=%s\n' "$prefix" > "$stage/install.conf"
put 644 "$stage/capture.conf" /etc/neuraiwave/capture.conf
put 644 "$stage/install.conf" /etc/neuraiwave/install.conf
put 644 "$stage/packaging/org.neuraiwave.Dashboard.desktop" "$share/applications/org.neuraiwave.Dashboard.desktop"
put 644 "$stage/packaging/org.neuraiwave.Dashboard.svg" "$share/icons/hicolor/scalable/apps/org.neuraiwave.Dashboard.svg"
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  $root gtk-update-icon-cache -qf "$share/icons/hicolor" 2>/dev/null || true
fi

wait_for() { # command...
  n=0
  until "$@" >/dev/null 2>&1; do
    n=$((n + 1)); [ $n -lt 15 ] || return 1; sleep 1
  done
}

# A socket file can outlive its program, so really connect
keyboard_service_answers() {
  $py -I -c 'import socket; socket.socket(socket.AF_UNIX).connect("/run/neuraiwave/capture.sock")'
}

if [ -n "$systemd" ]; then
  put 644 "$stage/packaging/neuraiwave-capture.service" /etc/systemd/system/neuraiwave-capture.service
  put 644 "$stage/packaging/neuraiwave-agent.service" /etc/systemd/user/neuraiwave-agent.service
  $root systemctl daemon-reload
  $root systemctl enable neuraiwave-capture.service
  $root systemctl restart neuraiwave-capture.service || true
  if ! wait_for keyboard_service_answers || ! systemctl is-active --quiet neuraiwave-capture; then
    $root journalctl -u neuraiwave-capture -n 15 --no-pager >&2 || true
    die "The keyboard service did not start. Its last messages are above."
  fi
  if systemctl --user daemon-reload 2>/dev/null; then
    systemctl --user enable neuraiwave-agent.service
    systemctl --user restart neuraiwave-agent.service || true
    if ! wait_for "$prefix/bin/neuraiwave" status; then
      journalctl --user -u neuraiwave-agent -n 15 --no-pager >&2 || true
      die "The background agent did not start. Its last messages are above."
    fi
  else
    $root systemctl --global enable neuraiwave-agent.service
    warn "You have no desktop session here, so the background agent starts the next time you log in."
  fi
else
  warn "No systemd here. NeurAiWave works, with fewer protections around the keyboard service. See docs/THREAT_MODEL.md."
  getent group input >/dev/null 2>&1 || grep -q '^input:' /etc/group || die "There is no 'input' group, so keyboards cannot be read safely."
  if ! id neuraiwave >/dev/null 2>&1; then
    if command -v useradd >/dev/null 2>&1; then $root useradd --system --no-create-home --shell /sbin/nologin neuraiwave
    else $root adduser -S -D -H -s /sbin/nologin neuraiwave; fi
  fi
  put 644 "$stage/packaging/neuraiwave-agent-autostart.desktop" /etc/xdg/autostart/neuraiwave-agent.desktop
  if command -v rc-service >/dev/null 2>&1; then
    put 755 "$stage/packaging/neuraiwave-capture.openrc" /etc/init.d/neuraiwave-capture
    $root rc-update add neuraiwave-capture default
    $root rc-service neuraiwave-capture restart || true
    if ! wait_for keyboard_service_answers; then
      $root tail -n 15 /var/log/neuraiwave-capture.log >&2 || true
      die "The keyboard service did not start. Its last messages are above."
    fi
  else
    warn "Have your init system run this as root at every start:
  env NEURAIWAVE_UID=$(id -u) $py -I $lib/run.py capture"
  fi
  # An update must not leave the old version running
  was_running=''
  if pkill -TERM -u "$(id -u)" -f "$lib/.*run.py agent"; then was_running=1; sleep 2; fi
  if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}$was_running" ]; then
    "$prefix/bin/neuraiwave" start || warn "The background agent did not start. Run: neuraiwave doctor"
  else
    warn "The background agent starts the next time you log in to your desktop."
  fi
fi

changed=''
$root rm -rf "$prefix/lib/neuraiwave.old"
say ""
say "Done. Nothing is recorded until you open NeurAiWave and agree."
say "Open it from your apps, or run: neuraiwave"
say "If something does not work, run: neuraiwave doctor"
