<p align="center"><img src="docs/images/banner.png" alt="NeurAiWave. Your typing has a rhythm. Notice when it changes. Private, offline, for Linux. Not a medical device."></p>

<p align="center">
<a href="https://github.com/kahzmotech/NeurAiWave/releases/latest"><img src="https://img.shields.io/github/v/release/kahzmotech/NeurAiWave?label=version&color=0f8b8d" alt="Newest version"></a>
<a href="https://github.com/kahzmotech/NeurAiWave/actions/workflows/tests.yml"><img src="https://github.com/kahzmotech/NeurAiWave/actions/workflows/tests.yml/badge.svg?branch=main" alt="Automatic tests"></a>
<a href="docs/PRIVACY.md"><img src="https://img.shields.io/badge/network-blocked-0f8b8d" alt="Network: blocked"></a>
<a href="docs/LICENSING.md"><img src="https://img.shields.io/badge/licence-free%2C%20noncommercial-0f8b8d" alt="Licence: free, noncommercial"></a>
<br>
<a href="https://github.com/kahzmotech/NeurAiWave"><img src="https://img.shields.io/github/stars/kahzmotech/NeurAiWave?label=stars&style=flat&color=ffd166" alt="Stars"></a>
<a href="https://github.com/kahzmotech/NeurAiWave/forks"><img src="https://img.shields.io/github/forks/kahzmotech/NeurAiWave?label=forks&style=flat&color=ffd166" alt="Forks"></a>
<a href="https://github.com/kahzmotech/NeurAiWave/releases"><img src="https://img.shields.io/github/downloads/kahzmotech/NeurAiWave/total?label=downloads&color=ffd166" alt="Downloads"></a>
<a href="docs/PRIVACY.md#this-github-page"><img src="https://hits.sh/github.com/kahzmotech/NeurAiWave.svg?label=page%20views&color=ffd166" alt="Page views"></a>
</p>

<p align="center">
<a href="#try-it-in-one-minute"><b>Try it</b></a> ·
<a href="docs/INSTALL.md">Install</a> ·
<a href="docs/USER_GUIDE.md">User guide</a> ·
<a href="docs/PRIVACY.md">Privacy</a> ·
<a href="https://github.com/kahzmotech/NeurAiWave/wiki">Wiki</a> ·
<a href="CONTRIBUTING.md">Contribute</a>
</p>

You type thousands of keys a day, and the rhythm is your own. Research links changes in that rhythm to
some neurological conditions. Ordinary things change it too, such as poor sleep, a new keyboard or a sore wrist.

**NeurAiWave learns your rhythm, tells you in plain words when it changes, and suggests when to see a doctor.**
All of it happens on your computer. It never records what you type, and the Linux kernel keeps it off the internet.

> [!IMPORTANT]
> **It is not a medical device and does not diagnose.** It can miss real problems and flag
> harmless changes. It has been tested on simulated typing only, not on patients. If you feel
> unwell, get medical help, whatever the app shows.

## Meet Nawi

![Nawi the pixel pet typing, watching, having tea, sleeping, bringing a letter, and using an old telephone](docs/images/nawi.gif)

Nawi lives in a corner of your screen and shows what the app is doing, so no window has to stay open. It types when you
type, has tea when you stop, and falls asleep when you are away. After a sudden change it shows your emergency number.
It cannot call for you, and it never shows your results. [More about Nawi](docs/USER_GUIDE.md#nawi-the-desktop-pet)

## Try it in one minute

Nothing is installed, and your keyboard is not touched. You see an invented person.

```bash
git clone https://github.com/kahzmotech/NeurAiWave.git
```

```bash
cd NeurAiWave && ./run.py demo
```

Something missing? `./run.py doctor` says what.

## What it does

| | |
|---|---|
| **Lasting changes** | Follows 11 typing measurements and compares them only with your own past |
| **Sudden changes** | Opens a short check for stroke signs, with your emergency number at hand |
| **Work strain** | A two-minute check of hands, eyes, neck, back and sleep, for anyone who sits for long |
| **Do breaks help you?** | A 14-day experiment with a coin toss and an honest answer |
| **Quick tests** | Typing and finger tapping, if you do not want to wait two weeks |
| **For your doctor** | A short report you can print or send yourself |
| **Local AI (optional)** | Explains results in plain words, on your computer. It never decides anything |

<details>
<summary><b>See the pages</b> (all with an invented person)</summary>

![The overview page](docs/images/overview.png)
![The trends page](docs/images/trends.png)
![The health page](docs/images/health.png)
![The strain page](docs/images/strain.png)
![The privacy page](docs/images/privacy.png)

</details>

## How it works

```mermaid
flowchart LR
    A["You type"] --> B["Only timing is kept.<br>The letter is forgotten"]
    B --> C["14 typing days<br>teach it your usual"]
    C --> D["New days are compared<br>with your usual"]
    D --> E["Plain words:<br>steady, watch,<br>or see a doctor"]
```

## Install

Download the [newest version](https://github.com/kahzmotech/NeurAiWave/releases/latest), or use the folder from above. Then run:

```bash
./install.sh
```

It finds your distribution, installs what is missing, and puts the old version back if an update fails.
With the AI, use `./install.sh --with-ai` and then `./get-model.sh` (2.72 GB).

| Tested | Not supported |
|---|---|
| Ubuntu 24.04 and 26.04, Debian 13, Fedora 45, Arch, openSUSE Tumbleweed, Alpine 3.25 | NixOS (demo only), Debian 12, Ubuntu 22.04, RHEL 9 and older, 32-bit computers |

Others, such as Linux Mint 22 and Manjaro, should work. See the [full list](docs/INSTALL.md#does-it-work-on-my-linux).
The app cannot look for updates, because it has no internet. [How to hear about new versions](docs/INSTALL.md#hear-about-new-versions)

## Do not trust us, check

| Claim | Check it yourself |
|---|---|
| It cannot use the internet | The kernel refuses it. Run `neuraiwave status`, or read [netlock.py](neuraiwave/netlock.py), about 100 lines |
| It never records what you type | `classify()` in [capture.py](neuraiwave/capture.py) is the only code that sees a key |
| Your data is encrypted | AES-256-GCM, with a key tied to your computer or protected by your passphrase |
| It records nothing without your consent | No keyboard is opened before you agree, or while paused |
| The download is this code | Each release has a checksum and a build proof signed by GitHub. [How to check](docs/INSTALL.md#check-the-download) |

It cannot protect you from everything. Read [your privacy](docs/PRIVACY.md) in plain words, or the
[security model](docs/THREAT_MODEL.md) with its limits. There has been no independent security audit yet.

## Help wanted

You do not need to write code. These would help most:

- **Try it on your Linux**, above all KDE Plasma, sway, Hyprland or an ARM computer, and [send a report](https://github.com/kahzmotech/NeurAiWave/issues/new?template=distribution.yml)
- **Clinicians and researchers:** review the [evidence](docs/EVIDENCE.md), the health texts and the [study plan](docs/RESEARCH.md)
- **Security people:** try to break the [security model](docs/THREAT_MODEL.md), and [report it privately](SECURITY.md)
- **Anyone:** tell us which sentence you did not understand

Start with the [contributing guide](CONTRIBUTING.md). If you like the idea, a star helps others find it.

## Documentation

| For everyone | For developers and researchers |
|---|---|
| [Install, update, remove](docs/INSTALL.md) | [Architecture and protocols](docs/ARCHITECTURE.md) |
| [User guide](docs/USER_GUIDE.md) | [Contributing](CONTRIBUTING.md) |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | [Security model](docs/THREAT_MODEL.md), [reporting a security problem](SECURITY.md) |
| [Your privacy](docs/PRIVACY.md) | [Evidence](docs/EVIDENCE.md), [study plan](docs/RESEARCH.md) |
| [Licence questions](docs/LICENSING.md), [changelog](CHANGELOG.md) | [Design decisions](docs/PLAN.md), [name, logo and credit](docs/NAME_AND_LOGO.md) |

## Licence

**NeurAiWave, Copyright © 2026 Minhajul Hossain.** Free for noncommercial use under the
[PolyForm Noncommercial License 1.0.0](LICENSE).

| You may | You may not |
|---|---|
| Use it for yourself, for free | Sell it, or make a paid app from it |
| Use it for research, teaching, or in a charity, public health body or government | Use it or a changed version for any other commercial purpose |
| Read, change and share it, if the licence and the "Required Notice" lines stay with it | Remove the author from it, or present it as your own work |

**Changed versions need their own name, logo and pet**, and must keep the credit to NeurAiWave and Minhajul Hossain.
[Common questions about the licence](docs/LICENSING.md)

This table is only a summary. The [licence text](LICENSE) is what counts. The code is public to read, but because of
the commercial limit this is *source-available*, not "open source" in the strict sense.

Using it in research? Press **Cite this repository** on the GitHub page.
