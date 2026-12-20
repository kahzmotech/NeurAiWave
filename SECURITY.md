# Security

NeurAiWave reads a keyboard and stores health-related data, so security reports matter.

## Report a problem

**Do not open a public issue.** Use **Security → Report a vulnerability** on the GitHub page.
Say what you found, how to repeat it, and which version and distribution you use. Never include real health data.

Especially important:

- any way to make a NeurAiWave process use the network
- typed text, or anything that reveals which letter was pressed, leaving `capture.py`
- another user reading timings or records
- data readable without the key or passphrase

Only the newest version gets fixes. This project is run by volunteers and has had **no independent security audit**.

What is protected, and what is not: [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md).
