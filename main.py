#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

Draws one 1024x1024 PNG with nothing but the standard library:
a wide-eyed orange tabby with airplane ears, sitting very still beside a
freshly knocked-over coffee mug, while a trail of coffee pawprints and
little yellow evidence markers tell on it. Its speech bubble insists the
mug jumped.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor, box-downscaled for smooth edges


class Canvas:
    def __init__(self, w, h, scale):
        self.w, self.h, self.s = w * scale, h * scale, scale
        self.px = bytearray(self.w * self.h * 3)

    def _span(self, y, x0, x1, rgb):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, rgb):
        s = self.s
        for yy in range(int(y * s), int((y + h) * s)):
            self._span(yy, x * s, (x + w) * s - 1, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        s = self.s
        cy, ry, cx, rx = cy * s, ry * s, cx * s, rx * s
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(yy, cx - dx, cx + dx, rgb)

    def polygon(self, pts, rgb):
        s = self.s
        pts = [(x * s, y * s) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, nodes[i], nodes[i + 1], rgb)

    def line(self, x0, y0, x1, y1, thick, rgb):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist * self.s / 2))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                         thick / 2, thick / 2, rgb)

    def polyline(self, pts, thick, rgb):
        for a, b in zip(pts, pts[1:]):
            self.line(a[0], a[1], b[0], b[1], thick, rgb)

    def arc(self, cx, cy, r, a0, a1, thick, rgb):
        steps = max(8, int(abs(a1 - a0) * r / 4))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], thick, rgb)
            prev = p

    def rounded(self, x, y, w, h, r, rgb):
        self.rect(x + r, y, w - 2 * r, h, rgb)
        self.rect(x, y + r, w, h - 2 * r, rgb)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.ellipse(cx, cy, r, r, rgb)

    def downscale_png(self):
        s, ow, oh = self.s, self.w // self.s, self.h // self.s
        raw = bytearray()
        area = s * s
        for y in range(oh):
            raw.append(0)
            for x in range(ow):
                r = g = b = 0
                for dy in range(s):
                    base = ((y * s + dy) * self.w + x * s) * 3
                    for dx in range(s):
                        i = base + dx * 3
                        r += self.px[i]
                        g += self.px[i + 1]
                        b += self.px[i + 2]
                raw += bytes((r // area, g // area, b // area))

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        ihdr = struct.pack(">IIBBBBB", ow, oh, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


# A tiny hand-drawn 5x7 bitmap font, just the glyphs this picture needs.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    "'": ["..#..", "..#..", ".#...", ".....", ".....", ".....", "....."],
    " ": ["....."] * 7,
}


def text(cv, s, x, y, px, rgb, bold=True):
    cx = x
    for ch in s:
        glyph = FONT[ch]
        for row, line in enumerate(glyph):
            for col, cell in enumerate(line):
                if cell == "#":
                    cv.rect(cx + col * px, y + row * px, px + (1 if bold else 0),
                            px + (1 if bold else 0), rgb)
        cx += 6 * px
    return cx - x - px


def text_width(s, px):
    return len(s) * 6 * px - px


INK = (58, 38, 28)
ORANGE = (243, 156, 62)
ORANGE_D = (214, 116, 38)
CREAM = (255, 238, 214)
PINK = (244, 141, 150)
COFFEE = (92, 52, 28)
COFFEE_L = (140, 86, 44)


def draw():
    cv = Canvas(W, H, SS)

    # Kitchen wall, warm gradient, and a window with morning light.
    for i in range(64):
        t = i / 63
        cv.rect(0, i * 12, W, 12,
                (int(252 - 30 * t), int(231 - 42 * t), int(196 - 52 * t)))
    cv.rounded(64, 58, 250, 300, 18, (255, 250, 238))
    cv.rounded(84, 78, 210, 260, 12, (174, 216, 232))
    cv.ellipse(150, 140, 42, 42, (255, 214, 92))
    cv.ellipse(238, 150, 52, 24, (255, 255, 255))
    cv.ellipse(196, 132, 40, 20, (255, 255, 255))
    cv.rect(182, 78, 14, 260, (255, 250, 238))
    cv.rect(84, 200, 210, 14, (255, 250, 238))
    # A crooked little picture frame: even the wall art is alarmed.
    cv.polygon([(880, 300), (972, 282), (984, 386), (892, 402)], INK)
    cv.polygon([(894, 314), (960, 300), (969, 374), (902, 386)], (250, 243, 224))
    cv.ellipse(933, 344, 17, 22, ORANGE)
    cv.polygon([(918, 330), (912, 306), (932, 322)], ORANGE)
    cv.polygon([(948, 330), (954, 306), (934, 322)], ORANGE)

    # Tabletop and its front edge.
    cv.rect(0, 742, W, 208, (176, 116, 70))
    for yy in (782, 828, 874, 916):
        cv.rect(0, yy, W, 5, (150, 94, 52))
    cv.rect(0, 950, W, 74, (128, 78, 44))
    cv.rect(0, 742, W, 10, (206, 146, 92))

    # --- The spill, first, so everything sits in it -----------------------
    cv.ellipse(790, 918, 215, 46, COFFEE)
    cv.ellipse(712, 902, 130, 34, COFFEE)
    cv.ellipse(880, 900, 110, 30, COFFEE_L)
    cv.ellipse(790, 912, 150, 30, COFFEE_L)
    for x, y, r in ((596, 884, 13), (640, 936, 10), (968, 862, 12),
                    (930, 946, 9), (560, 928, 8), (1002, 910, 8)):
        cv.ellipse(x, y, r, r * 0.55, COFFEE)
    # Coffee dripping off the table edge.
    cv.polygon([(858, 950), (884, 950), (878, 1006), (866, 1006)], COFFEE)
    cv.ellipse(872, 1010, 9, 12, COFFEE)

    # --- Tail, curled tight around the cat like a held breath -------------
    cv.polyline([(238, 884), (150, 896), (104, 852), (116, 790)], 52, ORANGE)
    cv.polyline([(238, 884), (150, 896), (104, 852), (116, 790)], 52, ORANGE)
    for x, y in ((168, 894), (122, 866), (112, 818)):
        cv.line(x - 12, y - 16, x + 14, y + 18, 13, ORANGE_D)
    cv.ellipse(118, 778, 27, 27, CREAM)

    # --- Body: sitting up very straight, very innocent --------------------
    cv.ellipse(408, 706, 218, 238, INK)
    cv.ellipse(408, 700, 208, 228, ORANGE)
    cv.ellipse(408, 748, 128, 168, CREAM)
    # Haunches.
    cv.ellipse(238, 838, 92, 104, INK)
    cv.ellipse(238, 834, 82, 94, ORANGE)
    cv.ellipse(578, 838, 92, 104, INK)
    cv.ellipse(578, 834, 82, 94, ORANGE)
    for x in (196, 232, 268):
        cv.line(x, 782, x - 8, 826, 12, ORANGE_D)
    for x in (548, 584, 620):
        cv.line(x, 782, x + 8, 826, 12, ORANGE_D)
    # Front legs planted neatly together. Nothing to see here.
    cv.rounded(330, 742, 62, 178, 30, INK)
    cv.rounded(338, 748, 46, 166, 23, ORANGE)
    cv.rounded(424, 742, 62, 178, 30, INK)
    cv.rounded(432, 748, 46, 166, 23, ORANGE)
    cv.ellipse(361, 922, 48, 26, INK)
    cv.ellipse(361, 918, 40, 20, CREAM)
    cv.ellipse(455, 922, 48, 26, INK)
    cv.ellipse(455, 918, 40, 20, CREAM)
    for x in (346, 361, 376, 440, 455, 470):
        cv.line(x, 906, x, 924, 5, INK)
    # One paw is still raised mid-retreat, pad stained with coffee.
    cv.polyline([(560, 700), (648, 742), (676, 700)], 58, INK)
    cv.polyline([(560, 700), (648, 742), (676, 700)], 44, ORANGE)
    cv.ellipse(682, 688, 44, 48, INK)
    cv.ellipse(682, 686, 36, 40, CREAM)
    cv.ellipse(682, 700, 17, 14, COFFEE)
    for dx, dy in ((-24, -18), (-8, -28), (9, -28), (24, -16)):
        cv.ellipse(682 + dx, 686 + dy, 9, 11, COFFEE)

    # --- Head --------------------------------------------------------------
    # Airplane ears, flattened sideways in pure guilt.
    cv.polygon([(300, 268), (128, 300), (196, 392), (316, 360)], INK)
    cv.polygon([(296, 284), (162, 306), (208, 374), (308, 348)], ORANGE)
    cv.polygon([(284, 308), (196, 320), (222, 356)], PINK)
    cv.polygon([(516, 268), (688, 300), (620, 392), (500, 360)], INK)
    cv.polygon([(520, 284), (654, 306), (608, 374), (508, 348)], ORANGE)
    cv.polygon([(532, 308), (620, 320), (594, 356)], PINK)
    cv.ellipse(408, 402, 202, 188, INK)
    cv.ellipse(408, 396, 192, 178, ORANGE)
    cv.ellipse(408, 492, 118, 82, CREAM)
    # Forehead tabby stripes.
    for x, tilt in ((348, -14), (392, -4), (436, 6), (476, 16)):
        cv.line(x, 238, x + tilt, 292, 15, ORANGE_D)
    for x, y in ((238, 420), (244, 472), (578, 420), (572, 472)):
        cv.line(x, y, x + (34 if x < 408 else -34), y + 8, 12, ORANGE_D)
    # Raised, slanted guilty brows.
    cv.polyline([(268, 318), (322, 292), (372, 302)], 13, INK)
    cv.polyline([(548, 318), (494, 292), (444, 302)], 13, INK)
    # Enormous eyes, pupils slid sideways toward the mug it never touched.
    for cx in (322, 494):
        cv.ellipse(cx, 396, 66, 78, INK)
        cv.ellipse(cx, 396, 58, 70, (255, 255, 255))
        cv.ellipse(cx + 26, 408, 30, 40, (66, 44, 30))
        cv.ellipse(cx + 26, 408, 21, 31, (24, 16, 12))
        cv.ellipse(cx + 16, 386, 10, 13, (255, 255, 255))
        cv.ellipse(cx + 36, 428, 6, 8, (255, 255, 255))
    # Nose and a tiny wobbly mouth that is definitely not confessing.
    cv.polygon([(386, 478), (430, 478), (408, 502)], INK)
    cv.polygon([(392, 482), (424, 482), (408, 498)], PINK)
    cv.polyline([(408, 502), (408, 518), (388, 528), (370, 518)], 8, INK)
    cv.polyline([(408, 518), (428, 528), (446, 518)], 8, INK)
    # Droopy whiskers and a blush of shame.
    for x0, y0, x1, y1 in ((300, 486, 176, 462), (298, 510, 182, 516),
                           (306, 534, 206, 566), (516, 486, 640, 462),
                           (518, 510, 634, 516), (510, 534, 610, 566)):
        cv.line(x0, y0, x1, y1, 6, (255, 250, 240))
    cv.ellipse(262, 500, 34, 18, (248, 168, 140))
    cv.ellipse(554, 500, 34, 18, (248, 168, 140))
    # Sweat drops flying off.
    for x, y in ((196, 300), (622, 286), (660, 356)):
        cv.polygon([(x, y - 30), (x - 15, y + 12), (x + 15, y + 12)], (96, 178, 226))
        cv.ellipse(x, y + 12, 15, 15, (96, 178, 226))
        cv.ellipse(x - 5, y + 6, 5, 8, (210, 240, 252))

    # --- The mug, on its side, still steaming ------------------------------
    # Handle first, poking up.
    cv.arc(826, 802, 42, math.pi * 0.98, math.pi * 2.02, 26, INK)
    cv.arc(826, 802, 42, math.pi * 0.98, math.pi * 2.02, 15, (66, 140, 180))
    # Body: a trapezoid lying down, mouth to the right.
    cv.polygon([(724, 772), (892, 796), (892, 896), (724, 876)], INK)
    cv.polygon([(732, 784), (884, 806), (884, 886), (732, 864)], (84, 164, 205))
    cv.polygon([(732, 784), (884, 806), (884, 838), (732, 818)], (112, 188, 226))
    # Closed base on the left, open rim on the right with coffee inside.
    cv.ellipse(730, 824, 20, 52, INK)
    cv.ellipse(730, 824, 13, 44, (66, 140, 180))
    cv.ellipse(888, 846, 26, 58, INK)
    cv.ellipse(888, 846, 19, 50, (240, 248, 252))
    cv.ellipse(890, 852, 14, 40, COFFEE)
    # Coffee still pouring out of the rim.
    cv.polygon([(896, 872), (922, 880), (946, 922), (908, 922)], COFFEE)
    # The mug's own label, for the record.
    text(cv, "NOT", 772, 820, 4, (255, 255, 255))
    text(cv, "MINE", 764, 852, 4, (255, 255, 255))
    # Steam curls rising clear of the mug, from the hot spill.
    for x, phase in ((694, 0.0), (958, 3.1)):
        pts = []
        for i in range(21):
            t = i / 20
            pts.append((x + 16 * math.sin(phase + t * 5.2), 872 - t * 132))
        cv.polyline(pts, 7, (255, 255, 255))

    # --- The damning trail: coffee pawprints from mug to cat ---------------
    prints = [(700, 932, -0.4), (632, 902, 0.3), (566, 934, -0.3),
              (508, 902, 0.25)]
    for x, y, tilt in prints:
        cv.ellipse(x, y, 19, 14, (166, 104, 56))
        for dx, dy in ((-20, -13), (-7, -21), (8, -21), (20, -12)):
            cv.ellipse(x + dx, y + dy, 7, 9, (166, 104, 56))

    # --- Crime-scene evidence markers ---------------------------------------
    def marker(x, y, label):
        cv.polygon([(x - 34, y), (x, y - 62), (x + 34, y)], INK)
        cv.polygon([(x - 27, y - 4), (x, y - 54), (x + 27, y - 4)], (250, 205, 44))
        text(cv, label, x - text_width(label, 4) // 2, y - 40, 4, INK)

    marker(632, 972, "1")
    marker(958, 982, "2")
    marker(672, 812, "3")

    # --- Speech bubble: the official statement ------------------------------
    cv.polygon([(636, 196), (560, 300), (700, 216)], INK)
    cv.polygon([(642, 192), (584, 282), (694, 208)], (255, 255, 255))
    cv.rounded(512, 42, 484, 168, 34, INK)
    cv.rounded(522, 52, 464, 148, 27, (255, 255, 255))
    line1, line2 = "I WAS ASLEEP.", "THE MUG JUMPED."
    text(cv, line1, 754 - text_width(line1, 5) // 2, 82, 5, INK)
    text(cv, line2, 754 - text_width(line2, 5) // 2, 140, 5, INK)

    return cv.downscale_png()


def check_gate(path):
    """Read the file back and hold it to the competition gate:
    a whole PNG, 1024 by 1024, at most 1 MiB."""
    with open(path, "rb") as fh:
        blob = fh.read()
    assert blob[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    assert blob[12:16] == b"IHDR", "missing IHDR"
    width, height = struct.unpack(">II", blob[16:24])
    assert (width, height) == (1024, 1024), f"size is {width}x{height}"
    assert len(blob) <= 1024 * 1024, f"{len(blob)} bytes over the 1 MiB cap"
    assert blob[-8:-4] == b"IEND" or b"IEND" in blob[-16:], "truncated PNG"
    return len(blob)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    data = draw()
    with open(path, "wb") as fh:
        fh.write(data)
    size = check_gate(path)
    print(f"wrote {path} ({size} bytes, gate ok)")


if __name__ == "__main__":
    main()
