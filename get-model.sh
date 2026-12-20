#!/bin/sh
# Downloads the medical model (2.72 GB, Apache-2.0). This is the only step that
# uses the internet, and it is separate from the app, which cannot.
set -eu

file=medpsy-4b-q4_k_m-imat.gguf
commit=1122b5d8dc5b3ad3e04166937907808ede83a183
sha=2ecbf622a2856f631001f20f593669aa03acba39977f521bef80cd8600864980
url=https://huggingface.co/qvac/MedPsy-4B-GGUF/resolve/$commit/$file
need_mb=2800

die() { printf '\nError: %s\n' "$*" >&2; exit 1; }
case ${1:-} in
  '') ;;
  --help|-h) echo "Usage: ./get-model.sh"; echo; echo "Downloads the 2.72 GB AI model and checks it. Run it again to continue a broken download."; exit 0 ;;
  *) echo "Unknown option: $1. Usage: ./get-model.sh" >&2; exit 2 ;;
esac
[ "$(id -u)" -ne 0 ] || die "Run this as yourself, not as root."

dir=${NEURAIWAVE_MODELS:-${XDG_DATA_HOME:-${HOME:?}/.local/share}/neuraiwave-models}
mkdir -p "$dir" || die "Cannot write to $dir"
check() { echo "Checking the file..."; [ "$(sha256sum "$1" | cut -d' ' -f1)" = "$sha" ]; }
if [ -f "$dir/$file" ]; then
  if check "$dir/$file"; then echo "The model is already here."; exit 0; fi
  echo "The model here is damaged. Downloading it again."
  rm -f "${dir:?}/${file:?}"
fi

part=$dir/$file.part
have=0
[ ! -f "$part" ] || have=$(($(wc -c < "$part") / 1000000))
free=$(df -Pm "$dir" | awk 'NR==2 {print $4}')
[ "$((free + have))" -ge "$need_mb" ] || die "Not enough space in $dir: $free MB free, $need_mb MB needed."

if [ "$have" -lt 2716 ] || ! check "$part"; then
  echo "Downloading $file (2.72 GB) from huggingface.co/qvac/MedPsy-4B-GGUF"
  if command -v curl >/dev/null 2>&1; then
    curl --fail --location --retry 5 --continue-at - --output "$part" "$url" || failed=1
  elif command -v wget >/dev/null 2>&1; then
    wget -c -O "$part" "$url" || failed=1
  else
    die "curl or wget is needed. Install one of them, then run this again."
  fi
  [ -z "${failed:-}" ] || die "The download stopped. Run this again to continue where it left off."
  if ! check "$part"; then
    rm -f "${part:?}"
    die "The download did not match its checksum, so it was deleted. Please run this again."
  fi
fi
mv "$part" "$dir/$file"
echo "Done. The checksum matches. The app finds the model by itself."
if ! command -v llama-server >/dev/null 2>&1; then
  echo "llama.cpp is still missing. Run: ./install.sh --with-ai"
fi
