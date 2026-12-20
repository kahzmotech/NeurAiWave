<p align="center"><img src="branding/neuraiwave-logo.svg" width="120" alt="NeurAiWave logo: a keyboard key with a brain wave shaped like an N"></p>

<h1 align="center">NeurAiWave</h1>

<p align="center">A private, offline Linux app that learns how you type and tells you when that changes.</p>

<p align="center">
<a href="docs/INSTALL.md">Install</a> ·
<a href="docs/USER_GUIDE.md">User guide</a> ·
<a href="docs/TROUBLESHOOTING.md">Troubleshooting</a> ·
<a href="docs/ARCHITECTURE.md">For developers</a> ·
<a href="CONTRIBUTING.md">Contribute</a> ·
<a href="https://github.com/kahzmotech/NeurAiWave/wiki">Wiki</a>
</p>

![The overview page, with an invented person](docs/images/overview.png)

Some neurological conditions change typing early. NeurAiWave looks for such changes, explains
them in plain words, and suggests when to see a doctor.

> [!IMPORTANT]
> **It is not a medical device and does not diagnose.** It can miss real problems and flag
> harmless changes. It has been tested on simulated typing only, not on patients. If you feel
> unwell, get medical help, whatever the app shows.

## What it does

- **Watches for lasting changes** in 11 typing measurements, compared only with your own past
- **Checks for stroke signs** when typing changes suddenly, with your emergency number at hand
- **Work strain check** for developers, writers, gamers and others who sit for long: hands, eyes, neck, back, sleep
- **Break experiment:** 14 days that show whether break reminders help *you*
- **Quick tests** for typing and finger tapping, if you do not want to wait two weeks
- **Explanations by a local medical AI** (optional), and a report for your doctor

## Meet Nawi

![Nawi the pixel pet typing, watching, having tea, sleeping, bringing a letter, and using an old telephone](docs/images/nawi.gif)

Nawi is a small pixel pet that sits on your desktop and shows what NeurAiWave is doing, so you do not need to keep
a window open. It types when you type and sleeps when you are away. If your typing changes suddenly, it shows your
emergency number. It cannot call for you, and it never shows your results. [More about Nawi](docs/USER_GUIDE.md#nawi-the-desktop-pet)

## Try it in one minute

Download or clone this repository, open a terminal in its folder, and run:

```bash
./run.py demo
```

This shows an invented person. It installs nothing and does not touch your keyboard.

## Install

```bash
./install.sh
```

It finds your distribution, installs what is missing, and puts the old version back if an update fails.
With the AI, use `./install.sh --with-ai` and then `./get-model.sh` (2.72 GB).

| Tested | Not supported |
|---|---|
| Ubuntu 24.04 and 26.04, Debian 13, Fedora 45, Arch, openSUSE Tumbleweed, Alpine 3.25 | NixOS (demo only), Debian 12, Ubuntu 22.04, RHEL 9 and older, 32-bit computers |

Others, such as Linux Mint 22 and Manjaro, should work. See the [full list](docs/INSTALL.md#does-it-work-on-my-linux).
If something is wrong, `neuraiwave doctor` says what and how to fix it.

## Why you can trust it

| Claim | Check it yourself |
|---|---|
| It cannot use the internet | The kernel refuses it. Run `neuraiwave status`, or read [netlock.py](neuraiwave/netlock.py), about 100 lines |
| It never records what you type | `classify()` in [capture.py](neuraiwave/capture.py) is the only code that sees a key |
| Your data is encrypted | AES-256-GCM, with a key tied to your computer or protected by your passphrase |
| It records nothing without your consent | No keyboard is opened before you agree, or while paused |

It cannot protect you from everything. The limits are in the [threat model](docs/THREAT_MODEL.md).

## Documentation

| For everyone | For developers and researchers |
|---|---|
| [Install, update, remove](docs/INSTALL.md) | [Architecture and protocols](docs/ARCHITECTURE.md) |
| [User guide](docs/USER_GUIDE.md) | [Contributing](CONTRIBUTING.md) |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | [Security model](docs/THREAT_MODEL.md), [reporting a security problem](SECURITY.md) |
| [Changelog](CHANGELOG.md) | [Evidence](docs/EVIDENCE.md), [study plan](docs/RESEARCH.md), [design decisions](docs/PLAN.md) |

## Licence

**NeurAiWave, Copyright © 2026 Minhajul Hossain.** Free for noncommercial use under the
[PolyForm Noncommercial License 1.0.0](LICENSE).

| You may | You may not |
|---|---|
| Use it for yourself, for free | Sell it, or make a paid app from it |
| Use it for research, teaching, or in a charity, public health body or government | Use it or a changed version for any other commercial purpose |
| Read, change and share it, if the licence and the "Required Notice" lines stay with it | Remove the author from it, or present it as your own work |

**Changed versions need their own name and logo**, and must keep the credit to NeurAiWave and Minhajul Hossain.
See [name, logo and credit](docs/NAME_AND_LOGO.md).

This table is only a summary. The [licence text](LICENSE) is what counts. For commercial use, ask the author
for permission first.

The code is public to read, but because of the commercial limit this is *source-available*, not "open source"
in the strict sense. The optional MedPsy-4B model is separate, by other authors, under Apache-2.0.
