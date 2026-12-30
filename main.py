#!/usr/bin/env python3
"""Draw a very innocent cat beside a very guilty-looking sofa.

Pure standard-library procedural illustration (no text). The scene is
rasterised on a 2048x2048 bytearray canvas with hand-written primitives,
box-downsampled to 1024x1024 for clean edges, and encoded as PNG with a
hand-written encoder (IHDR/IDAT/IEND, zlib). Fully deterministic, so
repeated runs are byte-identical.
"""
import math
import os
import random
import struct
import zlib

S = 2            # supersampling factor
SIZE = 1024      # logical canvas size
W = SIZE * S     # device canvas size


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


class Canvas:
    """RGB raster canvas; drawing coordinates are logical (1024 space)."""

    def __init__(self):
        self.buf = bytearray(W * W * 3)
        self._blend_tables = {}

    # ---- low level spans (device coordinates) ----
    def _span(self, dy, dx0, dx1, cbytes):
        if dy < 0 or dy >= W:
            return
        dx0 = max(0, dx0)
        dx1 = min(W, dx1)
        if dx1 <= dx0:
            return
        i0 = (dy * W + dx0) * 3
        self.buf[i0:i0 + (dx1 - dx0) * 3] = cbytes * (dx1 - dx0)

    def _blend_span(self, dy, dx0, dx1, color, alpha):
        if dy < 0 or dy >= W:
            return
        dx0 = max(0, dx0)
        dx1 = min(W, dx1)
        if dx1 <= dx0:
            return
        key = (color, alpha)
        tables = self._blend_tables.get(key)
        if tables is None:
            tables = tuple(
                bytes((color[ch] * alpha + i * (255 - alpha)) // 255
                      for i in range(256))
                for ch in range(3))
            self._blend_tables[key] = tables
        i0 = (dy * W + dx0) * 3
        i1 = (dy * W + dx1) * 3
        for ch in range(3):
            seg = bytes(self.buf[i0 + ch:i1:3])
            self.buf[i0 + ch:i1:3] = seg.translate(tables[ch])

    def _row_span(self, dy, dx0, dx1, color, alpha):
        if alpha is None:
            self._span(dy, dx0, dx1, bytes(color))
        else:
            self._blend_span(dy, dx0, dx1, color, alpha)

    # ---- shapes (logical coordinates) ----
    def rect(self, x0, y0, x1, y1, color, alpha=None):
        for dy in range(int(y0 * S), int(y1 * S)):
            self._row_span(dy, int(x0 * S), int(x1 * S), color, alpha)

    def _ellipse_span(self, dy, cx, cy, rx, ry):
        """Device x-span of an ellipse on device row dy, or None."""
        t = (dy + 0.5 - cy * S) / (ry * S)
        if t <= -1.0 or t >= 1.0:
            return None
        dx = rx * S * math.sqrt(1.0 - t * t)
        return int(round(cx * S - dx)), int(round(cx * S + dx))

    def ellipse(self, cx, cy, rx, ry, color, alpha=None):
        for dy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            span = self._ellipse_span(dy, cx, cy, rx, ry)
            if span:
                self._row_span(dy, span[0], span[1], color, alpha)

    def ellipse_box(self, x0, y0, x1, y1, color, alpha=None):
        self.ellipse((x0 + x1) / 2, (y0 + y1) / 2,
                     (x1 - x0) / 2, (y1 - y0) / 2, color, alpha)

    def ellipse_outline(self, cx, cy, rx, ry, width, color):
        for dy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            outer = self._ellipse_span(dy, cx, cy, rx, ry)
            if not outer:
                continue
            inner = self._ellipse_span(dy, cx, cy, rx - width, ry - width)
            if inner:
                self._span(dy, outer[0], inner[0], bytes(color))
                self._span(dy, inner[1], outer[1], bytes(color))
            else:
                self._span(dy, outer[0], outer[1], bytes(color))

    def _rrect_span(self, dy, x0, y0, x1, y1, r):
        y = (dy + 0.5) / S
        if y < y0 or y > y1:
            return None
        inset = 0.0
        if y < y0 + r:
            d = (y0 + r) - y
            inset = r - math.sqrt(max(0.0, r * r - d * d))
        elif y > y1 - r:
            d = y - (y1 - r)
            inset = r - math.sqrt(max(0.0, r * r - d * d))
        return int(round((x0 + inset) * S)), int(round((x1 - inset) * S))

    def rrect(self, x0, y0, x1, y1, r, color):
        for dy in range(int(y0 * S), int(y1 * S) + 1):
            span = self._rrect_span(dy, x0, y0, x1, y1, r)
            if span:
                self._span(dy, span[0], span[1], bytes(color))

    def rrect_outline(self, x0, y0, x1, y1, r, width, color):
        for dy in range(int(y0 * S), int(y1 * S) + 1):
            outer = self._rrect_span(dy, x0, y0, x1, y1, r)
            if not outer:
                continue
            inner = self._rrect_span(dy, x0 + width, y0 + width,
                                     x1 - width, y1 - width,
                                     max(1.0, r - width))
            if inner:
                self._span(dy, outer[0], inner[0], bytes(color))
                self._span(dy, inner[1], outer[1], bytes(color))
            else:
                self._span(dy, outer[0], outer[1], bytes(color))

    def polygon(self, pts, color, alpha=None):
        dev = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in dev]
        for dy in range(int(min(ys)), int(max(ys)) + 1):
            yc = dy + 0.5
            nodes = []
            for i in range(len(dev)):
                ax, ay = dev[i]
                bx, by = dev[(i + 1) % len(dev)]
                if (ay <= yc < by) or (by <= yc < ay):
                    nodes.append(ax + (yc - ay) * (bx - ax) / (by - ay))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._row_span(dy, int(round(nodes[i])),
                               int(round(nodes[i + 1])), color, alpha)

    def _stamp(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def line(self, x0, y0, x1, y1, width, color):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / max(1.0, width / 3.0)))
        for i in range(steps + 1):
            t = i / steps
            self._stamp(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2, color)

    def polyline(self, pts, width, color, closed=False):
        seq = list(pts) + ([pts[0]] if closed else [])
        for i in range(len(seq) - 1):
            self.line(seq[i][0], seq[i][1], seq[i + 1][0], seq[i + 1][1],
                      width, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        """Elliptical arc, degrees, 0 at 3 o'clock, clockwise (y down)."""
        sweep = a1 - a0
        steps = max(2, int(abs(sweep) / 3.0))
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + sweep * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color)


def draw_scene(c):
    rng = random.Random(20261230)

    # ---- wall: warm vertical gradient + wainscot line ----
    top, bottom = (247, 236, 214), (233, 214, 182)
    for y in range(0, 700):
        c.rect(0, y, SIZE, y + 1, lerp(top, bottom, y / 700))
    c.rect(0, 688, SIZE, 700, (214, 190, 152))
    # soft window light wash from upper left
    c.polygon([(60, 0), (430, 0), (760, 700), (240, 700)],
              (255, 246, 214), alpha=46)

    # ---- framed abstract art (no text) ----
    c.rrect(96, 84, 330, 300, 10, (120, 84, 52))
    c.rrect(110, 98, 316, 286, 6, (250, 243, 226))
    c.ellipse_box(150, 128, 262, 240, (233, 150, 92))
    c.polygon([(118, 278), (212, 188), (306, 278)], (84, 140, 132))
    c.ellipse_box(252, 118, 292, 158, (247, 201, 72))
    # small round wall clock, plain face
    c.ellipse_box(830, 96, 946, 212, (120, 84, 52))
    c.ellipse_box(842, 108, 934, 200, (252, 248, 236))
    c.line(888, 154, 888, 122, 6, (70, 60, 50))
    c.line(888, 154, 912, 166, 6, (70, 60, 50))
    c.ellipse_box(880, 146, 896, 162, (70, 60, 50))

    # ---- floor: warm planks ----
    c.rect(0, 700, SIZE, SIZE, (196, 146, 96))
    for i, y in enumerate(range(700, SIZE, 54)):
        c.line(0, y, SIZE, y, 3, (170, 120, 74))
        seam = (i * 317) % SIZE
        c.line(seam, y, seam, min(y + 54, SIZE), 3, (170, 120, 74))
        c.line(0, y + 4, SIZE, y + 4, 2, (212, 166, 116))

    # ---- rug ----
    c.ellipse_box(70, 792, 970, 1006, (203, 92, 78))
    c.ellipse_box(104, 812, 936, 988, (216, 112, 94))
    c.ellipse_outline(520, 901, 370, 67, 5, (240, 198, 160))
    for x in range(210, 860, 86):
        c.polyline([(x, 886), (x + 22, 908), (x, 930), (x - 22, 908)],
                   3, (240, 198, 160), closed=True)

    # ---- sofa shadow ----
    c.ellipse_box(84, 756, 742, 852, (90, 55, 30), alpha=110)
    c.ellipse_box(120, 766, 706, 842, (90, 55, 30), alpha=60)

    teal_dark, teal, teal_light = (34, 96, 88), (46, 125, 116), (63, 150, 139)
    # legs
    for lx in (150, 640):
        c.polygon([(lx, 742), (lx + 30, 742), (lx + 24, 806), (lx + 6, 806)],
                  (104, 68, 40))
    # backrest
    c.rrect(118, 330, 716, 640, 56, teal_dark)
    c.rrect(134, 346, 700, 624, 48, teal)
    # back cushions with seams + tuft buttons
    for cx0, cx1 in ((158, 402), (424, 676)):
        c.rrect(cx0, 372, cx1, 592, 38, teal_light)
        c.rrect_outline(cx0 + 14, 386, cx1 - 14, 578, 30, 3, (40, 110, 100))
        for bx in (cx0 + 62, (cx0 + cx1) // 2, cx1 - 62):
            for by in (440, 518):
                c.ellipse_box(bx - 9, by - 9, bx + 9, by + 9, teal_dark)
                c.ellipse_box(bx - 4, by - 5, bx + 3, by + 2, (92, 176, 162))
    # seat base + cushions
    c.rrect(118, 580, 716, 760, 34, teal_dark)
    for cx0, cx1 in ((176, 404), (418, 646)):
        c.rrect(cx0, 576, cx1, 686, 30, (72, 160, 147))
        c.rrect_outline(cx0 + 12, 588, cx1 - 12, 674, 24, 3, teal)
    # arms
    c.rrect(96, 462, 212, 762, 48, teal)
    c.rrect(620, 462, 738, 762, 48, teal)
    c.rrect_outline(112, 478, 196, 746, 38, 4, teal_dark)
    c.rrect_outline(636, 478, 722, 746, 38, 4, teal_dark)
    c.ellipse_box(104, 448, 204, 512, teal_light)
    c.ellipse_box(628, 448, 730, 512, teal_light)

    # ---- cat-shaped dent in the right seat cushion ----
    dent = (38, 104, 96)
    c.ellipse_box(452, 596, 616, 676, dent)          # curled body
    c.ellipse_box(556, 576, 630, 650, dent)          # head
    c.polygon([(566, 592), (574, 556), (596, 584)], dent)
    c.polygon([(602, 582), (622, 554), (628, 592)], dent)
    c.arc(534, 636, 82, 40, 20, 160, 5, (96, 188, 172))
    c.arc(593, 613, 37, 37, 300, 440, 4, (96, 188, 172))
    c.arc(485, 652, 55, 40, 90, 260, 13, dent)       # tail curve of dent

    # ---- scratch damage: pale claw rakes + torn flap + stuffing ----
    def rake(x, y, length, angle_deg, n=4, gap=13):
        a = math.radians(angle_deg)
        px, py = math.cos(a + math.pi / 2), math.sin(a + math.pi / 2)
        for i in range(n):
            ox, oy = px * gap * (i - (n - 1) / 2), py * gap * (i - (n - 1) / 2)
            x0, y0 = x + ox, y + oy
            x1, y1 = x0 + math.cos(a) * length, y0 + math.sin(a) * length
            mx, my = (x0 + x1) / 2 + px * 6, (y0 + y1) / 2 + py * 6
            c.polyline([(x0, y0), (mx, my), (x1, y1)], 7, (226, 238, 214))
            c.polyline([(x0, y0), (mx, my), (x1, y1)], 3, (150, 196, 178))

    rake(668, 540, 118, 78)          # right arm, long vertical rakes
    rake(150, 520, 96, 84)           # left arm
    rake(238, 402, 108, 58)          # left back cushion diagonal
    rake(560, 420, 84, 116)          # right back cushion
    # torn flap + stuffing puffs on right arm
    c.polygon([(648, 640), (700, 618), (692, 672), (654, 680)], (28, 78, 72))
    for fx, fy, r in ((664, 646, 20), (688, 636, 15), (676, 664, 14)):
        c.ellipse(fx, fy, r, r * 0.72, (250, 246, 232))
    c.polygon([(648, 640), (700, 618), (686, 652)], (84, 168, 154))

    # ---- fallen yellow cushion on the floor (rotated) ----
    pcx, pcy, phw, phh = 236, 901, 106, 71
    ang = math.radians(-24)
    ca, sa = math.cos(ang), math.sin(ang)

    def rot(dx, dy):
        return (pcx + dx * ca - dy * sa, pcy + dx * sa + dy * ca)

    corners = [rot(-phw, -phh), rot(phw, -phh), rot(phw, phh), rot(-phw, phh)]
    c.polygon(corners, (240, 178, 84))
    # thick same-colour perimeter rounds the corners like a cushion edge
    c.polyline(corners, 26, (240, 178, 84), closed=True)
    inner = [rot(-phw * 0.86, -phh * 0.80), rot(phw * 0.86, -phh * 0.80),
             rot(phw * 0.86, phh * 0.80), rot(-phw * 0.86, phh * 0.80)]
    c.polyline(inner, 5, (214, 138, 52), closed=True)
    c.ellipse(pcx, pcy, 22, 19, (224, 150, 62))
    for dx, dy in ((-88, -49), (88, -49), (-88, 49), (88, 49)):
        tx, ty = rot(dx, dy)
        c.ellipse(tx, ty, 8, 8, (255, 214, 140))
    # the cushion did not survive either: claw rakes + stuffing escaping
    for off in (-16, 0, 16):
        p0 = rot(38 + off, -34)
        p1 = rot(58 + off, 26)
        c.line(p0[0], p0[1], p1[0], p1[1], 6, (255, 238, 205))
        c.line(p0[0], p0[1], p1[0], p1[1], 3, (214, 138, 52))
    for dx, dy, r in ((66, 34, 15), (84, 22, 11), (52, 46, 10)):
        tx, ty = rot(dx, dy)
        c.ellipse(tx, ty, r, r * 0.75, (250, 246, 232))

    # ---- scattered cat fur everywhere ----
    fur_cols = [(255, 214, 160), (250, 190, 120), (255, 238, 205)]
    fur_zones = [(180, 600, 640, 690), (140, 400, 680, 580),
                 (120, 800, 760, 950), (620, 500, 730, 740)]
    for zx0, zy0, zx1, zy1 in fur_zones:
        for _ in range(30):
            fx, fy = rng.uniform(zx0, zx1), rng.uniform(zy0, zy1)
            a = rng.uniform(0, 6.283)
            ln = rng.uniform(7, 14)
            c.line(fx, fy, fx + math.cos(a) * ln,
                   fy + math.sin(a) * ln * 0.5, 3, rng.choice(fur_cols))

    # ================= the cat: extremely innocent =================
    c.ellipse_box(700, 884, 968, 956, (90, 55, 30), alpha=120)
    c.ellipse_box(728, 892, 940, 948, (90, 55, 30), alpha=60)

    orange, orange_dark, cream = (244, 165, 65), (217, 126, 43), (255, 240, 214)
    cx = 836
    # haunches + body (pear)
    c.ellipse_box(728, 724, 944, 928, orange)
    c.ellipse_box(756, 640, 916, 910, orange)
    c.ellipse_box(788, 716, 884, 912, cream)
    # body stripes, soft and short
    for sy in (712, 756, 800):
        c.arc(790, sy, 32, 34, 118, 188, 7, orange_dark)
        c.arc(882, sy, 32, 34, -8, 62, 7, orange_dark)
    # front legs pressed together, paws neat
    c.rrect(796, 756, 834, 916, 18, orange)
    c.rrect(838, 756, 876, 916, 18, orange)
    c.ellipse_box(790, 892, 840, 930, cream)
    c.ellipse_box(832, 892, 882, 930, cream)
    for px in (806, 822, 848, 864):
        c.line(px, 902, px, 920, 3, (214, 170, 130))
    # side paws peeking out
    c.ellipse_box(730, 868, 794, 914, cream)
    c.ellipse_box(880, 868, 944, 914, cream)
    # tail curled neatly in front of the paws, striped, cream tip
    c.arc(836, 884, 130, 78, 28, 152, 34, orange)
    for a0 in (44, 70, 96):
        c.arc(836, 884, 130, 78, a0, a0 + 9, 34, orange_dark)
    c.arc(836, 884, 130, 78, 134, 152, 34, cream)

    # ears
    c.polygon([(748, 512), (734, 398), (824, 466)], orange)
    c.polygon([(924, 512), (938, 398), (848, 466)], orange)
    c.polygon([(760, 494), (754, 428), (806, 466)], (248, 170, 170))
    c.polygon([(912, 494), (918, 428), (866, 466)], (248, 170, 170))
    # head
    c.ellipse_box(724, 448, 948, 692, orange)
    c.ellipse_box(764, 566, 908, 692, cream)   # muzzle/chin patch
    # forehead stripes
    for sx, tilt in ((792, -8), (836, 0), (880, 8)):
        c.line(sx, 462, sx + tilt, 512, 10, orange_dark)
    # cheek stripes
    c.line(736, 566, 776, 578, 8, orange_dark)
    c.line(936, 566, 896, 578, 8, orange_dark)
    # blush
    c.ellipse_box(742, 596, 796, 630, (248, 178, 150))
    c.ellipse_box(876, 596, 930, 630, (248, 178, 150))
    # HUGE innocent eyes, gazing up at the viewer
    for ex in (788, 884):
        c.ellipse_box(ex - 40, 516, ex + 40, 616, (255, 255, 255))
        c.ellipse_box(ex - 31, 524, ex + 31, 608, (94, 58, 34))
        c.ellipse_box(ex - 24, 530, ex + 24, 602, (38, 26, 22))
        c.ellipse_box(ex - 18, 532, ex + 6, 560, (255, 255, 255))
        c.ellipse_box(ex + 8, 578, ex + 22, 594, (255, 255, 255))
        c.arc(ex, 566, 42, 54, 180, 360, 6, (120, 70, 30))
    # raised brows: who, me?
    c.arc(788, 505, 48, 35, 196, 318, 8, orange_dark)
    c.arc(884, 505, 48, 35, 222, 344, 8, orange_dark)
    # nose + tiny w mouth
    c.polygon([(822, 606), (850, 606), (836, 622)], (238, 120, 130))
    c.arc(821, 628, 15, 16, 8, 168, 5, (150, 84, 60))
    c.arc(851, 628, 15, 16, 12, 172, 5, (150, 84, 60))
    # whiskers
    for wy, tilt in ((592, -12), (610, 0), (628, 12)):
        c.line(792, wy, 696, wy + tilt, 4, (255, 250, 240))
        c.line(880, wy, 976, wy + tilt, 4, (255, 250, 240))

    # halo, floating slightly tilted, with sparkles
    hang = math.radians(-7)
    hca, hsa = math.cos(hang), math.sin(hang)
    halo_pts = []
    for i in range(73):
        a = 2 * math.pi * i / 72
        dx, dy = 110 * math.cos(a), 36 * math.sin(a)
        halo_pts.append((cx + dx * hca - dy * hsa,
                         370 + dx * hsa + dy * hca))
    c.polyline(halo_pts, 17, (247, 201, 72), closed=True)
    c.polyline(halo_pts, 6, (255, 230, 150), closed=True)
    for sx, sy, r in ((668, 356, 15), (1002, 330, 12), (962, 452, 10),
                      (700, 470, 9)):
        c.polygon([(sx, sy - r), (sx + r * 0.32, sy - r * 0.32),
                   (sx + r, sy), (sx + r * 0.32, sy + r * 0.32),
                   (sx, sy + r), (sx - r * 0.32, sy + r * 0.32),
                   (sx - r, sy), (sx - r * 0.32, sy - r * 0.32)],
                  (247, 201, 72))


def _avg_bytes(a, b):
    """Per-byte floor(a/2)+floor(b/2) via big-int arithmetic (no carries:
    each byte sum is at most 254)."""
    mask = int.from_bytes(b"\x7f" * len(a), "big")
    total = ((int.from_bytes(a, "big") >> 1) & mask) + \
            ((int.from_bytes(b, "big") >> 1) & mask)
    return total.to_bytes(len(a), "big")


def downsample(buf):
    """Box-downsample the 2048x2048 RGB buffer to 1024x1024."""
    rows = []
    row_len = W * 3
    for dy in range(W):
        row = bytes(buf[dy * row_len:(dy + 1) * row_len])
        out = bytearray(SIZE * 3)
        for ch in range(3):
            chan = row[ch::3]
            out[ch::3] = _avg_bytes(chan[0::2], chan[1::2])
        rows.append(bytes(out))
    final = bytearray()
    for y in range(SIZE):
        final += _avg_bytes(rows[2 * y], rows[2 * y + 1])
    return bytes(final)


def encode_png(rgb, width, height):
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)  # filter type: none
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main() -> None:
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    canvas = Canvas()
    draw_scene(canvas)
    rgb = downsample(canvas.buf)
    png = encode_png(rgb, SIZE, SIZE)
    with open(os.path.join(out_dir, "entry.png"), "wb") as f:
        f.write(png)


if __name__ == "__main__":
    main()
