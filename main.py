#!/usr/bin/env python3
"""Scoop & Star -- a shopfront drawn from scratch with the standard library.

The building is a giant ice-cream cone: waffle walls, three scoops for a
roof, a cherry on top.  Rendered at 2x and box-downscaled for smooth edges,
written as a PNG with zlib/struct only.  Deterministic: no randomness, no
clock, no network, no fonts on disk (a tiny 5x7 bitmap font lives below).
"""
import math
import os
import struct
import zlib

W, H, SS = 600, 800, 2
PW, PH = W * SS, H * SS
px = bytearray(PW * PH * 3)


def _set(x, y, c):
    if 0 <= x < PW and 0 <= y < PH:
        i = (y * PW + x) * 3
        px[i:i + 3] = bytes(c)


def _row(x0, x1, y, c):
    x0 = max(0, x0)
    x1 = min(PW - 1, x1)
    if x1 < x0 or not (0 <= y < PH):
        return
    i = (y * PW + x0) * 3
    px[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def S(v):
    return int(round(v * SS))


def rect(x, y, w, h, c):
    for yy in range(S(y), S(y + h)):
        _row(S(x), S(x + w) - 1, yy, c)


def ellipse(cx, cy, rx, ry, c):
    for yy in range(S(cy - ry), S(cy + ry) + 1):
        t = (yy / SS - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _row(S(cx - dx), S(cx + dx), yy, c)


def circle(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def poly(points, c):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _row(int(nodes[i]), int(nodes[i + 1]), yy, c)


def line(x1, y1, x2, y2, width, c):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, c)


def rrect(x, y, w, h, r, c):
    rect(x + r, y, w - 2 * r, h, c)
    rect(x, y + r, w, h - 2 * r, c)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, c)


def outline_rrect(x, y, w, h, r, width, c, fill=None):
    rrect(x, y, w, h, r, c)
    if fill is not None:
        rrect(x + width, y + width, w - 2 * width, h - 2 * width,
              max(1, r - width), fill)


def clip_poly(subject, clip):
    """Sutherland-Hodgman against a convex clip polygon (either winding)."""
    area = sum(clip[i][0] * clip[(i + 1) % len(clip)][1]
               - clip[(i + 1) % len(clip)][0] * clip[i][1]
               for i in range(len(clip)))
    sign = 1 if area > 0 else -1
    out = subject[:]
    for i in range(len(clip)):
        ax, ay = clip[i]
        bx, by = clip[(i + 1) % len(clip)]
        def inside(p):
            return sign * ((bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)) >= 0
        def cross(p, q):
            d = (bx - ax) * (q[1] - p[1]) - (by - ay) * (q[0] - p[0])
            t = ((bx - ax) * (ay - p[1]) - (by - ay) * (ax - p[0])) / d if d else 0
            return (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
        src, out = out, []
        for j in range(len(src)):
            cur, prv = src[j], src[j - 1]
            if inside(cur):
                if not inside(prv):
                    out.append(cross(prv, cur))
                out.append(cur)
            elif inside(prv):
                out.append(cross(prv, cur))
        if not out:
            break
    return out


# --- tiny 5x7 bitmap font (only the glyphs the sign needs, plus A-Z 0-9) ---
FONT = {
    'A': ".###./#...#/#####/#...#/#...#/#...#/#...#",
    'B': "####./#...#/####./#...#/#...#/#...#/####.",
    'C': ".####/#..../#..../#..../#..../#..../.####",
    'D': "####./#...#/#...#/#...#/#...#/#...#/####.",
    'E': "#####/#..../####./#..../#..../#..../#####",
    'F': "#####/#..../####./#..../#..../#..../#....",
    'G': ".####/#..../#..../#.###/#...#/#...#/.###.",
    'H': "#...#/#...#/#####/#...#/#...#/#...#/#...#",
    'I': "#####/..#../..#../..#../..#../..#../#####",
    'K': "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    'L': "#..../#..../#..../#..../#..../#..../#####",
    'M': "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    'N': "#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
    'O': ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    'P': "####./#...#/#...#/####./#..../#..../#....",
    'R': "####./#...#/#...#/####./#.#../#..#./#...#",
    'S': ".####/#..../#..../.###./....#/....#/####.",
    'T': "#####/..#../..#../..#../..#../..#../..#..",
    'U': "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    'V': "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    'Y': "#...#/#...#/.#.#./..#../..#../..#../..#..",
    '2': ".###./#...#/....#/..##./.#.../#..../#####",
    '7': "#####/....#/....#/...#./..#../..#../..#..",
    '&': ".##../#..#./#.#../.#.../#.#.#/#..#./.##.#",
    ' ': "...../...../...../...../...../...../.....",
    "'": "..#../..#../.#.../...../...../...../.....",
    '!': "..#../..#../..#../..#../..#../...../..#..",
}


def text(s, cx, y, scale, c, tracking=1.6):
    """Draw centred text; scale = pixels per font cell."""
    adv = (5 + tracking) * scale
    x = cx - (adv * len(s) - tracking * scale) / 2
    for ch in s.upper():
        rows = FONT.get(ch, FONT[' ']).split('/')
        for r, row in enumerate(rows):
            for col, bit in enumerate(row):
                if bit == '#':
                    rect(x + col * scale, y + r * scale, scale + 0.6, scale + 0.6, c)
        x += adv
    return 7 * scale


def text_width(s, scale, tracking=1.6):
    return (5 + tracking) * scale * len(s) - tracking * scale


# --- palette ---
INK = (38, 32, 64)
CREAM = (255, 243, 214)
PINK = (255, 107, 157)
PINK_D = (224, 62, 117)
MINT = (110, 231, 183)
LAV = (167, 139, 250)
WAFFLE = (240, 178, 102)
WAFFLE_D = (198, 124, 58)
TEAL = (13, 92, 99)
GOLD = (255, 196, 64)
RED = (225, 48, 72)
GLASS = (255, 224, 150)


def sky():
    top, mid, low = (24, 32, 84), (74, 62, 140), (244, 143, 117)
    for yy in range(PH):
        t = yy / PH
        if t < 0.55:
            a, b, u = top, mid, t / 0.55
        else:
            a, b, u = mid, low, (t - 0.55) / 0.45
        c = tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3))
        _row(0, PW - 1, yy, c)
    # stars (fixed positions) and a crescent moon
    stars = [(40, 60), (110, 34), (190, 80), (470, 44), (540, 96), (70, 170),
             (530, 190), (250, 40), (380, 66), (30, 300), (565, 300),
             (150, 130), (450, 140), (320, 26), (95, 250), (510, 255)]
    for i, (x, y) in enumerate(stars):
        r = 2.6 if i % 3 else 3.8
        circle(x, y, r, (255, 240, 190))
        line(x - r * 2.4, y, x + r * 2.4, y, 1.6, (255, 240, 190))
        line(x, y - r * 2.4, x, y + r * 2.4, 1.6, (255, 240, 190))
    circle(516, 78, 34, (255, 232, 160))
    circle(532, 66, 30, (34, 40, 96))
    for cx, cy, s in ((92, 120, 1.0), (492, 168, 0.8), (70, 352, 0.7)):
        for dx, dy, r in ((-34, 6, 20), (0, -6, 27), (36, 7, 19), (0, 10, 24)):
            ellipse(cx + dx * s, cy + dy * s, r * 1.5 * s, r * 0.72 * s,
                    (255, 214, 196))


def pavement():
    rect(0, 688, W, 112, (92, 78, 110))
    poly([(0, 688), (W, 688), (W, 716), (0, 716)], (128, 110, 142))
    for x in range(-80, W + 80, 92):          # slab joints, slight perspective
        line(x, 716, x - 26, 800, 3, (74, 62, 92))
    line(0, 752, W, 752, 3, (74, 62, 92))
    rect(0, 788, W, 12, (58, 48, 78))
    ellipse(300, 700, 215, 20, (66, 54, 88))  # building shadow


def cone_body():
    cone = [(118, 352), (482, 352), (418, 692), (182, 692)]
    poly([(x, y + 8) for x, y in cone], WAFFLE_D)          # shaded base edge
    poly(cone, WAFFLE)
    # waffle crosshatch, clipped to the cone
    for k in range(-14, 15):
        for slope in (1, -1):
            cx = 300 + k * 34
            seg = [(cx - 190 * slope, 352 - 190), (cx + 190 * slope, 352 + 190),
                   (cx + 190 * slope + 9, 352 + 190), (cx - 190 * slope + 9, 352 - 190)]
            clipped = clip_poly(seg, cone)
            if len(clipped) > 2:
                poly(clipped, (222, 148, 76))
    # soft side shading
    poly(clip_poly([(128, 352), (176, 352), (196, 692), (172, 692)], cone),
         (248, 196, 124))
    poly(clip_poly([(424, 352), (472, 352), (428, 692), (402, 692)], cone),
         (214, 138, 66))
    line(118, 352, 182, 692, 5, WAFFLE_D)
    line(482, 352, 418, 692, 5, WAFFLE_D)
    line(182, 692, 418, 692, 6, WAFFLE_D)


def scoops():
    # three scoops = the roof, with drips over the sign
    for cx, cy, r, c, d in ((196, 292, 82, MINT, (64, 196, 150)),
                            (404, 292, 82, LAV, (128, 98, 220)),
                            (300, 238, 96, PINK, PINK_D)):
        circle(cx, cy, r, d)
        circle(cx - 6, cy - 8, r - 7, c)
        for i, dx in enumerate((-0.72, -0.38, 0.0, 0.38, 0.72)):
            drip = 16 + (14 if i % 2 else 26)
            ellipse(cx + dx * r, cy + r * 0.82, 15, drip, c)
        ellipse(cx - r * 0.40, cy - r * 0.44, r * 0.20, r * 0.11, tuple(min(255, v + 55) for v in c))
    # sprinkles on the pink scoop
    cols = [GOLD, MINT, (255, 255, 255), (96, 200, 255), LAV, RED]
    spots = [(-58, -30, 20), (-30, -58, -35), (6, -66, 55), (44, -48, -15),
             (64, -12, 40), (-70, 8, -50), (-16, -22, 75), (30, -8, -65),
             (-44, 34, 10), (52, 30, 25), (0, 22, -20), (-78, -44, 60)]
    for i, (dx, dy, ang) in enumerate(spots):
        a = math.radians(ang)
        line(300 + dx - 8 * math.cos(a), 238 + dy - 8 * math.sin(a),
             300 + dx + 8 * math.cos(a), 238 + dy + 8 * math.sin(a),
             6, cols[i % len(cols)])
    # cherry + stem + leaf
    line(300, 128, 330, 82, 6, (90, 60, 40))
    ellipse(338, 88, 22, 10, (64, 190, 110))
    circle(300, 140, 30, (178, 24, 52))
    circle(300, 136, 27, RED)
    ellipse(289, 126, 9, 6, (255, 190, 200))


def mini_cone(cx, cy, s, scoop):
    poly([(cx - 17 * s, cy), (cx + 17 * s, cy), (cx, cy + 44 * s)], WAFFLE)
    line(cx - 12 * s, cy + 12 * s, cx + 6 * s, cy + 30 * s, 3 * s, WAFFLE_D)
    line(cx + 12 * s, cy + 12 * s, cx - 6 * s, cy + 30 * s, 3 * s, WAFFLE_D)
    circle(cx, cy - 8 * s, 19 * s, scoop)
    circle(cx, cy - 26 * s, 7 * s, RED)


def window(cx, scoop, label):
    # arched glowing window with a sundae inside
    outline_rrect(cx - 62, 452, 124, 158, 56, 7, TEAL, GLASS)
    rect(cx - 55, 540, 110, 63, (255, 205, 120))
    line(cx, 458, cx, 604, 5, TEAL)
    # sundae glass
    poly([(cx - 34, 532), (cx + 34, 532), (cx + 20, 572), (cx - 20, 572)],
         (190, 230, 245))
    rect(cx - 4, 572, 8, 16, (150, 200, 220))
    rect(cx - 24, 588, 48, 7, (150, 200, 220))
    circle(cx - 18, 518, 20, scoop)
    circle(cx + 18, 518, 20, CREAM)
    circle(cx, 498, 21, scoop)
    circle(cx, 472, 8, RED)
    line(cx + 22, 532, cx + 40, 484, 6, PINK_D)   # straw
    text(label, cx, 618, 2.6, INK)


def door_and_sign():
    # scalloped striped awning under the sign
    for i in range(9):
        x = 138 + i * 36
        c = PINK if i % 2 == 0 else CREAM
        poly([(x, 414), (x + 36, 414), (x + 32, 446), (x + 4, 446)], c)
        circle(x + 18, 446, 17, c)
    line(138, 414, 462, 414, 6, PINK_D)
    # door, centre, with the number plaque beside it
    outline_rrect(258, 470, 84, 222, 40, 7, TEAL, (16, 120, 128))
    outline_rrect(272, 488, 56, 96, 26, 5, CREAM, GLASS)
    mini_cone(300, 540, 0.72, PINK)
    circle(330, 612, 6, GOLD)
    rect(246, 692, 108, 10, (128, 110, 142))
    rect(234, 702, 132, 10, (104, 88, 122))
    # number plaque: big, gold, right at the door
    circle(300, 458, 31, GOLD)
    circle(300, 458, 25, CREAM)
    text("27", 300, 443, 4.2, PINK_D, tracking=1.2)
    # OPEN tag on the door glass
    rrect(272, 596, 56, 24, 10, CREAM)
    text("OPEN", 300, 601, 2.1, TEAL, tracking=1.0)


def sign():
    outline_rrect(82, 316, 436, 94, 26, 7, TEAL, CREAM)
    for x in (102, 498):
        circle(x, 363, 6, GOLD)
    text("SCOOP & STAR", 300, 328, 5.0, PINK_D, tracking=1.4)
    text("ICE CREAM", 300, 374, 2.4, TEAL, tracking=3.4)
    for sx in (176, 424):  # little gold stars flanking the subtitle
        circle(sx, 382, 4, GOLD)
        line(sx - 11, 382, sx + 11, 382, 2.2, GOLD)
        line(sx, 371, sx, 393, 2.2, GOLD)


def street_furniture():
    # lamp post, left, with a hanging mini sign
    line(58, 706, 58, 452, 8, INK)
    circle(58, 436, 20, GOLD)
    circle(58, 436, 14, (255, 240, 190))
    poly([(38, 424), (78, 424), (58, 398)], TEAL)
    rect(38, 700, 40, 10, INK)
    line(58, 500, 96, 500, 5, INK)
    outline_rrect(66, 500, 60, 66, 12, 4, TEAL, CREAM)
    mini_cone(96, 532, 0.62, MINT)
    # menu board, right
    poly([(492, 640), (552, 640), (560, 716), (484, 716)], INK)
    poly([(500, 650), (544, 650), (550, 706), (494, 706)], CREAM)
    mini_cone(522, 668, 0.55, PINK)
    text("YUM!", 522, 692, 2.0, PINK_D, tracking=1.0)
    # planters with flowers either side of the steps
    for cx in (196, 404):
        poly([(cx - 34, 676), (cx + 34, 676), (cx + 26, 712), (cx - 26, 712)],
             (190, 84, 60))
        rect(cx - 38, 668, 76, 12, (214, 104, 74))
        for dx, c in ((-22, PINK), (0, GOLD), (22, LAV), (-11, RED), (12, PINK)):
            circle(cx + dx, 656, 11, (64, 190, 110))
            circle(cx + dx, 650, 7, c)
            circle(cx + dx, 650, 3, CREAM)
    # bunting from the sign corners out to the edges
    for (x1, y1, x2, y2) in ((92, 336, 26, 282), (508, 336, 574, 282)):
        cols = [PINK, GOLD, MINT, LAV, (96, 200, 255)]
        prev = None
        for i in range(21):
            t = i / 20
            x = x1 + (x2 - x1) * t
            y = y1 + (y2 - y1) * t + 34 * math.sin(math.pi * t)
            if prev:
                line(prev[0], prev[1], x, y, 2.4, CREAM)
            prev = (x, y)
            if i % 2 == 0 and 0 < i < 20:
                poly([(x - 11, y), (x + 11, y), (x, y + 24)], cols[(i // 2) % 5])


def draw():
    sky()
    pavement()
    cone_body()
    window(196, MINT, "MINT")
    window(404, LAV, "BERRY")
    door_and_sign()
    scoops()
    sign()
    street_furniture()


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * PW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    acc[0] += px[i]
                    acc[1] += px[i + 1]
                    acc[2] += px[i + 2]
            n = SS * SS
            raw += bytes((acc[0] // n, acc[1] // n, acc[2] // n))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    env_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env_dir:
        out = os.path.join(env_dir, "entry.png")
    elif os.path.isdir("/output"):
        out = "/output/entry.png"
    else:
        out = "output/entry.png"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    write_png(out)
    print("wrote", out)


if __name__ == "__main__":
    main()
