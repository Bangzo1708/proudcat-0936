#!/usr/bin/env python3
"""Wordless picture: a proud cat beside the flowerpot it definitely
did not knock over. Pure-stdlib PNG rendering with 2x supersampling."""
import math
import os
import struct
import zlib

W = 1024
SS = 2
CW = W * SS
canvas = bytearray(CW * CW * 3)

# Palette: soft teal wall, cream floor, ginger cat, terracotta pot.
WALL = (127, 196, 181)
WALL_DARK = (104, 175, 161)
FLOOR = (244, 219, 170)
FLOOR_LINE = (222, 190, 138)
RUG = (238, 166, 124)
INK = (74, 44, 32)
CAT = (245, 150, 62)
CAT_DARK = (214, 105, 38)
CAT_LIGHT = (255, 190, 110)
CREAM = (255, 240, 214)
PINK = (244, 130, 140)
POT = (196, 92, 58)
POT_DARK = (160, 66, 40)
POT_LIGHT = (222, 124, 82)
SOIL = (96, 62, 42)
SOIL_DARK = (70, 43, 30)
LEAF = (74, 160, 84)
LEAF_DARK = (50, 124, 64)
ROOT = (214, 180, 128)
WHITE = (255, 252, 244)


def blend(x, y, color, alpha):
    if 0 <= x < CW and 0 <= y < CW:
        i = (y * CW + x) * 3
        if alpha >= 1.0:
            canvas[i] = color[0]
            canvas[i + 1] = color[1]
            canvas[i + 2] = color[2]
        else:
            canvas[i] = int(canvas[i] * (1 - alpha) + color[0] * alpha)
            canvas[i + 1] = int(canvas[i + 1] * (1 - alpha) + color[1] * alpha)
            canvas[i + 2] = int(canvas[i + 2] * (1 - alpha) + color[2] * alpha)


def fill_span(py, px0, px1, color, alpha=1.0):
    px0 = max(0, px0)
    px1 = min(CW - 1, px1)
    if px1 < px0 or not 0 <= py < CW:
        return
    if alpha >= 1.0:
        i = (py * CW + px0) * 3
        canvas[i:(py * CW + px1 + 1) * 3] = bytes(color) * (px1 - px0 + 1)
    else:
        for px in range(px0, px1 + 1):
            blend(px, py, color, alpha)


def rect(x0, y0, x1, y1, color, alpha=1.0):
    for y in range(int(y0 * SS), int(y1 * SS)):
        fill_span(y, int(x0 * SS), int(x1 * SS) - 1, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, angle=0.0):
    """Filled ellipse, optionally rotated by angle (radians)."""
    ca = math.cos(angle)
    sa = math.sin(angle)
    ext_y = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2) + 2
    y0 = int((cy - ext_y) * SS)
    y1 = int((cy + ext_y) * SS)
    # Solve the rotated-ellipse quadratic per scanline for the x span.
    qa = (ca / rx) ** 2 + (sa / ry) ** 2
    for py in range(y0, y1 + 1):
        dy = py / SS - cy
        qb = 2 * dy * (ca * sa / rx ** 2 - sa * ca / ry ** 2)
        qc = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1.0
        disc = qb * qb - 4 * qa * qc
        if disc < 0:
            continue
        root = math.sqrt(disc)
        xa = cx + (-qb - root) / (2 * qa)
        xb = cx + (-qb + root) / (2 * qa)
        fill_span(py, int(xa * SS), int(xb * SS), color, alpha)


def polygon(points, color, alpha=1.0):
    ys = [p[1] for p in points]
    y0 = int(min(ys) * SS)
    y1 = int(max(ys) * SS)
    n = len(points)
    for py in range(y0, y1 + 1):
        y = py / SS
        nodes = []
        for i in range(n):
            xa, ya = points[i]
            xb, yb = points[(i + 1) % n]
            if (ya <= y < yb) or (yb <= y < ya):
                nodes.append(xa + (y - ya) * (xb - xa) / (yb - ya))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            fill_span(py, int(nodes[i] * SS), int(nodes[i + 1] * SS),
                      color, alpha)


def capsule(xa, ya, xb, yb, radius, color, alpha=1.0):
    """Thick line segment with round caps."""
    dx = xb - xa
    dy = yb - ya
    length2 = dx * dx + dy * dy or 1.0
    x0 = int((min(xa, xb) - radius - 2) * SS)
    x1 = int((max(xa, xb) + radius + 2) * SS)
    y0 = int((min(ya, yb) - radius - 2) * SS)
    y1 = int((max(ya, yb) + radius + 2) * SS)
    for py in range(y0, y1 + 1):
        y = py / SS
        for px in range(x0, x1 + 1):
            x = px / SS
            t = ((x - xa) * dx + (y - ya) * dy) / length2
            t = max(0.0, min(1.0, t))
            ex = x - (xa + t * dx)
            ey = y - (ya + t * dy)
            if ex * ex + ey * ey <= radius * radius:
                blend(px, py, color, alpha)


def curve(p0, p1, p2, radius, color, alpha=1.0, steps=48):
    """Quadratic bezier as a thick stroke."""
    prev = p0
    for i in range(1, steps + 1):
        t = i / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        capsule(prev[0], prev[1], x, y, radius, color, alpha)
        prev = (x, y)


def outlined_ellipse(cx, cy, rx, ry, fill, line=7, angle=0.0):
    ellipse(cx, cy, rx + line, ry + line, INK, angle=angle)
    ellipse(cx, cy, rx, ry, fill, angle=angle)


def draw_background():
    rect(0, 0, W, 724, WALL)
    # Gentle wall panels so the backdrop stays quiet but not flat.
    for x in (128, 384, 640, 896):
        rect(x, 0, x + 5, 724, WALL_DARK, 0.45)
    # A soft sun patch high on the left, away from the action.
    ellipse(150, 150, 190, 120, WHITE, 0.16, angle=-0.4)
    rect(0, 724, W, W, FLOOR)
    rect(0, 712, W, 730, CREAM)
    rect(0, 730, W, 738, FLOOR_LINE)
    for y in (812, 898, 978):
        rect(0, y, W, y + 4, FLOOR_LINE, 0.7)
    # Oval rug grounding cat and mess together.
    ellipse(512, 884, 448, 104, INK, 0.18)
    ellipse(512, 874, 448, 104, RUG)
    ellipse(512, 874, 392, 82, (244, 190, 148))
    ellipse(512, 874, 330, 62, RUG, 0.55)


def draw_soil_and_plant():
    # Spilled soil: a dark arc sweeping from the pot mouth toward the cat.
    ellipse(238, 856, 196, 58, SOIL_DARK)
    ellipse(238, 844, 196, 58, SOIL)
    ellipse(420, 884, 170, 44, SOIL, 0.92)
    ellipse(120, 884, 110, 38, SOIL, 0.95)
    for (x, y, r) in [(150, 838, 15), (250, 824, 19), (340, 848, 14),
                      (452, 876, 13), (96, 872, 12), (520, 896, 10)]:
        ellipse(x, y, r, r * 0.62, SOIL_DARK, 0.8)
    # Muddy paw prints trailing from the soil across the rug to the cat,
    # kept in the open foreground so the trail actually reads.
    for (x, y, a) in [(356, 944, 0.3), (448, 966, 0.1)]:
        ellipse(x, y, 20, 14, SOIL, 0.92, angle=a)
        for k in (-1, 0, 1):
            ellipse(x + 17 + k * 5, y - 18 + abs(k) * 6, 7, 9,
                    SOIL, 0.92, angle=a)
    # The uprooted plant flopped out of the pot mouth, roots in the air.
    for (x2, y2) in [(96, 560), (140, 522), (196, 548)]:
        curve((238, 690), ((238 + x2) / 2 - 26, 606), (x2, y2), 6, ROOT)
        curve((238, 690), ((238 + x2) / 2 - 26, 606), (x2, y2), 2.5,
              (236, 208, 160))
    stems = [((210, 700), (120, 640), (72, 706)),
             ((214, 724), (130, 726), (86, 788)),
             ((226, 676), (168, 588), (118, 566))]
    for p0, p1, p2 in stems:
        curve(p0, p1, p2, 7, LEAF_DARK)
    leaves = [(72, 700, -0.7), (104, 650, -1.1), (86, 790, 0.5),
              (130, 756, 0.1), (118, 560, -0.9), (166, 600, -0.4),
              (60, 748, 0.9)]
    for (x, y, a) in leaves:
        ellipse(x, y, 46, 20, INK, angle=a)
        ellipse(x, y, 40, 15, LEAF, angle=a)
        capsule(x - 30 * math.cos(a), y - 30 * math.sin(a),
                x + 30 * math.cos(a), y + 30 * math.sin(a), 3, LEAF_DARK)


def draw_pot():
    # Terracotta pot lying on its side: wide mouth left, narrow base right.
    body = [(222, 596), (448, 648), (448, 812), (222, 856)]
    outline = [(210, 584), (460, 638), (460, 822), (210, 868)]
    polygon(outline, INK)
    polygon(body, POT)
    # Shading bands along the body.
    polygon([(300, 614), (352, 626), (352, 836), (300, 846)], POT_LIGHT, 0.75)
    polygon([(404, 640), (448, 648), (448, 812), (404, 820)], POT_DARK, 0.8)
    # Base disc at the right end.
    outlined_ellipse(448, 730, 26, 84, POT_DARK, line=6)
    ellipse(448, 730, 13, 58, POT)
    # Rim band and dark mouth at the left end, soil visible inside.
    outlined_ellipse(222, 726, 52, 136, POT_LIGHT, line=7)
    ellipse(222, 726, 36, 116, SOIL_DARK)
    ellipse(214, 760, 26, 76, SOIL)
    # A crack zig-zagging down the body.
    crack = [(330, 640), (356, 692), (332, 726), (366, 782), (348, 828)]
    for i in range(len(crack) - 1):
        capsule(crack[i][0], crack[i][1], crack[i + 1][0],
                crack[i + 1][1], 4, INK, 0.75)
    # Broken shards scattered by the soil.
    for pts in [[(128, 916), (196, 896), (184, 944)],
                [(492, 842), (548, 862), (508, 892)],
                [(262, 930), (316, 918), (300, 954)]]:
        cx = sum(p[0] for p in pts) / 3
        cy = sum(p[1] for p in pts) / 3
        big = [(cx + (x - cx) * 1.22, cy + (y - cy) * 1.22) for x, y in pts]
        polygon(big, INK)
        polygon(pts, POT_LIGHT)


def draw_tail():
    # Tail sweeping out to the right, tip flicked up clear of the body
    # so it reads as a tail, not a spare arm.
    curve((846, 852), (968, 828), (962, 664), 40, INK)
    curve((846, 852), (968, 828), (962, 664), 31, CAT)
    curve((962, 664), (960, 566), (902, 516), 40, INK)
    curve((962, 664), (960, 566), (902, 516), 31, CAT)
    ellipse(902, 516, 30, 30, CREAM)
    ellipse(902, 516, 30, 30, INK, 0.0)
    for (x, y) in [(958, 748), (964, 648)]:
        capsule(x - 28, y + 10, x + 26, y - 12, 11, CAT_DARK)


def draw_cat():
    cx = 692
    # Sitting body: a plump pear, chest puffed out.
    outlined_ellipse(cx, 668, 196, 238, CAT, line=8)
    ellipse(cx - 58, 600, 108, 150, CAT_LIGHT, 0.55, angle=0.25)
    # Cream belly.
    ellipse(cx, 742, 118, 156, CREAM)
    # Haunches either side.
    outlined_ellipse(cx - 168, 830, 82, 96, CAT, line=7, angle=0.35)
    outlined_ellipse(cx + 168, 830, 82, 96, CAT, line=7, angle=-0.35)
    # Body stripes.
    for (x, y, a) in [(cx - 178, 620, 0.5), (cx - 186, 700, 0.3),
                      (cx + 178, 620, -0.5), (cx + 186, 700, -0.3)]:
        capsule(x - 34 * math.cos(a), y - 34 * math.sin(a),
                x + 34 * math.cos(a), y + 34 * math.sin(a), 12, CAT_DARK)
    # The incriminating foreleg, stretched out and resting on the pot.
    capsule(cx - 118, 596, 452, 646, 47, INK)
    capsule(cx - 118, 596, 452, 646, 38, CAT)
    for (x, y) in [(520, 622), (566, 610)]:
        capsule(x, y - 30, x + 12, y + 30, 10, CAT_DARK)
    # Paw draped casually over the pot's top edge, toes dangling.
    outlined_ellipse(438, 648, 56, 42, CAT, line=7, angle=-0.25)
    for dx in (-30, -6, 18):
        capsule(438 + dx, 668, 438 + dx, 694, 4, INK, 0.8)
    ellipse(438, 640, 34, 22, CAT_LIGHT, 0.7, angle=-0.25)
    # Upright foreleg planted proudly in front.
    capsule(cx + 66, 700, cx + 66, 884, 46, INK)
    capsule(cx + 66, 700, cx + 66, 884, 37, CAT)
    outlined_ellipse(cx + 66, 902, 58, 36, CAT, line=7)
    for dx in (-22, 2, 26):
        capsule(cx + 66 + dx, 880, cx + 66 + dx, 904, 4, INK, 0.8)
    # Hind paws peeking out at the base.
    outlined_ellipse(cx - 150, 918, 66, 34, CAT, line=7, angle=0.15)
    outlined_ellipse(cx + 168, 918, 66, 34, CAT, line=7, angle=-0.15)
    for base in (cx - 150, cx + 168):
        for dx in (-24, 0, 24):
            capsule(base + dx, 898, base + dx, 922, 4, INK, 0.8)
    draw_head(cx)


def draw_head(cx):
    cy = 368
    # Ears, tall and unbothered.
    for side in (-1, 1):
        tip = (cx + side * 128, cy - 218)
        outer = [(cx + side * 52, cy - 128), tip, (cx + side * 172, cy - 52)]
        big = [(cx + (x - cx) * 1.09, cy + (y - cy) * 1.09) for x, y in outer]
        polygon(big, INK)
        polygon(outer, CAT)
        inner = [(cx + side * 84, cy - 116), (cx + side * 122, cy - 182),
                 (cx + side * 148, cy - 76)]
        polygon(inner, PINK)
    # Big round head, chin up.
    outlined_ellipse(cx, cy, 178, 164, CAT, line=8)
    # Forehead stripes.
    for dx in (-58, 0, 58):
        capsule(cx + dx, cy - 152, cx + dx, cy - 104, 11, CAT_DARK)
    for side in (-1, 1):
        capsule(cx + side * 150, cy - 30, cx + side * 108, cy - 14,
                10, CAT_DARK)
        capsule(cx + side * 154, cy + 34, cx + side * 112, cy + 44,
                10, CAT_DARK)
    # Cream muzzle.
    ellipse(cx - 52, cy + 74, 62, 46, CREAM)
    ellipse(cx + 52, cy + 74, 62, 46, CREAM)
    ellipse(cx, cy + 104, 54, 36, CREAM)
    # Half-lidded eyes glancing away from the mess, up and to the right.
    for side in (-1, 1):
        ex = cx + side * 72
        ey = cy - 6
        ellipse(ex, ey, 34, 30, INK)
        ellipse(ex, ey, 28, 24, WHITE)
        ellipse(ex + 13, ey - 7, 13, 17, INK)
        ellipse(ex + 17, ey - 13, 5, 6, WHITE)
        # Heavy smug eyelid slicing across the top half.
        polygon([(ex - 36, ey - 34), (ex + 36, ey - 34),
                 (ex + 36, ey - 2), (ex - 36, ey + 8)], CAT)
        capsule(ex - 36, ey + 8, ex + 36, ey - 2, 7, INK)
        # Raised brow, pure innocence.
        curve((ex - 34, ey - 58), (ex, ey - 74), (ex + 34, ey - 60),
              6, INK)
    # Small pink nose held high.
    polygon([(cx - 20, cy + 44), (cx + 20, cy + 44), (cx, cy + 68)], INK)
    polygon([(cx - 15, cy + 46), (cx + 15, cy + 46), (cx, cy + 63)], PINK)
    # Tiny self-satisfied smirk, curling up on one side.
    curve((cx, cy + 68), (cx - 4, cy + 86), (cx - 30, cy + 88), 6, INK)
    curve((cx, cy + 68), (cx + 14, cy + 90), (cx + 48, cy + 76), 6, INK)
    # Blush of total shamelessness.
    ellipse(cx - 128, cy + 62, 30, 17, PINK, 0.55, angle=0.2)
    ellipse(cx + 128, cy + 62, 30, 17, PINK, 0.55, angle=-0.2)
    # Whiskers, fanned with confidence.
    for side in (-1, 1):
        for (dy, tilt) in [(-16, -26), (4, 0), (24, 26)]:
            capsule(cx + side * 66, cy + 62 + dy,
                    cx + side * 196, cy + 62 + dy + tilt, 4, INK, 0.85)


def render():
    draw_background()
    draw_soil_and_plant()
    draw_pot()
    draw_tail()
    draw_cat()
    # Downscale the supersampled canvas with a 2x2 box filter.
    raw = bytearray()
    for y in range(W):
        raw.append(0)
        row = y * SS * CW * 3
        for x in range(W):
            i = row + x * SS * 3
            j = i + CW * 3
            raw.append((canvas[i] + canvas[i + 3] + canvas[j] +
                        canvas[j + 3]) // 4)
            raw.append((canvas[i + 1] + canvas[i + 4] + canvas[j + 1] +
                        canvas[j + 4]) // 4)
            raw.append((canvas[i + 2] + canvas[i + 5] + canvas[j + 2] +
                        canvas[j + 5]) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    if os.path.isdir("/output"):
        out = "/output/entry.png"
    else:
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "entry.png")
    with open(out, "wb") as fh:
        fh.write(png)
    print(out, len(png))


if __name__ == "__main__":
    render()
