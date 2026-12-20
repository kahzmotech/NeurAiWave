#!/usr/bin/env python3
"""Run before every merge: no health data or secrets, no broken links, licence and versions in order."""
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAMES = re.compile(r"(^|/)(key\.json(\.new)?|records\.db.*|participant.*\.csv|(checkins|sittings|quicktests|trialdays)\.csv"
                   r"|neuraiwave-(study|report)-.*|.*\.(backup|gguf|pem|p12|kdbx)|id_(rsa|ed25519)|\.env)$")
CONTENT = {
    "a NeurAiWave backup": re.compile(rb"^NEURAIWAVE-BACKUP-1\n"),
    "a doctor report": re.compile(rb"^<!DOCTYPE html>.{0,400}<title>NeurAiWave report</title>", re.S),
    "a database": re.compile(rb"^SQLite format 3\0"),
    "a sealed key": re.compile(rb'^\{"v": 1, "seal": "'),
    "a zip archive": re.compile(rb"^PK\x03\x04"),
    "a private key": re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----\s+[A-Za-z0-9+/=]{20}"),
    "an access token": re.compile(rb"\b(gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{60,}|AKIA[0-9A-Z]{16})\b"),
}
NETWORK = re.compile(r"^\s*(import|from)\s+(urllib|requests|ftplib|smtplib|xmlrpc|aiohttp|httpx|telnetlib)\b", re.M)


def problems(files):
    for f in files:
        data = (ROOT / f).read_bytes()
        if NAMES.search(f):
            yield f"{f}: looks like private data from its name"
        for what, pattern in CONTENT.items():
            if pattern.search(data):
                yield f"{f}: looks like {what}"
        if f.startswith("neuraiwave/") and f.endswith(".py") and NETWORK.search(data.decode()):
            yield f"{f}: imports a network library"
        if f.endswith(".md"):
            for link in re.findall(r"\]\(([^)\s]+)\)", data.decode()):
                target = link.partition("#")[0]
                if target and "://" not in link and not os.path.exists(ROOT / os.path.dirname(f) / target):
                    yield f"{f}: broken link {link}"
        if f.startswith(".github/workflows/"):
            for use in re.findall(r"uses:\s*(\S+)", data.decode()):
                if not use.startswith("./") and not re.search(r"@[0-9a-f]{40}$", use):
                    yield f"{f}: {use} must be pinned to a full commit"
    if "Required Notice: NeurAiWave, Copyright (c) 2026 Minhajul Hossain" not in (ROOT / "LICENSE").read_text():
        yield "LICENSE: the copyright notice is missing"
    version = re.search(r'__version__ = "(.+)"', (ROOT / "neuraiwave/__init__.py").read_text())[1]
    for f, text in (("CHANGELOG.md", f"## {version}"), ("CITATION.cff", f"version: {version}\n")):
        if text not in (ROOT / f).read_text():
            yield f"{f}: does not mention version {version}"


if __name__ == "__main__":
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT, capture_output=True, text=True, check=True)
    files = [f for f in listed.stdout.split("\0") if f and (ROOT / f).is_file()]
    found = list(problems(files))
    print("\n".join(found) or f"{len(files)} files checked, nothing wrong")
    sys.exit(bool(found) or not files)
