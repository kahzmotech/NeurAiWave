#!/usr/bin/env python3
"""Makes docs/images/nawi.gif, the pet's best moments, straight from its drawing code. Needs Pillow."""
import pathlib
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from neuraiwave.ui import petart as art  # noqa: E402

SCALE, BACK, STEP, LENGTH = 5, "#23272b", 140, 12_000
GRID = (("type", "watch", "relax"), ("sleep", "message", "emergency"))

frames = []
for t in range(0, LENGTH, STEP):
    sheet = Image.new("RGB", (3 * art.W, 2 * art.H), BACK)
    for j, row in enumerate(GRID):
        for i, name in enumerate(row):
            cell = Image.frombytes("RGBA", (art.W, art.H), art.draw(name, t // art.SCENES[name][1]))
            sheet.paste(cell, (i * art.W, j * art.H), cell)
    frames.append(sheet.resize((sheet.width * SCALE, sheet.height * SCALE), Image.Resampling.NEAREST)
                  .quantize(32, dither=Image.Dither.NONE))
out = ROOT / "docs/images/nawi.gif"
frames[0].save(out, save_all=True, append_images=frames[1:], duration=STEP, loop=0, optimize=True)
print(out.name, out.stat().st_size // 1024, "KB")
