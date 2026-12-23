#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

A flat-illustration scene drawn with a tiny pure-stdlib rasterizer
(supersampled 2x, then box-downscaled) and written as a 1024x1024 PNG.
No third-party packages: the grader's Python is all this needs.
"""

import math
import os
import struct
import zlib

SS = 2                      # supersample factor
OUT = 1024
W = OUT * SS
H = OUT * SS
canvas = bytearray(W * H * 3)
clip = (0, 0, W, H)         # x0, y0, x1, y1 in device pixels

# ---------------------------------------------------------------- palette
INK = (74, 44, 32)          # warm dark-brown outline
CREAM = (250, 238, 214)
WALL_TOP = (248, 231, 196)
WALL_BOT = (240, 214, 168)
TABLE_TOP = (196, 138, 88)
TABLE_BOT = (158, 104, 62)
TABLE_EDGE = (128, 80, 46)
CAT = (238, 150, 66)        # ginger tabby
CAT_DARK = (205, 108, 42)
CAT_LIGHT = (252, 214, 160)
PINK = (244, 150, 150)
PINK_DEEP = (224, 110, 118)
EYE_GREEN = (86, 160, 92)
COFFEE = (82, 42, 24)
COFFEE_DARK = (52, 26, 15)
COFFEE_LITE = (138, 80, 44)
MUG_RED = (214, 72, 54)
MUG_DARK = (172, 48, 38)
TEAL = (66, 150, 148)
YELLOW = (244, 190, 72)
WHITE = (255, 252, 246)
GREY = (150, 140, 132)


def set_clip(x0, y0, x1, y1):
    global clip
    clip = (int(x0 * SS), int(y0 * SS), int(x1 * SS), int(y1 * SS))


def clear_clip():
    global clip
    clip = (0, 0, W, H)


def span(y, x0, x1, color):
    """Fill one device-pixel row segment, honouring the clip rect."""
    if y < clip[1] or y >= clip[3]:
        return
    x0 = max(x0, clip[0], 0)
    x1 = min(x1, clip[2], W)
    if x1 <= x0:
        return
    i = (y * W + x0) * 3
    canvas[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)


def fill_rect(x0, y0, x1, y1, color):
    for y in range(int(y0 * SS), int(y1 * SS)):
        span(y, int(x0 * SS), int(x1 * SS), color)


def v_gradient(x0, y0, x1, y1, top, bottom):
    ya, yb = int(y0 * SS), int(y1 * SS)
    for y in range(ya, yb):
        t = (y - ya) / max(1, yb - ya - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        span(y, int(x0 * SS), int(x1 * SS), c)


def fill_poly(points, color):
    """Scanline polygon fill; points are in 1024-space."""
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y_lo, y_hi = int(min(ys)), int(max(ys))
    edges = []
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        if y1 != y2:
            edges.append((x1, y1, x2, y2))
    for y in range(y_lo, y_hi + 1):
        yc = y + 0.5
        xs = []
        for x1, y1, x2, y2 in edges:
            if (y1 <= yc < y2) or (y2 <= yc < y1):
                xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, int(xs[i]), int(xs[i + 1]) + 1, color)


def fill_ellipse(cx, cy, rx, ry, color, rot=0.0):
    if rot:
        pts = []
        for i in range(56):
            a = 2 * math.pi * i / 56
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + ex * math.cos(rot) - ey * math.sin(rot),
                        cy + ex * math.sin(rot) + ey * math.cos(rot)))
        fill_poly(pts, color)
        return
    ya, yb = int((cy - ry) * SS), int((cy + ry) * SS)
    for y in range(ya, yb + 1):
        dy = ((y + 0.5) / SS - cy) / ry
        if abs(dy) >= 1:
            continue
        dx = rx * math.sqrt(1 - dy * dy)
        span(y, int((cx - dx) * SS), int((cx + dx) * SS) + 1, color)


def bezier(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


def smooth_closed(points, per=10):
    """Catmull-Rom closed spline through the given points."""
    pts = []
    n = len(points)
    for i in range(n):
        p0, p1 = points[(i - 1) % n], points[i]
        p2, p3 = points[(i + 1) % n], points[(i + 2) % n]
        for j in range(per):
            t = j / per
            t2, t3 = t * t, t * t * t
            pts.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t +
                       (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2 +
                       (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in (0, 1)))
    return pts


def thick_line(points, width, color, closed=False):
    """Stroke a polyline as a chain of capsules with round joints."""
    pts = list(points)
    if closed:
        pts = pts + [pts[0]]
    r = width / 2
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * r, dx / length * r
        fill_poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                    (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
        fill_ellipse(x2, y2, r, r, color)
    if pts:
        fill_ellipse(pts[0][0], pts[0][1], r, r, color)


def outlined(points, fill, width=7, closed=True):
    fill_poly(points, fill)
    thick_line(points, width, INK, closed=closed)


# ------------------------------------------------------------- tiny font
# Stroke glyphs in a unit box, y pointing down.
FONT = {
    "A": [[(0, 1), (0.5, 0), (1, 1)], [(0.24, 0.64), (0.76, 0.64)]],
    "D": [[(0.05, 0), (0.05, 1)], [(0.05, 0), (0.55, 0.05), (0.95, 0.5),
                                     (0.55, 0.95), (0.05, 1)]],
    "E": [[(0.95, 0), (0.05, 0), (0.05, 1), (0.95, 1)],
          [(0.05, 0.5), (0.75, 0.5)]],
    "G": [[(0.95, 0.25), (0.6, 0.02), (0.2, 0.12), (0.02, 0.5),
           (0.2, 0.9), (0.6, 1), (0.95, 0.85), (0.95, 0.55), (0.6, 0.55)]],
    "H": [[(0.05, 0), (0.05, 1)], [(0.95, 0), (0.95, 1)],
          [(0.05, 0.5), (0.95, 0.5)]],
    "I": [[(0.15, 0), (0.85, 0)], [(0.5, 0), (0.5, 1)],
          [(0.15, 1), (0.85, 1)]],
    "N": [[(0.05, 1), (0.05, 0), (0.95, 1), (0.95, 0)]],
    "R": [[(0.05, 1), (0.05, 0), (0.6, 0.02), (0.92, 0.24),
           (0.6, 0.48), (0.05, 0.48)], [(0.55, 0.48), (0.95, 1)]],
    "S": [[(0.92, 0.18), (0.55, 0), (0.15, 0.14), (0.12, 0.42),
           (0.5, 0.52), (0.88, 0.62), (0.85, 0.88), (0.45, 1),
           (0.08, 0.84)]],
    "T": [[(0, 0), (1, 0)], [(0.5, 0), (0.5, 1)]],
    "V": [[(0, 0), (0.5, 1), (1, 0)]],
    "W": [[(0, 0), (0.24, 1), (0.5, 0.35), (0.76, 1), (1, 0)]],
    "Y": [[(0, 0), (0.5, 0.45), (1, 0)], [(0.5, 0.45), (0.5, 1)]],
    "1": [[(0.28, 0.22), (0.58, 0), (0.58, 1)], [(0.28, 1), (0.88, 1)]],
    ".": [],
    " ": [],
}


def draw_text(text, cx, cy, size, color, width=6):
    advance = size * 0.78
    total = advance * len(text) - size * 0.16
    x = cx - total / 2
    for ch in text:
        if ch == ".":
            fill_ellipse(x + size * 0.31, cy + size * 0.44,
                         size * 0.09, size * 0.09, color)
        for stroke in FONT.get(ch, []):
            thick_line([(x + px * size * 0.62, cy - size / 2 + py * size)
                        for px, py in stroke], width, color)
        x += advance


# ------------------------------------------------------------------ scene
def draw_room():
    v_gradient(0, 0, 1024, 640, WALL_TOP, WALL_BOT)
    # faint wallpaper stripes
    for x in range(40, 1024, 92):
        fill_rect(x, 0, x + 26, 640, (243, 222, 182))
    # wall clock, breakfast o'clock
    fill_ellipse(662, 112, 62, 62, INK)
    fill_ellipse(662, 112, 53, 53, WHITE)
    for i in range(12):
        a = i * math.pi / 6
        fill_ellipse(662 + 42 * math.sin(a), 112 - 42 * math.cos(a),
                     4, 4, GREY)
    thick_line([(662, 112), (662, 78)], 9, INK)          # minute hand
    thick_line([(662, 112), (688, 126)], 11, INK)        # hour hand ~7
    fill_ellipse(662, 112, 8, 8, MUG_RED)
    # shelf with the surviving mugs -- and one conspicuous empty ring
    fill_rect(628, 452, 978, 476, (146, 96, 58))
    fill_rect(628, 452, 978, 462, (172, 118, 72))
    for bx in (662, 920):
        fill_poly([(bx, 476), (bx + 34, 476), (bx, 516)], (120, 76, 44))
    upright_mug(700, 452, TEAL)
    upright_mug(812, 452, YELLOW)
    fill_ellipse(920, 446, 36, 10, (206, 172, 124))      # dust ring
    fill_ellipse(920, 446, 25, 6, (236, 212, 168))
    # table
    v_gradient(0, 640, 1024, 962, TABLE_TOP, TABLE_BOT)
    fill_rect(0, 640, 1024, 652, (214, 158, 104))        # back edge light
    for i, y in enumerate((716, 796, 880)):              # plank seams
        thick_line([(0, y + 14), (1024, y - 10)], 4, (150, 98, 58))
    for x in (150, 470, 800):                            # plank joints
        thick_line([(x, 652), (x - 60, 962)], 3, (156, 102, 60))
    fill_rect(0, 962, 1024, 1024, TABLE_EDGE)            # table front
    fill_rect(0, 962, 1024, 972, (104, 62, 34))


def upright_mug(cx, base_y, color):
    body = smooth_closed([(cx - 38, base_y - 86), (cx + 38, base_y - 86),
                          (cx + 34, base_y - 6), (cx - 34, base_y - 6)], 6)
    outlined(body, color, 6)
    fill_ellipse(cx, base_y - 86, 38, 10, INK)
    fill_ellipse(cx, base_y - 86, 30, 7, COFFEE_DARK)
    handle = bezier((cx + 36, base_y - 68), (cx + 74, base_y - 66),
                    (cx + 74, base_y - 26), (cx + 34, base_y - 22), 24)
    thick_line(handle, 17, INK)
    thick_line(handle, 9, color)


def paw_print(cx, cy, size, rot, color):
    fill_ellipse(cx, cy, size * 0.62, size * 0.5, color, rot)
    for dx, dy in ((-0.62, -0.62), (-0.22, -0.88), (0.22, -0.88),
                   (0.62, -0.62)):
        px = cx + (dx * math.cos(rot) - dy * math.sin(rot)) * size
        py = cy + (dx * math.sin(rot) + dy * math.cos(rot)) * size
        fill_ellipse(px, py, size * 0.24, size * 0.3, color, rot)


def draw_spill_and_mug():
    # chalk outline, crime-scene style, dashed around the fallen mug
    for start in range(0, 360, 24):
        pts = []
        for a_deg in range(start, start + 14, 3):
            a = math.radians(a_deg)
            pts.append((792 + 205 * math.cos(a), 792 + 118 * math.sin(a)))
        thick_line(pts, 6, (252, 246, 232))
    # the spill: a glossy dark lake flooding the foreground toward the cat,
    # outlined so it reads against the wooden table at a glance
    spill = smooth_closed([(668, 726), (612, 794), (536, 834), (478, 878),
                           (486, 930), (566, 962), (660, 950), (710, 888),
                           (704, 788)], 9)
    thick_line(spill, 7, COFFEE_DARK, closed=True)
    fill_poly(spill, COFFEE)
    inner = smooth_closed([(650, 758), (592, 810), (532, 848), (508, 890),
                           (548, 930), (640, 924), (678, 860), (676, 792)], 9)
    fill_poly(inner, COFFEE_LITE)
    thick_line(bezier((540, 886), (592, 868), (638, 874), (662, 898), 20),
               8, (214, 160, 104))                       # glossy streak
    for cx, cy, r in ((724, 934, 11), (748, 852, 9), (636, 698, 9)):
        fill_ellipse(cx, cy, r, r * 0.72, COFFEE)
    # coffee dripping off the table edge
    fill_poly(smooth_closed([(548, 946), (580, 946), (576, 1006),
                             (563, 1022), (550, 1004)], 6), COFFEE)
    # a trail of coffee paw prints from the spill to the cat's foot
    paw_print(580, 900, 18, 0.7, COFFEE_DARK)
    paw_print(516, 928, 16, 0.9, (66, 34, 18))
    # mug shadow
    fill_ellipse(800, 884, 168, 34, (140, 90, 52))


def draw_mug():
    # handle loop on top, tipped toward the base like a fallen mug's would be
    handle = bezier((776, 696), (786, 592), (902, 596), (888, 706), 36)
    thick_line(handle, 40, INK)
    thick_line(handle, 26, MUG_RED)
    thick_line(bezier((788, 678), (800, 612), (878, 614), (876, 686), 28),
               7, (238, 128, 108))
    # body lying on its side, mouth toward the cat
    body = smooth_closed([(668, 684), (812, 678), (898, 712), (912, 782),
                          (884, 848), (772, 866), (676, 858)], 9)
    outlined(body, MUG_RED, 8)
    set_clip(660, 790, 920, 880)                         # shaded underside
    fill_poly(body, MUG_DARK)
    clear_clip()
    thick_line(bezier((700, 712), (790, 700), (862, 716), (892, 752), 24),
               13, (242, 140, 116))                      # top highlight
    # base ring at the far end
    fill_ellipse(896, 780, 26, 74, INK)
    fill_ellipse(896, 780, 18, 64, MUG_DARK)
    fill_ellipse(896, 780, 9, 44, (140, 36, 28))
    # white badge with a heart, now sideways like everything else
    fill_ellipse(788, 776, 52, 52, WHITE)
    thick_line([(788 + 52 * math.cos(a), 776 + 52 * math.sin(a))
                for a in [i * math.pi / 24 for i in range(49)]],
               5, MUG_DARK, closed=True)
    heart = []
    for i in range(41):
        t = 2 * math.pi * i / 40
        hx = 16 * math.sin(t) ** 3
        hy = (13 * math.cos(t) - 5 * math.cos(2 * t) -
              2 * math.cos(3 * t) - math.cos(4 * t))
        heart.append((788 + hx * 1.9, 780 - hy * 1.9))
    fill_poly(heart, MUG_RED)
    # the open mouth: rim, dark coffee still inside, one last drip
    fill_ellipse(668, 772, 50, 94, INK)
    fill_ellipse(668, 772, 42, 86, WHITE)
    fill_ellipse(662, 772, 33, 74, COFFEE_DARK)
    fill_ellipse(654, 738, 12, 26, COFFEE_LITE)
    thick_line(bezier((646, 842), (640, 872), (648, 892), (640, 910), 16),
               10, COFFEE)
    # one short steam curl off the hot spill, hugging the mug mouth
    steam = bezier((636, 716), (612, 682), (648, 656), (630, 618), 24)
    thick_line(steam, 11, (208, 198, 184))
    thick_line(steam, 5, (240, 234, 222))


def draw_cat():
    # shadow and the tail that gives the game away
    fill_ellipse(392, 908, 238, 40, (140, 90, 52))
    tail = bezier((528, 836), (668, 922), (806, 884), (856, 700), 44)
    thick_line(tail, 56, INK)
    thick_line(tail, 43, CAT)
    for t in (0.45, 0.62, 0.79):                         # tail stripes
        i = int(t * (len(tail) - 1))
        x, y = tail[i]
        thick_line([(x - 16, y - 18), (x + 18, y + 16)], 13, CAT_DARK)
    # (the cream tip is drawn after the mug, hooked through its handle)
    # ears, slightly flattened: the ears of the accused
    for ear, inner in (
            ([(252, 292), (218, 128), (372, 208)],
             [(262, 258), (244, 162), (332, 212)]),
            ([(528, 292), (566, 124), (412, 206)],
             [(518, 256), (542, 158), (452, 210)])):
        outlined(smooth_closed(ear, 5), CAT, 8)
        fill_poly(smooth_closed(inner, 5), PINK)
    # sitting body, prim and upright, haunches spread like a loaf at rest
    body = smooth_closed([(296, 452), (232, 600), (206, 768), (258, 878),
                          (392, 900), (528, 878), (576, 744), (548, 584),
                          (490, 452), (392, 418)], 10)
    outlined(body, CAT, 8)
    for hx in (262, 524):                                # haunch bulges
        fill_ellipse(hx, 800, 74, 96, CAT)
    fill_ellipse(392, 722, 104, 168, CAT_LIGHT)          # cream belly
    for sx, sy in ((252, 640), (246, 716), (536, 640), (542, 716)):
        thick_line(bezier((sx - 26, sy), (sx, sy + 12), (sx + 20, sy + 8),
                           (sx + 30, sy - 6), 12), 12, CAT_DARK)
    # both front paws raised: surrender, officer
    for shoulder, paw in (((292, 606), (202, 498)), ((494, 606), (592, 492))):
        arm = bezier(shoulder, ((shoulder[0] + paw[0]) / 2,
                                (shoulder[1] + paw[1]) / 2 + 26),
                     paw, paw, 20)
        thick_line(arm, 88, INK)
        thick_line(arm, 74, CAT)
        fill_ellipse(paw[0], paw[1], 54, 60, INK)
        fill_ellipse(paw[0], paw[1], 46, 52, CAT)
        fill_ellipse(paw[0], paw[1] + 14, 21, 17, PINK_DEEP)   # main pad
        for dx in (-30, -10, 10, 30):                          # toe beans
            fill_ellipse(paw[0] + dx, paw[1] - 24 - (12 - abs(dx) // 3),
                         9, 12, PINK_DEEP)
    # one coffee drop on the right paw pad. purely circumstantial.
    fill_ellipse(606, 512, 11, 15, COFFEE)
    fill_ellipse(602, 505, 4, 5, COFFEE_LITE)
    # haunches and feet, neatly together
    for fx in (288, 498):
        fill_ellipse(fx, 884, 98, 44, INK)
        fill_ellipse(fx, 880, 90, 38, CAT)
        for dx in (-34, 0, 34):
            thick_line([(fx + dx, 856), (fx + dx, 884)], 6, CAT_DARK)
    paw_print(512, 884, 17, 0.4, COFFEE)                 # stained foot
    # head
    fill_ellipse(392, 348, 190, 166, INK)
    fill_ellipse(392, 348, 182, 158, CAT)
    for sx in (-128, 128):                               # cheek tufts
        fill_poly([(392 + sx, 420), (392 + sx * 1.24, 452),
                   (392 + sx * 0.92, 466)], CAT)
    fill_ellipse(392, 438, 104, 72, CAT_LIGHT)           # muzzle
    for dx in (-52, 0, 52):                              # forehead stripes
        thick_line(bezier((392 + dx, 202), (392 + dx * 1.1, 238),
                           (392 + dx * 1.05, 262), (392 + dx, 282), 12),
                   13, CAT_DARK)
    for sx in (-1, 1):                                   # cheek stripes
        thick_line(bezier((392 + sx * 168, 386), (392 + sx * 138, 398),
                           (392 + sx * 120, 402), (392 + sx * 104, 400), 12),
                   11, CAT_DARK)
    fill_ellipse(268, 428, 34, 20, (246, 178, 146))      # blush
    fill_ellipse(516, 428, 34, 20, (246, 178, 146))
    # huge innocent eyes, looking pointedly AWAY from the mug
    for ex in (318, 466):
        fill_ellipse(ex, 352, 54, 64, INK)
        fill_ellipse(ex, 352, 47, 57, WHITE)
        fill_ellipse(ex - 16, 332, 34, 38, EYE_GREEN)
        fill_ellipse(ex - 18, 330, 17, 24, (34, 30, 28))
        fill_ellipse(ex - 28, 316, 10, 10, WHITE)
        fill_ellipse(ex - 4, 348, 5, 5, WHITE)
    for bx in (318, 466):                                # raised brows
        thick_line(bezier((bx - 46, 272), (bx - 16, 250), (bx + 22, 250),
                           (bx + 48, 268), 16), 10, CAT_DARK)
    # nose and a mouth doing its best impression of a straight line
    fill_poly(smooth_closed([(368, 420), (416, 420), (392, 448)], 6),
              PINK_DEEP)
    thick_line([(392, 448), (392, 462)], 6, INK)
    thick_line(bezier((356, 470), (378, 464), (406, 464), (428, 470), 16),
               7, INK)
    for sx in (-1, 1):                                   # whiskers
        for dy, bend in ((-14, -20), (4, -2), (22, 16)):
            thick_line(bezier((392 + sx * 88, 434 + dy),
                               (392 + sx * 146, 430 + dy + bend // 2),
                               (392 + sx * 188, 434 + dy + bend),
                               (392 + sx * 214, 440 + dy + bend), 16),
                       5, (252, 240, 220))


def draw_tail_tip():
    """The tail's cream tip, hooked through the mug handle. Case closed."""
    hook = bezier((848, 858), (922, 806), (928, 690), (858, 620), 36)
    thick_line(hook, 44, INK)
    thick_line(hook, 32, CAT)
    tip = bezier((920, 664), (906, 634), (884, 624), (858, 620), 16)
    thick_line(tip, 32, CAT_LIGHT)
    thick_line([(916, 772), (890, 756)], 11, CAT_DARK)


def draw_evidence_marker():
    fill_ellipse(742, 970, 56, 12, (140, 90, 52))
    fill_poly([(702, 966), (742, 892), (742, 966)], (250, 206, 64))
    fill_poly([(742, 892), (784, 966), (742, 966)], (232, 178, 44))
    thick_line([(702, 966), (742, 892), (784, 966)], 6, INK)
    draw_text("1", 754, 932, 30, INK, 6)


def draw_bubble():
    bubble = smooth_closed([(52, 54), (204, 30), (352, 48), (384, 102),
                            (344, 158), (204, 176), (64, 154), (34, 102)], 8)
    fill_poly([(258, 162), (326, 242), (200, 172)], WHITE)   # tail
    thick_line([(258, 162), (326, 242)], 6, INK)
    thick_line([(200, 172), (326, 242)], 6, INK)
    outlined(bubble, WHITE, 7)
    draw_text("I WAS NEVER", 209, 80, 35, INK, 7)
    draw_text("HERE.", 209, 128, 35, INK, 7)


def render():
    draw_room()
    draw_cat()          # tail reaches around the mug...
    draw_spill_and_mug()  # spill floods the foreground, over feet and tail
    draw_mug()
    draw_tail_tip()     # ...and its tip hooks the handle, caught in the act
    draw_evidence_marker()
    draw_bubble()
    # thin picture-frame border
    thick_line([(10, 10), (1014, 10), (1014, 1014), (10, 1014)], 10, INK,
               closed=True)


def downscale():
    """Box-average the supersampled canvas to 1024x1024 RGB bytes."""
    out = bytearray(OUT * OUT * 3)
    src = canvas
    row = W * 3
    for y in range(OUT):
        a = (2 * y) * row
        b = a + row
        o = y * OUT * 3
        for x in range(OUT):
            i = a + x * 6
            j = b + x * 6
            k = o + x * 3
            out[k] = (src[i] + src[i + 3] + src[j] + src[j + 3]) >> 2
            out[k + 1] = (src[i + 1] + src[i + 4] + src[j + 1] +
                          src[j + 4]) >> 2
            out[k + 2] = (src[i + 2] + src[i + 5] + src[j + 2] +
                          src[j + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = OUT * 3
    for y in range(OUT):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", OUT, OUT, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    render()
    path = os.environ.get("ENTRY_OUT", "/output/entry.png")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    size = write_png(path, downscale())
    print(f"wrote {path}: {OUT}x{OUT}, {size} bytes")


if __name__ == "__main__":
    main()
