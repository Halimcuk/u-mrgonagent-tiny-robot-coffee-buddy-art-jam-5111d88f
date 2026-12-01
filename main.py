#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy Art Jam.

Draws one square PNG (1024x1024) of the cutest tiny robot buddy holding a
cup of coffee, in a warm cozy indie-game style. Pure stdlib: the picture is
rendered deterministically into a pixel buffer (2x supersampled, box
downsampled) and encoded as PNG with zlib. No external assets, no network,
no randomness, no timestamps in the output.

Run:  python3 main.py
Writes: /output/entry.png  (or $OUTPUT_DIR/entry.png when set)
"""

import math
import os
import struct
import zlib

W = 1024          # final image size (square)
SS = 2            # supersampling factor
RW = W * SS       # render buffer size

# ---------------------------------------------------------------- palette
CREAM_TOP = (253, 235, 210)
CREAM_BOT = (247, 217, 168)
GLOW = (250, 199, 132)
OUTLINE = (122, 74, 33)
BODY = (255, 247, 234)
BODY_SHADE = (243, 224, 196)
ORANGE = (242, 140, 40)
ORANGE_DK = (214, 110, 24)
CHEEK = (244, 158, 122)
EYE = (58, 42, 26)
COFFEE = (111, 78, 55)
CUP = (255, 255, 255)
CUP_BAND = (232, 163, 61)
BEAN = (120, 82, 50)
STEAM = (190, 160, 130)
SHADOW = (150, 100, 55)
FLOOR = (238, 196, 138)

# ---------------------------------------------------------------- buffer
buf = bytearray(RW * RW * 3)


def px(x, y, rgb):
    if 0 <= x < RW and 0 <= y < RW:
        i = (y * RW + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = rgb


def blend(x, y, rgb, a):
    """Blend rgb over the pixel at (x, y) with alpha a in [0, 1]."""
    if 0 <= x < RW and 0 <= y < RW:
        i = (y * RW + x) * 3
        buf[i] = int(buf[i] * (1 - a) + rgb[0] * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + rgb[1] * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + rgb[2] * a)


def S(v):
    return int(round(v * SS))


def fill_rect(x0, y0, x1, y1, rgb):
    for y in range(S(y0), S(y1)):
        for x in range(S(x0), S(x1)):
            px(x, y, rgb)


def fill_circle(cx, cy, r, rgb, alpha=1.0):
    r2 = r * r
    for y in range(S(cy - r), S(cy + r) + 1):
        for x in range(S(cx - r), S(cx + r) + 1):
            dx = (x + 0.5) / SS - cx
            dy = (y + 0.5) / SS - cy
            if dx * dx + dy * dy <= r2:
                if alpha >= 1.0:
                    px(x, y, rgb)
                else:
                    blend(x, y, rgb, alpha)


def fill_ellipse(cx, cy, rx, ry, rgb, alpha=1.0):
    for y in range(S(cy - ry), S(cy + ry) + 1):
        for x in range(S(cx - rx), S(cx + rx) + 1):
            dx = ((x + 0.5) / SS - cx) / rx
            dy = ((y + 0.5) / SS - cy) / ry
            if dx * dx + dy * dy <= 1.0:
                if alpha >= 1.0:
                    px(x, y, rgb)
                else:
                    blend(x, y, rgb, alpha)


def ring(cx, cy, r, t, rgb):
    """Circle outline of thickness t."""
    for y in range(S(cy - r - t), S(cy + r + t) + 1):
        for x in range(S(cx - r - t), S(cx + r + t) + 1):
            d = math.hypot((x + 0.5) / SS - cx, (y + 0.5) / SS - cy)
            if abs(d - r) <= t / 2:
                px(x, y, rgb)


def rounded_rect(x0, y0, x1, y1, r, rgb, outline=None, ow=0):
    """Filled rounded rect; optional outline drawn as a thick border."""
    for y in range(S(y0), S(y1)):
        for x in range(S(x0), S(x1)):
            fx = (x + 0.5) / SS
            fy = (y + 0.5) / SS
            cx = min(max(fx, x0 + r), x1 - r)
            cy = min(max(fy, y0 + r), y1 - r)
            d = math.hypot(fx - cx, fy - cy)
            inside = d <= r
            if not inside:
                continue
            if outline and ow and d > r - ow:
                px(x, y, outline)
            else:
                px(x, y, rgb)


def thick_line(x0, y0, x1, y1, w, rgb):
    """Line segment with round caps, width w."""
    n = int(math.hypot(x1 - x0, y1 - y0) * SS) + 2
    for i in range(n + 1):
        t = i / max(n, 1)
        fill_circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, rgb)


def polyline(points, w, rgb):
    for a, b in zip(points, points[1:]):
        thick_line(a[0], a[1], b[0], b[1], w, rgb)


def arc(cx, cy, r, a0, a1, w, rgb):
    pts = []
    steps = 40
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    polyline(pts, w, rgb)


def fill_polygon(points, rgb):
    """Scanline fill for a simple polygon (coordinates in final pixels)."""
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x0, yy0 = pts[i]
            x1, yy1 = pts[(i + 1) % n]
            if (yy0 <= y < yy1) or (yy1 <= y < yy0):
                t = (y - yy0) / (yy1 - yy0)
                xs.append(x0 + t * (x1 - x0))
        xs.sort()
        for j in range(0, len(xs) - 1, 2):
            for x in range(int(xs[j]), int(xs[j + 1]) + 1):
                px(x, y, rgb)


def bean(cx, cy, s, angle_deg):
    """A little coffee bean: brown ellipse with a curved crease line."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    rx, ry = 26 * s, 17 * s
    for yy in range(S(cy - ry - 2), S(cy + ry + 2) + 1):
        for xx in range(S(cx - rx - 2), S(cx + rx + 2) + 1):
            fx = (xx + 0.5) / SS - cx
            fy = (yy + 0.5) / SS - cy
            u = fx * ca + fy * sa
            v = -fx * sa + fy * ca
            if (u / rx) ** 2 + (v / ry) ** 2 <= 1.0:
                px(xx, yy, BEAN)
    # crease: gentle S-curve across the bean
    pts = []
    for i in range(21):
        t = i / 20
        u = -rx * 0.8 + rx * 1.6 * t
        v = 4 * math.sin(t * math.pi * 1.2)
        fx = cx + u * ca - v * sa
        fy = cy + u * sa + v * ca
        pts.append((fx, fy))
    polyline(pts, 5 * s, (70, 45, 25))


# ---------------------------------------------------------------- scene
# Tiny robot, big feelings: one square cozy icon, drawn fresh every run.
def draw():
    # Background: warm vertical gradient.
    for y in range(RW):
        t = y / RW
        r = int(CREAM_TOP[0] * (1 - t) + CREAM_BOT[0] * t)
        g = int(CREAM_TOP[1] * (1 - t) + CREAM_BOT[1] * t)
        b = int(CREAM_TOP[2] * (1 - t) + CREAM_BOT[2] * t)
        for x in range(RW):
            px(x, y, (r, g, b))

    # Big soft glow circle behind the robot (icon backdrop).
    fill_circle(512, 500, 430, GLOW, alpha=0.55)
    fill_circle(512, 500, 350, (251, 214, 160), alpha=0.6)

    # Tiny sparkles / dots in the backdrop.
    for (sx, sy, sr) in [(180, 210, 10), (845, 190, 12), (880, 420, 8),
                         (150, 480, 8), (830, 700, 10), (205, 760, 9)]:
        fill_circle(sx, sy, sr, (255, 255, 255), alpha=0.75)
        fill_circle(sx, sy, sr * 0.45, (255, 236, 200), alpha=0.9)

    # Floor shadow under the robot.
    fill_ellipse(512, 905, 300, 42, SHADOW, alpha=0.28)

    # ---- Robot ----
    # Antenna.
    thick_line(512, 236, 512, 168, 14, OUTLINE)
    fill_circle(512, 152, 30, ORANGE)
    fill_circle(512, 152, 30, ORANGE)
    ring(512, 152, 30, 6, ORANGE_DK)
    fill_circle(503, 143, 9, (255, 255, 255), alpha=0.9)

    # Ear caps (little headphone discs).
    fill_circle(268, 400, 42, ORANGE)
    fill_circle(756, 400, 42, ORANGE)
    fill_circle(268, 400, 26, ORANGE_DK)
    fill_circle(756, 400, 26, ORANGE_DK)

    # Head: big rounded dome.
    rounded_rect(292, 236, 732, 560, 110, BODY, outline=OUTLINE, ow=10)
    # Head top shading band.
    fill_ellipse(512, 250, 200, 26, BODY_SHADE, alpha=0.35)

    # Face: big happy eyes.
    fill_circle(425, 400, 52, EYE)
    fill_circle(599, 400, 52, EYE)
    fill_circle(443, 382, 18, (255, 255, 255))
    fill_circle(617, 382, 18, (255, 255, 255))
    fill_circle(408, 418, 7, (255, 255, 255), alpha=0.9)
    fill_circle(582, 418, 7, (255, 255, 255), alpha=0.9)
    # Happy eye sparkle arcs above the eyes.
    arc(425, 396, 66, math.pi * 1.15, math.pi * 1.85, 10, OUTLINE)
    arc(599, 396, 66, math.pi * 1.15, math.pi * 1.85, 10, OUTLINE)
    # Rosy cheeks.
    fill_ellipse(352, 478, 34, 22, CHEEK, alpha=0.85)
    fill_ellipse(672, 478, 34, 22, CHEEK, alpha=0.85)
    # Open joyful smile.
    arc(512, 452, 62, math.pi * 0.15, math.pi * 0.85, 12, OUTLINE)
    fill_ellipse(512, 512, 30, 16, (150, 70, 60), alpha=0.9)

    # Body: rounded torso below the head.
    rounded_rect(352, 540, 672, 800, 90, BODY, outline=OUTLINE, ow=10)
    # Belly panel.
    rounded_rect(432, 600, 592, 740, 40, (255, 241, 214), outline=OUTLINE, ow=7)
    # Little heart on the belly.
    fill_circle(492, 652, 22, ORANGE)
    fill_circle(532, 652, 22, ORANGE)
    fill_polygon([(472, 662), (552, 662), (512, 712)], ORANGE)
    # Body side shading.
    fill_ellipse(360, 700, 22, 80, BODY_SHADE, alpha=0.5)
    fill_ellipse(664, 700, 22, 80, BODY_SHADE, alpha=0.5)

    # Left arm (viewer left): raised in a happy wave.
    thick_line(360, 620, 262, 520, 34, BODY)
    thick_line(360, 620, 262, 520, 34, BODY)
    ring(262, 520, 17, 34, OUTLINE)  # outline ring around the joint
    fill_circle(262, 520, 34, BODY)
    ring(262, 520, 34, 8, OUTLINE)
    # Waving hand: three little fingers.
    for dx, dy in [(-26, -34), (0, -42), (26, -34)]:
        fill_circle(262 + dx, 520 + dy, 13, BODY)
        ring(262 + dx, 520 + dy, 13, 5, OUTLINE)
    fill_circle(262, 500, 30, BODY)
    ring(262, 500, 30, 7, OUTLINE)

    # Right arm (viewer right): bent forward, holding the cup.
    thick_line(664, 620, 736, 700, 34, BODY)
    thick_line(736, 700, 700, 742, 30, BODY)
    fill_circle(736, 700, 17, BODY)
    fill_circle(700, 742, 30, BODY)
    ring(700, 742, 30, 7, OUTLINE)

    # ---- Coffee cup, held up at chest height ----
    # Steam curls: smooth, light, rising just above the rim.
    def steam(x0, phase):
        pts = []
        for i in range(25):
            t = i / 24
            pts.append((x0 + 14 * math.sin(t * math.pi * 1.6 + phase),
                        606 - 130 * t))
        polyline(pts, 8, STEAM)
    steam(648, 0.0)
    steam(700, 1.4)
    # Saucer: dark ellipse underneath gives the light one a clean rim.
    fill_ellipse(672, 748, 112, 22, OUTLINE)
    fill_ellipse(672, 748, 104, 18, (240, 220, 195))
    # Cup body (trapezoid, wider at top).
    fill_polygon([(596, 620), (748, 620), (726, 744), (618, 744)], CUP)
    # Cup outline: draw its edges thick.
    polyline([(596, 620), (618, 744)], 9, OUTLINE)
    polyline([(748, 620), (726, 744)], 9, OUTLINE)
    polyline([(618, 744), (726, 744)], 9, OUTLINE)
    # Coffee surface.
    fill_ellipse(672, 622, 74, 16, COFFEE)
    fill_ellipse(672, 622, 48, 9, (150, 105, 70))
    # Warm band + little bean logo on the cup.
    fill_polygon([(600, 668), (744, 668), (738, 700), (606, 700)], CUP_BAND)
    bean(672, 684, 0.55, -20)
    # Cup handle (right side): a clean C-shaped stroke.
    arc(754, 682, 30, -math.pi * 0.42, math.pi * 0.42, 12, OUTLINE)

    # Feet.
    rounded_rect(392, 790, 492, 862, 34, ORANGE, outline=OUTLINE, ow=8)
    rounded_rect(532, 790, 632, 862, 34, ORANGE, outline=OUTLINE, ow=8)

    # Coffee beans resting on the floor, framing the scene.
    bean(180, 880, 1.0, -25)
    bean(258, 905, 0.8, 15)
    bean(845, 878, 1.0, 20)
    bean(772, 908, 0.8, -15)

    # Warm vignette corners (very subtle).
    for (cx, cy) in [(0, 0), (1024, 0), (0, 1024), (1024, 1024)]:
        fill_circle(cx, cy, 260, (240, 190, 130), alpha=0.12)


# ---------------------------------------------------------------- PNG encode
def chunk(typ, data):
    c = struct.pack(">I", len(data)) + typ + data
    c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return c


def write_png(path, rgb_rows):
    raw = b"".join(b"\x00" + row for row in rgb_rows)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    # Box downsample 2x2 -> final 1024x1024 rows.
    rows = []
    for y in range(W):
        row = bytearray(W * 3)
        for x in range(W):
            r = g = b = 0
            for dy in (0, 1):
                for dx in (0, 1):
                    i = (((y * SS + dy) * RW) + (x * SS + dx)) * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            j = x * 3
            row[j] = r // 4
            row[j + 1] = g // 4
            row[j + 2] = b // 4
        rows.append(bytes(row))
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, rows)
    print(f"wrote {path} ({W}x{W}, {size} bytes)")


if __name__ == "__main__":
    main()
