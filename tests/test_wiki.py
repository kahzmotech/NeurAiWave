import pathlib, re, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import make_wiki as W


class Wiki(unittest.TestCase):
    def test_every_link_leads_somewhere(self):
        pages = W.build()
        base = W.REPO + "/wiki/"
        for file, text in pages.items():
            text = re.sub(r"^```.*?^```|`[^`\n]+`", "", text, flags=re.M | re.S)
            for to in re.findall(r"\]\(([^)\s]+)\)", text):
                page, _, part = to.partition("#")
                if page.startswith(base) or not page:
                    there = pages[page.removeprefix(base) + ".md" if page else file]
                    self.assertTrue(not part or part in W.anchors(there), f"{file}: {to}")
                elif page.startswith(W.RAW):
                    self.assertTrue((ROOT / page.removeprefix(W.RAW)).exists(), to)
                elif page.startswith(W.REPO + "/blob/main/"):
                    self.assertTrue((ROOT / page.removeprefix(W.REPO + "/blob/main/")).exists(), to)
                else:
                    self.assertTrue(page.startswith("https://"), f"{file}: {to}")

    def test_every_guide_is_there_and_no_page_is_empty(self):
        used = {f for f, _ in W.PAGES.values()}
        for p in (ROOT / "docs").glob("*.md"):
            self.assertIn(f"docs/{p.name}", used)
        for file, text in W.build().items():
            self.assertGreater(len(text), 150, file)
            self.assertFalse(text.startswith("# "), file)


if __name__ == "__main__":
    unittest.main()
