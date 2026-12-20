# Changelog

## 1.0.2 (20 December 2026)

- **Fixed:** the setting for how long data is kept now also deletes old notes, alerts, explanations and test results.
  Before, these stayed until you deleted them. The normal time is 2 years, and your baseline days are still always kept
- The app asks before a shorter time deletes anything
- New pages: [your privacy](https://github.com/kahzmotech/NeurAiWave/blob/main/docs/PRIVACY.md) in plain words, and [licence questions](https://github.com/kahzmotech/NeurAiWave/blob/main/docs/LICENSING.md)
- New guides: checking a download, hearing about new versions, and showing a report to your doctor
- The licence notice now also names the pet Nawi

## 1.0.1 (20 December 2026)

**New: Nawi, a small pixel pet on your desktop**
- It shows what NeurAiWave is doing: types when you type, then watches, has tea, and falls asleep
- It brings a letter when there is something to read, stretches with you at break time, and covers its eyes while paused
- After a sudden change it picks up an old telephone and shows your emergency number. **You** must make the call
- It never shows results, never takes the keyboard from you, and lets clicks through the empty space around it
- Drag it anywhere, right-click for a menu, and choose its size or turn it off under Settings

## 1.0.0 (20 December 2026)

First public version, under the PolyForm Noncommercial License 1.0.0.

**For everyone**
- Dashboard, trends, research patterns, doctor report, and emergency check for stroke signs
- Quick typing test, finger tap test, daily tags
- Strain page: work strain check, typing wear, 14-day break experiment, study file
- Optional local AI explanations, encrypted backup, passphrase lock
- Works on Debian, Ubuntu, Fedora, Arch, openSUSE and Alpine, with or without systemd
- `neuraiwave doctor` finds problems and says how to fix them

**Fixed since the 0.1 test version**
- Computers without a TPM chip were wrongly told that the chip protected their key
- An emergency check that nobody answered kept later sudden changes from opening a new one
- A full disk could silently end recording. The dashboard now says so, and recording goes on
- Damaged files are explained instead of stopping the app from starting
- Damaged records in a backup are left out, and a report can no longer contain active content
- Only one program at a time can read typing timings
- The agent could hang when it was stopped
- A stopped demo no longer leaves its agent running
