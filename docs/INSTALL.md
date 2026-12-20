# Installing NeurAiWave

## Before you start

| You need | Why | Check it |
|---|---|---|
| A 64-bit Linux computer (x86-64, ARM64 or RISC-V) | The network lock is written for these | `uname -m` |
| Python 3.12 or newer, at `/usr/bin/python3` | The app is written in it | `/usr/bin/python3 --version` |
| GTK 4.14 and libadwaita 1.5 or newer | The window | `./run.py doctor` |
| `sudo` or `doas` | To install the keyboard service | |
| About 1 MB, or 3 GB with the AI model | | |

The installer checks all of this before it changes anything.

## Does it work on my Linux?

| System | Status | Encryption key |
|---|---|---|
| Ubuntu 26.04 | **In daily use** | Sealed to the computer |
| Debian 13 | **Tested** | Sealed to the computer |
| Fedora 45, with SELinux on | **Tested** | Sealed to the computer |
| Arch Linux | **Tested** | Sealed to the computer |
| openSUSE Tumbleweed | **Tested** | Sealed to the computer |
| Ubuntu 24.04 | **Tested** | Passphrase needed |
| Alpine 3.25 (OpenRC, `doas`, no systemd) | **Tested** | Passphrase needed |
| Linux Mint 22, Zorin, Pop!\_OS, elementary and others based on the above | Should work, not tested | As the system they are based on |
| Manjaro, EndeavourOS, CachyOS | Should work, not tested | Sealed to the computer |
| Fedora Silverblue, Kinoite, Bazzite | May work, not tested. Goes to `/usr/local` | Sealed to the computer |
| Void and other systems without systemd or OpenRC | Partly: you [start one service yourself](#other-init-systems) | Passphrase needed |
| Gentoo and other systems the installer does not know | Install the [packages](#packages-by-hand) yourself first | Depends on systemd |
| Debian 12, Ubuntu 22.04, RHEL 9 and older | **No**, their libadwaita or Python is too old | |
| NixOS, Guix | **Only the demo** | |
| Windows, macOS, ChromeOS, Android | **No** | |

*Tested* means: installed on a fresh virtual machine, agreed to the terms, pressed 40 keys
on an emulated keyboard and checked the count, ran the automatic tests, opened the
window, updated, broke an update on purpose, and uninstalled (20 December 2026). ARM64 and
RISC-V use the same code but have not been tested.

*Sealed to the computer* needs systemd 256 or newer. It uses the TPM security chip if there is one.

## Install

1. Download `NeurAiWave-….tar.gz` from the [newest version](https://github.com/kahzmotech/NeurAiWave/releases/latest) and unpack it.
   `git clone https://github.com/kahzmotech/NeurAiWave.git` works too, and gives you the latest work.
2. Open a terminal **in that folder**.
3. Run:

   ```bash
   ./install.sh
   ```

4. Open **NeurAiWave** from your apps and follow the welcome page.

Want to look first? `./install.sh --dry-run` shows what would happen. `./run.py demo`
opens the app with an invented person, without installing anything.

| Option | What it does |
|---|---|
| `--with-ai` | Also installs llama.cpp for the AI |
| `--yes` | Does not ask before installing packages |
| `--no-deps` | Never installs packages, only checks |
| `--dry-run` | Changes nothing |

### Check the download

This is optional. It shows that the file is complete and really comes from this project.
Download `SHA256SUMS` into the same folder, and run there:

```bash
sha256sum -c SHA256SUMS
```

It must say `OK`. With a recent [GitHub command line tool](https://cli.github.com) you can also check GitHub's signature, which
proves that GitHub built the file from this code:

```bash
gh attestation verify NeurAiWave-*.tar.gz --repo kahzmotech/NeurAiWave
```

## Add the AI (optional)

Without it you get built-in explanations, and everything else works the same.

```bash
./install.sh --with-ai
```

```bash
./get-model.sh
```

The second command downloads 2.72 GB and checks it. If it breaks off, run it again and it continues.

The installer can get llama.cpp on Ubuntu 26.04, Fedora, Arch and openSUSE. Debian 13, Ubuntu 24.04 and
Alpine 3.25 do not have it. There, get `llama-server` from [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) and put it
in `/usr/local/bin` or `~/.local/bin`. It must be recent enough to listen on a unix socket.

## Update

Get the new files and run `./install.sh` again. Your data stays. If the new version does
not start, the installer puts the old one back.

What changed is in the [changelog](../CHANGELOG.md). `neuraiwave version` shows what you have.

### Hear about new versions

The app has no internet, so it **cannot tell you** about updates. On the [GitHub page](https://github.com/kahzmotech/NeurAiWave), press
**Watch → Custom → Releases**, and GitHub sends you a message. Without an account, look there now and then. Only the newest
version gets security fixes.

## Remove

```bash
./uninstall.sh
```

This keeps your encrypted data. To delete that too, which **cannot be undone**:

```bash
./uninstall.sh --delete-data
```

Packages from your distribution stay installed, because other programs may use them.

## What gets installed

| Place | What |
|---|---|
| `/usr/lib/neuraiwave`, `/usr/bin/neuraiwave` | The program |
| `/etc/neuraiwave` | Which user is served, and where the program is |
| `/etc/systemd/system/neuraiwave-capture.service` | Keyboard service, a separate locked-down user |
| `/etc/systemd/user/neuraiwave-agent.service` | Background agent, runs as you |
| `/etc/init.d/neuraiwave-capture`, `/etc/xdg/autostart/neuraiwave-agent.desktop` | The same two, without systemd |
| `/usr/share/applications`, `icons`, `doc/neuraiwave` | Menu entry, icon, documents |
| `~/.local/share/neuraiwave` | Your encrypted data |
| `~/.local/share/neuraiwave-models` | The AI model |

On systems with a read-only `/usr`, `/usr/local` is used instead.

NeurAiWave serves **one person per computer**: whoever ran the installer last.

## Packages by hand

| Family | Command |
|---|---|
| Debian, Ubuntu, Mint | `sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 python3-cryptography libnotify-bin` |
| Fedora | `sudo dnf install python3 python3-gobject gtk4 libadwaita python3-cryptography libnotify` |
| Arch | `sudo pacman -S python python-gobject gtk4 libadwaita python-cryptography libnotify` |
| openSUSE | `sudo zypper install python3 python3-gobject python3-gobject-Gdk typelib-1_0-Gtk-4_0 typelib-1_0-Adw-1 python3-cryptography libnotify-tools` |
| Alpine | `doas apk add python3 py3-gobject3 py3-cryptography gtk4.0 libadwaita adwaita-icon-theme libnotify` |
| Void (not tested) | `sudo xbps-install -S python3 python3-gobject gtk4 libadwaita python3-cryptography libnotify` |
| Others | Python 3.12+, PyGObject, GTK 4, libadwaita with introspection, Python `cryptography`, `notify-send` |

Do not use `pip` for these. The app uses the system's Python on purpose.

## Window managers (sway, i3, Hyprland and others)

Some do not start background services when you log in. Add this to their startup file:

```
neuraiwave start
```

For sway and i3 the line is `exec neuraiwave start`, for Hyprland `exec-once = neuraiwave start`.

## Other init systems

Without systemd or OpenRC, have your init system run this **as root** at every start,
with your own user number from `id -u`:

```
env NEURAIWAVE_UID=1000 /usr/bin/python3 -I /usr/lib/neuraiwave/run.py capture
```

It gives up root at once and continues as the user `neuraiwave`, which may only read
keyboards. `elogind` must be running, because keys only count for the person at the screen.

## Something went wrong?

Run `neuraiwave doctor`. It names the problem and the fix. Then see [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
