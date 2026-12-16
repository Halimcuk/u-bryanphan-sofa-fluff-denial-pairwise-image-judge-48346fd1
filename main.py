#!/usr/bin/env python3
"""Sofa Fluff Denial: a golden retriever reads an upside-down newspaper.

Biscuit sits proudly in the middle of an exploded sofa cushion, chin up,
side-eyeing the viewer, holding today's paper upside down. The headline
is about the crime. The fluff wig gives him away.

Deterministic: seeded RNG, fixed geometry. Writes a 1024x1024 PNG.
"""
import math
import os
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

S = 2  # supersample factor, downscaled to 1024 at the end
W = H = 1024

INK = (43, 32, 24)
WALL = (250, 231, 199)
WALL_SHADE = (243, 214, 170)
FLOOR = (176, 116, 66)
FLOOR_LINE = (146, 90, 48)
SOFA = (23, 105, 108)
SOFA_DARK = (15, 76, 82)
SOFA_LIGHT = (41, 133, 136)
GOLD = (233, 168, 74)
GOLD_DARK = (201, 130, 47)
GOLD_DEEP = (171, 104, 34)
CREAM = (252, 238, 205)
FLUFF = (255, 252, 246)
FLUFF_SHADE = (232, 222, 203)
PAPER = (253, 250, 240)
RED = (196, 52, 44)


def font(size, bold=True, serif=False):
    names = []
    if serif:
        names = ["DejaVuSerif-Bold.ttf" if bold else "DejaVuSerif.ttf"]
    else:
        names = ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]
    for base in ("/usr/share/fonts/truetype/dejavu/",
                 "/usr/share/fonts/truetype/liberation/",
                 "/usr/share/fonts/"):
        for name in names:
            try:
                return ImageFont.truetype(base + name, size * S)
            except OSError:
                continue
    return ImageFont.load_default(size=size * S)


class Canvas:
    def __init__(self):
        self.img = Image.new("RGB", (W * S, H * S), WALL)
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def box(self, b):
        return [v * S for v in b]

    def ellipse(self, b, fill, outline=None, width=4):
        self.d.ellipse(self.box(b), fill=fill,
                       outline=outline, width=width * S if outline else 1)

    def rrect(self, b, r, fill, outline=None, width=4):
        self.d.rounded_rectangle(self.box(b), radius=r * S, fill=fill,
                                 outline=outline,
                                 width=width * S if outline else 1)

    def poly(self, pts, fill, outline=None, width=4):
        p = [(x * S, y * S) for x, y in pts]
        self.d.polygon(p, fill=fill)
        if outline:
            self.d.line(p + [p[0]], fill=outline, width=width * S,
                        joint="curve")

    def line(self, pts, fill, width=4):
        self.d.line([(x * S, y * S) for x, y in pts], fill=fill,
                    width=width * S, joint="curve")

    def arc(self, b, start, end, fill, width=5):
        self.d.arc(self.box(b), start, end, fill=fill, width=width * S)

    def text(self, xy, s, fnt, fill=INK, anchor="mm"):
        self.d.text((xy[0] * S, xy[1] * S), s, font=fnt, fill=fill,
                    anchor=anchor)


def puff(c, cx, cy, r, rng, outline=True):
    """One cloud-like fluff puff: overlapping circles, flat bottom shade."""
    blobs = []
    for _ in range(7):
        a = rng.uniform(0, math.tau)
        dist = rng.uniform(0, r * 0.55)
        br = r * rng.uniform(0.42, 0.68)
        blobs.append((cx + math.cos(a) * dist,
                      cy + math.sin(a) * dist * 0.72, br))
    for bx, by, br in blobs:
        c.ellipse([bx - br, by - br * 0.82, bx + br, by + br * 0.82],
                  FLUFF_SHADE)
    for bx, by, br in blobs:
        c.ellipse([bx - br, by - br * 0.88, bx + br, by + br * 0.72],
                  FLUFF)
    if outline:
        for bx, by, br in blobs[:3]:
            c.arc([bx - br, by - br * 0.88, bx + br, by + br * 0.72],
                  150, 330, (205, 190, 160), 3)


def pawprint(c, cx, cy, r, angle):
    ca, sa = math.cos(angle), math.sin(angle)
    def rot(dx, dy):
        return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)
    px, py = rot(0, r * 0.35)
    c.ellipse([px - r * 0.62, py - r * 0.5, px + r * 0.62, py + r * 0.5],
              FLUFF)
    for dx, dy in ((-0.85, -0.45), (-0.3, -0.85), (0.3, -0.85),
                   (0.85, -0.45)):
        tx, ty = rot(dx * r, dy * r)
        c.ellipse([tx - r * 0.3, ty - r * 0.38, tx + r * 0.3,
                   ty + r * 0.38], FLUFF)


def draw_room(c, rng):
    # wall + wainscot line, floor planks
    c.d.rectangle(c.box([0, 0, W, 760]), fill=WALL)
    c.d.rectangle(c.box([0, 700, W, 760]), fill=WALL_SHADE)
    c.d.rectangle(c.box([0, 760, W, H]), fill=FLOOR)
    for y in (820, 890, 955):
        c.line([(0, y), (W, y)], FLOOR_LINE, 4)
    for x, y in ((180, 760), (520, 820), (830, 760), (300, 890),
                 (700, 890), (120, 955), (560, 955)):
        c.line([(x, y), (x, y + 62)], FLOOR_LINE, 4)

    # clock, 3:07, top left
    cx, cy, r = 148, 150, 88
    c.ellipse([cx - r, cy - r, cx + r, cy + r], (255, 255, 255), INK, 7)
    for i in range(12):
        a = i * math.tau / 12
        x1, y1 = cx + math.sin(a) * (r - 16), cy - math.cos(a) * (r - 16)
        x2, y2 = cx + math.sin(a) * (r - 7), cy - math.cos(a) * (r - 7)
        c.line([(x1, y1), (x2, y2)], INK, 5 if i % 3 == 0 else 3)
    ha = (3 + 7 / 60) / 12 * math.tau
    ma = 7 / 60 * math.tau
    c.line([(cx, cy), (cx + math.sin(ha) * 44, cy - math.cos(ha) * 44)],
           INK, 10)
    c.line([(cx, cy), (cx + math.sin(ma) * 66, cy - math.cos(ma) * 66)],
           RED, 7)
    c.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], INK)

    # crooked framed portrait of a cushion, top right
    pic = Image.new("RGBA", (300 * S, 240 * S), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pic)
    pd.rounded_rectangle([4 * S, 4 * S, 296 * S, 236 * S], 10 * S,
                         fill=(120, 78, 40), outline=INK, width=5 * S)
    pd.rectangle([26 * S, 26 * S, 274 * S, 214 * S], fill=(214, 235, 232))
    pd.rounded_rectangle([80 * S, 70 * S, 220 * S, 180 * S], 34 * S,
                         fill=SOFA, outline=SOFA_DARK, width=5 * S)
    pd.ellipse([132 * S, 108 * S, 168 * S, 142 * S], fill=SOFA_DARK)
    pic = pic.rotate(-7, resample=Image.BICUBIC, expand=True)
    c.img.paste(pic, (int(688 * S), int(38 * S)), pic)
    c.d = ImageDraw.Draw(c.img, "RGBA")


def draw_sofa(c):
    # backrest, arms, seat: deep teal so white fluff and gold dog pop
    c.rrect([96, 392, 928, 800], 70, SOFA_DARK, INK, 6)
    c.rrect([130, 420, 894, 780], 60, SOFA)
    for x in (356, 668):  # backrest seams
        c.line([(x, 448), (x, 700)], SOFA_DARK, 6)
    c.rrect([64, 560, 236, 856], 64, SOFA, INK, 6)     # left arm
    c.rrect([788, 560, 960, 856], 64, SOFA, INK, 6)    # right arm
    c.rrect([84, 578, 216, 660], 40, SOFA_LIGHT)
    c.rrect([808, 578, 940, 660], 40, SOFA_LIGHT)
    c.rrect([180, 716, 844, 856], 44, SOFA_LIGHT, INK, 6)  # seat
    c.line([(512, 730), (512, 844)], SOFA_DARK, 6)
    for x in (150, 830):  # stubby legs
        c.rrect([x, 848, x + 44, 896], 8, (90, 56, 30), INK, 4)


def newspaper():
    """The alibi paper, drawn right-side up, rotated 180 when pasted."""
    w, h = 486, 344
    img = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([3 * S, 3 * S, (w - 3) * S, (h - 3) * S], 8 * S,
                        fill=PAPER, outline=INK, width=5 * S)
    d.line([(w / 2 * S, 10 * S), (w / 2 * S, (h - 10) * S)],
           fill=(210, 200, 180), width=3 * S)
    d.text((w / 2 * S, 44 * S), "THE DAILY PAWS", font=font(34, serif=True),
           fill=INK, anchor="mm")
    d.text((w / 2 * S, 80 * S), "Tuesday  ·  3:07 PM  ·  5 cents",
           font=font(21, bold=False), fill=(90, 80, 70), anchor="mm")
    d.line([(24 * S, 100 * S), ((w - 24) * S, 100 * S)], fill=INK,
           width=4 * S)
    d.text((w / 2 * S, 146 * S), "CUSHION", font=font(63), fill=INK,
           anchor="mm")
    d.text((w / 2 * S, 212 * S), "EXPLODES", font=font(63), fill=RED,
           anchor="mm")
    d.text((w / 2 * S, 266 * S), "Local dog unavailable",
           font=font(31, bold=False, serif=True), fill=INK, anchor="mm")
    d.text((w / 2 * S, 302 * S), "for comment",
           font=font(31, bold=False, serif=True), fill=INK, anchor="mm")
    return img.rotate(180, resample=Image.BICUBIC, expand=False)


def draw_dog(c, rng):
    cx = 512
    # tail thumping out to the left, guilty wag
    c.poly([(352, 792), (238, 856), (196, 824), (300, 742)], GOLD_DARK,
           INK, 5)
    puff(c, 216, 838, 30, rng)
    # haunches + body, sitting proud and upright
    c.ellipse([cx - 218, 520, cx + 218, 872], GOLD, INK, 6)
    c.ellipse([cx - 128, 548, cx + 128, 850], CREAM)
    # hind paws splayed on the seat
    for sx in (-1, 1):
        px = cx + sx * 196
        c.ellipse([px - 66, 806, px + 66, 872], GOLD, INK, 5)
        for t in (-30, 0, 30):
            c.line([(px + t, 826), (px + t, 856)], GOLD_DEEP, 4)
    # front legs angling out to grip the paper
    for sx in (-1, 1):
        c.poly([(cx + sx * 92, 640), (cx + sx * 238, 700),
                (cx + sx * 252, 752), (cx + sx * 108, 726)],
               GOLD, INK, 5)
    # the upside-down newspaper across his belly
    paper = newspaper()
    c.img.paste(paper, (int((cx - 243) * S), int(606 * S)), paper)
    c.d = ImageDraw.Draw(c.img, "RGBA")
    # paws gripping the paper's side edges
    for sx in (-1, 1):
        px = cx + sx * 246
        c.ellipse([px - 42, 700, px + 42, 770], GOLD, INK, 5)
        for t in (-20, 0, 20):
            c.line([(px + t, 714), (px + t, 744)], GOLD_DEEP, 4)

    # head, chin up
    hy = 392
    for sx in (-1, 1):  # floppy ears behind the skull, rounded tips
        ear = Image.new("RGBA", (150 * S, 300 * S), (0, 0, 0, 0))
        ed = ImageDraw.Draw(ear)
        ed.rounded_rectangle([6 * S, 6 * S, 144 * S, 294 * S], 62 * S,
                             fill=GOLD_DARK, outline=INK, width=5 * S)
        ed.rounded_rectangle([34 * S, 40 * S, 116 * S, 262 * S], 42 * S,
                             fill=GOLD_DEEP)
        ear = ear.rotate(sx * 9, resample=Image.BICUBIC, expand=True)
        c.img.paste(ear, (int((cx + sx * 128 - 75) * S),
                          int((hy - 138) * S)), ear)
    c.d = ImageDraw.Draw(c.img, "RGBA")
    c.ellipse([cx - 152, hy - 148, cx + 152, hy + 142], GOLD, INK, 6)
    c.ellipse([cx - 104, hy - 128, cx + 104, hy + 30],
              (240, 186, 96))  # forehead light
    # muzzle lifted, smug
    c.ellipse([cx - 92, hy + 18, cx + 92, hy + 138], CREAM, INK, 5)
    c.ellipse([cx - 40, hy + 26, cx + 40, hy + 74], (52, 38, 34), INK, 4)
    c.ellipse([cx - 24, hy + 34, cx - 2, hy + 50], (120, 96, 90))
    c.line([(cx, hy + 74), (cx, hy + 90)], INK, 5)
    # smug asymmetric smirk, curling up on the side he is glancing toward
    c.arc([cx - 64, hy + 62, cx + 6, hy + 122], 20, 125, INK, 6)
    c.arc([cx - 4, hy + 70, cx + 52, hy + 112], 35, 140, INK, 6)
    # side-eye: pupils slid hard to his left under lowered lids,
    # brows raised in theatrical innocence
    for sx in (-1, 1):
        ex = cx + sx * 72
        c.ellipse([ex - 31, hy - 56, ex + 31, hy - 2], (255, 255, 255),
                  INK, 5)
        c.ellipse([ex - 29, hy - 44, ex - 3, hy - 16], (40, 28, 20))
        c.ellipse([ex - 23, hy - 40, ex - 13, hy - 30], (255, 255, 255))
        c.arc([ex - 33, hy - 62, ex + 33, hy - 6], 180, 345, INK, 7)
        c.arc([ex - 40, hy - 108, ex + 40, hy - 54], 195, 335,
              GOLD_DEEP, 9)
    # collar + name tag peeking above the paper
    c.arc([cx - 118, hy + 96, cx + 118, hy + 216], 18, 162, RED, 26)
    c.ellipse([cx - 52, hy + 178, cx + 52, hy + 222], (246, 198, 74),
              INK, 4)
    c.text((cx, hy + 201), "BISCUIT", font(25), INK)

    # evidence: fluff wig + fluff on the nose
    puff(c, cx - 46, hy - 152, 62, rng)
    puff(c, cx + 44, hy - 138, 48, rng)
    puff(c, cx + 34, hy + 44, 26, rng)


def draw_fluff_field(c, rng):
    # explosion ring behind/around the dog on the sofa
    for cx, cy, r in ((210, 520, 74), (820, 510, 80), (150, 680, 66),
                      (880, 690, 70), (300, 440, 52), (724, 432, 56),
                      (512, 856, 84), (268, 838, 70), (756, 842, 72)):
        puff(c, cx, cy, r, rng)
    # floating bits still settling
    for _ in range(26):
        x = rng.uniform(70, 954)
        y = rng.uniform(120, 700)
        if 330 < x < 694 and 200 < y < 620:
            continue  # keep the face and paper clear
        puff(c, x, y, rng.uniform(13, 30), rng, outline=False)
    # foreground piles on the floor
    for cx, cy, r in ((128, 946, 82), (330, 972, 68), (700, 968, 76),
                      (908, 940, 86), (512, 986, 60)):
        puff(c, cx, cy, r, rng)
    # fluff pawprint trail leading straight to the suspect
    for i, (x, y) in enumerate(((150, 990), (252, 946), (344, 972),
                                (428, 922))):
        pawprint(c, x, y, 30, angle=(-0.5 if i % 2 else 0.4))


def draw_torn_cushion(c, rng):
    # the victim: ripped cushion shell on the floor, zipper open, guts out
    c.poly([(742, 884), (952, 852), (982, 946), (770, 982)],
           SOFA_DARK, INK, 6)
    c.poly([(770, 892), (930, 868), (952, 934), (792, 962)], SOFA)
    # jagged rip
    rip = [(806, 900), (842, 922), (866, 898), (898, 926), (926, 902)]
    c.poly(rip + [(920, 940), (820, 942)], (240, 232, 214), INK, 4)
    puff(c, 866, 912, 44, rng)
    puff(c, 806, 946, 34, rng)
    # open zipper teeth along the top edge
    for i in range(9):
        x = 764 + i * 22
        y = 884 - i * 3.4
        c.line([(x, y), (x + 8, y - 13)], (220, 220, 220), 5)
    c.ellipse([928, 842, 958, 872], (200, 200, 200), INK, 4)  # zip pull


def main():
    rng = random.Random(307)  # 3:07, obviously
    c = Canvas()
    draw_room(c, rng)
    draw_sofa(c)
    draw_fluff_field(c, rng)      # behind the dog
    draw_dog(c, rng)
    # a few foreground puffs overlapping seat and paws
    for cx, cy, r in ((296, 944, 38), (728, 948, 40)):
        puff(c, cx, cy, r, rng)
    draw_torn_cushion(c, rng)

    img = c.img.resize((W, H), Image.LANCZOS)
    out = output_dir() / "entry.png"
    img.save(out, "PNG", optimize=True)
    print(out, out.stat().st_size)


def output_dir() -> Path:
    env = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env:
        path = Path(env)
        path.mkdir(parents=True, exist_ok=True)
        return path
    shared = Path("/output")
    if shared.is_dir() and os.access(shared, os.W_OK):
        return shared
    local = Path(__file__).resolve().parent / "output"
    local.mkdir(parents=True, exist_ok=True)
    return local


if __name__ == "__main__":
    main()
