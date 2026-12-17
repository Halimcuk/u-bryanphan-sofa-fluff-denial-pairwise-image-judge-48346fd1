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
import re
import struct
import zlib
from array import array
from pathlib import Path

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


# ---------------------------------------------------------------------------
# Pure-stdlib rasterizer shim. The grader image has no Pillow, so the small
# slice of the PIL API this drawing uses (Image.new/paste/rotate/resize/save,
# ImageDraw shapes/text) is implemented here on an RGBA bytearray buffer:
# span fills, scanline polygons, disc-stamped thick lines/arcs, bilinear
# rotation, box downscale, zlib PNG encode, and a built-in 5x7 bitmap font
# (no external font files exist in the grader either).
# ---------------------------------------------------------------------------

_OPAQUE_RUN = re.compile(rb"\xff+")
_SEMI_RUN = re.compile(rb"[\x01-\xfe]+")


def _rgba(color):
    if color is None:
        return None
    if len(color) == 3:
        return (color[0], color[1], color[2], 255)
    return tuple(color)


class _Raster:
    """RGBA pixel buffer with paste / rotate / resize / PNG save."""

    def __init__(self, w, h, data=None):
        self.size = (w, h)
        self.data = data if data is not None else bytearray(w * h * 4)

    def paste(self, src, xy, mask=None):
        """Alpha-composite src over this (opaque) image at xy."""
        sw, sh = src.size
        dw, dh = self.size
        dx, dy = int(xy[0]), int(xy[1])
        x0, y0 = max(0, dx), max(0, dy)
        x1, y1 = min(dw, dx + sw), min(dh, dy + sh)
        if x1 <= x0 or y1 <= y0:
            return
        seg_w = x1 - x0
        sx0 = x0 - dx
        sdata, ddata = src.data, self.data
        for y in range(y0, y1):
            srow = ((y - dy) * sw + sx0) * 4
            seg = bytes(sdata[srow:srow + seg_w * 4])
            alphas = seg[3::4]
            drow = (y * dw + x0) * 4
            for m in _OPAQUE_RUN.finditer(alphas):
                a, b = m.start(), m.end()
                ddata[drow + a * 4:drow + b * 4] = seg[a * 4:b * 4]
            for m in _SEMI_RUN.finditer(alphas):
                for i in range(m.start(), m.end()):
                    sa = alphas[i]
                    si, di = i * 4, drow + i * 4
                    inv = 255 - sa
                    ddata[di] = (seg[si] * sa + ddata[di] * inv) // 255
                    ddata[di + 1] = (seg[si + 1] * sa
                                     + ddata[di + 1] * inv) // 255
                    ddata[di + 2] = (seg[si + 2] * sa
                                     + ddata[di + 2] * inv) // 255
                    ddata[di + 3] = 255

    def rotate(self, angle, resample=None, expand=False):
        """Rotate counter-clockwise (PIL convention), bilinear sampling."""
        w, h = self.size
        ang = angle % 360
        if ang == 0:
            return _Raster(w, h, bytearray(self.data))
        if ang == 180:
            px = array("I")
            px.frombytes(bytes(self.data))
            px.reverse()
            return _Raster(w, h, bytearray(px.tobytes()))
        th = math.radians(angle)
        c, s = math.cos(th), math.sin(th)
        if expand:
            nw = int(math.ceil(abs(w * c) + abs(h * s) - 1e-9))
            nh = int(math.ceil(abs(w * s) + abs(h * c) - 1e-9))
        else:
            nw, nh = w, h
        out = _Raster(nw, nh)
        src, dst = self.data, out.data
        for oy in range(nh):
            dyp = oy + 0.5 - nh / 2
            sx = w / 2 - s * dyp + c * (0.5 - nw / 2) - 0.5
            sy = h / 2 + c * dyp + s * (0.5 - nw / 2) - 0.5
            orow = oy * nw * 4
            for ox in range(nw):
                x0 = math.floor(sx)
                y0 = math.floor(sy)
                if -1 <= x0 < w and -1 <= y0 < h:
                    fx, fy = sx - x0, sy - y0
                    ra = ga = ba = aa = 0.0
                    for j, wy in ((y0, 1 - fy), (y0 + 1, fy)):
                        if wy == 0 or j < 0 or j >= h:
                            continue
                        base = j * w * 4
                        for i, wx in ((x0, 1 - fx), (x0 + 1, fx)):
                            if wx == 0 or i < 0 or i >= w:
                                continue
                            k = base + i * 4
                            a = src[k + 3]
                            if a == 0:
                                continue
                            wt = wx * wy * a
                            ra += src[k] * wt
                            ga += src[k + 1] * wt
                            ba += src[k + 2] * wt
                            aa += wt
                    if aa > 0:
                        o = orow + ox * 4
                        dst[o] = int(ra / aa + 0.5)
                        dst[o + 1] = int(ga / aa + 0.5)
                        dst[o + 2] = int(ba / aa + 0.5)
                        dst[o + 3] = int(aa + 0.5)
                sx += c
                sy += s
        return out

    def resize(self, size, resample=None):
        """Box-average downscale (the only resize used is 2048 -> 1024)."""
        w, h = self.size
        nw, nh = size
        out = _Raster(nw, nh)
        src, dst = self.data, out.data
        if w % nw == 0 and h % nh == 0:
            fx, fy = w // nw, h // nh
            if fx == 2 and fy == 2:
                for y in range(nh):
                    r0 = (2 * y) * w * 4
                    r1 = r0 + w * 4
                    orow = y * nw * 4
                    for x in range(nw):
                        i = r0 + x * 8
                        j = r1 + x * 8
                        o = orow + x * 4
                        dst[o] = (src[i] + src[i + 4] + src[j]
                                  + src[j + 4] + 2) >> 2
                        dst[o + 1] = (src[i + 1] + src[i + 5] + src[j + 1]
                                      + src[j + 5] + 2) >> 2
                        dst[o + 2] = (src[i + 2] + src[i + 6] + src[j + 2]
                                      + src[j + 6] + 2) >> 2
                        dst[o + 3] = (src[i + 3] + src[i + 7] + src[j + 3]
                                      + src[j + 7] + 2) >> 2
                return out
        for y in range(nh):  # generic nearest fallback
            sy = min(h - 1, y * h // nh)
            for x in range(nw):
                sx = min(w - 1, x * w // nw)
                i, o = (sy * w + sx) * 4, (y * nw + x) * 4
                dst[o:o + 4] = src[i:i + 4]
        return out

    def save(self, path, fmt=None, optimize=False):
        """Write a PNG (RGB when fully opaque, else RGBA) via zlib."""
        w, h = self.size
        data = self.data
        opaque = data[3::4] == b"\xff" * (w * h)
        bpp = 3 if opaque else 4
        raw = bytearray(h * (1 + w * bpp))
        for y in range(h):
            row = memoryview(data)[y * w * 4:(y + 1) * w * 4]
            base = y * (1 + w * bpp) + 1
            if opaque:
                raw[base:base + w * 3:3] = row[0::4]
                raw[base + 1:base + w * 3:3] = row[1::4]
                raw[base + 2:base + w * 3:3] = row[2::4]
            else:
                raw[base:base + w * 4] = row

        def chunk(tag, payload):
            return (struct.pack(">I", len(payload)) + tag + payload
                    + struct.pack(">I", zlib.crc32(tag + payload)))

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8,
                                            2 if opaque else 6, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
               + chunk(b"IEND", b""))
        with open(path, "wb") as fh:
            fh.write(png)


class Image:
    BICUBIC = 3
    LANCZOS = 1

    @staticmethod
    def new(mode, size, color=None):
        w, h = size
        px = bytes(_rgba(color) or (0, 0, 0, 0))
        return _Raster(w, h, bytearray(px * (w * h)))


# 5x7 bitmap glyphs, rows top to bottom, '#' = ink. Capitals fill the cell;
# lowercase sits on the baseline (rows 2-6) with ascenders/descenders.
_GLYPHS = {
    "A": ".###./#...#/#...#/#####/#...#/#...#/#...#",
    "B": "####./#...#/#...#/####./#...#/#...#/####.",
    "C": ".####/#..../#..../#..../#..../#..../.####",
    "D": "###../#..#./#...#/#...#/#...#/#..#./###..",
    "E": "#####/#..../#..../####./#..../#..../#####",
    "F": "#####/#..../#..../####./#..../#..../#....",
    "G": ".####/#..../#..../#.###/#...#/#...#/.###.",
    "H": "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    "I": "#####/..#../..#../..#../..#../..#../#####",
    "J": "..###/...#./...#./...#./...#./#..#./.##..",
    "K": "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    "L": "#..../#..../#..../#..../#..../#..../#####",
    "M": "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    "N": "#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
    "O": ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    "P": "####./#...#/#...#/####./#..../#..../#....",
    "Q": ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    "R": "####./#...#/#...#/####./#.#../#..#./#...#",
    "S": ".####/#..../#..../.###./....#/....#/####.",
    "T": "#####/..#../..#../..#../..#../..#../..#..",
    "U": "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    "V": "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    "W": "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",
    "X": "#...#/.#.#./..#../..#../..#../.#.#./#...#",
    "Y": "#...#/#...#/.#.#./..#../..#../..#../..#..",
    "Z": "#####/....#/...#./..#../.#.../#..../#####",
    "a": "...../...../.###./....#/.####/#...#/.####",
    "b": "#..../#..../####./#...#/#...#/#...#/####.",
    "c": "...../...../.####/#..../#..../#..../.####",
    "d": "....#/....#/.####/#...#/#...#/#...#/.####",
    "e": "...../...../.###./#...#/#####/#..../.###.",
    "f": "..##./.#.../.#.../####./.#.../.#.../.#...",
    "g": "...../.####/#...#/#...#/.####/....#/.###.",
    "h": "#..../#..../####./#...#/#...#/#...#/#...#",
    "i": "..#../...../.##../..#../..#../..#../.###.",
    "j": "...#./...../..##./...#./...#./#..#./.##..",
    "k": "#..../#..../#..#./#.#../##.../#.#../#..#.",
    "l": ".##../..#../..#../..#../..#../..#../.###.",
    "m": "...../...../##.#./#.#.#/#.#.#/#.#.#/#.#.#",
    "n": "...../...../####./#...#/#...#/#...#/#...#",
    "o": "...../...../.###./#...#/#...#/#...#/.###.",
    "p": "...../####./#...#/#...#/####./#..../#....",
    "q": "...../.####/#...#/#...#/.####/....#/....#",
    "r": "...../...../#.##./##..#/#..../#..../#....",
    "s": "...../...../.####/#..../.###./....#/####.",
    "t": ".#.../.#.../####./.#.../.#.../.#..#/..##.",
    "u": "...../...../#...#/#...#/#...#/#..##/.##.#",
    "v": "...../...../#...#/#...#/#...#/.#.#./..#..",
    "w": "...../...../#...#/#.#.#/#.#.#/#.#.#/.#.#.",
    "x": "...../...../#...#/.#.#./..#../.#.#./#...#",
    "y": "...../#...#/#...#/#...#/.####/....#/.###.",
    "z": "...../...../#####/...#./..#../.#.../#####",
    "0": ".###./#..##/#.#.#/##..#/#...#/#...#/.###.",
    "1": "..#../.##../..#../..#../..#../..#../.###.",
    "2": ".###./#...#/....#/...#./..#../.#.../#####",
    "3": "#####/...#./..#../...#./....#/#...#/.###.",
    "4": "...#./..##./.#.#./#..#./#####/...#./...#.",
    "5": "#####/#..../####./....#/....#/#...#/.###.",
    "6": "..#../.#.../#..../####./#...#/#...#/.###.",
    "7": "#####/....#/...#./..#../..#../..#../..#..",
    "8": ".###./#...#/#...#/.###./#...#/#...#/.###.",
    "9": ".###./#...#/#...#/.####/....#/...#./..#..",
    " ": "...../...../...../...../...../...../.....",
    ":": "...../..#../..#../...../..#../..#../.....",
    ".": "...../...../...../...../...../.##../.##..",
    ",": "...../...../...../...../.##../.##../.#...",
    "·": "...../...../...../..#../...../...../.....",
    "'": "..#../..#../.#.../...../...../...../.....",
    "-": "...../...../...../#####/...../...../.....",
    "!": "..#../..#../..#../..#../..#../...../..#..",
    "?": ".###./#...#/....#/...#./..#../...../..#..",
}
_GLYPH_ROWS = {ch: spec.split("/") for ch, spec in _GLYPHS.items()}


class _Font:
    def __init__(self, size_px, bold=True):
        self.size = size_px
        self.bold = bold


def font(size, bold=True, serif=False):
    # Bitmap font: serif/bold collapse to one face, bold drawn thicker.
    return _Font(size * S, bold)


class _Draw:
    def __init__(self, img):
        self.img = img
        self.w, self.h = img.size
        self.data = img.data

    def _span(self, y, xa, xb, color):
        """Fill pixels ceil(xa)..floor(xb) on row y with an RGBA color."""
        if y < 0 or y >= self.h or color is None:
            return
        x0 = max(0, math.ceil(xa))
        x1 = min(self.w - 1, math.floor(xb))
        if x1 < x0:
            return
        base = (y * self.w + x0) * 4
        n = x1 - x0 + 1
        if color[3] == 255:
            self.data[base:base + n * 4] = bytes(color) * n
        elif color[3] > 0:
            sa, inv = color[3], 255 - color[3]
            d = self.data
            for i in range(base, base + n * 4, 4):
                d[i] = (color[0] * sa + d[i] * inv) // 255
                d[i + 1] = (color[1] * sa + d[i + 1] * inv) // 255
                d[i + 2] = (color[2] * sa + d[i + 2] * inv) // 255
                d[i + 3] = sa + d[i + 3] * inv // 255

    def _rectf(self, x0, y0, x1, y1, color):
        for y in range(math.ceil(y0), math.floor(y1) + 1):
            self._span(y, x0, x1, color)

    def rectangle(self, box, fill=None, outline=None, width=1):
        x0, y0, x1, y1 = box
        self._rectf(x0, y0, x1, y1, _rgba(fill))
        if outline is not None:
            oc = _rgba(outline)
            self._rectf(x0, y0, x1, y0 + width - 1, oc)
            self._rectf(x0, y1 - width + 1, x1, y1, oc)
            self._rectf(x0, y0, x0 + width - 1, y1, oc)
            self._rectf(x1 - width + 1, y0, x1, y1, oc)

    def ellipse(self, box, fill=None, outline=None, width=1):
        x0, y0, x1, y1 = box
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
        if rx <= 0 or ry <= 0:
            return
        fc, oc = _rgba(fill), _rgba(outline)
        irx, iry = rx - width, ry - width
        for y in range(math.ceil(cy - ry), math.floor(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            if fc is not None:
                self._span(y, cx - dx, cx + dx, fc)
            if oc is not None:
                if irx > 0 and iry > 0 and abs(y - cy) <= iry:
                    ti = (y - cy) / iry
                    idx = irx * math.sqrt(max(0.0, 1 - ti * ti))
                    self._span(y, cx - dx, cx - idx, oc)
                    self._span(y, cx + idx, cx + dx, oc)
                else:
                    self._span(y, cx - dx, cx + dx, oc)

    @staticmethod
    def _rrect_interval(box, radius, y):
        x0, y0, x1, y1 = box
        if y < y0 or y > y1:
            return None
        r = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
        inset = 0.0
        if y < y0 + r:
            dy = (y0 + r) - y
            inset = r - math.sqrt(max(0.0, r * r - dy * dy))
        elif y > y1 - r:
            dy = y - (y1 - r)
            inset = r - math.sqrt(max(0.0, r * r - dy * dy))
        return (x0 + inset, x1 - inset)

    def rounded_rectangle(self, box, radius=0, fill=None, outline=None,
                          width=1):
        fc, oc = _rgba(fill), _rgba(outline)
        inner = [box[0] + width, box[1] + width,
                 box[2] - width, box[3] - width]
        for y in range(math.ceil(box[1]), math.floor(box[3]) + 1):
            iv = self._rrect_interval(box, radius, y)
            if iv is None:
                continue
            if fc is not None:
                self._span(y, iv[0], iv[1], fc)
            if oc is not None:
                iiv = self._rrect_interval(inner, max(0, radius - width), y)
                if iiv is None:
                    self._span(y, iv[0], iv[1], oc)
                else:
                    self._span(y, iv[0], iiv[0], oc)
                    self._span(y, iiv[1], iv[1], oc)

    def polygon(self, pts, fill=None, outline=None, width=1):
        fc = _rgba(fill)
        if fc is not None and len(pts) >= 3:
            ys = [p[1] for p in pts]
            edges = list(zip(pts, pts[1:] + pts[:1]))
            for y in range(math.ceil(min(ys)), math.floor(max(ys)) + 1):
                xs = []
                for (ax, ay), (bx, by) in edges:
                    if (ay <= y < by) or (by <= y < ay):
                        xs.append(ax + (y - ay) * (bx - ax) / (by - ay))
                xs.sort()
                for i in range(0, len(xs) - 1, 2):
                    self._span(y, xs[i], xs[i + 1], fc)
        if outline is not None:
            self.line(list(pts) + [pts[0]], fill=outline, width=width)

    def _disc(self, cx, cy, r, color):
        for dy in range(-math.ceil(r), math.ceil(r) + 1):
            if abs(dy) > r:
                continue
            hw = math.sqrt(max(0.0, r * r - dy * dy))
            self._span(round(cy) + dy, cx - hw, cx + hw, color)

    def line(self, pts, fill=None, width=1, joint=None):
        color = _rgba(fill)
        if color is None or len(pts) < 2:
            return
        r = width / 2
        step = max(1.0, r * 0.6)
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dist = math.hypot(bx - ax, by - ay)
            n = max(1, math.ceil(dist / step))
            for i in range(n + 1):
                t = i / n
                self._disc(ax + (bx - ax) * t, ay + (by - ay) * t, r, color)

    def arc(self, box, start, end, fill=None, width=1):
        color = _rgba(fill)
        if color is None:
            return
        x0, y0, x1, y1 = box
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
        sweep = end - start
        while sweep < 0:
            sweep += 360
        r = width / 2
        step_deg = math.degrees(max(1.0, r * 0.6) / max(rx, ry, 1))
        n = max(1, math.ceil(sweep / step_deg))
        for i in range(n + 1):
            a = math.radians(start + sweep * i / n)
            self._disc(cx + rx * math.cos(a), cy + ry * math.sin(a),
                       r, color)

    def text(self, xy, s, font=None, fill=None, anchor="mm"):
        color = _rgba(fill) or _rgba(INK)
        size = font.size if font is not None else 16 * S
        bold = font.bold if font is not None else True
        unit = size / 9.6            # 7 units tall ~= cap height 0.73em
        advance = 5.7 * unit
        width = advance * (len(s) - 1) + 5 * unit if s else 0
        height = 7 * unit
        x = xy[0] - width / 2 if anchor and "m" in anchor[0] else xy[0]
        y = xy[1] - height / 2 if anchor and len(anchor) > 1 \
            and anchor[1] == "m" else xy[1]
        extra = 0.38 * unit if bold else 0.05 * unit
        for ci, ch in enumerate(s):
            rows = _GLYPH_ROWS.get(ch, _GLYPH_ROWS["?"])
            gx = x + ci * advance
            for ri, row in enumerate(rows):
                gy = y + ri * unit
                for col, cell in enumerate(row):
                    if cell == "#":
                        px = gx + col * unit
                        self._rectf(px, gy, px + unit + extra - 0.01,
                                    gy + unit - 0.01, color)


class ImageDraw:
    @staticmethod
    def Draw(img, mode=None):
        return _Draw(img)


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
    c.ellipse([cx - 58, hy + 178, cx + 58, hy + 222], (246, 198, 74),
              INK, 4)
    c.text((cx, hy + 201), "BISCUIT", font(21), INK)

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
