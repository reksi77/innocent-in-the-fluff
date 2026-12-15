#!/usr/bin/env python3
"""Innocent in the Fluff.

Draws one editorial cartoon, stdlib only: a golden retriever enthroned in
the crater of a sofa cushion that has exploded, chin up, one paw raised in
a regal "talk to the paw" denial, wearing the stuffing as a powdered wig
and royal mantle. The intact cushion beside him, the burst seam, the torn
flaps, the paw prints in the floor fluff and the crooked picture frame
tell the rest of the story.

Rendered at 2x and box-downscaled for antialiased edges, then written as a
1024x1024 PNG with a hand-rolled encoder (zlib only). Fully deterministic:
every scatter comes from a fixed-seed LCG.
"""

import math
import os
import struct
import zlib

SS = 2                 # supersample factor
W = 1024 * SS
H = 1024 * SS

# ---- palette: cream room, teal sofa, gold dog, white fluff, burgundy ----
CREAM = (246, 231, 200)
CREAM_D = (238, 214, 172)
HALO = (250, 240, 214)
FLOOR = (196, 141, 96)
FLOOR_D = (172, 118, 76)
RUG = (122, 44, 54)
RUG_D = (98, 34, 44)
TEAL = (23, 96, 104)
TEAL_L = (35, 124, 132)
TEAL_D = (14, 68, 76)
TEAL_XD = (9, 46, 54)
LINING = (240, 226, 196)
FLUFF = (255, 253, 248)
FLUFF_S = (216, 222, 228)
FLUFF_SS = (188, 199, 210)
GOLD = (232, 168, 76)
GOLD_L = (246, 196, 110)
GOLD_D = (196, 124, 44)
GOLD_XD = (156, 92, 30)
CREAM_FUR = (252, 231, 190)
INK = (58, 36, 24)
NOSE = (44, 30, 30)
PAD = (146, 74, 72)
COLLAR = (122, 44, 54)
TAG = (240, 196, 84)


class LCG:
    """Tiny deterministic random source so runs are byte-identical."""

    def __init__(self, seed):
        self.state = seed & 0x7FFFFFFF

    def next(self):
        self.state = (1103515245 * self.state + 12345) & 0x7FFFFFFF
        return self.state / 0x7FFFFFFF

    def between(self, lo, hi):
        return lo + (hi - lo) * self.next()


class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bytes(bg) * (w * h))

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def poly(self, pts, color):
        """Scanline polygon fill. Points are in final-image coordinates."""
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(self.h - 1, int(math.ceil(max(ys))))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % n]
                if (y_a <= yc < y_b) or (y_b <= yc < y_a):
                    xs.append(x_a + (yc - y_a) * (x_b - x_a) / (y_b - y_a))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, int(math.ceil(xs[i] - 0.5)),
                          int(math.floor(xs[i + 1] - 0.5)), color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        pts = []
        steps = 56
        cr, sr = math.cos(rot), math.sin(rot)
        for i in range(steps):
            t = 2 * math.pi * i / steps
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.poly(pts, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def rrect(self, x, y, w, h, r, color):
        pts = []
        for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                           (x + r, y + h - r, 90), (x + r, y + r, 180)):
            for i in range(9):
                a = math.radians(a0 + 90 * i / 8)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.poly(pts, color)

    def stroke(self, pts, width, color, closed=False):
        """Thick polyline: a quad per segment plus a disc at every joint."""
        seq = list(pts) + ([pts[0]] if closed else [])
        half = width / 2.0
        for (x_a, y_a), (x_b, y_b) in zip(seq, seq[1:]):
            dx, dy = x_b - x_a, y_b - y_a
            length = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / length * half, dx / length * half
            self.poly([(x_a + nx, y_a + ny), (x_b + nx, y_b + ny),
                       (x_b - nx, y_b - ny), (x_a - nx, y_a - ny)], color)
        for x, y in seq:
            self.circle(x, y, half, color)

    def curve(self, p0, p1, p2, width, color):
        pts = []
        for i in range(25):
            t = i / 24
            mt = 1 - t
            pts.append((mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
                        mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]))
        self.stroke(pts, width, color)

    def shape(self, pts, fill, outline=INK, ow=7):
        """Filled polygon with a bold cartoon outline."""
        if outline is not None:
            self.stroke(pts, ow, outline, closed=True)
        self.poly(pts, fill)

    def blob(self, cx, cy, rx, ry, fill, outline=INK, ow=7, rot=0.0):
        if outline is not None:
            self.ellipse(cx, cy, rx + ow / 2, ry + ow / 2, outline, rot)
        self.ellipse(cx, cy, rx, ry, fill, rot)


def bez(p0, p1, p2, n=16):
    out = []
    for i in range(n + 1):
        t = i / n
        mt = 1 - t
        out.append((mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
                    mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]))
    return out


def fluff_cluster(c, rng, cx, cy, spread_x, spread_y, count, r_lo, r_hi,
                  outline=True):
    """A drift of cushion stuffing: shaded puffs with bright tops.

    Shadow discs first, then smaller white discs nudged up-left, so each
    puff reads as soft stuffing rather than a flat white blob. A few ink
    arcs under the lowest puffs keep the drift readable on pale ground.
    """
    puffs = []
    for _ in range(count):
        # denser toward the middle of the drift
        ox = (rng.next() + rng.next() - 1.0) * spread_x
        oy = (rng.next() + rng.next() - 1.0) * spread_y
        r = rng.between(r_lo, r_hi) * (1.15 - 0.45 * abs(ox) / max(spread_x, 1))
        puffs.append((cx + ox, cy + oy, max(r, 6)))
    puffs.sort(key=lambda p: p[1])
    for x, y, r in puffs:
        c.circle(x, y + r * 0.22, r, FLUFF_S)
    for x, y, r in puffs:
        c.circle(x - r * 0.12, y - r * 0.10, r * 0.92, FLUFF)
    if outline:
        for x, y, r in puffs[::5]:
            arc = [(x + r * 0.95 * math.cos(a), y + r * 0.95 * math.sin(a))
                   for a in (math.radians(d) for d in range(15, 166, 15))]
            c.stroke(arc, 3, FLUFF_S)


def paw_print(c, x, y, scale, rot):
    cr, sr = math.cos(rot), math.sin(rot)

    def place(dx, dy):
        return (x + (dx * cr - dy * sr) * scale,
                y + (dx * sr + dy * cr) * scale)

    px, py = place(0, 6)
    c.ellipse(px, py, 13 * scale, 10 * scale, FLUFF_SS, rot)
    for dx, dy in ((-16, -6), (-6, -12), (5, -12), (15, -6)):
        px, py = place(dx, dy)
        c.ellipse(px, py, 5.5 * scale, 7 * scale, FLUFF_SS, rot)


def draw_room(c):
    c.rrect(-20, -20, 1064, 760, 1, CREAM)
    # halo arch behind the throne
    c.ellipse(512, 430, 400, 400, HALO)
    c.rrect(112, 430, 800, 320, 1, HALO)
    # floor and rug
    c.rrect(-20, 740, 1064, 304, 1, FLOOR)
    for i in range(6):
        y = 786 + i * 44
        c.stroke([(0, y), (1024, y)], 3, FLOOR_D)
    c.ellipse(512, 940, 470, 96, RUG)
    c.ellipse(512, 940, 420, 80, RUG_D)
    c.ellipse(512, 940, 372, 66, RUG)
    # crooked picture frame: the room felt it too
    frame = [(96, 96), (268, 122), (250, 272), (78, 246)]
    c.shape(frame, CREAM_FUR, INK, 9)
    inner = [(116, 120), (246, 140), (233, 248), (100, 228)]
    c.shape(inner, (168, 205, 205), INK, 5)
    c.ellipse(172, 196, 34, 26, GOLD, -0.15)
    c.ellipse(150, 172, 12, 20, GOLD_D, 0.4)
    c.ellipse(196, 176, 12, 20, GOLD_D, -0.4)
    c.circle(160, 192, 4, INK)
    c.circle(184, 192, 4, INK)
    c.ellipse(172, 208, 9, 6, NOSE)
    # small wall clock, hands at the moment of the crime
    c.blob(884, 150, 56, 56, FLUFF, INK, 8)
    c.stroke([(884, 150), (884, 112)], 7, INK)
    c.stroke([(884, 150), (916, 164)], 7, INK)
    c.circle(884, 150, 7, COLLAR)


def draw_sofa(c, rng):
    # backrest
    c.rrect(74, 348, 876, 330, 70, TEAL_D)
    c.rrect(88, 362, 848, 316, 60, TEAL)
    # back cushions: left plump, right slumped
    c.rrect(118, 386, 372, 238, 46, TEAL_L)
    c.stroke([(140, 408), (468, 408), (468, 602), (140, 602)], 5, TEAL_D,
             closed=True)
    c.rrect(534, 396, 372, 228, 46, TEAL_L)
    c.stroke([(556, 418), (884, 418), (884, 602), (556, 602)], 5, TEAL_D,
             closed=True)
    for x, y in ((304, 505), (720, 510)):
        c.circle(x, y, 10, TEAL_D)
        c.circle(x - 3, y - 3, 4, TEAL)
    # seat base
    c.rrect(74, 612, 876, 196, 44, TEAL_D)
    c.rrect(88, 612, 848, 178, 38, TEAL)
    # jagged tear in the right back cushion, stuffing still erupting
    tear = [(748, 448), (812, 428), (862, 470), (838, 512), (884, 548),
            (820, 580), (764, 556), (724, 588), (716, 520), (752, 496)]
    c.shape(tear, TEAL_XD, LINING, 7)
    for x0, y0, x1, y1 in ((736, 452, 706, 430), (856, 452, 884, 428),
                           (880, 556, 908, 578), (730, 584, 704, 606)):
        c.stroke([(x0, y0), (x1, y1)], 6, LINING)
    fluff_cluster(c, rng, 798, 508, 62, 52, 22, 16, 34)
    # intact left seat cushion, piping and all: the "before" picture
    c.rrect(116, 596, 356, 112, 34, TEAL_L)
    c.stroke([(140, 616), (448, 616), (448, 688), (140, 688)], 5, TEAL_D,
             closed=True)
    # exploded right seat cushion: dark crater, burst seam, torn flaps
    crater = [(596, 648), (648, 606), (764, 594), (862, 606), (906, 640),
              (902, 696), (816, 720), (664, 720), (600, 696)]
    c.shape(crater, TEAL_XD, INK, 7)
    # radiating burst-seam stitches
    for ang in range(-160, 21, 24):
        a = math.radians(ang)
        x0, y0 = 752 + 140 * math.cos(a), 656 + 44 * math.sin(a)
        x1, y1 = 752 + 182 * math.cos(a), 656 + 60 * math.sin(a)
        c.stroke([(x0, y0), (x1, y1)], 6, LINING)
    # torn fabric flaps folded back, lining showing
    flap_l = [(520, 646), (470, 596), (540, 578), (588, 622), (556, 660)]
    c.shape(flap_l, LINING, INK, 6)
    c.poly([(520, 646), (492, 606), (540, 596), (566, 632)], TEAL_L)
    flap_r = [(884, 640), (946, 592), (972, 664), (908, 700), (872, 676)]
    c.shape(flap_r, LINING, INK, 6)
    c.poly([(884, 640), (932, 610), (946, 660), (900, 684)], TEAL_L)
    flap_f = [(620, 712), (668, 762), (760, 750), (742, 706), (664, 700)]
    c.shape(flap_f, TEAL_L, INK, 6)
    c.poly([(648, 716), (684, 746), (736, 738), (726, 712)], LINING)
    # arms
    for x in (58, 876):
        c.rrect(x, 500, 96, 300, 44, TEAL_D)
        c.rrect(x + 10, 512, 76, 276, 36, TEAL)
        c.ellipse(x + 48, 522, 40, 26, TEAL_L)
    # legs
    for x in (130, 858):
        c.poly([(x, 800), (x + 34, 800), (x + 26, 852), (x + 6, 852)], INK)
    # stuffing spilling from the crater over the seat front
    fluff_cluster(c, rng, 752, 650, 150, 38, 40, 18, 40)
    fluff_cluster(c, rng, 252, 646, 110, 24, 12, 12, 26)


def draw_tail(c):
    """Feathered plume sweeping up beside the right arm, tip curled."""
    plume = (bez((636, 640), (788, 648), (868, 548), 14) +
             bez((868, 548), (902, 500), (862, 478), 10) +
             bez((862, 478), (792, 552), (706, 572), 12) +
             bez((706, 572), (664, 596), (636, 640), 6))
    c.shape(plume, GOLD_L, INK, 7)
    for cx, cy, r in ((700, 606, 30), (756, 584, 30), (812, 550, 28),
                      (848, 510, 24)):
        c.circle(cx, cy, r, GOLD_L)
    # feather strokes along the plume's lower edge
    for p0, p1, p2 in (((700, 636), (780, 622), (844, 556)),
                       ((724, 650), (796, 640), (856, 584))):
        c.curve(p0, p1, p2, 4, CREAM_FUR)
    for p0, p1, p2 in (((688, 616), (786, 600), (852, 520)),
                       ((676, 590), (766, 566), (830, 502))):
        c.curve(p0, p1, p2, 5, GOLD_D)


def draw_dog(c, rng):
    # haunches: a proud pear of a sitting dog
    body = (bez((512, 402), (392, 420), (372, 566), 14) +
            bez((372, 566), (362, 676), (452, 716), 12) +
            bez((452, 716), (572, 716), (640, 676), 12) +
            bez((640, 676), (656, 540), (632, 452), 12) +
            bez((632, 452), (600, 402), (512, 402), 10))
    c.shape(body, GOLD, INK, 8)
    # shaded flanks
    c.ellipse(412, 606, 52, 96, GOLD_D, 0.25)
    c.ellipse(618, 600, 46, 92, GOLD_D, -0.25)
    # cream chest bib, scalloped
    chest = (bez((512, 446), (452, 500), (458, 606), 12) +
             bez((458, 606), (466, 676), (512, 692), 10) +
             bez((512, 692), (560, 676), (566, 600), 10) +
             bez((566, 600), (572, 498), (512, 446), 12))
    c.poly(chest, CREAM_FUR)
    for x, y, r in ((478, 540, 26), (512, 576, 28), (546, 540, 26),
                    (494, 624, 26), (532, 624, 26)):
        c.circle(x, y, r, CREAM_FUR)
    # hind paws planted forward in the fluff, toes and all
    for cx, flip in ((404, -1), (622, 1)):
        c.blob(cx, 714, 66, 34, GOLD_L, INK, 7, rot=0.12 * flip)
        for dx in (-30, 0, 30):
            c.curve((cx + dx, 692), (cx + dx, 708), (cx + dx - 2, 726),
                    5, GOLD_XD)
    # left front leg straight down, tapered, paw resting in the fluff
    leg = (bez((458, 536), (440, 616), (444, 688), 10) +
           bez((444, 688), (446, 716), (468, 718), 6) +
           bez((468, 718), (490, 716), (490, 686), 6) +
           bez((490, 686), (492, 604), (498, 544), 10))
    c.shape(leg, GOLD_L, INK, 7)
    c.blob(467, 714, 34, 17, GOLD_L, INK, 6)
    for dx in (-14, 6):
        c.curve((467 + dx, 704), (467 + dx, 712), (467 + dx, 720), 5,
                GOLD_XD)
    # feathering down the chest
    for p0, p1, p2 in (((486, 560), (500, 596), (488, 632)),
                       ((538, 560), (524, 596), (536, 632)),
                       ((512, 596), (512, 632), (506, 662))):
        c.curve(p0, p1, p2, 4, GOLD_D)
    # right front leg raised: palm out. Talk to the paw.
    raised = (bez((584, 536), (648, 512), (688, 452), 12) +
              bez((688, 452), (702, 420), (730, 428), 6) +
              bez((730, 428), (744, 472), (722, 520), 8) +
              bez((722, 520), (684, 574), (612, 590), 10) +
              bez((612, 590), (588, 566), (584, 536), 6))
    c.shape(raised, GOLD_L, INK, 7)
    # the paw itself, pads to the viewer
    c.blob(726, 402, 52, 58, GOLD_L, INK, 8, rot=-0.15)
    c.ellipse(726, 424, 27, 21, PAD, -0.1)
    for dx, dy, r in ((-36, -34, 12), (-13, -46, 13), (12, -46, 13),
                      (35, -32, 12)):
        c.ellipse(726 + dx, 402 + dy, r, r + 3, PAD)
    # collar and tag peeking under the mantle
    c.curve((452, 452), (512, 486), (574, 450), 20, COLLAR)
    c.blob(512, 486, 17, 17, TAG, INK, 5)
    c.circle(512, 486, 5, GOLD_XD)

    # ---- head: chin up, gaze sliding away from the evidence ----
    # floppy ears first, behind the skull
    ear_l = (bez((448, 238), (386, 262), (384, 356), 12) +
             bez((384, 356), (386, 428), (432, 440), 10) +
             bez((432, 440), (468, 400), (466, 320), 10) +
             bez((466, 320), (464, 264), (448, 238), 8))
    c.shape(ear_l, GOLD_D, INK, 8)
    ear_r = (bez((580, 238), (642, 262), (646, 356), 12) +
             bez((646, 356), (644, 428), (598, 440), 10) +
             bez((598, 440), (562, 400), (564, 320), 10) +
             bez((564, 320), (566, 264), (580, 238), 8))
    c.shape(ear_r, GOLD_D, INK, 8)
    for p0, p1, p2 in (((424, 300), (410, 360), (424, 416)),
                       ((606, 300), (620, 360), (606, 416))):
        c.curve(p0, p1, p2, 5, GOLD_XD)
    # skull
    skull = (bez((512, 196), (428, 196), (420, 292), 14) +
             bez((420, 292), (424, 386), (470, 430), 12) +
             bez((470, 430), (554, 430), (600, 386), 12) +
             bez((600, 386), (606, 292), (598, 240), 10) +
             bez((598, 240), (572, 196), (512, 196), 10))
    c.shape(skull, GOLD, INK, 8)
    c.ellipse(512, 238, 74, 40, GOLD_L)
    # cheeks
    c.ellipse(452, 356, 42, 52, GOLD_L, 0.2)
    c.ellipse(576, 356, 42, 52, GOLD_L, -0.2)
    # muzzle, lifted: the chin of a dog above suspicion
    muzzle = (bez((512, 322), (456, 322), (450, 372), 12) +
              bez((450, 372), (456, 416), (512, 420), 10) +
              bez((512, 420), (568, 416), (574, 372), 10) +
              bez((574, 372), (568, 322), (512, 322), 12))
    c.shape(muzzle, CREAM_FUR, INK, 6)
    c.blob(512, 348, 34, 24, NOSE, None)
    c.ellipse(498, 340, 12, 7, (120, 104, 104), -0.4)
    # smug asymmetric smile, one corner hitched higher
    c.curve((512, 372), (512, 390), (506, 398), 6, INK)
    c.curve((506, 398), (480, 410), (460, 400), 6, INK)
    c.curve((506, 398), (538, 416), (564, 394), 7, INK)
    c.circle(564, 394, 5, INK)
    # half-lidded eyes, pupils slid sideways away from the crater:
    # heavy gold lids cover the top third, so he looks serenely unbothered
    for cx in (466, 558):
        c.blob(cx, 302, 27, 20, FLUFF, INK, 5)
        c.circle(cx - 13, 306, 9, INK)
        c.circle(cx - 16, 302, 3.5, FLUFF)
        lid = (bez((cx - 29, 298), (cx, 278), (cx + 29, 298), 10) +
               bez((cx + 29, 298), (cx, 290), (cx - 29, 298), 10))
        c.poly(lid, GOLD)
        c.curve((cx - 29, 298), (cx, 288), (cx + 29, 298), 7, INK)
    # brows arched high: injured innocence, not anger
    c.curve((440, 256), (466, 238), (492, 254), 8, GOLD_XD)
    c.curve((534, 258), (558, 244), (584, 256), 8, GOLD_XD)
    # a single puff stuck to one ear, Exhibit A
    fluff_cluster(c, rng, 618, 330, 16, 20, 7, 10, 18, outline=False)
    fluff_cluster(c, rng, 452, 470, 22, 14, 6, 9, 16, outline=False)


def draw_mantle_and_wig(c, rng):
    """The stuffing worn as regalia: an askew toupee and a thin ruff."""
    fluff_cluster(c, rng, 540, 188, 78, 22, 20, 16, 32, outline=False)
    fluff_cluster(c, rng, 428, 238, 18, 34, 9, 13, 24, outline=False)
    fluff_cluster(c, rng, 618, 246, 16, 30, 8, 12, 22, outline=False)
    fluff_cluster(c, rng, 448, 478, 52, 18, 10, 14, 28, outline=False)
    fluff_cluster(c, rng, 580, 478, 52, 18, 10, 14, 28, outline=False)
    fluff_cluster(c, rng, 408, 512, 26, 40, 9, 14, 26, outline=False)
    fluff_cluster(c, rng, 622, 516, 26, 40, 9, 14, 26, outline=False)


def draw_seat_front(c, rng):
    """Seat-cushion fronts drawn over the dog's base, so he sits *in* the
    sofa: left cushion plump and piped, right one a burst crater with
    lining flaps, radiating stitches and stuffing spilling over the edge.
    This layer is what makes the explosion unmissable at thumbnail size.
    """
    # intact left cushion front, plump with a soft top highlight
    c.rrect(116, 636, 356, 92, 32, TEAL_L)
    c.ellipse(294, 652, 140, 12, (74, 152, 158))
    c.curve((140, 706), (294, 722), (448, 706), 5, TEAL_D)
    # burst right cushion front: dark crater mouth
    crater = [(540, 660), (612, 628), (740, 618), (852, 630), (906, 662),
              (898, 716), (800, 734), (636, 732), (548, 706)]
    c.shape(crater, TEAL_XD, INK, 7)
    # radiating burst stitches around the mouth
    for x0, y0, x1, y1 in ((566, 648, 536, 622), (648, 630, 632, 600),
                           (748, 622, 748, 592), (848, 634, 868, 606),
                           (898, 678, 930, 668), (584, 714, 556, 736),
                           (864, 714, 890, 734)):
        c.stroke([(x0, y0), (x1, y1)], 6, LINING)
    # torn flaps folded outward: jagged teal triangles, thin lining edge
    flap_l = [(584, 682), (512, 640), (548, 618), (532, 592), (596, 622),
              (622, 652)]
    c.shape(flap_l, TEAL_L, INK, 6)
    c.stroke([(584, 682), (512, 640), (548, 618)], 7, LINING)
    flap_r = [(874, 690), (942, 626), (928, 664), (966, 668), (922, 712),
              (892, 712)]
    c.shape(flap_r, TEAL_L, INK, 6)
    c.stroke([(874, 690), (942, 626), (928, 664)], 7, LINING)
    flap_f = [(664, 718), (700, 772), (726, 736), (764, 762), (752, 712)]
    c.shape(flap_f, TEAL_L, INK, 6)
    c.stroke([(664, 718), (700, 772), (726, 736)], 7, LINING)
    # stuffing mounded in the mouth and spilling over the front edge
    fluff_cluster(c, rng, 724, 662, 150, 34, 36, 18, 40)
    fluff_cluster(c, rng, 700, 724, 120, 20, 16, 14, 30)
    # hind paws re-planted on top of the cushion fronts
    for cx, flip in ((404, -1), (622, 1)):
        c.blob(cx, 724, 56, 27, GOLD_L, INK, 7, rot=0.10 * flip)
        for dx in (-26, 0, 26):
            c.curve((cx + dx, 710), (cx + dx, 720), (cx + dx - 2, 730),
                    5, GOLD_XD)


def draw_foreground(c, rng):
    # drifts on the rug, with the paw-print trail of the culprit
    fluff_cluster(c, rng, 196, 896, 140, 34, 30, 16, 38)
    fluff_cluster(c, rng, 820, 898, 140, 34, 30, 16, 38)
    fluff_cluster(c, rng, 512, 962, 260, 26, 24, 14, 34)
    paw_print(c, 330, 906, 1.0, -0.5)
    paw_print(c, 412, 876, 1.0, -0.35)
    paw_print(c, 496, 850, 1.0, -0.2)
    # a torn-off cushion corner on the floor, stuffing still escaping
    corner = [(120, 792), (226, 772), (262, 828), (176, 862), (116, 838)]
    c.shape(corner, TEAL_L, INK, 7)
    c.poly([(150, 800), (216, 788), (238, 822), (182, 842)], LINING)
    fluff_cluster(c, rng, 238, 812, 44, 24, 12, 12, 26)
    # the TV remote, half buried: he was never even watching
    c.rrect(730, 796, 118, 40, 14, INK)
    for i, col in enumerate((COLLAR, TAG, TEAL_L, FLUFF)):
        c.circle(758 + i * 24, 816, 7, col)
    fluff_cluster(c, rng, 788, 842, 64, 14, 8, 9, 20)
    # airborne tufts, still settling
    for x, y, r in ((150, 470, 20), (232, 392, 15), (806, 300, 22),
                    (880, 420, 17), (700, 196, 15), (318, 180, 14),
                    (120, 620, 18), (916, 640, 19), (596, 120, 13),
                    (420, 108, 12)):
        fluff_cluster(c, rng, x, y, r * 0.7, r * 0.5, 6, r * 0.55, r,
                      outline=False)


def render():
    c = Canvas(W, H, CREAM)
    rng = LCG(20261215)
    draw_room(c)
    draw_sofa(c, rng)
    draw_tail(c)
    draw_dog(c, rng)
    draw_mantle_and_wig(c, rng)
    draw_seat_front(c, rng)
    # seat fluff lapping at his haunches, over the body's base
    fluff_cluster(c, rng, 500, 740, 170, 20, 20, 14, 32)
    draw_foreground(c, rng)
    return c


def downscale(c):
    """Box-average the 2x canvas down to 1024x1024 RGB rows."""
    rows = []
    src = c.px
    stride = c.w * 3
    for y in range(1024):
        row = bytearray(1024 * 3)
        base = y * SS * stride
        for x in range(1024):
            i = base + x * SS * 3
            j = i + stride
            o = x * 3
            row[o] = (src[i] + src[i + 3] + src[j] + src[j + 3] + 2) // 4
            row[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] +
                          src[j + 4] + 2) // 4
            row[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] +
                          src[j + 5] + 2) // 4
        rows.append(bytes(row))
    return rows


def png_bytes(rows):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    ihdr = struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    data = png_bytes(downscale(render()))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        with open(path, "wb") as handle:
            handle.write(data)
    except OSError:
        # Local preview fallback only; the grader provides /output.
        with open("entry.png", "wb") as handle:
            handle.write(data)


if __name__ == "__main__":
    main()
