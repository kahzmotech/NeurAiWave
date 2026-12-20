# Architecture

For developers. Why things are this way is in [PLAN.md](PLAN.md), what the research supports in
[EVIDENCE.md](EVIDENCE.md), and what is and is not protected in [THREAT_MODEL.md](THREAT_MODEL.md).

## Processes

```mermaid
flowchart TD
    K["Keyboard<br>/dev/input"] --> C["capture<br>own system user, no network"]
    C -- "kind, hand, timing<br>unix socket" --> A["agent<br>runs as you, no network"]
    A <--> S[("records.db<br>AES-256-GCM")]
    A -- "only while explaining" --> L["llama-server<br>inherits the network lock"]
    D["dashboard"] -- "JSON, unix socket" --> A
    E["emergency check"] -- "JSON, unix socket" --> A
    A -- "starts on sudden change" --> E
```

| Process | Started by | Command |
|---|---|---|
| capture | systemd system service, or OpenRC | `neuraiwave capture` |
| agent | systemd user service, or desktop autostart | `neuraiwave agent` |
| dashboard, emergency check | You, or the agent | `neuraiwave`, `neuraiwave check` |
| desktop pet | The agent | `neuraiwave pet-window` |

Every one calls `netlock.engage()` before anything else and **refuses to run** if the lock does not hold.

## Files

| File | Job |
|---|---|
| `run.py` | Entry point. `python3 -I` ignores the current folder and user packages |
| `neuraiwave/__main__.py` | Commands |
| `netlock.py` | Seccomp filter: only `AF_UNIX` sockets, no `io_uring`, no foreign system calls |
| `capture.py` | Reads keyboards. `classify()` is the only code that sees a key |
| `features.py` | Keystrokes to 11 measurements per window of about 90 seconds |
| `analysis.py` | Baseline, trends, sudden change |
| `patterns.py` | Research patterns, weights, wording of results |
| `keys.py`, `store.py`, `backup.py` | Master key, encrypted records, backup file |
| `llm.py` | Runs llama.cpp, checks its answer, falls back to built-in text |
| `quicktest.py` | One-minute typing test |
| `strain.py`, `checkin.py`, `trial.py`, `research.py` | Typing wear, symptom rules, break experiment, study file |
| `agent.py` | Ties it together. Each `do_*` method is one request |
| `client.py`, `service.py`, `doctor.py`, `paths.py` | Talk to the agent, start it, find problems, folders |
| `report.py` | Report for the doctor |
| `sim.py` | Invented typists for the demo and the tests |
| `pet.py`, `ui/petart.py`, `ui/petwindow.py` | Desktop pet: what to show, the drawings, the window |
| `ui/` | GTK 4 windows. `ui/compat.py` covers older libadwaita |

## Capture protocol

Socket `/run/neuraiwave/capture.sock`, one JSON object per line, capture to agent only. The kernel
reports the caller's user ID, and any other user is cut off. So is a second connection: only one program can listen at a time. Keyboards are open **only while an agent is connected**.

```json
{"type":"kbd","id":"1a2b3c4d","name":"AT Translated Set 2 keyboard"}
{"k":"1a2b3c4d","p":81234.5,"h":92.1,"c":"a","s":"L","r":0,"x":0}
```

| Field | Meaning |
|---|---|
| `k` | Keyboard: hash of its ids and name |
| `p`, `h` | Pressed at, and held for, in milliseconds (monotonic clock) |
| `c` | `a` letter, `n` number, `s` space, `p` punctuation, `b` backspace or delete, `e` enter, `m` modifier, `v` navigation, `o` other |
| `s` | Hand for letters: `L` or `R`, otherwise `-` |
| `r` | 1 if it is the same key as before |
| `x` | 1 if part of a shortcut |

## Agent protocol

Socket `$XDG_RUNTIME_DIR/neuraiwave/agent.sock`, mode 0600, same user only. Send one JSON object per line:

```json
{"do":"settings","values":{"keep_days":365}}
```

The answer is `{"ok":true,...}` or `{"ok":false,"error":"text for the user"}`. From Python:

```python
from neuraiwave.client import ask
ask("status")["level"]
```

| Request | Arguments |
|---|---|
| `status`, `series`, `strain`, `trial`, `taps`, `typings` | |
| `activity` | `days` |
| `day` | `day`: `"2026-12-20"` |
| `consent` | `emergency`, `passphrase` (only needed if `status` says `need_passphrase`) |
| `unlock`, `lock` | `passphrase` |
| `passphrase` | `old`, `new` |
| `pause` | `on` |
| `settings` | `values`: any of `breaks`, `popups`, `auto_explain`, `emergency`, `contact`, `keep_days` |
| `expiring` | `keep_days`: how many records that would delete |
| `note`, `delete_note` | `text`; `id` |
| `tag` | `text` |
| `tap`, `typing` | Results of the two tests |
| `checkin` | Answers of the work strain check |
| `trial_start`, `trial_rate`, `trial_stop` | `hour`; `pain`, `tired` |
| `explain`, `checkup`, `new_baseline` | |
| `answer` | `id`, `answer`, `signs` |
| `backup`, `restore` | `path`, `passphrase` |
| `report`, `research` | none; `agree` |
| `pet`, `seen` | none. `pet` is asked up to twice a second and holds no results |
| `pet_set` | `values`: any of `on`, `size` (2 to 4), `x`, `y` |
| `delete_all` | `sure` |

`trial` never reveals which kind of day it is, or any result, while an experiment runs.

## Storage

`~/.local/share/neuraiwave/`, mode 0700.

**`key.json`** holds the random 32-byte master key, sealed:

| `seal` | Protection |
|---|---|
| `tpm2` | `systemd-creds --user`, using the TPM and the system's own key |
| `host` | `systemd-creds --user`, using the system's own key only |
| `none` | Not sealed. A passphrase is then required |

With a passphrase, the master key is first encrypted with AES-256-GCM under a scrypt key
(N=2¹⁷, r=8, p=1). For a single user, systemd **ignores** `--with-key`, so the app reads the
real type from the sealed data.

**`records.db`** is SQLite with one table, `records(id, blob)`. Each blob is a 12-byte nonce plus
AES-256-GCM over JSON. The record's id is authenticated too, so records cannot be swapped.

| Kind | Content |
|---|---|
| `window` | Time, keyboard, key count, measurements, duration |
| `sit` | Start and end of computer use |
| `alert`, `note`, `explanation`, `settings` | As named |
| `tap`, `typing`, `checkin` | Test results |
| `trial`, `trialday` | Break experiment |

A new kind also needs a check in `SHAPES` (`backup.py`) and an age in `AGES` (`agent.py`), so that backups and the time limit cover it.

**`pet.json`** is not encrypted, because it is needed while the records are locked. It holds only
whether the pet is shown, its size and its place.

## The desktop pet

Wayland lets no ordinary window stay on top, so the pet runs through X11 (Xwayland) where it can, over a local socket.
Without X11 it is a plain small window. It refuses keyboard focus, and an X11 input shape lets clicks through its empty parts.

To add a scene, write `_name(c, f)` and a line in `SCENES` in `petart.py`, then choose it in `pet.scene()`. Keep red flashes
below three a second, never show a result, and never suggest that the app calls for help. `tools/pet_gif.py` remakes the picture.

## Analysis in short

1. **Window** (`features.measure`): about 90 seconds with at least 60 typing keys. Games and held keys are rejected.
2. **Trend** (`analysis.trends`): the last 14 days against the first 14 typing days, per keyboard, using medians.
   The reference is frozen so that a slow decline is not absorbed.
3. **Patterns** (`analysis.match_patterns`): the score is a resemblance, never a probability.
4. **Sudden change** (`AcuteDetector`): three windows within 20 minutes, each with three or more measurements
   four or more robust deviations away.

Quick tests, the strain check and the AI **never** change the main result or an alert.

## Environment variables

| Variable | Use |
|---|---|
| `NEURAIWAVE_DEMO` | Invented data, unprotected key |
| `NEURAIWAVE_DATA`, `NEURAIWAVE_RUN`, `NEURAIWAVE_MODELS` | Other folders |
| `NEURAIWAVE_CAPTURE_SOCKET` | Other keyboard service socket |
| `NEURAIWAVE_LLAMA_SERVER` | Path of your own `llama-server` |
| `NEURAIWAVE_ALLOW_VIRTUAL` | Keyboard service: also read virtual keyboards |
| `NEURAIWAVE_UID`, `NEURAIWAVE_RUN_AS` | Keyboard service: user to serve, user to become |

## Porting

- **Another processor:** add its audit number and the `socket` and `io_uring_setup` call numbers to
  `ARCHES` in `netlock.py`. Not possible as is where sockets go through `socketcall`, such as 32-bit x86 and POWER.
- **Another distribution:** add its `ID` and package names to `install.sh`, and a line to `tests/test_portable.py`.
- **Another desktop's idle time:** extend `desktop_idle()` in `agent.py`. Return `None` when unsure.
