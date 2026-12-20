#!/usr/bin/env python3
"""Makes docs/images/banner.png for the README and for link previews (1280 x 640). Needs Pillow and the Noto Sans font."""
import math
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from neuraiwave.ui import petart as art  # noqa: E402

FONT = "/usr/share/fonts/truetype/noto/NotoSans-{}.ttf"
img = Image.new("RGB", (1280, 640), "#0b2226")
d = ImageDraw.Draw(img)


def text(x, y, words, size, colour, style="Bold"):
    d.text((x, y), words, font=ImageFont.truetype(FONT.format(style), size), fill=colour)


# A typing rhythm in square pixels, calm at first and then changed
for i in range(160):
    x = i * 8
    size = 10 + 22 * max(0, math.sin((x - 640) / 204)) if x > 640 else 10
    y = round((566 + size * math.sin(i / (3 if x < 640 else 2.2))) / 8) * 8
    d.rectangle((x, y, x + 7, y + 7), fill="#0f8b8d" if x < 640 else "#ffd166")
scale = 13
pet = Image.frombytes("RGBA", (art.W, art.H), art.draw("type", 2)).resize((art.W * scale, art.H * scale), Image.Resampling.NEAREST)
img.paste(pet, (60, 130), pet)
text(540, 130, "NeurAiWave", 92, "#ffffff")
text(544, 262, "Your typing has a rhythm.", 42, "#8fd6d3")
text(544, 318, "Notice when it changes.", 42, "#8fd6d3")
text(544, 408, "Private. Offline. For Linux.", 30, "#ffd166")
text(544, 452, "Not a medical device", 24, "#a9bfc1", "Regular")
out = ROOT / "docs/images/banner.png"
img.quantize(64, dither=Image.Dither.NONE).save(out, optimize=True)
print(out.name, out.stat().st_size // 1024, "KB")
