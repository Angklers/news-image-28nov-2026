#!/usr/bin/env python3
"""THE WORLD IN ONE DAY -- Saturday, 28 November 2026.

Draws a newspaper front page summing up 28 November 2026's world
news in one image. Written from scratch: hand-rolled PNG encoder,
hand-designed 5x7 bitmap font, code-drawn geometric icons.
Rendered at 2x and box-downsampled to 1024x1024 (supersampling).

Standard library only. No network, no clock, no randomness:
two runs write byte-identical files.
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

PAPER = (247, 242, 231)
INK = (26, 26, 26)
RED = (176, 30, 36)
WHITE = (255, 255, 255)
LEAD_BG = (251, 248, 240)
MUTE = (110, 106, 98)
TAN = (214, 200, 170)

# ---------------------------------------------------------------- font ----
# 5x7 bitmap glyphs, designed here. '#' = ink, '.' = empty.
FONT = {
    'A': (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    'B': ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    'C': (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    'D': ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    'E': ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    'F': ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    'G': (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    'H': ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    'I': (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    'J': ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    'K': ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    'L': ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    'M': ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    'N': ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    'O': (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    'P': ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    'Q': (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    'R': ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    'S': (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    'T': ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    'U': ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    'V': ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    'W': ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    'X': ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    'Y': ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    'Z': ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    '0': (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    '1': ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    '2': (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    '3': ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    '4': ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    '5': ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    '6': (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    '7': ("#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."),
    '8': (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    '9': (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    ' ': (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    '.': (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ',': (".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."),
    ':': (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    "'": ("..#..", "..#..", "..#..", ".....", ".....", ".....", "....."),
    '-': (".....", ".....", ".....", ".###.", ".....", ".....", "....."),
    '!': ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    '?': (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    '/': ("....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."),
    '(': ("...##", "..#..", ".#...", ".#...", ".#...", "..#..", "...##"),
    ')': ("##...", "..#..", "...#.", "...#.", "...#.", "..#..", "##..."),
    '%': ("#...#", "#..#.", "..#..", ".#...", "#..#.", "#...#", "....."),
    '+': (".....", "..#..", "..#..", ".###.", "..#..", "..#..", "....."),
    '=': (".....", ".....", ".###.", ".....", ".###.", ".....", "....."),
}

# ------------------------------------------------------------- canvas ----
buf = bytearray(W * H * 3)


def set_px(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i] = c[0]
        buf[i + 1] = c[1]
        buf[i + 2] = c[2]


def fill_rect(x, y, w, h, c):
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(W, x + w)
    y1 = min(H, y + h)
    for yy in range(y0, y1):
        base = (yy * W + x0) * 3
        for xx in range(x0, x1):
            i = base + (xx - x0) * 3
            buf[i] = c[0]
            buf[i + 1] = c[1]
            buf[i + 2] = c[2]


def hline(x, y, w, c, t=1):
    fill_rect(x, y - t // 2, w, t, c)


def vline(x, y, h, c, t=1):
    fill_rect(x - t // 2, y, t, h, c)


def frame(x, y, w, h, c, t=3):
    fill_rect(x, y, w, t, c)
    fill_rect(x, y + h - t, w, t, c)
    fill_rect(x, y, t, h, c)
    fill_rect(x + w - t, y, t, h, c)


def dot(x, y, r, c):
    for dy in range(-r, r + 1):
        dx = int(math.isqrt(max(0, r * r - dy * dy)))
        fill_rect(x - dx, y + dy, 2 * dx + 1, 1, c)


def line(x0, y0, x1, y1, c, t=1):
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    x, y = x0, y0
    while True:
        dot(x, y, max(1, t // 2), c)
        if x == x1 and y == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x += sx
        if e2 <= dx:
            err += dx
            y += sy


def circle_outline(cx, cy, r, c, t=3):
    steps = max(24, r * 4)
    prev = None
    for i in range(steps + 1):
        a = 2.0 * math.pi * i / steps
        p = (cx + int(r * math.cos(a)), cy + int(r * math.sin(a)))
        if prev is not None:
            line(prev[0], prev[1], p[0], p[1], c, t)
        prev = p


def circle_fill(cx, cy, r, c):
    for dy in range(-r, r + 1):
        dx = int(math.isqrt(max(0, r * r - dy * dy)))
        fill_rect(cx - dx, cy + dy, 2 * dx + 1, 1, c)


def arc(cx, cy, rx, ry, a0, a1, c, t=3, steps=40):
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + int(rx * math.cos(a)), cy + int(ry * math.sin(a)))
        if prev is not None:
            line(prev[0], prev[1], p[0], p[1], c, t)
        prev = p


# --------------------------------------------------------------- text ----
def text_w(s, scale):
    return len(s) * 6 * scale - scale


def draw_glyph(ch, x, y, scale, c):
    g = FONT.get(ch, FONT[' '])
    for row in range(7):
        bits = g[row]
        for col in range(5):
            if bits[col] == '#':
                fill_rect(x + col * scale, y + row * scale, scale, scale, c)


def draw_text(s, x, y, scale, c, align="left"):
    s = s.upper()
    w = text_w(s, scale)
    if align == "center":
        x -= w // 2
    elif align == "right":
        x -= w
    cx = x
    for ch in s:
        draw_glyph(ch, cx, y, scale, c)
        cx += 6 * scale
    return w


def wrap(s, scale, max_w):
    words = s.split(" ")
    lines = []
    cur = ""
    for w in words:
        trial = (cur + " " + w).strip()
        if text_w(trial, scale) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_block(s, x, y, scale, c, max_w, lh=None):
    if lh is None:
        lh = 7 * scale + scale
    lines = wrap(s, scale, max_w)
    for i, ln in enumerate(lines):
        draw_text(ln, x, y + i * lh, scale, c)
    return len(lines)


# -------------------------------------------------------------- icons ----
def icon_ballot(x, y, w, c):
    # ballot box with a red check above it
    line(x + int(w * 0.55), y + 10, x + int(w * 0.75), y + int(w * 0.42), RED, 16)
    line(x + int(w * 0.75), y + int(w * 0.42), x + int(w * 1.05), y - 30, RED, 16)
    fill_rect(x, y + int(w * 0.5), w, int(w * 0.5), WHITE)
    frame(x, y + int(w * 0.5), w, int(w * 0.5), INK, 8)
    fill_rect(x + int(w * 0.18), y + int(w * 0.56), int(w * 0.64), 16, INK)
    # paper slip sticking out
    fill_rect(x + int(w * 0.30), y + int(w * 0.28), int(w * 0.40), int(w * 0.26), PAPER)
    frame(x + int(w * 0.30), y + int(w * 0.28), int(w * 0.40), int(w * 0.26), INK, 6)


def icon_blast(x, y, w, c):
    cx, cy = x + w // 2, y + w // 3
    for k in range(12):
        a = 2.0 * math.pi * k / 12
        r1 = int(w * 0.16)
        r2 = int(w * 0.34)
        line(cx + int(r1 * math.cos(a)), cy + int(r1 * math.sin(a)),
             cx + int(r2 * math.cos(a)), cy + int(r2 * math.sin(a)), RED, 8)
    circle_fill(cx, cy, int(w * 0.12), RED)
    # small schoolhouse below
    hx, hy, hw, hh = x + int(w * 0.18), y + int(w * 0.62), int(w * 0.64), int(w * 0.34)
    line(hx, hy, hx + hw // 2, hy - int(hw * 0.30), INK, 8)
    line(hx + hw // 2, hy - int(hw * 0.30), hx + hw, hy, INK, 8)
    fill_rect(hx, hy, hw, hh, WHITE)
    frame(hx, hy, hw, hh, INK, 7)
    fill_rect(hx + hw // 2 - 10, hy + hh - 34, 20, 34, INK)


def icon_drone(x, y, w, c):
    cx, cy = x + w // 2, y + w // 2
    d = int(w * 0.34)
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        line(cx, cy, cx + sx * d, cy + sy * d, INK, 10)
        circle_outline(cx + sx * d, cy + sy * d, int(w * 0.14), INK, 6)
        hline(cx + sx * d - int(w * 0.14), cy + sy * d, int(w * 0.28), INK, 5)
    fill_rect(cx - int(w * 0.16), cy - int(w * 0.10), int(w * 0.32), int(w * 0.20), INK)
    circle_fill(cx, cy, int(w * 0.05), RED)


def icon_cross(x, y, w, c):
    u = w // 5
    fill_rect(x + 2 * u, y, u, 5 * u, RED)
    fill_rect(x, y + 2 * u, 5 * u, u, RED)
    frame(x, y, w, w, INK, 7)


def icon_bars(x, y, w, c):
    n = 4
    bw = w // (n + 1)
    for i in range(n):
        h = int(w * (0.28 + 0.18 * i))
        col = RED if i == n - 1 else INK
        fill_rect(x + i * (bw + bw // n) + bw // 2, y + w - h, bw, h, col)
    # rising arrow
    line(x + 6, y + int(w * 0.30), x + w - 10, y + 4, INK, 8)
    line(x + w - 10, y + 4, x + w - 34, y + 6, INK, 8)
    line(x + w - 10, y + 4, x + w - 12, y + 28, INK, 8)


def icon_tennis(x, y, w, c):
    cx, cy = x + w // 2, y + w // 2
    r = int(w * 0.42)
    circle_outline(cx, cy, r, INK, 8)
    arc(cx, cy, r, r, -1.1, 1.1, INK, 6)
    arc(cx, cy, r, r, math.pi - 1.1, math.pi + 1.1, INK, 6)
    # seams
    arc(cx - r, cy, int(r * 0.55), int(r * 0.9), -1.2, 1.2, INK, 5)
    arc(cx + r, cy, int(r * 0.55), int(r * 0.9), math.pi - 1.2, math.pi + 1.2, INK, 5)


def icon_heli(x, y, w, c):
    cx, cy = x + w // 2, y + int(w * 0.55)
    # main rotor
    hline(cx - int(w * 0.48), cy - int(w * 0.30), int(w * 0.96), INK, 10)
    vline(cx, cy - int(w * 0.30), int(w * 0.14), INK, 8)
    # body
    fill_rect(cx - int(w * 0.26), cy - int(w * 0.16), int(w * 0.52), int(w * 0.30), INK)
    circle_fill(cx + int(w * 0.16), cy - int(w * 0.02), int(w * 0.07), PAPER)
    # tail
    hline(cx + int(w * 0.26), cy - int(w * 0.06), int(w * 0.24), INK, 10)
    vline(cx + int(w * 0.48), cy - int(w * 0.16), int(w * 0.18), INK, 8)
    # skids
    hline(cx - int(w * 0.30), cy + int(w * 0.26), int(w * 0.60), INK, 8)
    line(cx - int(w * 0.18), cy + int(w * 0.14), cx - int(w * 0.18), cy + int(w * 0.26), INK, 6)
    line(cx + int(w * 0.18), cy + int(w * 0.14), cx + int(w * 0.18), cy + int(w * 0.26), INK, 6)


def icon_globe(x, y, w, c):
    cx, cy = x + w // 2, y + w // 2
    r = int(w * 0.44)
    circle_outline(cx, cy, r, INK, 7)
    arc(cx, cy, r, r, -1.35, 1.35, INK, 5)
    arc(cx, cy, r, r, math.pi - 1.35, math.pi + 1.35, INK, 5)
    hline(cx - r, cy, 2 * r, INK, 5)
    # continent blobs
    circle_fill(cx - int(r * 0.35), cy - int(r * 0.30), int(r * 0.22), INK)
    circle_fill(cx + int(r * 0.30), cy + int(r * 0.10), int(r * 0.26), INK)
    circle_fill(cx - int(r * 0.10), cy + int(r * 0.45), int(r * 0.18), INK)


# -------------------------------------------------------------- layout ----
M = 44  # margin


def draw():
    fill_rect(0, 0, W, H, PAPER)

    # masthead
    draw_text("THE WORLD IN ONE DAY", W // 2, 48, 15, INK, align="center")
    hline(M, 178, W - 2 * M, INK, 5)
    hline(M, 190, W - 2 * M, INK, 2)

    # date bar -- big and red, the day must be unmistakable
    fill_rect(M, 212, W - 2 * M, 100, RED)
    draw_text("SATURDAY, 28 NOVEMBER 2026", W // 2, 236, 9, WHITE, align="center")

    # sub-line
    draw_text("SEVEN STORIES - FIVE REGIONS - ONE DAY", W // 2, 330, 5, MUTE,
              align="center")
    hline(M, 372, W - 2 * M, TAN, 3)

    # ---- lead: Taiwan ----
    lx, ly, lw, lh = M, 392, W - 2 * M, 470
    fill_rect(lx, ly, lw, lh, LEAD_BG)
    frame(lx, ly, lw, lh, INK, 6)
    draw_text("LEAD - ASIA", lx + 36, ly + 30, 5, RED)
    draw_text("TAIWAN VOTES", lx + 36, ly + 78, 13, INK)
    draw_text("ISLAND GOES TO THE POLLS", lx + 36, ly + 196, 7, INK)
    draw_block(
        "LOCAL ELECTIONS IN 22 CITIES AND COUNTIES. "
        "NUCLEAR REFERENDUM ON THE BALLOT. "
        "CHINA SENDS 33 WARPLANES AND 8 WARSHIPS "
        "AROUND THE ISLAND.",
        lx + 36, ly + 268, 5, INK, 1150, lh=52)
    icon_ballot(lx + lw - 380, ly + 90, 300, INK)

    # ---- six story boxes ----
    cw = (W - 2 * M - 40) // 2
    ch = 352
    rows = [884, 1256, 1628]
    stories = [
        ("ASIA - TRAGEDY", "KUNAR SCHOOL BLAST",
         "10 KILLED, 110 HURT IN A BLAST BESIDE A SCHOOL IN ASADABAD. "
         "MOST VICTIMS WERE CHILDREN AGED 10 TO 14.", icon_blast),
        ("EUROPE - WAR", "DRONE WAR RECORD",
         "RUSSIA CLAIMS 1,246 UKRAINIAN DRONES DOWN IN ONE NIGHT, "
         "400+ HEADING FOR MOSCOW. KYIV SEEKS A BLACK SEA TRUCE.", icon_drone),
        ("MIDDLE EAST", "GAZA: MSF STAFF KILLED",
         "2 MSF STAFF KILLED OUTSIDE A GAZA CITY CLINIC. "
         "THE AID GROUP'S DEATH TOLL IN GAZA RISES TO 17.", icon_cross),
        ("OCEANIA - VOTE", "VICTORIA LANDSLIDE",
         "CONSERVATIVES WIN 49+ OF 88 SEATS, ENDING 12 YEARS OF LABOR "
         "RULE. JESS WILSON, 36, FIRST WOMAN PREMIER.", icon_bars),
        ("SPORT", "DAVIS CUP SEMI",
         "SPAIN BEAT ENGLAND 2-0 IN BOLOGNA. JODAR AND ALCARAZ WON IN "
         "STRAIGHT SETS. FINAL VS ITALY ON SUNDAY.", icon_tennis),
        ("SOUTH AMERICA", "PERU HELICOPTER CRASH",
         "8 KILLED AS AN AIR FORCE HELICOPTER CRASHED IN THE VRAEM "
         "VALLEY. THE PILOT WAS THE ONLY SURVIVOR.", icon_heli),
    ]
    for i, (kick, head, body, icon) in enumerate(stories):
        x = M + (i % 2) * (cw + 40)
        y = rows[i // 2]
        fill_rect(x, y, cw, ch, WHITE)
        frame(x, y, cw, ch, INK, 6)
        icon(x + 26, y + 96, 180, INK)
        tx = x + 232
        tw = cw - 232 - 28
        draw_text(kick, tx, y + 26, 4, RED)
        n = draw_block(head, tx, y + 62, 6, INK, tw, lh=52)
        draw_block(body, tx, y + 62 + n * 52 + 8, 4, INK, tw, lh=36)

    # footer
    hline(M, 1998, W - 2 * M, TAN, 3)
    draw_text("ALL EVENTS FROM SATURDAY, 28 NOVEMBER 2026",
              W // 2, 2010, 4, MUTE, align="center")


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
    draw()
    rgb = downsample()
    data = encode_png(rgb)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "out")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "entry.png"), "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
