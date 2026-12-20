# Design decisions

## Goal

A free, source-available Linux app that watches *how* you type, keeps everything
encrypted on your own computer, and tells you when your typing has changed in a
way worth asking a doctor about.

It is a **change detector, not a diagnosis**. Why that matters: the best pooled
figures for Parkinson's and typing are 86% sensitivity and 83% specificity
([source](https://pmc.ncbi.nlm.nih.gov/articles/PMC9095860/)). If 1 in 100 people
in an age group has the disease, a tool that good is still wrong for about 95 of
every 100 people it flags. So the app compares you only with your own past, shows
its evidence, and points to a real check-up.

## Decisions

| Question | Decision | Why |
|---|---|---|
| Record what is typed? | **No.** Each key becomes a category (letter, space, backspace...), a hand, and timings. The key itself is dropped inside the capture service. | The health signal in the research is in the timing. Text would add passwords and private messages to the risk and little to the result. |
| Who reads the keyboard? | A small, separate system service, locked down by systemd. | The usual shortcut, adding you to the `input` group, would let *every* app you run log your keys. |
| Network | Every NeurAiWave process blocks itself in the kernel (seccomp) from opening a network connection, and keeps testing that the block holds. | "We don't connect" is a promise. A kernel block is checkable. |
| Encryption | AES-256-GCM on every record, timestamps included. The key is sealed by the TPM chip, with an optional passphrase on top. | AES-256 is the strongest widely reviewed choice. The sealed key does not open on another computer. |
| Who decides something is wrong? | Plain statistics against your own baseline. | Repeatable, testable, explainable. A language model is none of these when reading raw numbers. |
| What does the LLM do? | Explains the result in plain language and suggests questions for a doctor. It cannot raise, lower or trigger an alert. | A made-up sentence must never cause or cancel an emergency. |
| Which LLM? | **MedPsy-4B**, 4-bit (2.72 GB, Apache-2.0), run by llama.cpp. | See below. |
| Interface | Native GTK 4 app. | No web server and no open port. |

## Choosing the model

| Model | Licence | Fits 6 GB GPU | Verdict |
|---|---|---|---|
| **MedPsy-4B Q4_K_M** | Apache-2.0 | Yes | **Chosen.** Its authors report it beats MedGemma-1.5-4B by 19 points on seven medical benchmarks, and that this 4-bit version loses 0.8 points. |
| II-Medical-8B-1706 | Apache-2.0 | Tight | Good fallback, but larger and slower. |
| MedGemma 1.5 4B | Google's own terms | Yes | Rejected: the weights are not open source and the terms restrict clinical use. |

Measured on an RTX 2060 laptop: an explanation takes 25 to 36 seconds and the model uses
about 3.5 GB of graphics memory, only while it is writing. Steady results never use it.

The benchmark figures are the authors' own, and measure medical questions, not
reading typing data. The published 4-bit file is already calibrated, so
re-quantizing it for this project would gain at most about 0.8 points.

## How it fits together

```
 keyboard
    |  /dev/input (root only)
    v
 neuraiwave-capture     system service, throwaway user, no network
    |                   key -> category + hand + timing, then forgotten
    |  unix socket, only your user may connect
    v
 neuraiwave-agent       runs as you, no network
    |   90-second windows -> features -> baseline -> patterns / sudden change
    |   encrypted store (key sealed by TPM)
    |   starts llama.cpp only when an explanation is wanted
    |  unix socket
    v
 dashboard   +   emergency popup
```

## Analysis

1. **Windows.** About 90 seconds of typing becomes 11 measurements: hold time,
   gap between keys, rhythm, corrections, pauses, left/right difference, and so on.
   Raw keystrokes stay in memory and are never written to disk.
2. **Baseline.** Your first 14 typing days become your reference. It is frozen on
   purpose: a baseline that keeps moving would absorb a slow decline. Each
   keyboard has its own.
3. **Trends.** The last 14 days are compared with that reference, then matched
   with patterns described in research. The score means "how closely this
   resembles the pattern", never "chance of disease".
4. **Sudden change.** Three extreme windows in a row open the emergency check.

## Criticality and next steps

| Level | Trigger | What the user sees |
|---|---|---|
| Learning | Under 14 typing days | Progress, no conclusions |
| Steady | No lasting change | Nothing to do |
| Watch | Mild, lasting change | Common causes to rule out, look again in two weeks |
| See a doctor | Clear, lasting change | Book a routine visit and take the report |
| Urgent check | Sudden severe change | Full-screen stroke-sign check. Any sign: call emergency services now |

## Added beyond the request

Pause button (closes the keyboard device), "Check me now", doctor report, demo
mode, delete everything, "someone else is typing", passphrase lock, context notes
(new medicine, injury) that explain a change.

## Phases

1. **This version:** Linux, everything above.
2. **Validation:** replay public research datasets (neuroQWERTY on PhysioNet) and
   measure false alarms with consenting volunteers.
3. **Packages:** `.deb` and Flatpak-compatible split, signed releases, outside security audit.
4. **Windows and macOS** capture services. The analysis code carries over.

Marketing it as detecting disease would make it a regulated medical device in
most countries. Keep the wording as it is until phase 2 is done and reviewed.
