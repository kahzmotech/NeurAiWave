# Security

NeurAiWave reads a keyboard and stores health-related data, so security reports matter.

## Report a problem

**Do not open a public issue.** Use **Security → Report a vulnerability** on the GitHub page.
Say what you found, how to repeat it, and which version and distribution you use. Never include real health data.
Use the demo (`./run.py demo`) or a test folder instead.

What happens then: we read it, ask back if needed, fix it, publish a new version, and credit you if you like. This is
a free-time project, so we cannot promise a date. Please give us time to fix it before you write about it.

Especially important:

- any way to make a NeurAiWave process use the network
- typed text, or anything that reveals which letter was pressed, leaving `capture.py`
- another user reading timings or records
- data readable without the key or passphrase

| Version | Gets security fixes |
|---|---|
| The [newest one](https://github.com/kahzmotech/NeurAiWave/releases/latest) | Yes |
| Older ones | No, please update |

This project is run by volunteers and has had **no independent security audit**.

What is protected, and what is not: [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md).
