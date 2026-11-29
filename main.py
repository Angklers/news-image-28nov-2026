#!/usr/bin/env python3
"""THE WORLD IN ONE DAY -- Saturday, 28 November 2026 (v2).

Draws a newspaper front page summing up 28 November 2026's world
news in one image: 36 dated stories, 10 regions, 13 drawn scenes,
a world map with numbered pins, a UTC timeline, a date check and
a "how sure" legend.

Written from scratch. Standard library only. No network, no clock,
no randomness: two runs write byte-identical files.

Technique (same approach as our own v1, new implementation):
hand-rolled PNG encoder, hand-designed STROKE font (glyphs are
line segments in the style of a Hershey simplex font -- designed
here, not copied), code-drawn scenes from rectangles, lines,
circles and polygons. Rendered at 2x and box-downsampled to
1024x1024 (supersampling).
"""

import binascii
import math
import os
import struct
import zlib

SS = 2                      # supersampling factor
OUT_W = 1024
OUT_H = 1024
W = OUT_W * SS              # 2048
H = OUT_H * SS              # 2048

PAPER = (248, 244, 236)
INK = (28, 28, 28)
NAVY = (18, 42, 66)
RED = (176, 30, 36)
WHITE = (255, 255, 255)
MUTE = (105, 100, 92)
TAN = (212, 198, 168)
CARD_BG = (255, 255, 255)
SKY = (205, 226, 240)
SEA = (47, 111, 159)
LAND = (198, 214, 176)
OCEAN = (178, 214, 232)

GREEN = (30, 122, 62)
BLUE = (32, 80, 128)
AMBER = (168, 110, 18)
PURPLE = (106, 76, 147)

BADGE = {"CONFIRMED": GREEN, "REPORTED": BLUE, "CLAIM": AMBER,
         "ONGOING": PURPLE}

REGION_COLORS = {
    "EUROPE": (31, 78, 121),
    "MIDDLE EAST": (169, 50, 38),
    "NORTH AMERICA": (17, 120, 100),
    "SOUTH ASIA": (108, 52, 131),
    "EAST ASIA": (202, 111, 30),
    "SE ASIA": (125, 102, 8),
    "OCEANIA": (30, 132, 73),
    "AFRICA": (126, 81, 9),
    "LATIN AMERICA": (46, 134, 193),
    "WORLD": (93, 109, 126),
}

# ------------------------------------------------------------- stroke font
# Glyphs designed here: each glyph is (advance-width, strokes) where a
# stroke is a polyline "x,y x,y ..." on a 10-wide grid. Cap height is
# 14 units (y 0..14, baseline 14); lowercase x-height top is y 4;
# descenders reach y 18. Rendered x is compressed by XSCALE so the
# font reads as a condensed newspaper face.
XSCALE = 0.78
FONT_RAW = {
    'A': (10, "1,14 5,0 9,14;3,9 7,9"),
    'B': (10, "1,0 1,14 7,14 9,12 9,9 7,7 1,7;1,0 7,0 9,2 9,5 7,7"),
    'C': (10, "9,3 7,0 3,0 1,2 1,12 3,14 7,14 9,11"),
    'D': (10, "1,0 1,14 7,14 9,11 9,3 7,0 1,0"),
    'E': (10, "9,0 1,0 1,14 9,14;1,7 6,7"),
    'F': (10, "9,0 1,0 1,14;1,7 6,7"),
    'G': (10, "9,3 7,0 3,0 1,2 1,12 3,14 7,14 9,12 9,8 6,8"),
    'H': (10, "1,0 1,14;9,0 9,14;1,7 9,7"),
    'I': (5, "5,0 5,14;2,0 8,0;2,14 8,14"),
    'J': (10, "9,0 9,11 7,14 3,14;4,0 9,0"),
    'K': (10, "1,0 1,14;9,0 1,8;4,6 9,14"),
    'L': (10, "1,0 1,14 9,14"),
    'M': (12, "1,14 1,0 6,8 11,0 11,14"),
    'N': (11, "1,14 1,0 10,14 10,0"),
    'O': (10, "5,0 8,1 9,4 9,10 8,13 5,14 2,13 1,10 1,4 2,1 5,0"),
    'P': (10, "1,14 1,0 7,0 9,2 9,6 7,8 1,8"),
    'Q': (10, "5,0 8,1 9,4 9,10 8,13 5,14 2,13 1,10 1,4 2,1 5,0;6,11 9,14"),
    'R': (10, "1,14 1,0 7,0 9,2 9,6 7,8 1,8;5,8 9,14"),
    'S': (10, "9,2 7,0 3,0 1,2 1,5 3,7 7,7 9,9 9,12 7,14 3,14 1,12"),
    'T': (10, "1,0 9,0;5,0 5,14"),
    'U': (10, "1,0 1,11 3,14 7,14 9,11 9,0"),
    'V': (10, "1,0 5,14 9,0"),
    'W': (12, "1,0 3,14 6,7 9,14 11,0"),
    'X': (10, "1,0 9,14;9,0 1,14"),
    'Y': (10, "1,0 5,7 9,0;5,7 5,14"),
    'Z': (10, "1,0 9,0 1,14 9,14"),
    'a': (9, "9,4 9,14;2,7 4,5 7,5 9,7 9,11 7,13 4,13 2,11"),
    'b': (9, "1,0 1,14;1,9 3,5 7,5 9,8 9,11 7,14 3,14 1,11"),
    'c': (9, "9,6 7,4 3,4 1,6 1,11 3,14 7,14 9,12"),
    'd': (9, "9,0 9,14;9,9 7,5 3,5 1,8 1,11 3,14 7,14 9,11"),
    'e': (9, "9,9 9,6 7,4 3,4 1,6 1,11 3,14 7,14 9,12;1,9 9,9"),
    'f': (7, "3,14 3,4 4,1 7,0;2,7 7,7"),
    'g': (9, "2,7 4,5 7,5 9,7 9,11 7,13 4,13 2,11;9,5 9,15 7,18 3,18"),
    'h': (9, "1,0 1,14;1,8 3,5 7,5 9,7 9,14"),
    'i': (5, "5,5 5,14;5,1 5,2"),
    'j': (5, "7,5 7,15 5,18 2,18;7,1 7,2"),
    'k': (9, "1,0 1,14;9,5 1,9;3,7 9,14"),
    'l': (5, "5,0 5,14;5,14 7,14"),
    'm': (13, "1,14 1,5 3,4 5,5 5,14;5,6 7,4 9,5 9,14;9,6 11,4 13,5 13,14"),
    'n': (9, "1,14 1,5 3,4 7,4 9,6 9,14"),
    'o': (9, "3,5 5,4 7,5 9,7 9,11 7,13 5,14 3,13 1,11 1,7 3,5"),
    'p': (9, "1,4 1,18;1,9 3,5 7,5 9,8 9,11 7,14 3,14 1,11"),
    'q': (9, "9,4 9,18;9,9 7,5 3,5 1,8 1,11 3,14 7,14 9,11"),
    'r': (9, "1,14 1,5;1,8 3,5 6,5 8,7"),
    's': (9, "9,6 7,4 3,4 1,6 1,8 3,10 7,10 9,12 9,13 7,14 3,14 1,12"),
    't': (7, "5,0 5,14;3,5 7,5;5,14 7,14 8,12"),
    'u': (9, "1,5 1,11 3,14 7,14 9,11 9,5"),
    'v': (9, "1,5 5,14 9,5"),
    'w': (13, "1,5 3,14 6,8 9,14 12,5"),
    'x': (9, "1,5 9,14;9,5 1,14"),
    'y': (9, "1,5 5,12 9,5;5,12 4,16 2,18"),
    'z': (9, "1,5 9,5 1,14 9,14"),
    '0': (10, "5,0 8,1 9,4 9,10 8,13 5,14 2,13 1,10 1,4 2,1 5,0"),
    '1': (5, "3,4 5,0 5,14;2,14 8,14"),
    '2': (10, "2,3 4,0 7,0 9,2 9,5 7,8 1,14 9,14"),
    '3': (10, "1,0 7,0 9,2 9,5 7,7 4,7;7,7 9,9 9,12 7,14 1,14"),
    '4': (10, "7,0 7,14;1,9 8,9;7,0 1,9"),
    '5': (10, "9,0 1,0 1,7 7,7 9,9 9,12 7,14 3,14 1,12"),
    '6': (10, "9,2 7,0 3,0 1,3 1,11 3,14 7,14 9,11 9,8 7,6 3,6 1,8"),
    '7': (10, "1,0 9,0 5,14"),
    '8': (10, "3,1 5,0 7,1 8,3 8,5 7,7 5,7 3,7 2,5 2,3 3,1;5,7 7,8 8,10 8,12 7,14 3,14 2,12 2,10 3,8 5,7"),
    '9': (10, "2,9 1,5 3,1 6,0 8,2 9,5 9,11 7,14 3,14;2,8 5,6 8,6"),
    ' ': (5, ""),
    '.': (5, "2,13 4,13"),
    ',': (5, "2,12 4,12 4,14 2,16"),
    ':': (5, "2,4 4,4;2,10 4,10"),
    ';': (5, "2,4 4,4;2,10 4,10 3,13 2,16"),
    "'": (5, "3,0 2,3"),
    '"': (7, "2,0 2,3;5,0 5,3"),
    '-': (7, "1,7 6,7"),
    '\u2014': (12, "1,7 11,7"),
    '\u00b7': (5, "2,6 4,6"),
    '!': (5, "3,0 3,10;3,12 3,13"),
    '?': (8, "2,3 3,0 6,0 8,2 8,5 6,7 4,7 4,9;4,12 4,13"),
    '/': (7, "6,0 1,14"),
    '(': (5, "4,0 2,3 2,11 4,14"),
    ')': (5, "1,0 3,3 3,11 1,14"),
    '[': (5, "4,0 1,0 1,14 4,14"),
    ']': (5, "1,0 4,0 4,14 1,14"),
    '%': (11, "7,0 2,14;2,2 3,1 4,1 5,2 5,4 4,5 3,5 2,4 2,2;7,9 8,8 9,8 10,9 10,11 9,12 8,12 7,11 7,9"),
    '+': (9, "1,7 8,7;4,3 4,11"),
    '=': (9, "1,5 8,5;1,10 8,10"),
    '$': (9, "8,3 6,1 3,1 1,3 1,5 3,7 7,7 8,9 8,12 6,14 3,14 1,12;4,0 4,14"),
}

FONT = {}
for _ch, (_w, _s) in FONT_RAW.items():
    _strokes = []
    for _st in _s.split(";"):
        _st = _st.strip()
        if not _st:
            continue
        _pts = []
        for _p in _st.split(" "):
            _a, _b = _p.split(",")
            _pts.append((int(_a), int(_b)))
        _strokes.append(_pts)
    FONT[_ch] = (_w, _strokes)


def glyph_advance(ch, unit):
    w, _ = FONT.get(ch, (5, []))
    return (w * XSCALE + 1.2) * unit


def text_w(s, size):
    unit = size / 14.0
    return sum(glyph_advance(ch, unit) for ch in s)


# ------------------------------------------------------------- canvas ----
buf = bytearray(W * H * 3)


def fill_rect(x, y, w, h, c):
    x0 = max(0, int(x))
    y0 = max(0, int(y))
    x1 = min(W, int(x + w))
    y1 = min(H, int(y + h))
    if x1 <= x0 or y1 <= y0:
        return
    r, g, b = c
    for yy in range(y0, y1):
        base = (yy * W + x0) * 3
        for xx in range(x0, x1):
            i = base + (xx - x0) * 3
            buf[i] = r
            buf[i + 1] = g
            buf[i + 2] = b


def hline(x, y, w, c, t=1):
    fill_rect(x, y - t // 2, w, t, c)


def vline(x, y, h, c, t=1):
    fill_rect(x - t // 2, y, t, h, c)


def frame(x, y, w, h, c, t=3):
    fill_rect(x, y, w, t, c)
    fill_rect(x, y + h - t, w, t, c)
    fill_rect(x, y, t, h, c)
    fill_rect(x + w - t, y, t, h, c)


def _stamp(x, y, t, r, g, b):
    h2 = t // 2
    x0 = max(0, x - h2)
    y0 = max(0, y - h2)
    x1 = min(W, x - h2 + t)
    y1 = min(H, y - h2 + t)
    for yy in range(y0, y1):
        base = (yy * W + x0) * 3
        for xx in range(x0, x1):
            i = base + (xx - x0) * 3
            buf[i] = r
            buf[i + 1] = g
            buf[i + 2] = b


def line(x0, y0, x1, y1, c, t=1):
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    r, g, b = c
    t = max(1, int(t))
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    x, y = x0, y0
    while True:
        _stamp(x, y, t, r, g, b)
        if x == x1 and y == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x += sx
        if e2 <= dx:
            err += dx
            y += sy


def polyline(pts, c, t=1, closed=False):
    if len(pts) < 2:
        return
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], c, t)
    if closed:
        line(pts[-1][0], pts[-1][1], pts[0][0], pts[0][1], c, t)


def poly_fill(pts, c):
    if len(pts) < 3:
        return
    ys = [p[1] for p in pts]
    y0 = max(0, int(min(ys)))
    y1 = min(H, int(max(ys)) + 1)
    n = len(pts)
    for y in range(y0, y1):
        xs = []
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                if y2p != y1p:
                    xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            fill_rect(int(xs[k]), y, max(1, int(xs[k + 1]) - int(xs[k])), 1, c)


def circle_fill(cx, cy, r, c):
    r = int(r)
    for dy in range(-r, r + 1):
        dx = int(math.isqrt(max(0, r * r - dy * dy)))
        fill_rect(cx - dx, cy + dy, 2 * dx + 1, 1, c)


def circle_outline(cx, cy, r, c, t=3):
    steps = max(28, int(r * 4))
    pts = []
    for i in range(steps + 1):
        a = 2.0 * math.pi * i / steps
        pts.append((cx + int(r * math.cos(a)), cy + int(r * math.sin(a))))
    polyline(pts, c, t)


def arc(cx, cy, rx, ry, a0, a1, c, t=3, steps=36):
    pts = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pts.append((cx + int(rx * math.cos(a)), cy + int(ry * math.sin(a))))
    polyline(pts, c, t)


# --------------------------------------------------------------- text ----
def draw_glyph(ch, x, y_top, size, c, weight):
    w, strokes = FONT.get(ch, (5, []))
    unit = size / 14.0
    for pts in strokes:
        sp = [(x + px * XSCALE * unit, y_top + py * unit) for px, py in pts]
        polyline(sp, c, weight)


def draw_text(s, x, y, size, c, align="left", bold=False):
    """Draw text; y is the top of the cap height. Returns pixel width."""
    weight = max(2, int(size * 0.16)) if bold else max(2, int(size * 0.10))
    w = text_w(s, size)
    if align == "center":
        x -= w / 2
    elif align == "right":
        x -= w
    cx = x
    unit = size / 14.0
    for ch in s:
        draw_glyph(ch, cx, y, size, c, weight)
        cx += glyph_advance(ch, unit)
    return w


def fit_size(s, size, max_w, min_size=8):
    while size > min_size and text_w(s, size) > max_w:
        size -= 1
    return size


def wrap(s, size, max_w):
    words = s.split(" ")
    lines = []
    cur = ""
    for w in words:
        trial = (cur + " " + w).strip()
        if text_w(trial, size) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_para(s, x, y, size, c, max_w, lh, bold=False, max_lines=None):
    lines = wrap(s, size, max_w)
    if max_lines is not None:
        lines = lines[:max_lines]
    for i, ln in enumerate(lines):
        draw_text(ln, x, y + i * lh, size, c, bold=bold)
    return len(lines)

# -------------------------------------------------------------- scenes ----
def scene_sky(x, y, w, h, c):
    fill_rect(x, y, w, h, c)


def scene_vote(x, y, w, h):
    scene_sky(x, y, w, h, (207, 228, 242))
    circle_fill(x + int(w * 0.82), y + int(h * 0.22), int(h * 0.13), (240, 200, 90))
    # skyline
    for i, bh in enumerate((0.30, 0.45, 0.36, 0.52, 0.40)):
        bx = x + int(w * (0.05 + i * 0.13))
        fill_rect(bx, y + h - int(h * bh) - int(h * 0.18), int(w * 0.10),
                  int(h * bh), (120, 140, 165))
    fill_rect(x, y + int(h * 0.82), w, int(h * 0.18), (232, 220, 195))
    # ballot box
    bx, by, bw, bh = x + int(w * 0.08), y + int(h * 0.30), int(w * 0.34), int(h * 0.48)
    fill_rect(bx, by, bw, bh, WHITE)
    frame(bx, by, bw, bh, INK, 4)
    fill_rect(bx + int(bw * 0.18), by + int(bh * 0.12), int(bw * 0.64), 5, INK)
    fill_rect(bx + int(bw * 0.30), by - int(h * 0.16), int(bw * 0.40), int(h * 0.18),
              PAPER)
    frame(bx + int(bw * 0.30), by - int(h * 0.16), int(bw * 0.40), int(h * 0.18),
          INK, 3)
    # red check above the box
    line(bx + int(bw * 0.55), by - int(h * 0.30), bx + int(bw * 0.78),
         by - int(h * 0.08), RED, 7)
    line(bx + int(bw * 0.78), by - int(h * 0.08), bx + int(bw * 1.15),
         by - int(h * 0.48), RED, 7)
    # result bars
    for i, (bh, col) in enumerate(((0.30, BLUE), (0.42, RED), (0.24, (90, 130, 90)))):
        bx2 = x + int(w * (0.56 + i * 0.14))
        fill_rect(bx2, y + int(h * 0.78) - int(h * bh), int(w * 0.09),
                  int(h * bh), col)


def scene_blast(x, y, w, h, dusk=False):
    scene_sky(x, y, w, h, (232, 201, 168) if dusk else (238, 214, 180))
    fill_rect(x, y + int(h * 0.72), w, int(h * 0.28), (190, 175, 150))
    # building
    bx, by, bw, bh = x + int(w * 0.10), y + int(h * 0.42), int(w * 0.38), int(h * 0.32)
    fill_rect(bx, by, bw, bh, (245, 240, 228))
    frame(bx, by, bw, bh, INK, 4)
    line(bx, by, bx + bw // 2, by - int(h * 0.14), INK, 4)
    line(bx + bw // 2, by - int(h * 0.14), bx + bw, by, INK, 4)
    for i in range(2):
        for j in range(2):
            fill_rect(bx + int(bw * (0.16 + j * 0.45)), by + int(bh * (0.18 + i * 0.42)),
                      int(bw * 0.22), int(bh * 0.24), (90, 120, 150))
    # explosion burst
    cx, cy = x + int(w * 0.68), y + int(h * 0.38)
    for k in range(10):
        a = 2.0 * math.pi * k / 10
        line(cx + int(h * 0.10 * math.cos(a)), cy + int(h * 0.10 * math.sin(a)),
             cx + int(h * 0.34 * math.cos(a)), cy + int(h * 0.34 * math.sin(a)),
             RED if k % 2 == 0 else (230, 160, 40), 6)
    circle_fill(cx, cy, int(h * 0.11), (240, 190, 60))
    circle_fill(cx, cy, int(h * 0.06), RED)
    # smoke
    for sx, sy, sr in ((0.55, 0.22, 0.09), (0.72, 0.16, 0.11), (0.85, 0.28, 0.08)):
        circle_fill(x + int(w * sx), y + int(h * sy), int(h * sr), (150, 145, 135))


def scene_skywar(x, y, w, h, intercept=False):
    scene_sky(x, y, w, h, (22, 40, 63))
    for sx, sy in ((0.12, 0.15), (0.30, 0.08), (0.55, 0.18), (0.78, 0.10), (0.92, 0.25),
                   (0.45, 0.30), (0.08, 0.45)):
        circle_fill(x + int(w * sx), y + int(h * sy), 3, (220, 225, 235))
    # moon
    circle_fill(x + int(w * 0.86), y + int(h * 0.20), int(h * 0.10), (235, 230, 200))
    # drones
    for dx, dy, s in ((0.28, 0.45, 1.0), (0.52, 0.30, 0.8), (0.68, 0.55, 0.9)):
        cx, cy = x + int(w * dx), y + int(h * dy)
        d = int(h * 0.16 * s)
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            line(cx, cy, cx + sx * d, cy + sy * d, (200, 205, 215), 4)
            circle_outline(cx + sx * d, cy + sy * d, int(h * 0.07), (200, 205, 215), 3)
        fill_rect(cx - int(h * 0.08), cy - int(h * 0.05), int(h * 0.16), int(h * 0.10),
                  (220, 225, 235))
        circle_fill(cx, cy, 4, RED)
    # missile trail
    arc(x + int(w * 0.10), y + int(h * 0.95), int(w * 0.55), int(h * 0.85),
        -1.4, -0.5, (240, 200, 90), 4)
    if intercept:
        bx, by = x + int(w * 0.78), y + int(h * 0.28)
        for k in range(8):
            a = 2.0 * math.pi * k / 8
            line(bx + int(h * 0.08 * math.cos(a)), by + int(h * 0.08 * math.sin(a)),
                 bx + int(h * 0.26 * math.cos(a)), by + int(h * 0.26 * math.sin(a)),
                 (240, 200, 90), 5)
        circle_fill(bx, by, int(h * 0.07), (250, 220, 120))
    # ground
    fill_rect(x, y + int(h * 0.86), w, int(h * 0.14), (40, 60, 45))


def scene_clinic(x, y, w, h):
    scene_sky(x, y, w, h, (217, 236, 245))
    fill_rect(x, y + int(h * 0.78), w, int(h * 0.22), (140, 180, 120))
    # clinic building
    bx, by, bw, bh = x + int(w * 0.14), y + int(h * 0.30), int(w * 0.72), int(h * 0.50)
    fill_rect(bx, by, bw, bh, WHITE)
    frame(bx, by, bw, bh, INK, 4)
    fill_rect(bx, by, bw, int(h * 0.08), (200, 60, 60))
    # red cross sign
    cx, cy = bx + bw // 2, by + int(bh * 0.38)
    u = int(h * 0.07)
    fill_rect(cx - u // 2, cy - int(u * 1.4), u, int(u * 2.8), RED)
    fill_rect(cx - int(u * 1.4), cy - u // 2, int(u * 2.8), u, RED)
    # door + windows
    fill_rect(bx + int(bw * 0.44), by + int(bh * 0.62), int(bw * 0.12), int(bh * 0.38),
              (60, 90, 120))
    for j in (0.12, 0.72):
        fill_rect(bx + int(bw * j), by + int(bh * 0.62), int(bw * 0.12),
                  int(bh * 0.26), (150, 190, 220))
    # tree
    circle_fill(x + int(w * 0.90), y + int(h * 0.55), int(h * 0.10), (60, 130, 70))
    fill_rect(x + int(w * 0.89), y + int(h * 0.62), int(w * 0.02), int(h * 0.16),
              (110, 80, 50))


def scene_city(x, y, w, h):
    scene_sky(x, y, w, h, (219, 231, 240))
    # skyline
    for i, bh in enumerate((0.42, 0.60, 0.50, 0.68, 0.46, 0.55)):
        bx = x + int(w * (0.03 + i * 0.16))
        fill_rect(bx, y + int(h * 0.78) - int(h * bh), int(w * 0.13), int(h * bh),
                  (110, 135, 160) if i % 2 else (90, 115, 145))
        for wy in range(3):
            fill_rect(bx + int(w * 0.03), y + int(h * 0.78) - int(h * bh) + 8 + wy * 12,
                      int(w * 0.07), 4, (230, 235, 240))
    fill_rect(x, y + int(h * 0.78), w, int(h * 0.22), (232, 220, 195))
    # result bars
    for i, (bh, col) in enumerate(((0.34, BLUE), (0.52, RED), (0.20, (120, 120, 120)))):
        bx2 = x + int(w * (0.18 + i * 0.26))
        fill_rect(bx2, y + int(h * 0.74) - int(h * bh), int(w * 0.16), int(h * bh), col)


def scene_sport(x, y, w, h, kind="ball"):
    scene_sky(x, y, w, h, (214, 232, 214))
    fill_rect(x, y + int(h * 0.68), w, int(h * 0.32), (110, 175, 100))
    hline(x, y + int(h * 0.68), w, WHITE, 4)
    if kind == "ball":
        cx, cy = x + int(w * 0.50), y + int(h * 0.36)
        r = int(h * 0.26)
        circle_fill(cx, cy, r, (250, 245, 220))
        circle_outline(cx, cy, r, INK, 4)
        arc(cx - r, cy, int(r * 0.55), int(r * 0.9), -1.2, 1.2, INK, 4)
        arc(cx + r, cy, int(r * 0.55), int(r * 0.9), math.pi - 1.2, math.pi + 1.2,
            INK, 4)
        # court lines
        line(x + int(w * 0.08), y + int(h * 0.80), x + int(w * 0.92), y + int(h * 0.80),
             WHITE, 4)
    else:  # trophy
        cx, cy = x + int(w * 0.50), y + int(h * 0.34)
        cup_w, cup_h = int(w * 0.30), int(h * 0.34)
        fill_rect(cx - cup_w // 2, cy - cup_h // 2, cup_w, cup_h, (230, 190, 60))
        frame(cx - cup_w // 2, cy - cup_h // 2, cup_w, cup_h, (150, 110, 20), 4)
        arc(cx - cup_w // 2, cy, int(w * 0.07), int(h * 0.10), math.pi / 2,
            math.pi * 3 / 2, (200, 160, 40), 5)
        arc(cx + cup_w // 2, cy, int(w * 0.07), int(h * 0.10), -math.pi / 2,
            math.pi / 2, (200, 160, 40), 5)
        fill_rect(cx - int(w * 0.03), cy + cup_h // 2, int(w * 0.06), int(h * 0.12),
                  (200, 160, 40))
        fill_rect(cx - int(w * 0.12), cy + cup_h // 2 + int(h * 0.12), int(w * 0.24),
                  int(h * 0.05), (200, 160, 40))
        circle_fill(x + int(w * 0.20), y + int(h * 0.62), int(h * 0.09), WHITE)
        circle_outline(x + int(w * 0.20), y + int(h * 0.62), int(h * 0.09), INK, 3)
        circle_fill(x + int(w * 0.82), y + int(h * 0.60), int(h * 0.08), WHITE)
        circle_outline(x + int(w * 0.82), y + int(h * 0.60), int(h * 0.08), INK, 3)


def scene_market(x, y, w, h):
    fill_rect(x, y, w, h, (250, 246, 236))
    for i, bh in enumerate((0.22, 0.34, 0.30, 0.46, 0.62)):
        bx = x + int(w * (0.08 + i * 0.17))
        col = RED if i == 4 else (BLUE if i % 2 else (60, 140, 90))
        fill_rect(bx, y + int(h * 0.82) - int(h * bh), int(w * 0.11), int(h * bh), col)
    hline(x, y + int(h * 0.82), w, INK, 4)
    line(x + int(w * 0.10), y + int(h * 0.55), x + int(w * 0.88), y + int(h * 0.14),
         INK, 5)
    line(x + int(w * 0.88), y + int(h * 0.14), x + int(w * 0.76), y + int(h * 0.14),
         INK, 5)
    line(x + int(w * 0.88), y + int(h * 0.14), x + int(w * 0.88), y + int(h * 0.26),
         INK, 5)
    draw_text("$", x + int(w * 0.06), y + int(h * 0.06), int(h * 0.30), GREEN, bold=True)


def scene_quake(x, y, w, h):
    scene_sky(x, y, w, h, (233, 226, 208))
    # mountains
    poly_fill([(x, y + int(h * 0.75)), (x + int(w * 0.28), y + int(h * 0.30)),
               (x + int(w * 0.52), y + int(h * 0.75))], (140, 120, 95))
    poly_fill([(x + int(w * 0.40), y + int(h * 0.75)),
               (x + int(w * 0.68), y + int(h * 0.22)),
               (x + int(w * 0.98), y + int(h * 0.75))], (110, 95, 75))
    poly_fill([(x + int(w * 0.60), y + int(h * 0.40)),
               (x + int(w * 0.68), y + int(h * 0.22)),
               (x + int(w * 0.76), y + int(h * 0.40))], (245, 245, 240))
    fill_rect(x, y + int(h * 0.75), w, int(h * 0.25), (190, 170, 140))
    # seismic zigzag
    pts = []
    for i in range(13):
        px = x + int(w * (0.04 + i * 0.075))
        py = y + int(h * 0.52) + (int(h * 0.16) if i % 2 else -int(h * 0.10))
        if i in (5, 6):
            py = y + int(h * 0.52) + (int(h * 0.26) if i == 5 else -int(h * 0.24))
        pts.append((px, py))
    polyline(pts, RED, 5)
    # ground cracks
    line(x + int(w * 0.15), y + int(h * 0.82), x + int(w * 0.30), y + int(h * 0.95),
         INK, 4)
    line(x + int(w * 0.30), y + int(h * 0.95), x + int(w * 0.42), y + int(h * 0.86),
         INK, 4)


def scene_ship(x, y, w, h):
    scene_sky(x, y, w, h, (207, 227, 242))
    circle_fill(x + int(w * 0.84), y + int(h * 0.18), int(h * 0.11), (240, 200, 90))
    fill_rect(x, y + int(h * 0.62), w, int(h * 0.38), SEA)
    for i in range(4):
        arc(x + int(w * (0.05 + i * 0.28)), y + int(h * 0.72), int(w * 0.12),
            int(h * 0.07), math.pi, 2 * math.pi, WHITE, 4)
    # hull
    poly_fill([(x + int(w * 0.10), y + int(h * 0.52)),
               (x + int(w * 0.88), y + int(h * 0.52)),
               (x + int(w * 0.82), y + int(h * 0.68)),
               (x + int(w * 0.16), y + int(h * 0.68))], (40, 45, 55))
    # containers
    for i, col in enumerate(((200, 60, 50), (60, 120, 180), (230, 170, 40), (70, 150, 90))):
        fill_rect(x + int(w * (0.16 + i * 0.16)), y + int(h * 0.36),
                  int(w * 0.13), int(h * 0.16), col)
        frame(x + int(w * (0.16 + i * 0.16)), y + int(h * 0.36), int(w * 0.13),
              int(h * 0.16), INK, 3)
    # bridge + mast
    fill_rect(x + int(w * 0.80), y + int(h * 0.34), int(w * 0.09), int(h * 0.18), WHITE)
    frame(x + int(w * 0.80), y + int(h * 0.34), int(w * 0.09), int(h * 0.18), INK, 3)
    line(x + int(w * 0.84), y + int(h * 0.34), x + int(w * 0.84), y + int(h * 0.18),
         INK, 4)
    circle_fill(x + int(w * 0.76), y + int(h * 0.20), int(h * 0.06), (150, 150, 150))
    circle_fill(x + int(w * 0.80), y + int(h * 0.14), int(h * 0.07), (150, 150, 150))


def scene_parade(x, y, w, h):
    scene_sky(x, y, w, h, (188, 217, 239))
    # buildings both sides
    for bx, bh in ((0.02, 0.55), (0.12, 0.70), (0.82, 0.62), (0.90, 0.50)):
        fill_rect(x + int(w * bx), y + int(h * 0.78) - int(h * bh), int(w * 0.08),
                  int(h * bh), (120, 130, 145))
    fill_rect(x, y + int(h * 0.78), w, int(h * 0.22), (150, 150, 150))
    hline(x, y + int(h * 0.78), w, WHITE, 4)
    # big balloon
    bx, by = x + int(w * 0.50), y + int(h * 0.30)
    circle_fill(bx, by, int(h * 0.24), RED)
    circle_fill(bx - int(h * 0.07), by - int(h * 0.07), int(h * 0.07),
                (220, 90, 90))
    line(bx, by + int(h * 0.24), bx + int(w * 0.04), y + int(h * 0.62), INK, 3)
    # small balloons
    for sx, sy, col in ((0.28, 0.22, (240, 200, 60)), (0.74, 0.16, (60, 140, 200)),
                        (0.66, 0.42, (90, 180, 90))):
        circle_fill(x + int(w * sx), y + int(h * sy), int(h * 0.08), col)
    # confetti
    for sx, sy, col in ((0.15, 0.30, RED), (0.35, 0.55, (240, 200, 60)),
                        (0.85, 0.35, BLUE), (0.60, 0.60, RED), (0.22, 0.62, (90, 180, 90)),
                        (0.90, 0.55, (240, 200, 60))):
        fill_rect(x + int(w * sx), y + int(h * sy), 7, 7, col)


SCENES = {
    "vote": scene_vote,
    "blast": lambda x, y, w, h: scene_blast(x, y, w, h, dusk=False),
    "blast_dusk": lambda x, y, w, h: scene_blast(x, y, w, h, dusk=True),
    "skywar": lambda x, y, w, h: scene_skywar(x, y, w, h, intercept=False),
    "intercept": lambda x, y, w, h: scene_skywar(x, y, w, h, intercept=True),
    "clinic": scene_clinic,
    "city": scene_city,
    "ball": lambda x, y, w, h: scene_sport(x, y, w, h, kind="ball"),
    "trophy": lambda x, y, w, h: scene_sport(x, y, w, h, kind="cup"),
    "market": scene_market,
    "quake": scene_quake,
    "ship": scene_ship,
    "parade": scene_parade,
}


# ------------------------------------------------------------ world map ----
# Simplified coastline polygons, drawn from a rough lat/lon sketch made
# for this page (equirectangular, lon -180..180, lat 72..-58).
LAND_POLYS = [
    [(-168, 66), (-150, 70), (-135, 69), (-125, 71), (-110, 68), (-95, 69),
     (-85, 66), (-82, 62), (-78, 62), (-70, 62), (-65, 60), (-60, 55),
     (-55, 52), (-60, 47), (-65, 44), (-70, 42), (-74, 39), (-76, 35),
     (-80, 32), (-81, 26), (-84, 30), (-90, 21), (-94, 17), (-97, 16),
     (-102, 18), (-105, 20), (-110, 23), (-114, 28), (-117, 33), (-122, 37),
     (-124, 42), (-124, 48), (-130, 54), (-140, 60), (-150, 59), (-158, 58),
     (-162, 55), (-168, 66)],
    [(-58, 64), (-52, 60), (-44, 60), (-40, 64), (-32, 68), (-22, 70),
     (-25, 74), (-40, 76), (-55, 76), (-58, 70)],
    [(-79, 9), (-77, 8), (-72, 11), (-64, 10), (-60, 8), (-54, 6), (-51, 4),
     (-50, 0), (-44, -3), (-38, -5), (-35, -8), (-37, -13), (-39, -17),
     (-41, -22), (-48, -26), (-52, -32), (-58, -35), (-62, -39), (-65, -41),
     (-68, -47), (-70, -52), (-74, -54), (-73, -45), (-73, -37), (-71, -30),
     (-70, -20), (-75, -15), (-80, -6), (-81, -1), (-80, 4), (-79, 9)],
    [(30, 70), (40, 68), (50, 69), (60, 70), (70, 72), (80, 73), (90, 75),
     (100, 77), (110, 74), (120, 73), (130, 72), (140, 72), (150, 70),
     (160, 69), (170, 66), (178, 65), (170, 60), (162, 56), (158, 52),
     (150, 45), (142, 40), (140, 35), (135, 34), (130, 32), (127, 35),
     (124, 39), (121, 32), (120, 25), (115, 22), (110, 20), (108, 15),
     (105, 9), (103, 5), (100, 7), (98, 12), (94, 17), (92, 21), (88, 22),
     (85, 19), (80, 13), (77, 8), (75, 12), (72, 20), (68, 23), (64, 25),
     (60, 25), (57, 26), (54, 27), (51, 29), (48, 30), (44, 29), (41, 28),
     (39, 24), (37, 18), (35, 14), (33, 12), (30, 10), (28, 14), (30, 20),
     (33, 28), (35, 36), (33, 42), (30, 46), (28, 50), (30, 55), (28, 60),
     (30, 70)],
    [(-10, 36), (-9, 38), (-9, 43), (-2, 44), (-1, 46), (-4, 48), (-2, 50),
     (0, 51), (3, 52), (5, 53), (8, 55), (8, 57), (10, 58), (12, 56),
     (18, 56), (21, 55), (23, 58), (24, 59), (27, 60), (30, 62), (30, 65),
     (28, 69), (25, 71), (30, 70), (35, 67), (40, 67), (44, 66), (40, 63),
     (38, 60), (35, 58), (32, 55), (30, 52), (28, 48), (28, 45), (26, 43),
     (23, 40), (22, 38), (19, 40), (16, 40), (12, 42), (8, 44), (4, 43),
     (0, 40), (-2, 37), (-6, 36), (-10, 36)],
    [(-17, 15), (-16, 20), (-13, 27), (-10, 31), (-6, 34), (-1, 35), (5, 37),
     (10, 37), (11, 34), (15, 32), (20, 32), (25, 32), (30, 31), (32, 31),
     (34, 28), (35, 24), (37, 20), (39, 16), (41, 12), (44, 11), (48, 11),
     (51, 12), (51, 10), (46, 5), (42, 0), (40, -5), (38, -10), (35, -16),
     (33, -22), (32, -28), (29, -32), (26, -34), (20, -35), (17, -32),
     (15, -27), (12, -18), (12, -12), (9, -1), (9, 4), (4, 6), (-3, 5),
     (-8, 5), (-13, 8), (-17, 12), (-17, 15)],
    [(113, -22), (114, -28), (115, -32), (115, -35), (120, -34), (124, -33),
     (129, -32), (132, -32), (135, -35), (137, -35), (140, -38), (142, -39),
     (145, -38), (147, -39), (150, -37), (152, -32), (153, -27), (151, -24),
     (149, -20), (146, -19), (143, -15), (142, -11), (141, -13), (138, -15),
     (136, -12), (135, -15), (132, -12), (130, -13), (127, -14), (125, -15),
     (122, -17), (120, -20), (117, -20), (114, -22), (113, -22)],
    [(-5, 50), (-3, 53), (-5, 56), (-3, 58), (-1, 57), (0, 53), (1, 51), (-3, 50)],
    [(130, 31), (132, 33), (134, 34), (136, 35), (138, 35), (140, 36),
     (141, 39), (141, 41), (143, 42), (145, 44), (144, 44), (141, 43),
     (140, 40), (139, 38), (137, 37), (135, 34), (132, 33), (130, 31)],
    [(167, -45), (169, -43), (172, -41), (174, -39), (176, -38), (178, -38),
     (176, -40), (174, -42), (172, -44), (169, -46), (167, -45)],
    [(109, 1), (111, 3), (114, 4), (117, 6), (118, 2), (117, -2), (114, -3),
     (111, -2), (109, 1)],
    [(95, 5), (97, 3), (100, 0), (102, -2), (105, -4), (106, -6), (104, -5),
     (101, -2), (99, 1), (96, 4), (95, 5)],
    [(131, -1), (134, -2), (137, -3), (140, -4), (143, -6), (146, -7),
     (149, -9), (150, -10), (147, -9), (144, -8), (141, -8), (138, -7),
     (135, -4), (132, -2), (131, -1)],
    [(44, -16), (47, -15), (50, -16), (49, -20), (47, -24), (45, -25),
     (44, -22), (43, -18), (44, -16)],
]

# ---------------------------------------------------------------- data ----
# All facts, figures and sources are taken from RISET-V2.md as given.
# Nothing new was added; headlines and bodies are shortened wordings
# of the same verified facts.

CARDS = [
    dict(n=1, place="Taipei, Taiwan", region="EAST ASIA", cat="ELECTION",
         scene="vote", badge="CONFIRMED",
         headline="Taiwan votes in local elections and nuclear referendum",
         body="About 19.58m voters chose 11,051 local posts in 22 cities and "
              "counties, plus a referendum on scrapping the "
              "\"nuclear-free homeland\" policy. Taiwan counted about 33 "
              "Chinese warplanes and 8 warships around the island on "
              "polling day.",
         source="AP, Reuters",
         why="WHY IT MATTERS: the ballot and the pressure arrived on the same day."),
    dict(n=2, place="Asadabad, Kunar, Afghanistan", region="SOUTH ASIA",
         cat="TRAGEDY", scene="blast", badge="CONFIRMED",
         headline="Blast beside Afghan school kills 10, wounds 110 -- most of them children",
         body="An explosion at a mining explosives depot beside a primary "
              "and secondary school in Andar Ser, outside Asadabad, at "
              "10:00 local time (05:30 UTC). Ten were killed and 110 "
              "wounded, most of them children aged 10-14.",
         source="AP, Reuters, CNN"),
    dict(n=3, place="Moscow / Kyiv", region="EUROPE", cat="WAR",
         scene="skywar", badge="CLAIM",
         headline="Russia claims record 1,246 Ukrainian drones downed overnight",
         body="Russia's defence ministry claimed it shot down 1,246 "
              "Ukrainian drones overnight, including 400+ heading for "
              "Moscow -- a record claim not independently verified. "
              "Ukraine said Russia launched 162 drones, with 141 shot "
              "down or suppressed.",
         source="AP, Reuters, Russian MoD"),
    dict(n=4, place="Gaza City", region="MIDDLE EAST", cat="AID",
         scene="clinic", badge="CONFIRMED",
         headline="Israeli drone strike kills two MSF watchmen in Gaza",
         body="An Israeli drone strike killed two unarmed MSF watchmen at "
              "a Gaza City clinic; MSF announced it on Saturday. Its "
              "Gaza death toll rose to 17.",
         source="MSF, Reuters, CNN, AP"),
    dict(n=5, place="Melbourne, Victoria, Australia", region="OCEANIA",
         cat="ELECTION", scene="city", badge="CONFIRMED",
         headline="Victoria sweeps Labor out after 12 years",
         body="The Liberal-National coalition swept Victoria: ABC "
              "projected at least 49 of 88 seats. Jess Wilson, 36, "
              "becomes the youngest and first woman premier.",
         source="Reuters, ABC"),
    dict(n=6, place="Bologna, Italy", region="EUROPE", cat="SPORT",
         scene="ball", badge="CONFIRMED",
         headline="Spain sweep Britain 2-0 to reach Davis Cup final",
         body="Spain beat Britain 2-0 in Bologna: Jodar beat Norrie 6-2, "
              "7-5, and Alcaraz beat Fery 6-2, 6-1. Spain meet Italy in "
              "Sunday's final.",
         source="ATP Tour, AP, Reuters"),
    dict(n=7, place="United States", region="NORTH AMERICA", cat="ECONOMY",
         scene="market", badge="CONFIRMED",
         headline="Black Friday online sales hit record $13.1bn",
         body="US online spending hit a record $13.1bn on Black Friday, "
              "up 11.1% (Adobe Analytics), beating the $12.9bn forecast. "
              "Electronics and toys led.",
         source="Reuters, Adobe Analytics"),
    dict(n=8, place="Yelizovo, Kamchatka, Russia", region="EUROPE",
         cat="QUAKE", scene="quake", badge="CONFIRMED",
         headline="Magnitude 6.7 quake strikes deep beneath Kamchatka",
         body="A magnitude 6.7 quake shook Kamchatka at 13:15 UTC, 62 km "
              "NNW of Yelizovo, about 188 km deep. No casualties or "
              "damage were reported; no tsunami threat.",
         source="USGS, EMSC, NCS India"),
    dict(n=9, place="Gulf of Aden, off Balhaf, Yemen", region="MIDDLE EAST",
         cat="SEA", scene="ship", badge="CONFIRMED",
         headline="Armed men seize cargo ship in the Gulf of Aden",
         body="Six armed men hijacked the Panama-flagged MV Marsa Virgo "
              "in the Gulf of Aden at 06:30 UTC. The crew hid in the "
              "citadel and were safe once the attackers left.",
         source="UKMTO, AP, Reuters"),
    dict(n=10, place="Montevideo, Uruguay", region="LATIN AMERICA",
         cat="SPORT", scene="trophy", badge="CONFIRMED",
         headline="Palmeiras beat Estudiantes 1-0 to win Libertadores",
         body="Palmeiras beat Estudiantes 1-0 in Montevideo, Ramon Sosa "
              "scoring in the 51st minute. A fourth title for Palmeiras; "
              "Brazil's 26th against Argentina's 25.",
         source="CONMEBOL, OneFootball, Reuters"),
    dict(n=11, place="Riyadh, Saudi Arabia", region="MIDDLE EAST",
         cat="DEFENCE", scene="intercept", badge="REPORTED",
         headline="Saudi defences intercept Houthi missile for Riyadh",
         body="Saudi defences intercepted a Houthi cruise missile aimed "
              "at Riyadh overnight -- the third weapon type in 72 hours. "
              "A missile for Jazan was also stopped.",
         source="Reuters, Saudi Press Agency"),
    dict(n=12, place="Moe Bye, Myanmar", region="SE ASIA", cat="STRIKE",
         scene="blast_dusk", badge="REPORTED",
         headline="Myanmar airstrike hits wedding, killing about 21",
         body="A military airstrike hit a wedding venue in Moe Bye on "
              "Saturday afternoon: 21 killed including five children, "
              "40+ wounded.",
         source="AFP, Al Jazeera"),
    dict(n=13, place="New York City, US", region="NORTH AMERICA",
         cat="PARADE", scene="parade", badge="CONFIRMED",
         headline="Macy's 100th parade marches -- two days late",
         body="The 100th Macy's parade marched on Saturday 28 Nov in New "
              "York -- the first time ever delayed by weather, after a "
              "nor'easter moved it from Thursday.",
         source="AP, USA Today, CNN, NBC"),
]

# (number, region, one-line item) -- grouped by region, in RISET order.
ALSO = [
    (14, "EUROPE", "14. Nizhyn: Final toll of factory strike 7 dead, 7 hurt; rescue ends Sat morning (AP) [REPORTED]"),
    (15, "EUROPE", "15. Hamburg: ITLOS rejects 18-3 Argentina bid to halt Falkland oil drilling (ITLOS) [CONFIRMED]"),
    (16, "EUROPE", "16. Manchester: Brentford thrash Man Utd 4-0 at Old Trafford; Leeds 3-0 Coventry (PL) [CONFIRMED]"),
    (17, "EUROPE", "17. Germany: Bundesliga - Hamburg SV hold Bayern 0-0; Paderborn rout Schalke 8-1 (Reports) [REPORTED]"),
    (18, "EUROPE", "18. Lusail: Qatar GP qualifying - Russell pole 1:21.695, Antonelli P2, Norris P3 (F1) [CONFIRMED]"),
    (19, "EUROPE", "19. Beijing: DeepSeek seeks third-party review of flagship V4 Pro model risks (SCMP) [REPORTED]"),
    (20, "MIDDLE EAST", "20. Sanaa: Air strike wounds 15+; offensive claims 121 Houthi fighters killed/hurt (AP) [REPORTED]"),
    (21, "MIDDLE EAST", "21. Bethlehem: Christmas opens - 16m tree in Manger Square; hotels 15-20% full (Reuters) [CONFIRMED]"),
    (22, "MIDDLE EAST", "22. Gaza City: One killed, several hurt in Israeli strike Sat, Shifa hospital says (AP) [REPORTED]"),
    (23, "MIDDLE EAST", "23. Riyadh: Al Nassr beat Al Hazem 1-0; Ronaldo stays on 987 career goals (Reports) [REPORTED]"),
    (24, "NORTH AMERICA", "24. Mansfield: Canada crush Panama 4-0, reach World Cup 2027 and LA28 (Canada Soccer) [CONFIRMED]"),
    (25, "NORTH AMERICA", "25. Mansfield: Mexico beat Haiti 4-2, also reach World Cup 2027 and LA28 (Reuters) [CONFIRMED]"),
    (26, "NORTH AMERICA", "26. Ottawa/Toronto: Shopify merchants sell $7.6bn on Black Friday, up 21% YoY (Shopify) [CONFIRMED]"),
    (27, "WORLD", "27. Vienna: OPEC+ expected to hold Q1 2027 output targets at Sunday meeting (Reuters) [REPORTED]"),
    (28, "WORLD", "28. Asia: 4,801 flights delayed, 307 cancelled at 51 airports; worst Bangkok (TTW) [REPORTED]"),
    (29, "AFRICA", "29. Yassin: Attack kills 16+ civilians, 100+ families flee; blamed on RSF (Sudan Now) [REPORTED]"),
    (30, "AFRICA", "30. Al-Lait: Drone strike partly destroys health centre, halting services (Darfur 24) [REPORTED]"),
    (31, "SOUTH ASIA", "31. Bhopal: India beat China 3-1 for record fourth Asian Champions Trophy (Hockey India) [CONFIRMED]"),
    (32, "SOUTH ASIA", "32. Delhi: Police rescue 164 Malaysians and Indonesians from online scam syndicate (SCMP) [REPORTED]"),
    (33, "SOUTH ASIA", "33. India: Bisleri bottled water samples unsafe over coliform bacteria (Reuters via SCMP) [REPORTED]"),
    (34, "SE ASIA", "34. Mrauk-U: Airstrike on market kills 9+; second strike on homes kills 10+ (AFP) [REPORTED]"),
    (35, "OCEANIA", "35. Off Hicks Bay, NZ: M5.5 quake 189 km north of Hicks Bay, depth 10 km, 17:10 UTC (USGS) [CONFIRMED]"),
    (36, "EAST ASIA", "36. Tokyo: Pilot shortage looms ('2030 problem'); govt tightens Cool Japan support (SCMP) [REPORTED]"),
]

NUMBERS = [
    ("1,246", "Drones Russia claims it downed overnight -- CLAIM"),
    ("10 \u00b7 110", "Killed and wounded in the Kunar school blast"),
    ("$13.1bn", "Record US Black Friday online sales, up 11.1%"),
    ("12 yrs", "Of Labor rule in Victoria ended by the sweep"),
    ("18-3", "ITLOS vote against Argentina's Falkland bid"),
    ("M6.7", "Kamchatka quake, 62 km NNW of Yelizovo, 188 km deep"),
]

TIMELINE = [
    ("05:30", "Kunar school blast"),
    ("06:30", "Ship seized in Gulf of Aden"),
    ("13:15", "M6.7 Kamchatka quake"),
    ("13:30", "Macy's 100th parade begins"),
    ("17:10", "M5.5 quake off New Zealand"),
    ("18:00", "Russell on pole, Qatar GP"),
]

# (lat, lon) for the 13 numbered map pins, matching the cards.
PINS = [
    (25.0, 121.5), (34.9, 71.2), (55.75, 37.6), (31.5, 34.5),
    (-37.8, 145.0), (44.5, 11.35), (40.0, -100.0), (53.2, 158.4),
    (13.0, 46.0), (-34.9, -56.2), (24.7, 46.7), (19.8, 97.1),
    (40.7, -74.0),
]

DATE_CHECK = (
    "All 36 stories above happened or were first reported on Saturday "
    "28 November 2026. Left out on purpose -- famous stories from other "
    "days: Peru helicopter crash (Thu 26 Nov) \u00b7 Kenya: Mackenzie "
    "verdict (Fri 27 Nov) \u00b7 Canary boat found off El Hierro, 14 dead "
    "(Fri 27 Nov) \u00b7 German budget EUR 556bn (Fri 27 Nov) \u00b7 Taiwan "
    "final results (Sun 29 Nov) \u00b7 Hormuz tanker and OPEC+ meeting "
    "(Sun 29 Nov). Borderline: the Nizhyn strike was 27 Nov, only the "
    "toll is new; the MSF Gaza strike was Friday night, only the "
    "announcement is new."
)

FOOTER_SOURCES = (
    "Sources: Reuters, AP, AFP, BBC, ABC, ATP Tour, USGS, UKMTO, ITLOS, MSF, "
    "CONMEBOL, Hockey India, SCMP, Canada Soccer, Shopify, Saudi Press Agency, "
    "Al Jazeera, Darfur 24, Sudan Now. Scenes are drawn, not photographs."
)

# -------------------------------------------------------------- layout ----
M = 44  # margin


def badge(x, y, label, size=15):
    col = BADGE[label]
    w = int(text_w(label, size)) + 16
    h = size + 12
    fill_rect(x, y, w, h, col)
    draw_text(label, x + 8, y + 5, size, WHITE, bold=True)
    return w


def draw_card(c, x, y, w, h, lead=False):
    fill_rect(x, y, w, h, CARD_BG)
    frame(x, y, w, h, INK, 4)
    region_col = REGION_COLORS[c["region"]]
    scene_h = 80 if lead else 68
    SCENES[c["scene"]](x + 6, y + 6, w - 12, scene_h)
    # number pin on the scene
    nx, ny = x + 26, y + 26
    circle_fill(nx, ny, 20, region_col)
    circle_outline(nx, ny, 20, WHITE, 3)
    ns = fit_size(str(c["n"]), 22, 30)
    draw_text(str(c["n"]), nx, ny - ns // 2 - 2, ns, WHITE, align="center",
              bold=True)
    ty = y + scene_h + 12
    # place + category label, badge at right
    label = (c["place"] + " \u00b7 " + c["region"]).upper()
    ls = 17 if lead else 15
    lw = text_w(label, ls)
    if lw > w - 130:
        ls = fit_size(label, ls, w - 130)
        lw = text_w(label, ls)
    draw_text(label, x + 12, ty, ls, region_col, bold=True)
    bw = badge(x + w - 12 - (int(text_w(c["badge"], 14)) + 16), ty - 2,
               c["badge"], size=14)
    ty += ls + 8
    # headline
    hs = 24 if lead else 19
    hlh = 30 if lead else 24
    n = draw_para(c["headline"], x + 12, ty, hs, INK, w - 24, hlh, bold=True,
                  max_lines=2)
    ty += n * hlh + 4
    # body
    bs = 17 if lead else 15.5
    blh = 21 if lead else 20
    n = draw_para(c["body"], x + 12, ty, bs, INK, w - 24, blh,
                  max_lines=4)
    ty += n * blh + 4
    # why it matters (lead card only)
    if c.get("why"):
        n = draw_para(c["why"], x + 12, ty, 15, RED, w - 24, 17,
                      max_lines=1)
        ty += n * 17 + 2
    # source line pinned to the bottom
    draw_text("Sources: " + c["source"], x + 12, y + h - 22, 15, MUTE)


def region_counts():
    counts = {}
    for c in CARDS:
        counts[c["region"]] = counts.get(c["region"], 0) + 1
    for _, r, _ in ALSO:
        counts[r] = counts.get(r, 0) + 1
    return counts


def draw():
    fill_rect(0, 0, W, H, PAPER)
    counts = region_counts()
    n_stories = len(CARDS) + len(ALSO)
    n_regions = len(counts)

    # ---- kicker bar ----
    fill_rect(0, 0, W, 64, NAVY)
    draw_text("THE WORLD IN ONE DAY", M, 18, 28, WHITE, bold=True)
    kicker_r = ("%d DATED STORIES \u00b7 %d REGIONS \u00b7 ALL FROM SATURDAY "
                "28 NOVEMBER 2026" % (n_stories, n_regions))
    ks = fit_size(kicker_r, 26, W - 2 * M - text_w("THE WORLD IN ONE DAY", 28) - 60)
    draw_text(kicker_r, W - M, 20, ks, (200, 210, 225), align="right")

    # ---- masthead ----
    title = "Saturday 28 November 2026"
    ts = fit_size(title, 108, W - 2 * M)
    draw_text(title, W // 2, 78, ts, INK, align="center", bold=True)
    sub = ("Taiwan votes as China circles \u00b7 Kunar blast kills 10, "
           "wounds 110 \u00b7 Victoria sweeps Labor out after 12 years")
    ss = fit_size(sub, 27, W - 2 * M)
    sub_y = 78 + int(ts * 18 / 14) + 10  # descenders reach 4/14 below baseline
    draw_text(sub, W // 2, sub_y, ss, RED, align="center")
    hline(M, sub_y + ss + 14, W - 2 * M, INK, 4)

    # ---- the day in numbers ----
    ny = sub_y + ss + 14 + 12
    draw_text("THE DAY IN NUMBERS", M, ny, 20, INK, bold=True)
    draw_text("SIX FIGURES THAT DEFINE SATURDAY", W - M, ny, 18, MUTE,
              align="right")
    ny += 30
    cw = (W - 2 * M) // 6
    for i, (big, lab) in enumerate(NUMBERS):
        cx = M + i * cw
        if i:
            vline(cx - 4, ny, 92, TAN, 3)
        bs = fit_size(big, 46, cw - 20)
        draw_text(big, cx + 8, ny, bs, RED, bold=True)
        draw_para(lab, cx + 8, ny + 54, 17, INK, cw - 22, 21, max_lines=2)
    hline(M, ny + 100, W - 2 * M, INK, 3)

    # ---- region bar ----
    ry = ny + 112
    chips = []
    for region in ("EUROPE", "MIDDLE EAST", "NORTH AMERICA", "SOUTH ASIA",
                   "EAST ASIA", "SE ASIA", "OCEANIA", "AFRICA",
                   "LATIN AMERICA", "WORLD"):
        chips.append((region, counts.get(region, 0)))
    total_w = sum(int(text_w(r + " " + str(n), 19)) + 30 for r, n in chips)
    total_w += 18 * (len(chips) - 1)
    cs = 19
    while total_w > W - 2 * M and cs > 14:
        cs -= 1
        total_w = sum(int(text_w(r + " " + str(n), cs)) + 30 for r, n in chips)
        total_w += 18 * (len(chips) - 1)
    cx = M
    for region, n in chips:
        label = region + " " + str(n)
        wch = int(text_w(label, cs)) + 30
        fill_rect(cx, ry, wch, 40, REGION_COLORS[region])
        draw_text(label, cx + 15, ry + 10, cs, WHITE, bold=True)
        cx += wch + 18
    hline(M, ry + 52, W - 2 * M, TAN, 3)

    # ---- timeline UTC ----
    ty = ry + 62
    fill_rect(M, ty, W - 2 * M, 64, (24, 36, 52))
    draw_text("SATURDAY", M + 18, ty + 8, 20, (240, 200, 90), bold=True)
    draw_text("IN UTC", M + 18, ty + 34, 20, (240, 200, 90), bold=True)
    t1 = "  ".join("%s %s" % (t, e) for t, e in TIMELINE[:3])
    t2 = "  ".join("%s %s" % (t, e) for t, e in TIMELINE[3:])
    draw_text(t1, M + 210, ty + 8, 19, WHITE)
    draw_text(t2, M + 210, ty + 36, 19, WHITE)

    # ---- cards ----
    cy = ty + 76
    lead_w = (W - 2 * M - 2 * 16) // 3
    for i, c in enumerate(CARDS[:3]):
        draw_card(c, M + i * (lead_w + 16), cy, lead_w, 312, lead=True)
    cy += 312 + 6
    small_w = (W - 2 * M - 4 * 12) // 5
    for i, c in enumerate(CARDS[3:8]):
        draw_card(c, M + i * (small_w + 12), cy, small_w, 268)
    cy += 268 + 6
    for i, c in enumerate(CARDS[8:13]):
        draw_card(c, M + i * (small_w + 12), cy, small_w, 268)
    cy += 268 + 6

    # ---- also on saturday ----
    draw_text("ALSO ON SATURDAY 28 NOVEMBER", M, cy, 24, INK, bold=True)
    draw_text("ITEMS 14-36, GROUPED BY REGION", W - M, cy + 3, 17, MUTE,
              align="right")
    cy += 30
    hline(M, cy - 6, W - 2 * M, INK, 3)
    col_w = (W - 2 * M - 40) // 2
    rows = [[], []]
    # column 1: Europe + Middle East + North America (16 rows incl. headers)
    # column 2: World + Africa + South Asia + SE Asia + Oceania + East Asia
    col_of = {}
    for n, r, _ in ALSO:
        col_of[n] = 0 if r in ("EUROPE", "MIDDLE EAST", "NORTH AMERICA") else 1
    seen = set()
    for n, r, text in ALSO:
        col = col_of[n]
        if r not in seen:
            seen.add(r)
            rows[col].append(("head", r))
        rows[col].append(("item", text))
    row_h = 21
    for col in (0, 1):
        x = M + col * (col_w + 40)
        yy = cy
        for kind, val in rows[col]:
            if kind == "head":
                draw_text(val, x, yy + 2, 16, REGION_COLORS[val], bold=True)
            else:
                draw_text(val, x, yy + 2, 16, INK)
            yy += row_h
    cy += 16 * row_h + 6

    # ---- bottom band: map + how sure + date check ----
    by = cy
    map_x, map_w = M, 856
    map_y, map_h = by + 24, 170
    draw_text("WHERE IT HAPPENED", map_x, by, 20, INK, bold=True)
    draw_text("PINS 1-13 MATCH THE NUMBERED CARDS", map_x + 330, by + 3, 15,
              MUTE)
    fill_rect(map_x, map_y, map_w, map_h, OCEAN)
    frame(map_x, map_y, map_w, map_h, INK, 3)

    def mxy(lon, lat):
        return (map_x + (lon + 180) / 360.0 * map_w,
                map_y + (72 - lat) / 130.0 * map_h)

    for poly in LAND_POLYS:
        pts = [(int(px), int(py)) for px, py in (mxy(lon, lat) for lon, lat in poly)]
        poly_fill(pts, LAND)
        polyline(pts, (140, 160, 120), 2, closed=True)
    for i, (lat, lon) in enumerate(PINS):
        px, py = mxy(lon, lat)
        col = REGION_COLORS[CARDS[i]["region"]]
        circle_fill(int(px), int(py), 17, col)
        circle_outline(int(px), int(py), 17, WHITE, 3)
        ns = fit_size(str(i + 1), 19, 26)
        draw_text(str(i + 1), int(px), int(py) - ns // 2 - 1, ns, WHITE,
                  align="center", bold=True)

    rx = map_x + map_w + 24
    rw = W - M - rx
    # how sure
    draw_text("HOW SURE", rx, by, 20, INK, bold=True)
    how = ("CONFIRMED = official count or several outlets  \u00b7  REPORTED = "
           "one named outlet  \u00b7  CLAIM = one side's word, unverified  "
           "\u00b7  ONGOING = still developing")
    draw_para(how, rx, by + 30, 16, INK, rw, 20, max_lines=2)
    # date check
    dy = by + 76
    dh = map_y + map_h - dy
    fill_rect(rx, dy, rw, dh, (253, 240, 240))
    frame(rx, dy, rw, dh, RED, 5)
    draw_text("DATE CHECK", rx + 12, dy + 8, 20, RED, bold=True)
    draw_para(DATE_CHECK, rx + 12, dy + 36, 16, INK, rw - 24, 19)

    # ---- footer ----
    fy = map_y + map_h + 8
    hline(M, fy, W - 2 * M, TAN, 3)
    fs = fit_size(FOOTER_SOURCES, 14, W - 2 * M)
    draw_text(FOOTER_SOURCES, M, fy + 10, fs, MUTE)
    draw_text("36 DATED STORIES \u00b7 10 REGIONS \u00b7 13 DRAWN SCENES \u00b7 "
              "ALL FROM SATURDAY 28 NOVEMBER 2026",
              W // 2, fy + 30, 14, MUTE, align="center")
    print("layout bottom: footer text ends at", fy + 30 + 14, "of", H)


# ----------------------------------------------------------- downsample ----
def downsample():
    out = bytearray(OUT_W * OUT_H * 3)
    for oy in range(OUT_H):
        sy = oy * SS
        for ox in range(OUT_W):
            sx = ox * SS
            r = g = b = 0
            for dy in range(SS):
                base = ((sy + dy) * W + sx) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            o = (oy * OUT_W + ox) * 3
            out[o] = r // 4
            out[o + 1] = g // 4
            out[o + 2] = b // 4
    return out


# -------------------------------------------------------------- png out ----
def chunk(typ, data):
    out = struct.pack(">I", len(data)) + typ + data
    out += struct.pack(">I", binascii.crc32(typ + data) & 0xFFFFFFFF)
    return out


def encode_png(rgb):
    raw = bytearray()
    stride = OUT_W * 3
    for y in range(OUT_H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", OUT_W, OUT_H, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    return png


def main():
    counts = region_counts()
    print("stories:", len(CARDS) + len(ALSO), "regions:", len(counts),
          "counts:", counts)
    for n, r, text in ALSO:
        w = text_w(text, 16)
        if w > (W - 2 * M - 40) // 2:
            print("ALSO overflow #%d: %.0fpx over by %.0f" %
                  (n, w, w - (W - 2 * M - 40) // 2))
    draw()
    rgb = downsample()
    data = encode_png(rgb)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "out")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("wrote", path, len(data), "bytes")


if __name__ == "__main__":
    main()
