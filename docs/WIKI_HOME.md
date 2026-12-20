# Home

<img src="https://raw.githubusercontent.com/kahzmotech/NeurAiWave/main/branding/neuraiwave-logo.svg" width="110" alt="NeurAiWave logo">

**NeurAiWave is a private, offline Linux app that learns how you type and tells you when that changes.**
Some neurological conditions change typing early. The app looks for such changes, explains them in plain words,
and suggests when to see a doctor.

> [!IMPORTANT]
> **It is not a medical device and does not diagnose.** It can miss real problems and flag harmless changes.
> It has been tested on simulated typing only, not on patients. If you feel unwell, get medical help,
> whatever the app shows.

![The overview page, with an invented person](images/overview.png)

## Start here

1. Download the [latest version](https://github.com/kahzmotech/NeurAiWave/releases/latest) and unpack it
2. Open a terminal in its folder. To look around first, run `./run.py demo`. It installs nothing
3. Run `./install.sh`, then open NeurAiWave from your apps
4. Type as usual. It needs about two weeks to learn what is normal for you

Not sure whether your Linux is supported? See [the list](INSTALL.md#does-it-work-on-my-linux).

## I want to...

| | |
|---|---|
| Install, update or remove it | [Install](INSTALL.md) |
| Understand the pages and results | [User guide](USER_GUIDE.md) |
| Know what the little pet is doing | [Nawi](USER_GUIDE.md#nawi-the-desktop-pet) |
| Get a quick answer | [Questions](USER_GUIDE.md#everyday-questions) |
| Fix a problem | [Troubleshooting](TROUBLESHOOTING.md) |
| Know what happens to my data | [Your privacy](PRIVACY.md) |
| Know what it can and cannot protect, in detail | [Privacy and security](THREAT_MODEL.md) |
| Know whether I may use it at work, or change it | [Licence questions](LICENSING.md) |
| See the science behind it | [Evidence](EVIDENCE.md) |
| Use it in a study | [Research](RESEARCH.md) |
| Understand or change the code | [Architecture](ARCHITECTURE.md) and [Contributing](../CONTRIBUTING.md) |

## Four promises

- **No internet.** The Linux kernel refuses the app any network connection
- **No words.** It measures timing, and never stores or passes on which letters you typed
- **Encrypted.** Your records are tied to your computer, or protected by your passphrase
- **Your choice.** No keyboard is opened before you agree, or while you pause it

## Licence

NeurAiWave is made by Minhajul Hossain. It is free for noncommercial use under the
[PolyForm Noncommercial License 1.0.0](../LICENSE). Changed versions need their own name, logo and pet, and must keep the credit.
See [licence questions](LICENSING.md).
