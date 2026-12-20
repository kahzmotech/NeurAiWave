"""Nawi, the pixel pet: a tiny living keyboard key, with the logo's brain wave as its antenna.

draw(scene, frame) gives a 32 by 24 picture in flat colours. No GTK needed, so it is easy to test.
"""
W, H = 32, 24

COLOURS = {
    "t": "0f8b8d", "d": "0a5c63", "k": "06282c", "w": "ffffff", "y": "ffd166", "o": "b98a2f", "r": "e5383b",
    "l": "4cc3bf", "R": "8f1a1d", "g": "c3ced1", "G": "72858a", "s": "45565b", "b": "8fd3ff", "n": "a86b3c", "p": "ff9aa2",
}
RGBA = {k: bytes.fromhex(v) + b"\xff" for k, v in COLOURS.items()}

# scene: (frames, milliseconds per frame)
SCENES = {
    "type": (8, 140), "watch": (32, 260), "relax": (16, 340), "sleep": (16, 500), "paused": (16, 400),
    "locked": (16, 400), "problem": (8, 500), "think": (12, 300), "message": (12, 280), "stretch": (12, 300),
    "happy": (8, 130), "emergency": (48, 250),
}

PHONE = (".rrrrr.", "rr.r.rr", "..www..", ".rwywr.", "rrrrrrr")
CRADLE = (".......", ".r.r.r.", "..www..", ".rwywr.", "rrrrrrr")
AMBULANCE = ("...%......", "wwwwwww...", "wwrwwwbb..", "wrrrwwbbb.", "wwrwwwwwww", "rrrrrrrrry", ".kk....kk.")
MUG = ("www.", "wwww", "www.")
LOCK = (".GGG.", ".G.G.", "yyyyy", "yykyy", "yyyyy")
LETTER = ("wwwwwww", "wgwwwgw", "wwgrgww", "wwwwwww")
BOOK = ("wwwnwww", "wggnggw", "nnnnnnn")
HEART = ("r.r", "rrr", ".r.")
ZED = ("GG", ".G", "G.", "GG")
QUERY = ("yyy", "..y", ".yy", "...", ".y.")


class Canvas:
    def __init__(self):
        self.data = bytearray(W * H * 4)

    def rect(self, x, y, w, h, c):
        for j in range(max(y, 0), min(y + h, H)):
            for i in range(max(x, 0), min(x + w, W)):
                at = 4 * (j * W + i)
                self.data[at:at + 4] = RGBA[c]

    def sprite(self, rows, x, y, lamp="r"):
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c != ".":
                    self.rect(x + i, y + j, 1, 1, lamp if c == "%" else c)

    def edge_whites(self):
        """A thin grey edge around white things, so they also show on a white screen."""
        old = bytes(self.data)
        solid = lambda x, y: 0 <= x < W and 0 <= y < H and old[4 * (y * W + x) + 3]
        white = lambda x, y: solid(x, y) and old[4 * (y * W + x):4 * (y * W + x) + 4] == RGBA["w"]
        for y in range(H):
            for x in range(W):
                if not solid(x, y) and any(white(x + i, y + j) for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    self.rect(x, y, 1, 1, "G")


def nawi(c, x, y=21, eyes="open", look=0, sway=0, dot="y", tall=9, arms=(5, 5), step=0):
    """x: left edge of the key. y: its bottom edge. arms: how far down each arm hangs, None for hidden."""
    top = y - tall
    if y <= 21:                                      # feet
        c.rect(x + 2, y, 2, 2 - (step == 1), "d")
        c.rect(x + 8, y, 2, 2 - (step == 2), "d")
    c.rect(x + 1, top, 10, tall, "t")                # the key, corners cut
    c.rect(x, top + 1, 12, tall - 2, "t")
    c.rect(x, y - 2, 12, 1, "d")                     # its darker front edge
    c.rect(x + 1, y - 1, 10, 1, "d")
    for side, hang in zip((x - 2, x + 12), arms):
        if hang is not None:
            c.rect(side, top + hang, 2, 2 if hang > 2 else 4 - hang, "t")  # raised arms still reach the body
    c.rect(x + 5, top - 1, 1, 1, "l")                # brain wave and its spark
    c.rect(x + 6, top - 2, 1, 1, "l")
    c.rect(x + 7, top - 1, 1, 1, "l")
    c.rect(x + 8 + sway, top - 3, 1, 2, "l")
    c.rect(x + 8 + sway, top - 5, 2, 2, dot)
    ey = top + min(3, tall - 5)
    for ex in (x + 3 + look, x + 8 + look):
        if eyes == "open":
            c.rect(ex, ey, 1, 2, "k")
        elif eyes == "shut":
            c.rect(ex, ey + 1, 1, 1, "k")
        elif eyes == "happy":
            c.rect(ex - 1, ey + 1, 1, 1, "k")
            c.rect(ex, ey, 1, 1, "k")
            c.rect(ex + 1, ey + 1, 1, 1, "k")
        elif eyes == "wide":
            c.rect(ex - 1, ey, 2, 3, "w")
            c.rect(ex, ey + 1, 1, 1, "k")


def _type(c, f):
    nawi(c, 3, eyes="shut" if f == 7 else "open", look=1, sway=f // 4, arms=(5, None))
    c.rect(17, 22, 11, 1, "s")                       # laptop, from the side
    for i in range(4):
        c.rect(27 + i // 2, 20 - 2 * i, 1, 2, "s")
        c.rect(26 + i // 2, 20 - 2 * i, 1, 2, "b")
    up = f % 2
    c.rect(15, 17 + up, 4, 2, "t")                   # two arms, in turn
    c.rect(18, 19 + up, 2, 2, "t")
    c.rect(21, 20 - up, 2, 2, "t")
    c.rect(19, 18 - up // 2, 2, 2, "t")
    n = f // 2
    c.rect((20, 23, 21, 24)[n], 14 - f % 2, 1, 1, "lybl"[n])


def _watch(c, f):
    look = 1 if 8 <= f < 14 else -1 if 18 <= f < 24 else 0
    nawi(c, 10, eyes="shut" if f in (3, 16, 27) else "open", look=look, sway=(0, 1)[f // 8 % 2])


def _relax(c, f):
    c.rect(4, 22, 18, 1, "r")                        # cushion
    sip = 9 <= f < 12
    nawi(c, 6, 22, eyes="happy", sway=f // 8, arms=(5, None))
    my = 16 if sip else 18
    c.sprite(MUG, 20, my)
    c.rect(18, my + 1, 2, 2, "t")
    if not sip:
        c.rect(21 - f // 2 % 2, my - 2, 1, 1, "g")
        c.rect(20 + f // 2 % 2, my - 4, 1, 1, "g")


def _sleep(c, f):
    nawi(c, 6, 22, eyes="shut", dot="o", tall=5 + f // 4 % 2, sway=1, arms=(None, None))
    c.rect(4, 20, 16, 2, "b")                        # blanket
    c.rect(3, 22, 20, 1, "s")
    for n in range(2):
        s = (f + 8 * n) % 16
        if s < 12:
            c.sprite(ZED, 20 + s // 4 * 2, 13 - s)


def _paused(c, f):
    nawi(c, 3, eyes="open", dot="g", arms=(None, None))
    c.rect(5, 14, 4, 3, "l")                         # hands over the eyes: not looking
    if f not in (10, 11):
        c.rect(10, 14, 4, 3, "l")
    c.rect(20, 12, 8, 7, "y")
    c.rect(22, 13, 1, 5, "k")
    c.rect(25, 13, 1, 5, "k")
    c.rect(23, 19, 2, 4, "n")


def _locked(c, f):
    nawi(c, 4, eyes="shut" if f in (5, 12) else "open", look=1, dot="g")
    c.sprite(LOCK, 21, 18 - (f in (8, 9)))


def _problem(c, f):
    nawi(c, 3, look=f // 4, dot="oogg"[f % 4])
    c.sprite(QUERY, 20, 9 - f % 2)
    c.rect(18, 21, 4, 1, "G")                        # plug out of its socket
    c.rect(22, 20, 2, 3, "G")
    c.rect(24, 20, 1, 1, "y")
    c.rect(24, 22, 1, 1, "y")
    c.rect(28, 19, 2, 4, "g")


def _think(c, f):
    nawi(c, 5, eyes="shut" if f == 11 else "open", look=(-1, 0, 1)[f // 4], arms=(6, 6))
    c.sprite(BOOK, 8, 19)
    for i in range(f // 3):
        c.rect(19 + 4 * i, 11, 2, 2, "y")


def _message(c, f):
    hop = f % 2 if f < 6 else 0
    nawi(c, 4, 21 - hop, look=1, arms=(5, 4))
    c.sprite(LETTER, 18, 14 - hop)


def _stretch(c, f):
    up = min(f, 4) if f < 9 else 12 - f
    nawi(c, 10, eyes="happy" if up > 2 else "open", tall=9 + (up > 3), arms=(5 - 2 * up, 5 - 2 * up),
         step=(0, 1, 0, 2)[f % 4] if up > 3 else 0)


def _happy(c, f):
    hop = (0, 1, 3, 1)[f % 4]
    nawi(c, 10, 21 - hop, eyes="happy", arms=(2, 2))
    c.sprite(HEART, 25, 12 - f // 2)
    if f > 2:
        c.sprite(HEART, 4, 13 - f // 2)


def _emergency(c, f):
    lamp = "r" if f // 2 % 2 else "R"                # one flash a second: slow enough to be safe
    if f < 28:
        rings = f < 8
        c.rect(20, 18, 11, 1, "n")                   # old telephone on a desk
        c.rect(21, 19, 1, 4, "n")
        c.rect(29, 19, 1, 4, "n")
        nawi(c, 3, eyes="wide", look=0, dot=lamp, arms=(5, 4 if rings else None), step=1 + f % 2 if not rings else 0)
        c.sprite(PHONE if rings else CRADLE, 22, 13 - (f % 4 == 1 and rings))
        if not rings:                                # handset at the side of the head
            c.rect(16, 13, 1, 6, "r")
            c.rect(15, 13, 1, 2, "r")
            c.rect(15, 17, 1, 2, "r")
            c.rect(17, 16, 2, 2, "t")
            c.rect(18, 19, 1, 1, "R")
            c.rect(19, 18, 1, 1, "R")
            c.rect(20, 17, 2, 1, "R")
    else:                                            # the ambulance drives up
        nawi(c, 17, eyes="wide", dot=lamp, arms=(5, 0 if f // 2 % 2 else 2))
        c.sprite(AMBULANCE, min(3, 2 * (f - 28) - 11), 16, lamp)


DRAW = {n: globals()["_" + n] for n in SCENES}


def draw(scene, frame):
    """RGBA bytes, W * H * 4."""
    c = Canvas()
    DRAW[scene](c, frame % SCENES[scene][0])
    c.edge_whites()
    return bytes(c.data)
