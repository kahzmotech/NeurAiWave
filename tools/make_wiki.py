#!/usr/bin/env python3
"""Turns the guides in this repository into pages for the GitHub wiki.

    tools/make_wiki.py FOLDER     FOLDER is a clone of NeurAiWave.wiki.git

Change the guides, not the wiki: the next run replaces its pages.
"""
import pathlib
import posixpath
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = "https://github.com/kahzmotech/NeurAiWave"
RAW = "https://raw.githubusercontent.com/kahzmotech/NeurAiWave/main/"
# Page: (file, section that becomes this page). A section taken out of a file is left out of that file's own page.
GROUPS = {
    "For everyone": {
        "Home": ("docs/WIKI_HOME.md", None),
        "Install": ("docs/INSTALL.md", None),
        "User guide": ("docs/USER_GUIDE.md", None),
        "Nawi the pet": ("docs/USER_GUIDE.md", "Nawi, the desktop pet"),
        "Questions": ("docs/USER_GUIDE.md", "Everyday questions"),
        "Troubleshooting": ("docs/TROUBLESHOOTING.md", None),
        "Your privacy": ("docs/PRIVACY.md", None),
        "Licence questions": ("docs/LICENSING.md", None),
        "Changelog": ("CHANGELOG.md", None),
    },
    "Science": {
        "Evidence": ("docs/EVIDENCE.md", None),
        "Research": ("docs/RESEARCH.md", None),
    },
    "Developers": {
        "Architecture": ("docs/ARCHITECTURE.md", None),
        "Privacy and security": ("docs/THREAT_MODEL.md", None),
        "Design decisions": ("docs/PLAN.md", None),
        "Contributing": ("CONTRIBUTING.md", None),
        "Report a security problem": ("SECURITY.md", None),
        "Name, logo and credit": ("docs/NAME_AND_LOGO.md", None),
    },
}
PAGES = {name: source for group in GROUPS.values() for name, source in group.items()}


def slug(name):
    return re.sub(r"[^\w-]+", "-", name)


def url(name):
    return f"{REPO}/wiki/{slug(name)}"


def anchor(heading):
    """The way GitHub makes link targets from headings."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def anchors(text):
    text = re.sub(r"^```.*?^```", "", text, flags=re.M | re.S)
    return {anchor(h) for h in re.findall(r"^#{1,6} (.+)$", text, re.M)}


def section(heading):
    return re.compile(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", re.M | re.S)


def body(name):
    file, part = PAGES[name]
    text = (ROOT / file).read_text()
    if part:
        return section(part).search(text)[1].strip() + "\n"
    for other, (f, taken) in PAGES.items():
        if f == file and taken:
            text = section(taken).sub("", text)
    return re.sub(r"\A# .+\n+", "", text)  # the wiki shows the page's name itself


def target(link, name):
    """Where a link in a guide has to go in the wiki."""
    if re.match(r"[a-z]+:", link):
        return link
    here = PAGES[name][0]
    path, _, part = link.partition("#")
    file = posixpath.normpath(posixpath.join(posixpath.dirname(here), path)) if path else here
    if not (ROOT / file).exists():
        raise SystemExit(f"{here}: broken link {link}")
    if file.endswith((".png", ".gif", ".svg")):
        return RAW + file
    found = [n for n, (f, _) in PAGES.items() if f == file]
    if not found:
        return f"{REPO}/blob/main/{file}" + (f"#{part}" if part else "")
    for n in found:
        if part and PAGES[n][1] and anchor(PAGES[n][1]) == part:
            return url(n)  # the section is a page of its own now
    for n in found:
        if not part and not PAGES[n][1] or part and part in anchors(body(n)):
            same = n == name and part
            return f"#{part}" if same else url(n) + (f"#{part}" if part else "")
    raise SystemExit(f"{here}: no heading for {link}")


def link(text, to, name):
    to = target(to, name)
    if text.endswith(".md"):  # a file name says little in the wiki
        text = next((n for n in PAGES if to.partition("#")[0] == url(n)), text)
    return f"[{text}]({to})"


def page(name):
    kept = re.split(r"(^```.*?^```|`[^`\n]+`)", body(name), flags=re.M | re.S)  # code stays as it is
    for i in range(0, len(kept), 2):
        kept[i] = re.sub(r"\[([^\]\[]*)\]\(([^)\s]+)\)", lambda m: link(m[1], m[2], name), kept[i])
    return "".join(kept)


def build():
    out = {slug(n) + ".md": page(n) for n in PAGES}
    out["_Sidebar.md"] = "\n".join(f"**{group}**\n\n" + "".join(f"- [{n}]({url(n)})\n" for n in names)
                                   for group, names in GROUPS.items())
    out["_Footer.md"] = (f"NeurAiWave does not diagnose. If you feel unwell, get medical help. · "
                         f"[Download]({REPO}/releases/latest) · [Report a problem]({REPO}/issues) · "
                         f"© 2026 Minhajul Hossain, [noncommercial licence]({REPO}/blob/main/LICENSE)\n")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2 or not pathlib.Path(sys.argv[1]).is_dir():
        sys.exit(__doc__)
    folder, pages = pathlib.Path(sys.argv[1]), build()
    for file, text in pages.items():
        (folder / file).write_text(text)
    print(f"{len(pages)} pages written")
    extra = sorted(p.name for p in folder.glob("*.md") if p.name not in pages)
    if extra:
        print("Not made from a guide, left alone:", ", ".join(extra))
