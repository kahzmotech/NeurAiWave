# Changelog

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
- The agent could hang when it was stopped
- A stopped demo no longer leaves its agent running
