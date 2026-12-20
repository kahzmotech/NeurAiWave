# Your privacy

In short: **everything stays on your computer.** There is no account, no cloud, no advertising and no usage
tracking. The people who make NeurAiWave receive nothing from the app, because it cannot send anything.

This page is for everyone. The technical version, with the limits, is the [security model](THREAT_MODEL.md).

## What it keeps

| Kept, encrypted | Why |
|---|---|
| Typing summaries, one per stretch of about 90 seconds: 11 measurements, key count, time, which keyboard | To learn your usual and see changes |
| When you started and stopped using the computer | For the Strain page |
| Your notes, tags, test results and answers | Because you entered them |
| Alerts, and what you answered | For you and your doctor |
| Emergency number, and a person to call | To show them when needed |

Not encrypted, because it is needed while the app is locked: whether the pet is shown, its size and its place.

## What it never keeps

- **What you type.** Letters, passwords and messages are forgotten at once. Only the kind of key, the hand and the timing go on
- **Single keystrokes.** They stay in memory until a stretch is summed up, and are never written to disk
- **Which programs, websites or files you use,** your screen, camera, microphone or place

## Who can see it

| Who | Can they? |
|---|---|
| The makers of NeurAiWave | No. Nothing is sent |
| Someone who steals the computer | Not without your login or passphrase, in most cases. [The limits](THREAT_MODEL.md#not-protected) |
| Another user of the computer | No, unless they are its administrator |
| An administrator, such as your employer on a work computer | **Possibly.** Use it on your own computer, or set a passphrase and lock it |
| People who see your screen | They can see the pet. It never shows results |
| Your doctor, or a study | Only if you save a file and hand it over yourself |

## When the internet is used

Never by the app. Only by steps you start yourself in a terminal:

| You run | It contacts |
|---|---|
| `./install.sh` | Your distribution's normal package servers, if something is missing |
| `./get-model.sh` | Hugging Face, to download the AI model. They see your internet address, as with any download |

After that, the AI also runs without internet.

## You decide

- **Agree first.** No keyboard is opened before you agree
- **Pause** at any time. The keyboard is then closed
- **Set a passphrase** under Privacy. If you forget it, nobody can open your data, not even the makers
- **Choose how long** records are kept: 60 days to 10 years, normally 2 years. Older ones are deleted by themselves, also notes, alerts
  and test results. Only your settings and the days that taught it your usual stay. Up to version 1.0.1, notes, alerts and test results were not deleted by age
- **Take it with you** as an encrypted backup
- **Delete everything** under Privacy. This cannot be undone. Backups, reports and study files you saved elsewhere stay, so delete those yourself

## Files you share

| File | Encrypted? | Contains |
|---|---|---|
| Backup | Yes, with a passphrase you choose | Everything |
| Report for your doctor | **No** | Results, dates, your notes, test results |
| Study file | **No** | Numbers and answers. No names, notes or dates, but someone might still recognise you |

Never attach any of these to a GitHub issue. Issues are public.

## Children and other people

NeurAiWave is meant for adults who choose it for themselves. Study files are refused for anyone who answers "Under 18".
**Do not install it to watch somebody else.** Typing rhythm is health-related information about a person.

## This GitHub page

Our page on GitHub is a website, so it is different from the app. GitHub has its own privacy rules. The small number labels at
the top of the README come from shields.io and hits.sh. On GitHub, pictures reach you through GitHub's own servers, so those
services do not see your address. Elsewhere, such as in another program that shows the README, they might.
The page view number counts openings, not people, and includes our own.

## When this changes

Changes to this page are listed in its [history](https://github.com/kahzmotech/NeurAiWave/commits/main/docs/PRIVACY.md). A change in
what the app keeps is also listed in the [changelog](../CHANGELOG.md).
Found a privacy problem? [Report it privately](../SECURITY.md).
