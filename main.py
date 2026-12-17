#!/usr/bin/env python3
"""Night Shift Operator: retro-futuristic mission patch.

One original high-contrast mission patch for an autonomous night-shift
AI operator, drawn procedurally with the standard library only: a flat
mid-century screen-print emblem (deep navy, cream, burnt orange, teal,
amber) that stays readable at sleeve-patch size. A cream robot head in
profile -- chunky headset, microphone boom, one amber eye, star-tipped
antenna -- sits inside a crescent moon, ringed by real curved lettering
typeset from a hand-drawn stroke font: "NIGHT SHIFT OPERATOR" over
"AUTONOMOUS - 03:00". Lettering is drawn, never prompted into an image
model, so spelling is exact and edges are crisp.

Rendering is a small scanline rasteriser at twice the output size,
box-downsampled for anti-aliasing, then written as a 1024x1024 PNG
with zlib. No network, no dependencies, deterministic output.
Writes /output/entry.png, falling back to ./output/entry.png when
/output is not writable (local runs).
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2                      # supersample factor
W = SIZE * SS
CX = CY = SIZE / 2.0

NAVY = (10, 38, 66)
NAVY_DEEP = (7, 28, 50)
CREAM = (246, 231, 199)
ORANGE = (224, 108, 38)
TEAL = (28, 128, 134)
AMBER = (242, 160, 44)
INK = (8, 30, 52)

_buf = bytearray(W * W * 3)


def _span(y, x0, x1, colour):
    """Fill one horizontal span at supersampled row y (1024-space x)."""
    if y < 0 or y >= W:
        return
    a = max(0, int(round(x0 * SS)))
    b = min(W - 1, int(round(x1 * SS)))
    if b < a:
        return
    row = y * W * 3
    px = bytes(colour)
    _buf[row + a * 3: row + (b + 1) * 3] = px * (b - a + 1)


def rect(x, y, w, h, colour):
    for yy in range(int(y * SS), int((y + h) * SS)):
        _span(yy, x, x + w, colour)


def disc(cx, cy, r, colour):
    y0 = int((cy - r) * SS)
    y1 = int((cy + r) * SS)
    for yy in range(y0, y1 + 1):
        dy = (yy + 0.5) / SS - cy
        if abs(dy) >= r:
            continue
        dx = math.sqrt(r * r - dy * dy)
        _span(yy, cx - dx, cx + dx, colour)


def polygon(points, colour):
    ys = [p[1] for p in points]
    y0 = int(min(ys) * SS)
    y1 = int(max(ys) * SS)
    n = len(points)
    for yy in range(y0, y1 + 1):
        y = (yy + 0.5) / SS
        nodes = []
        for i in range(n):
            x1, y1p = points[i]
            x2, y2p = points[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                nodes.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(yy, nodes[i], nodes[i + 1], colour)


def capsule(x1, y1, x2, y2, width, colour):
    """Thick line segment with round caps."""
    r = width / 2.0
    minx = int((min(x1, x2) - r) * SS)
    maxx = int((max(x1, x2) + r) * SS)
    miny = int((min(y1, y2) - r) * SS)
    maxy = int((max(y1, y2) + r) * SS)
    vx, vy = x2 - x1, y2 - y1
    length2 = vx * vx + vy * vy or 1.0
    px = bytes(colour)
    for yy in range(max(0, miny), min(W - 1, maxy) + 1):
        y = (yy + 0.5) / SS
        row = yy * W * 3
        for xx in range(max(0, minx), min(W - 1, maxx) + 1):
            x = (xx + 0.5) / SS
            t = ((x - x1) * vx + (y - y1) * vy) / length2
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            dx = x - (x1 + t * vx)
            dy = y - (y1 + t * vy)
            if dx * dx + dy * dy <= r * r:
                _buf[row + xx * 3: row + xx * 3 + 3] = px


def polyline(points, width, colour):
    for i in range(len(points) - 1):
        capsule(points[i][0], points[i][1],
                points[i + 1][0], points[i + 1][1], width, colour)


def rrect(x, y, w, h, r, colour):
    rect(x + r, y, w - 2 * r, h, colour)
    rect(x, y + r, w, h - 2 * r, colour)
    disc(x + r, y + r, r, colour)
    disc(x + w - r, y + r, r, colour)
    disc(x + r, y + h - r, r, colour)
    disc(x + w - r, y + h - r, r, colour)


def star4(cx, cy, r, colour):
    """Four-point sparkle star, the patch's recurring motif."""
    waist = r * 0.22
    polygon([(cx, cy - r), (cx + waist, cy - waist), (cx + r, cy),
             (cx + waist, cy + waist), (cx, cy + r),
             (cx - waist, cy + waist), (cx - r, cy),
             (cx - waist, cy - waist)], colour)


def arc_band(cx, cy, r, width, start_deg, end_deg, colour):
    steps = max(8, int(abs(end_deg - start_deg) / 4))
    pts = []
    for i in range(steps + 1):
        a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    polyline(pts, width, colour)


# ---------------------------------------------------------------- font
# Hand-drawn stroke glyphs in a 0.7 x 1.0 box, y down. Only the letters
# the ring needs. Each glyph is a list of strokes; each stroke a list
# of (x, y) points.

def _ellipse(cx, cy, rx, ry, a0, a1, steps=14):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / steps)))
            for i in range(steps + 1)]


GLYPHS = {
    "A": [[(0, 1), (0.35, 0), (0.7, 1)], [(0.14, 0.64), (0.56, 0.64)]],
    "E": [[(0.66, 0), (0, 0), (0, 1), (0.66, 1)], [(0, 0.5), (0.56, 0.5)]],
    "F": [[(0.66, 0), (0, 0), (0, 1)], [(0, 0.5), (0.56, 0.5)]],
    "G": [_ellipse(0.36, 0.5, 0.34, 0.5, -55, 300),
          [(0.38, 0.56), (0.7, 0.56), (0.7, 0.92)]],
    "H": [[(0, 0), (0, 1)], [(0.7, 0), (0.7, 1)], [(0, 0.5), (0.7, 0.5)]],
    "I": [[(0.35, 0), (0.35, 1)], [(0.05, 0), (0.65, 0)],
          [(0.05, 1), (0.65, 1)]],
    "M": [[(0, 1), (0, 0), (0.35, 0.58), (0.7, 0), (0.7, 1)]],
    "N": [[(0, 1), (0, 0), (0.7, 1), (0.7, 0)]],
    "O": [_ellipse(0.35, 0.5, 0.35, 0.5, 0, 360)],
    "P": [[(0, 1), (0, 0), (0.42, 0)],
          _ellipse(0.42, 0.26, 0.28, 0.26, -90, 90),
          [(0.42, 0.52), (0, 0.52)]],
    "R": [[(0, 1), (0, 0), (0.42, 0)],
          _ellipse(0.42, 0.26, 0.28, 0.26, -90, 90),
          [(0.42, 0.52), (0, 0.52)], [(0.34, 0.52), (0.7, 1)]],
    "S": [[(0.62, 0.16), (0.45, 0.02), (0.2, 0.04), (0.06, 0.2),
           (0.12, 0.38), (0.35, 0.5), (0.58, 0.62), (0.64, 0.8),
           (0.5, 0.97), (0.24, 0.98), (0.06, 0.86)]],
    "T": [[(0, 0), (0.7, 0)], [(0.35, 0), (0.35, 1)]],
    "U": [[(0, 0), (0, 0.68)], _ellipse(0.35, 0.68, 0.35, 0.32, 180, 0),
          [(0.7, 0.68), (0.7, 0)]],
    "0": [_ellipse(0.35, 0.5, 0.33, 0.5, 0, 360)],
    "3": [_ellipse(0.34, 0.26, 0.3, 0.26, -110, 110),
          _ellipse(0.34, 0.74, 0.32, 0.26, -110, 110)],
    ":": [[(0.35, 0.3), (0.35, 0.34)], [(0.35, 0.68), (0.35, 0.72)]],
    "-": [[(0.05, 0.5), (0.65, 0.5)]],
    " ": [],
}


def ring_text(text, radius, centre_deg, span_deg, colour,
              glyph_h=58.0, stroke=9.5, flip=False):
    """Typeset text along the patch ring, one glyph at a time.

    flip=False: top arc, glyph tops point outward, reading clockwise.
    flip=True: bottom arc, glyph tops point inward so the line reads
    left to right along the bottom of the ring.
    """
    glyph_w = glyph_h * 0.7
    n = len(text)
    for i, ch in enumerate(text):
        frac = i / (n - 1) if n > 1 else 0.5
        if flip:
            ang = math.radians(centre_deg + span_deg / 2
                               - span_deg * frac)
        else:
            ang = math.radians(centre_deg - span_deg / 2
                               + span_deg * frac)
        radial = (math.cos(ang), math.sin(ang))
        up = (-radial[0], -radial[1]) if flip else radial
        right = (-up[1], up[0])
        gx = CX + radius * radial[0]
        gy = CY + radius * radial[1]
        for stroke_pts in GLYPHS[ch]:
            pts = []
            for lx, ly in stroke_pts:
                ox = (lx - 0.35) * glyph_w
                oy = (0.5 - ly) * glyph_h
                pts.append((gx + right[0] * ox + up[0] * oy,
                            gy + right[1] * ox + up[1] * oy))
            if len(pts) == 1:
                disc(pts[0][0], pts[0][1], stroke / 2, colour)
            else:
                polyline(pts, stroke, colour)


# ---------------------------------------------------------------- scene

def draw_patch():
    # Ground and patch rings: cream keyline, teal pinstripe, navy ring
    # carrying the lettering, cream pinstripe, navy inner field.
    rect(0, 0, SIZE, SIZE, NAVY_DEEP)
    disc(CX, CY, 494, CREAM)
    disc(CX, CY, 480, TEAL)
    disc(CX, CY, 468, NAVY)
    disc(CX, CY, 400, CREAM)
    disc(CX, CY, 390, NAVY_DEEP)

    # Crescent moon cradling the operator, left of centre.
    disc(438, 512, 302, CREAM)
    disc(556, 452, 262, NAVY_DEEP)
    # Moon craters, kept quiet so the silhouette stays bold.
    disc(268, 428, 26, (232, 211, 168))
    disc(300, 612, 36, (232, 211, 168))
    disc(238, 540, 16, (232, 211, 168))

    # Stars in the open navy, right of the moon, clear of the antenna.
    star4(790, 238, 34, ORANGE)
    star4(838, 356, 24, CREAM)
    star4(806, 492, 16, CREAM)
    star4(726, 322, 15, CREAM)

    # Horizon stripes low in the field, clipped by the ring by design
    # (their ends stop inside the inner disc's chord).
    rect(262, 766, 500, 26, ORANGE)
    rect(332, 802, 360, 20, TEAL)

    # Neck and collar / shoulders: the operator's uniform base,
    # sitting on the horizon stripes.
    rect(540, 640, 92, 62, TEAL)
    polygon([(452, 750), (700, 750), (648, 678), (504, 678)], TEAL)
    polygon([(452, 750), (700, 750), (672, 714), (480, 714)], CREAM)
    disc(576, 706, 13, ORANGE)

    # Robot head in profile, facing right: one bold cream silhouette.
    rrect(442, 328, 286, 344, 130, CREAM)
    # Cheek rivets on the face plate, clear of the microphone boom.
    disc(540, 596, 9, INK)
    disc(572, 606, 9, INK)

    # Headset band over the crown (arc through the top, 270 degrees),
    # ear cup overlapping the near edge of the head.
    arc_band(578, 516, 198, 36, 178, 338, TEAL)
    arc_band(578, 516, 198, 10, 178, 338, ORANGE)
    disc(468, 534, 68, ORANGE)
    disc(468, 534, 52, TEAL)
    disc(468, 534, 21, CREAM)
    disc(468, 534, 8, INK)

    # Antenna with the sparkle-star tip.
    capsule(618, 336, 656, 258, 17, CREAM)
    disc(618, 340, 20, TEAL)
    star4(662, 232, 44, ORANGE)

    # The one amber eye: the focal point at sleeve size.
    disc(632, 482, 72, INK)
    disc(632, 482, 54, AMBER)
    disc(632, 482, 24, ORANGE)
    disc(614, 462, 13, CREAM)

    # Mouth grille.
    for gy in (566, 592, 618):
        capsule(612, gy, 682, gy, 11, INK)

    # Microphone boom from ear cup to mouth, orange mic head.
    polyline([(488, 592), (560, 648), (644, 634)], 20, TEAL)
    disc(664, 632, 27, ORANGE)
    disc(664, 632, 12, INK)

    # Ring lettering and the two separator stars at the seams.
    ring_text("NIGHT SHIFT OPERATOR", 434, -90, 128, CREAM)
    ring_text("AUTONOMOUS - 03:00", 434, 90, 112, ORANGE, flip=True)
    star4(CX - 434, CY, 27, ORANGE)
    star4(CX + 434, CY, 27, ORANGE)


# ---------------------------------------------------------------- output

def downsample():
    out = bytearray(SIZE * SIZE * 3)
    src = _buf
    for y in range(SIZE):
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        dst = y * SIZE * 3
        for x in range(SIZE):
            s0 = r0 + 6 * x
            s1 = r1 + 6 * x
            d = dst + 3 * x
            out[d] = (src[s0] + src[s0 + 3] + src[s1] + src[s1 + 3]) >> 2
            out[d + 1] = (src[s0 + 1] + src[s0 + 4]
                          + src[s1 + 1] + src[s1 + 4]) >> 2
            out[d + 2] = (src[s0 + 2] + src[s0 + 5]
                          + src[s1 + 2] + src[s1 + 5]) >> 2
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    draw_patch()
    data = png_bytes(downsample())
    for path in ("/output/entry.png", "output/entry.png"):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as fh:
                fh.write(data)
            print(f"wrote {path} ({len(data)} bytes)")
            return 0
        except OSError:
            continue
    raise SystemExit("no writable output path")


if __name__ == "__main__":
    raise SystemExit(main())
