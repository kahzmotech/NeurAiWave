# Troubleshooting

Start with this. It checks everything and says how to fix what it finds:

```bash
neuraiwave doctor
```

`ok` is fine, `warn` is something optional or worth knowing, `FAIL` needs fixing.

## While installing

| Message | What to do |
|---|---|
| *Run this as yourself, not as root* | Run `./install.sh` without `sudo` |
| *No such file or directory* | Open the terminal inside the NeurAiWave folder first |
| *Permission denied* | Run `sh install.sh`. Some unzip tools drop the permission to run |
| *sudo or doas is needed* | Your user must be allowed to administer the computer. On Debian: `su -c "apt install sudo && usermod -aG sudo YOURNAME"`, then log in again |
| *The packages could not be installed* | Read the lines above it. Often the internet, or another update is running. On Arch, run `sudo pacman -Syu` first |
| *GTK* or *libadwaita ... or newer is needed* | Your distribution is too old. See [the list](INSTALL.md#does-it-work-on-my-linux) |
| *GTK 4 for Python is missing*, though it is installed | The app needs `/usr/bin/python3`, not Python from conda, pyenv or Homebrew |
| *The keyboard service did not start* | Its last messages are shown. Look for *Network lock*: very old or unusual kernels lack seccomp |
| *The install failed, so the earlier version was put back* | Nothing is lost. Fix the problem shown and try again |

## While using it

**The pet is missing.**
Run `neuraiwave pet`. It appears only after the setup is finished, and stops trying after three crashes.

**The pet goes behind other windows, or starts in the middle of the screen.**
Your desktop runs without Xwayland, so programs may not place themselves. Install Xwayland (often the package
`xwayland` or `xorg-xwayland`) and log in again, or turn the pet off under Settings.

**The app says the background agent is not running.**
Press **Start it now**, or run `neuraiwave start`. If it happens after every login, see
[Window managers](INSTALL.md#window-managers-sway-i3-hyprland-and-others).

**Keystrokes stay at 0.**
1. Is recording paused, or the app locked? Look at the Status tile.
2. Run `neuraiwave doctor`. *You are the user at the screen* must be `ok`. Keys typed over
   remote desktop or ssh do not count.
3. Virtual keyboards do not count. That includes key remappers such as `keyd`, `kmonad`,
   `kanata` and `input-remapper`, which turn your real keyboard into a virtual one. See below.

**I use a key remapper.**
It takes over the real keyboard, so NeurAiWave sees nothing. You can allow virtual
keyboards, but then typing made by *programs* counts as yours too:

```bash
sudo systemctl edit neuraiwave-capture
```

Add these two lines, save, then run `sudo systemctl restart neuraiwave-capture`:

```ini
[Service]
Environment=NEURAIWAVE_ALLOW_VIRTUAL=1
```

**It still says "Learning".**
It needs 14 days with enough typing, then 7 more. Meanwhile, use the quick typing test or
the Strain page.

**It asks for a passphrase after every login.**
Either you set one, or your system cannot seal keys (it has systemd older than 256, or none).
In the second case the passphrase is your only protection and cannot be removed.

**"Your data could not be opened."**
The key belongs to this computer and system. It stops working after the TPM was cleared, the
system was reinstalled, or the folder was copied from another computer. Restore a backup from
the Privacy page after starting again. Without a backup or the passphrase, nobody can open the data.

**No break reminders or popups.**
Turn off Do Not Disturb. Check that `notify-send hello` shows something. Plain window managers
need a notification program, such as `mako` or `dunst`.

**Sitting times look too short.**
Only GNOME tells the app about mouse use. Elsewhere only typing counts, so reading or using the
mouse for 5 minutes looks like a break.

**The AI does not answer.**
`neuraiwave status` shows the reason. `no-runtime` means llama.cpp is missing, `no-model` means
`./get-model.sh` has not finished. It needs about 4 GB of free memory, and without a graphics card it can
take several minutes.

## Reading the logs

They never contain what you type.

| Part | With systemd | Alpine and other OpenRC systems |
|---|---|---|
| Keyboard service | `sudo journalctl -u neuraiwave-capture -n 50` | `doas tail -n 50 /var/log/neuraiwave-capture.log` |
| Background agent | `journalctl --user -u neuraiwave-agent -n 50` | stop it, then run `neuraiwave agent` |

## Reporting a problem

Open an issue with the output of `neuraiwave doctor`, your distribution, and what you did.
**Do not attach** your data folder, a backup, a report or a study file: these are about your health.
