#!/usr/bin/env python3
"""Eight Arms, One Ramen Pot.

A focused octopus chef runs a tiny ramen counter with all eight arms.
Pure Python standard library, fully offline and deterministic.
Renders a 1024x1024 PNG to /output/entry.png (or argv[1] if given).
"""
import binascii
import math
import os
import struct
import sys
import zlib
from array import array

SIZE = 1024
SS = 2
W = SIZE * SS

INK = (58, 31, 22)
CREAM = (250, 238, 214)
WALL_TOP = (246, 214, 164)
WALL_BOT = (222, 158, 96)
TEAL_D = (18, 66, 70)
TEAL = (24, 92, 94)
TEAL_L = (42, 128, 124)
INDIGO = (38, 52, 110)
INDIGO_L = (56, 76, 148)
WOOD_D = (96, 54, 30)
WOOD = (146, 88, 46)
WOOD_L = (196, 132, 74)
OCTO = (238, 104, 54)
OCTO_D = (198, 70, 38)
OCTO_L = (255, 156, 92)
OCTO_PALE = (255, 205, 160)
GOLD = (246, 190, 72)
BROTH = (238, 166, 64)
BROTH_L = (252, 205, 110)
NOODLE = (250, 214, 110)
GREEN = (74, 168, 74)
GREEN_D = (34, 96, 52)
PINK = (248, 150, 160)
RED = (204, 48, 44)
WHITE = (255, 252, 244)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.buf = bytearray(W * W * 4)

    # ---------- low level spans ----------
    def _span(self, y, x0, x1, col):
        if y < 0 or y >= W:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        pat = bytes((col[0], col[1], col[2], 255))
        i = (y * W + x0) * 4
        self.buf[i:i + (x1 - x0 + 1) * 4] = pat * (x1 - x0 + 1)

    def _span_alpha(self, y, x0, x1, col, alpha):
        if y < 0 or y >= W or alpha <= 0:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        buf = self.buf
        inv = 255 - alpha
        r, g, b = col
        i = (y * W + x0) * 4
        for _ in range(x0, x1 + 1):
            buf[i] = (r * alpha + buf[i] * inv) // 255
            buf[i + 1] = (g * alpha + buf[i + 1] * inv) // 255
            buf[i + 2] = (b * alpha + buf[i + 2] * inv) // 255
            buf[i + 3] = 255
            i += 4

    # ---------- shapes (coords in 1024 space) ----------
    def rect(self, x, y, w, h, col, alpha=None):
        x0, x1 = int(x * SS), int((x + w) * SS) - 1
        for yy in range(int(y * SS), int((y + h) * SS)):
            if alpha is None:
                self._span(yy, x0, x1, col)
            else:
                self._span_alpha(yy, x0, x1, col, alpha)

    def vgrad(self, x, y, w, h, c1, c2):
        x0, x1 = int(x * SS), int((x + w) * SS) - 1
        y0, y1 = int(y * SS), int((y + h) * SS)
        for yy in range(y0, y1):
            t = (yy - y0) / max(1, y1 - y0 - 1)
            self._span(yy, x0, x1, mix(c1, c2, t))

    def ellipse(self, cx, cy, rx, ry, col, alpha=None):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry)
        for yy in range(y0, y1 + 1):
            dy = (yy + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            if alpha is None:
                self._span(yy, cx - dx, cx + dx, col)
            else:
                self._span_alpha(yy, cx - dx, cx + dx, col, alpha)

    def circle(self, cx, cy, r, col, alpha=None):
        self.ellipse(cx, cy, r, r, col, alpha)

    def polygon(self, pts, col, alpha=None):
        P = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in P]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(P)
        for yy in range(y0, y1 + 1):
            yc = yy + 0.5
            xs = []
            for i in range(n):
                x1, y1e = P[i]
                x2, y2e = P[(i + 1) % n]
                if (y1e <= yc < y2e) or (y2e <= yc < y1e):
                    xs.append(x1 + (yc - y1e) * (x2 - x1) / (y2e - y1e))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                if alpha is None:
                    self._span(yy, xs[i], xs[i + 1], col)
                else:
                    self._span_alpha(yy, xs[i], xs[i + 1], col, alpha)

    def thick_line(self, pts, width, col, alpha=None):
        r = width / 2.0
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            ang = math.atan2(y2 - y1, x2 - x1)
            poly = []
            for k in range(9):
                a = ang - math.pi / 2 + k * math.pi / 8
                poly.append((x2 + r * math.cos(a), y2 + r * math.sin(a)))
            for k in range(9):
                a = ang + math.pi / 2 + k * math.pi / 8
                poly.append((x1 + r * math.cos(a), y1 + r * math.sin(a)))
            self.polygon(poly, col, alpha)
        for x, y in pts[1:-1]:
            self.circle(x, y, r, col, alpha)

    def line(self, x1, y1, x2, y2, width, col, alpha=None):
        self.thick_line([(x1, y1), (x2, y2)], width, col, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, col, alpha=None, steps=40):
        pts = []
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.thick_line(pts, width, col, alpha)

    def ring(self, cx, cy, rx, ry, width, col, alpha=None):
        self.arc(cx, cy, rx, ry, 0, math.tau, width, col, alpha, steps=64)

    def glow(self, cx, cy, r, col, max_alpha):
        cx, cy, r = cx * SS, cy * SS, r * SS
        buf = self.buf
        cr, cg, cb = col
        for yy in range(int(cy - r), int(cy + r) + 1):
            if yy < 0 or yy >= W:
                continue
            dy = yy + 0.5 - cy
            if abs(dy) >= r:
                continue
            dxm = math.sqrt(r * r - dy * dy)
            x0 = max(0, int(cx - dxm))
            x1 = min(W - 1, int(cx + dxm))
            i = (yy * W + x0) * 4
            for xx in range(x0, x1 + 1):
                dx = xx + 0.5 - cx
                d = math.sqrt(dx * dx + dy * dy) / r
                if d < 1.0:
                    a = int(max_alpha * (1.0 - d) * (1.0 - d))
                    if a > 0:
                        inv = 255 - a
                        buf[i] = (cr * a + buf[i] * inv) // 255
                        buf[i + 1] = (cg * a + buf[i + 1] * inv) // 255
                        buf[i + 2] = (cb * a + buf[i + 2] * inv) // 255
                i += 4

    def shadow(self, cx, cy, rx, ry, alpha=70):
        self.ellipse(cx, cy, rx, ry, (40, 18, 10), alpha)


def bezier(p0, p1, p2, p3, n=30):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def normals(pts):
    out = []
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[max(0, i - 1)]
        x2, y2 = pts[min(n - 1, i + 1)]
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1.0
        out.append((-dy / ln, dx / ln))
    return out


def tentacle(cv, p0, p1, p2, p3, w0=46, w1=18, cups=True):
    """Tapered octopus arm with outline, highlight and suction cups."""
    pts = bezier(p0, p1, p2, p3, 34)
    ns = normals(pts)
    widths = []
    for i in range(len(pts)):
        t = i / (len(pts) - 1)
        widths.append(w0 + (w1 - w0) * (t ** 0.85))

    def poly(extra):
        left, right = [], []
        for (x, y), (nx, ny), w in zip(pts, ns, widths):
            hw = w / 2 + extra
            left.append((x + nx * hw, y + ny * hw))
            right.append((x - nx * hw, y - ny * hw))
        return left + right[::-1]

    cv.polygon(poly(3.5), INK)
    cv.circle(pts[-1][0], pts[-1][1], w1 / 2 + 3.5, INK)
    cv.polygon(poly(0), OCTO)
    cv.circle(pts[-1][0], pts[-1][1], w1 / 2, OCTO)
    # darker underside band
    under = []
    for (x, y), (nx, ny), w in zip(pts, ns, widths):
        s = 1.0 if ny >= 0 else -1.0
        under.append((x + s * nx * w * 0.30, y + s * ny * w * 0.30))
    cv.thick_line(under[3:-2], 9, OCTO_D, alpha=110)
    # highlight along the top
    hi = []
    for (x, y), (nx, ny), w in zip(pts, ns, widths):
        s = -1.0 if ny >= 0 else 1.0
        hi.append((x + s * nx * w * 0.24, y + s * ny * w * 0.24))
    cv.thick_line(hi[2:-3], 8, OCTO_L, alpha=150)
    if cups:
        for i in range(6, len(pts) - 3, 6):
            x, y = pts[i]
            nx, ny = ns[i]
            s = 1.0 if ny >= 0 else -1.0
            w = widths[i]
            cx, cy = x + s * nx * w * 0.27, y + s * ny * w * 0.27
            cv.ellipse(cx, cy, w * 0.17, w * 0.12, OCTO_PALE)
            cv.ellipse(cx, cy, w * 0.08, w * 0.055, OCTO_D)
    return pts[-1]


def steam(cv, cx, cy, height=110, amp=16, width=13, alpha=120, phase=0.0):
    pts = []
    steps = 26
    for i in range(steps + 1):
        t = i / steps
        x = cx + math.sin(phase + t * 4.6) * amp * (0.3 + t)
        y = cy - t * height
        pts.append((x, y))
    for i in range(steps):
        t = i / steps
        w = width * (1.15 - 0.75 * t)
        a = int(alpha * (1.0 - 0.55 * t))
        cv.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w,
                (255, 250, 238), alpha=a)


def sparkle(cv, cx, cy, r, col=(255, 226, 130)):
    pts = [(cx, cy - r), (cx + r * 0.28, cy - r * 0.28), (cx + r, cy),
           (cx + r * 0.28, cy + r * 0.28), (cx, cy + r),
           (cx - r * 0.28, cy + r * 0.28), (cx - r, cy),
           (cx - r * 0.28, cy - r * 0.28)]
    cv.polygon(pts, col)


def rot_rect(cx, cy, w, h, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        pts.append((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca))
    return pts


def bowl(cv, cx, cy, rx, hero=False, steam_h=0):
    """Ramen bowl: cy is rim centre. Returns rim top y."""
    ry = rx * 0.30
    depth = rx * 0.72
    cv.shadow(cx, cy + depth + 8, rx * 0.92, 13, 80)
    # foot
    cv.polygon([(cx - rx * 0.34, cy + depth - 4), (cx + rx * 0.34, cy + depth - 4),
                (cx + rx * 0.40, cy + depth + 12), (cx - rx * 0.40, cy + depth + 12)], INK)
    cv.polygon([(cx - rx * 0.30, cy + depth - 4), (cx + rx * 0.30, cy + depth - 4),
                (cx + rx * 0.35, cy + depth + 8), (cx - rx * 0.35, cy + depth + 8)],
               (44, 62, 120))
    # body
    body = []
    for i in range(25):
        a = math.pi * i / 24
        body.append((cx + rx * math.cos(a), cy + depth * math.sin(a) ** 0.8))
    cv.polygon([(cx - rx - 4, cy - 2)] + [(x, y + 4) for x, y in body] +
               [(cx + rx + 4, cy - 2)], INK)
    cv.polygon([(cx - rx, cy)] + body + [(cx + rx, cy)], (52, 78, 150))
    # stripe + motif on body
    cv.arc(cx, cy - depth * 0.18, rx * 0.86, depth * 0.86, 0.35, math.pi - 0.35,
           7, CREAM, alpha=220)
    cv.circle(cx, cy + depth * 0.52, rx * 0.13, CREAM)
    cv.circle(cx, cy + depth * 0.52, rx * 0.07, RED)
    # rim + broth
    cv.ellipse(cx, cy, rx + 4, ry + 4, INK)
    cv.ellipse(cx, cy, rx, ry, CREAM)
    cv.ellipse(cx, cy, rx * 0.90, ry * 0.84, BROTH)
    cv.ellipse(cx - rx * 0.25, cy - ry * 0.25, rx * 0.45, ry * 0.38, BROTH_L, alpha=160)
    # noodle swirls
    for k, (ox, oy, rr) in enumerate(((-0.38, 0.05, 0.30), (0.05, 0.28, 0.34),
                                      (0.42, -0.05, 0.26))):
        cv.arc(cx + rx * ox, cy + ry * oy, rx * rr, ry * rr * 0.9,
               0.3 + k, 4.6 + k, 6 if hero else 5, NOODLE)
    # nori sheet standing at back
    cv.polygon(rot_rect(cx - rx * 0.55, cy - ry * 1.15, rx * 0.42, rx * 0.52, -0.18), INK)
    cv.polygon(rot_rect(cx - rx * 0.55, cy - ry * 1.15, rx * 0.36, rx * 0.46, -0.18),
               (26, 70, 44))
    # egg half
    ex, ey = cx + rx * 0.48, cy + ry * 0.30
    cv.ellipse(ex, ey, rx * 0.20, ry * 0.52, INK)
    cv.ellipse(ex, ey, rx * 0.17, ry * 0.45, WHITE)
    cv.ellipse(ex, ey, rx * 0.095, ry * 0.27, (248, 164, 40))
    cv.ellipse(ex - rx * 0.03, ey - ry * 0.08, rx * 0.035, ry * 0.10, (255, 214, 120))
    # narutomaki
    nx_, ny_ = cx - rx * 0.08, cy - ry * 0.38
    cv.circle(nx_, ny_, rx * 0.15, INK)
    cv.circle(nx_, ny_, rx * 0.13, WHITE)
    cv.arc(nx_, ny_, rx * 0.075, rx * 0.075, 0.4, 5.6, 5, PINK)
    cv.circle(nx_, ny_, rx * 0.028, PINK)
    # meat slices
    for ox, oy in ((0.22, -0.42), (0.62, -0.30)):
        mx, my = cx + rx * ox, cy + ry * oy
        cv.ellipse(mx, my, rx * 0.17, ry * 0.42, INK)
        cv.ellipse(mx, my, rx * 0.145, ry * 0.35, (216, 138, 116))
        cv.ellipse(mx, my, rx * 0.09, ry * 0.20, (238, 182, 152))
    # green onion dots
    dots = [(-0.55, 0.35), (-0.25, -0.15), (0.12, 0.05), (0.35, 0.45),
            (-0.05, 0.55), (0.68, 0.18), (-0.68, -0.05)]
    for ox, oy in dots:
        cv.circle(cx + rx * ox, cy + ry * oy, max(3.5, rx * 0.045), GREEN)
        cv.circle(cx + rx * ox, cy + ry * oy, max(1.8, rx * 0.022), (190, 235, 170))
    if steam_h:
        steam(cv, cx - rx * 0.35, cy - ry - 6, steam_h, 13, 12, 115, phase=cx)
        steam(cv, cx + rx * 0.30, cy - ry - 6, steam_h * 0.85, 11, 10, 100,
              phase=cx + 2.0)
    return cy - ry


# ---------------------------------------------------------------- scene
def background(cv):
    cv.vgrad(0, 0, SIZE, 700, WALL_TOP, WALL_BOT)
    # teal arch backdrop behind the chef
    cv.ellipse(512, 300, 302, 215, WOOD_D)
    cv.rect(210, 300, 604, 385, WOOD_D)
    cv.ellipse(512, 300, 290, 203, TEAL_D)
    cv.rect(222, 300, 580, 385, TEAL_D)
    cv.vgrad(222, 300, 580, 385, TEAL, TEAL_D)
    cv.ellipse(512, 300, 290, 203, TEAL)
    cv.ellipse(512, 360, 250, 235, TEAL_L, alpha=70)
    cv.ellipse(512, 380, 195, 185, (255, 196, 110), alpha=55)
    # wainscot strip behind counter
    cv.rect(0, 600, SIZE, 88, (120, 70, 40))
    cv.rect(0, 600, SIZE, 8, WOOD_D)
    # floor
    cv.vgrad(0, 812, SIZE, 212, (110, 66, 38), (74, 42, 24))
    for i in range(9):
        y = 828 + i * 24
        cv.line(0, y, SIZE, y, 3, (60, 34, 18), alpha=160)
    for x in range(60, SIZE, 128):
        cv.line(x, 812, x - 26, 1024, 3, (60, 34, 18), alpha=110)

    # noren curtain across the top
    for i in range(6):
        x = i * 171
        col = INDIGO if i % 2 == 0 else INDIGO_L
        cv.rect(x, 0, 171, 74, col)
        cv.ellipse(x + 85, 74, 85, 26, col)
        cv.circle(x + 85, 40, 21, CREAM)
        cv.circle(x + 85, 40, 13, col)
        cv.line(x, 0, x, 82, 4, (24, 34, 78))
    cv.rect(0, 0, SIZE, 7, WOOD_D)

    # clock (left wall)
    cv.circle(92, 150, 40, INK)
    cv.circle(92, 150, 35, CREAM)
    for k in range(12):
        a = k * math.tau / 12
        cv.line(92 + 28 * math.cos(a), 150 + 28 * math.sin(a),
                92 + 32 * math.cos(a), 150 + 32 * math.sin(a), 3, INK)
    cv.line(92, 150, 92, 126, 5, INK)
    cv.line(92, 150, 110, 158, 5, INK)
    cv.circle(92, 150, 5, RED)

    # menu board (left wall)
    cv.rect(24, 216, 122, 140, WOOD_D)
    cv.rect(32, 224, 106, 124, (250, 240, 216))
    cv.rect(32, 224, 106, 26, RED)
    cv.circle(85, 237, 9, CREAM)
    cv.circle(85, 237, 5, RED)
    for i in range(5):
        y = 266 + i * 17
        cv.line(42, y, 96 - (i % 3) * 9, y, 5, (90, 70, 60))
        for d in range(3):
            cv.circle(112 + d * 9, y, 2.4, (150, 110, 80))

    # night window (right wall)
    cv.rect(884, 196, 118, 178, WOOD_D)
    cv.rect(894, 206, 98, 158, (22, 34, 78))
    cv.rect(894, 206, 98, 80, (30, 48, 104))
    cv.circle(962, 240, 19, (250, 232, 170))
    cv.circle(952, 232, 16, (30, 48, 104))
    for sx, sy in ((912, 228), (928, 262), (908, 300), (972, 300), (940, 330),
                   (916, 344), (976, 348)):
        sparkle(cv, sx, sy, 6, (255, 240, 190))
    cv.polygon([(894, 364), (930, 318), (958, 344), (980, 326), (992, 340),
                (992, 364)], (16, 26, 58))
    cv.line(943, 206, 943, 364, 6, WOOD_D)
    cv.line(894, 285, 992, 285, 6, WOOD_D)

    # bottle shelf inside arch, top right
    cv.rect(648, 196, 142, 10, WOOD_D)
    bottles = [(664, 150, 20, 46, (150, 52, 40)), (692, 138, 22, 58, (52, 110, 70)),
               (722, 156, 18, 40, (210, 150, 60)), (748, 144, 20, 52, (70, 90, 160)),
               (774, 158, 16, 38, (170, 80, 90))]
    for bx, by, bw, bh, bc in bottles:
        cv.rect(bx, by, bw, bh, bc)
        cv.rect(bx + bw * 0.32, by - 13, bw * 0.36, 14, bc)
        cv.rect(bx + 3, by + bh * 0.42, bw - 6, bh * 0.30, CREAM)
        cv.line(bx, by, bx, by + bh, 3, INK, alpha=140)

    # small hanging sign (right wall, under window)
    cv.line(940, 374, 940, 396, 4, INK)
    cv.rect(896, 396, 92, 104, WOOD_D)
    cv.rect(904, 404, 76, 88, (250, 240, 216))
    cv.arc(942, 442, 26, 20, 0.15, math.pi - 0.15, 8, (52, 78, 150))
    cv.line(916, 442, 968, 442, 6, (52, 78, 150))
    cv.arc(942, 436, 15, 8, 3.4, 6.0, 5, NOODLE)
    cv.line(922, 470, 962, 470, 5, (90, 70, 60))
    cv.line(930, 482, 954, 482, 5, (90, 70, 60))

    # hanging paper lamps
    for lx, ly, lr in ((128, 128, 44), (512, 112, 40), (896, 128, 44)):
        cv.line(lx, 60, lx, ly - lr, 4, INK)
        cv.glow(lx, ly, lr * 3.1, (255, 196, 96), 66)
        cv.ellipse(lx, ly, lr, lr * 0.86, INK)
        cv.ellipse(lx, ly, lr - 4, lr * 0.86 - 4, (255, 214, 128))
        cv.ellipse(lx, ly, lr * 0.62, lr * 0.52, (255, 232, 170))
        for k in (-0.55, 0.0, 0.55):
            cv.arc(lx, ly, lr * (0.92 - abs(k) * 0.5), lr * 0.80,
                   math.pi * (0.5 + k * 0.8), math.pi * (1.5 - k * 0.8),
                   3, (232, 160, 76), alpha=200)
        cv.rect(lx - 13, ly - lr * 0.86 - 6, 26, 10, WOOD_D)
        cv.rect(lx - 13, ly + lr * 0.86 - 4, 26, 10, WOOD_D)
        cv.line(lx, ly + lr * 0.86 + 6, lx, ly + lr * 0.86 + 26, 4, RED)
        cv.circle(lx, ly + lr * 0.86 + 31, 6, RED)


def counter(cv):
    # counter top (perspective slab)
    cv.polygon([(0, 652), (SIZE, 652), (SIZE, 700), (0, 700)], INK)
    cv.polygon([(0, 656), (SIZE, 656), (SIZE, 694), (0, 694)], WOOD_L)
    cv.polygon([(0, 656), (SIZE, 656), (SIZE, 668), (0, 668)], (222, 164, 102))
    for i in range(14):
        x = 30 + i * 74
        cv.line(x, 664 + (i % 3) * 7, x + 46, 664 + (i % 3) * 7, 3,
                (170, 112, 62), alpha=170)
    # counter front
    cv.vgrad(0, 700, SIZE, 116, WOOD, WOOD_D)
    for i in range(8):
        x = 24 + i * 128
        cv.rect(x, 714, 104, 88, (122, 72, 38))
        cv.rect(x + 8, 722, 88, 72, (134, 80, 42))
        cv.line(x, 714, x + 104, 714, 4, WOOD_D)
    cv.rect(0, 700, SIZE, 7, WOOD_D)
    cv.rect(0, 806, SIZE, 10, (64, 36, 20))


def pot(cv):
    cx, cy, rx = 322, 546, 132
    cv.shadow(cx, cy + 108, rx * 0.95, 15, 90)
    # stove
    cv.rect(cx - 92, cy + 88, 184, 26, (52, 48, 54))
    cv.ellipse(cx, cy + 90, 74, 13, (30, 28, 34))
    for k in range(7):
        fx = cx - 54 + k * 18
        cv.polygon([(fx - 8, cy + 90), (fx, cy + 66 - (k % 3) * 7), (fx + 8, cy + 90)],
                   (250, 140, 50))
        cv.polygon([(fx - 4, cy + 90), (fx, cy + 76 - (k % 3) * 5), (fx + 4, cy + 90)],
                   (255, 210, 90))
    # body
    body = [(cx - rx, cy), (cx - rx + 8, cy + 62), (cx - rx * 0.62, cy + 96),
            (cx + rx * 0.62, cy + 96), (cx + rx - 8, cy + 62), (cx + rx, cy)]
    cv.polygon([(x + (4 if x > cx else -4), y + 4) for x, y in body], INK)
    cv.polygon(body, (96, 104, 116))
    cv.polygon([(cx - rx + 14, cy + 8), (cx - rx * 0.45, cy + 8),
                (cx - rx * 0.52, cy + 88), (cx - rx + 24, cy + 60)],
               (150, 160, 174), alpha=200)
    cv.arc(cx, cy + 34, rx * 0.97, 58, 0.25, math.pi - 0.25, 6, (70, 78, 90))
    # side handles
    cv.arc(cx - rx - 6, cy + 26, 24, 20, math.pi * 0.55, math.pi * 1.55, 10, INK)
    cv.arc(cx + rx + 6, cy + 26, 24, 20, -math.pi * 0.55, math.pi * 0.45, 10, INK)
    # rim + broth
    cv.ellipse(cx, cy, rx + 5, 40, INK)
    cv.ellipse(cx, cy, rx, 36, (176, 186, 198))
    cv.ellipse(cx, cy, rx * 0.92, 31, BROTH)
    cv.ellipse(cx - 34, cy - 7, 62, 17, BROTH_L, alpha=170)
    # swirl + bubbles + floating bits
    cv.arc(cx + 6, cy + 2, 74, 20, 0.4, 4.4, 7, (252, 214, 130))
    cv.arc(cx + 6, cy + 2, 44, 12, 2.6, 6.6, 6, (222, 146, 52))
    for bx, by, br in ((-78, -8, 9), (-40, 12, 7), (52, -14, 8), (86, 6, 6),
                       (18, 16, 6), (-96, 8, 6)):
        cv.circle(cx + bx, cy + by, br, (255, 226, 160), alpha=210)
        cv.circle(cx + bx - 2, cy + by - 2, br * 0.4, WHITE, alpha=220)
    for bx, by in ((-58, 2), (34, -4), (70, 14), (-14, -16)):
        cv.circle(cx + bx, cy + by, 5, GREEN)
    steam(cv, cx - 62, cy - 34, 128, 17, 15, 125, phase=0.6)
    steam(cv, cx + 8, cy - 40, 152, 19, 16, 135, phase=2.4)
    steam(cv, cx + 74, cy - 32, 116, 15, 13, 115, phase=4.2)


def octopus_head(cv):
    # lower body behind counter
    cv.ellipse(512, 566, 176, 112, INK)
    cv.ellipse(512, 560, 196, 138, INK)
    cv.ellipse(512, 566, 170, 106, OCTO_D)
    cv.ellipse(512, 560, 190, 132, OCTO)
    # main dome
    cv.ellipse(512, 384, 194, 190, INK)
    cv.ellipse(512, 384, 188, 184, OCTO)
    # soft shading + warm highlight
    cv.ellipse(512, 470, 178, 104, OCTO_D, alpha=90)
    cv.ellipse(438, 300, 104, 120, OCTO_L, alpha=110)
    cv.ellipse(410, 262, 52, 66, (255, 196, 140), alpha=120)
    # spots
    for sx, sy, sr in ((368, 430, 13), (392, 486, 9), (648, 452, 12),
                       (628, 500, 8), (352, 372, 8)):
        cv.circle(sx, sy, sr, OCTO_D, alpha=130)

    # headband tails (behind knot, fluttering right)
    cv.polygon([(692, 322), (772, 306), (782, 332), (712, 350)], INK)
    cv.polygon([(694, 324), (768, 311), (777, 331), (713, 346)], WHITE)
    cv.polygon([(748, 316), (768, 311), (777, 331), (757, 336)], RED)
    cv.polygon([(696, 352), (764, 374), (752, 404), (700, 380)], INK)
    cv.polygon([(698, 354), (760, 376), (749, 400), (702, 376)], WHITE)
    cv.polygon([(738, 371), (760, 376), (749, 400), (728, 394)], RED)

    # headband band across forehead
    def band_pts(dy, grow):
        pts = []
        for i in range(33):
            a = math.radians(-168 + 156 * i / 32)
            pts.append((512 + (192 + grow) * math.cos(a),
                        384 + dy + (188 + grow) * math.sin(a)))
        return pts
    outer = band_pts(0, 4)
    inner = band_pts(50, 4)
    cv.polygon(outer + inner[::-1], INK)
    outer = band_pts(0, 0)
    inner = band_pts(44, 0)
    cv.polygon(outer + inner[::-1], WHITE)
    # band shading folds
    for fx in (392, 452, 572, 632):
        cv.line(fx, 268 - abs(fx - 512) * 0.28, fx + 6, 308 - abs(fx - 512) * 0.28,
                5, (214, 206, 192))
    cv.circle(512, 222, 21, INK)
    cv.circle(512, 222, 18, RED)
    cv.circle(506, 216, 6, (238, 110, 100))
    # knot
    cv.circle(696, 336, 19, INK)
    cv.circle(696, 336, 16, WHITE)
    cv.arc(696, 336, 9, 9, 0.4, 4.8, 4, (214, 206, 192))

    # determined brows
    cv.line(404, 348, 482, 370, 13, INK)
    cv.line(620, 348, 542, 370, 13, INK)
    # eyes glancing up-left toward the order ticket
    for ex in (446, 578):
        cv.ellipse(ex, 416, 37, 45, INK)
        cv.ellipse(ex, 416, 33, 41, WHITE)
        cv.circle(ex - 16, 398, 17, (40, 24, 20))
        cv.circle(ex - 21, 391, 6, WHITE)
        cv.circle(ex - 10, 406, 3.5, WHITE)
    # concentrated wavy mouth
    pts = []
    for i in range(21):
        t = i / 20
        pts.append((478 + 68 * t, 492 + math.sin(t * math.pi * 3) * 6))
    cv.thick_line(pts, 8, (122, 44, 34))
    # blush
    cv.ellipse(392, 470, 30, 17, PINK, alpha=150)
    cv.ellipse(632, 470, 30, 17, PINK, alpha=150)
    # sweat drop sliding down right cheek
    cv.polygon([(664, 402), (650, 436), (678, 436)], (120, 196, 240))
    cv.circle(664, 438, 15, (120, 196, 240))
    cv.circle(658, 432, 5, (220, 244, 255))
    cv.arc(664, 420, 30, 38, -0.7, 0.9, 5, (160, 214, 248), alpha=200)


def props_and_arms(cv):
    # ---- arm 5: holds the order ticket up (top left) ----
    tentacle(cv, (362, 372), (282, 330), (240, 272), (262, 214), 44, 17)
    ang = -0.20
    cv.polygon(rot_rect(276, 150, 112, 132, ang), INK)
    cv.polygon(rot_rect(276, 150, 104, 124, ang), (255, 250, 236))
    ca, sa = math.cos(ang), math.sin(ang)

    def tp(dx, dy):
        return (276 + dx * ca - dy * sa, 150 + dx * sa + dy * ca)
    p = tp(-42, -44)
    q = tp(42, -44)
    cv.line(p[0], p[1], q[0], q[1], 9, RED)
    for i, ln in enumerate((76, 62, 82, 54, 70)):
        y = -22 + i * 19
        p = tp(-40, y)
        q = tp(-40 + ln, y)
        cv.line(p[0], p[1], q[0], q[1], 6, (96, 80, 72))
    sx, sy = tp(32, 44)
    cv.circle(sx, sy, 15, RED, alpha=210)
    cv.circle(sx, sy, 9, (255, 250, 236))
    cv.circle(sx, sy, 5, RED, alpha=210)
    cv.circle(262, 214, 13, OCTO)  # fingertip over ticket corner
    cv.circle(262, 214, 13, INK, alpha=0)
    cv.arc(262, 214, 13, 13, 2.6, 6.4, 4, INK)

    # ---- arm 2: lifts a noodle strainer (left) ----
    tentacle(cv, (342, 478), (238, 468), (178, 440), (168, 398), 46, 17)
    # handle
    cv.line(168, 398, 140, 372, 11, INK)
    cv.line(168, 398, 140, 372, 7, WOOD)
    # basket
    bx, by, brx = 118, 356, 62
    basket = []
    for i in range(21):
        a = math.pi * i / 20
        basket.append((bx + brx * math.cos(a), by + 44 * math.sin(a)))
    cv.polygon([(bx - brx - 4, by - 2)] + [(x, y + 4) for x, y in basket] +
               [(bx + brx + 4, by - 2)], INK)
    cv.polygon([(bx - brx, by)] + basket + [(bx + brx, by)], (150, 160, 174))
    for k in range(4):
        cv.arc(bx, by - 6 - k * 2, brx - 8 - k * 12, 40 - k * 8,
               0.25, math.pi - 0.25, 3.5, (96, 104, 116))
    for k in range(-3, 4):
        cv.line(bx + k * 16, by + 2, bx + k * 11, by + 40 - abs(k) * 5,
                3.5, (96, 104, 116))
    cv.ellipse(bx, by, brx + 4, 17, INK)
    cv.ellipse(bx, by, brx, 14, (196, 204, 216))
    cv.ellipse(bx, by - 3, brx * 0.82, 15, NOODLE)
    for k in range(3):
        cv.arc(bx - 22 + k * 22, by - 6, 17, 8, 3.3, 6.1, 6, (240, 196, 92))
    # hanging noodle strands + drips
    for k, ox in enumerate((-42, -26, -10, 6, 22, 38)):
        pts = []
        for i in range(13):
            t = i / 12
            pts.append((bx + ox + math.sin(t * 5 + k * 1.7) * 5,
                        by + 26 + t * (86 - abs(ox))))
        cv.thick_line(pts, 7, INK)
        cv.thick_line(pts, 4.5, NOODLE)
        cv.circle(pts[-1][0], pts[-1][1] + 12, 4.5, (170, 216, 248))
    steam(cv, bx, by - 22, 74, 12, 11, 105, phase=1.2)

    # ---- arm 1: stirs the big broth pot ----
    tentacle(cv, (368, 548), (300, 542), (296, 496), (344, 466), 46, 18)
    # long wooden spoon into the pot
    cv.line(344, 466, 294, 554, 13, INK)
    cv.line(344, 466, 294, 554, 9, WOOD_L)
    cv.ellipse(290, 558, 24, 13, INK)
    cv.ellipse(290, 558, 20, 10, WOOD)
    cv.circle(344, 466, 14, OCTO)
    cv.arc(344, 466, 14, 14, 2.4, 6.2, 4, INK)

    # ---- arm 3: pours broth from a teapot (right) ----
    tentacle(cv, (668, 414), (748, 392), (782, 420), (772, 462), 44, 17)
    # teapot
    tx, ty = 812, 478
    cv.arc(tx - 44, ty - 6, 30, 34, math.pi * 0.45, math.pi * 1.55, 11, INK)
    cv.arc(tx - 44, ty - 6, 30, 34, math.pi * 0.45, math.pi * 1.55, 7, (52, 78, 150))
    cv.ellipse(tx, ty, 58, 48, INK)
    cv.ellipse(tx, ty, 54, 44, (64, 96, 172))
    cv.ellipse(tx - 16, ty - 14, 30, 24, (110, 144, 210), alpha=160)
    for dx, dy in ((-26, 14), (2, 24), (28, 8), (-4, -2)):
        cv.circle(tx + dx, ty + dy, 7, CREAM, alpha=220)
    cv.polygon([(tx + 42, ty - 18), (tx + 86, ty + 16), (tx + 74, ty + 30),
                (tx + 38, ty + 12)], INK)
    cv.polygon([(tx + 42, ty - 14), (tx + 82, ty + 16), (tx + 72, ty + 26),
                (tx + 38, ty + 8)], (64, 96, 172))
    cv.ellipse(tx, ty - 44, 30, 13, INK)
    cv.ellipse(tx, ty - 45, 27, 11, (44, 62, 120))
    cv.circle(tx, ty - 58, 10, INK)
    cv.circle(tx, ty - 58, 8, GOLD)
    cv.circle(772, 462, 13, OCTO)
    # broth stream down to the bird's bowl
    stream = bezier((892, 506), (906, 556), (872, 596), (828, 640), 24)
    cv.thick_line(stream, 11, (196, 128, 40), alpha=150)
    cv.thick_line(stream, 7, BROTH_L, alpha=215)
    for sx, sy in ((884, 548), (862, 592), (840, 622)):
        cv.circle(sx, sy, 5, BROTH_L, alpha=220)
    steam(cv, tx + 80, ty + 6, 56, 9, 9, 90, phase=3.1)

    # ---- arm 8: rings the service bell (far right; bell drawn later,
    # on top of the counter, in front_arms) ----
    tentacle(cv, (682, 528), (806, 528), (905, 575), (937, 624), 44, 17)


def counter_items(cv):
    # chopstick holder + soy bottle (far left)
    cv.shadow(66, 684, 34, 9, 80)
    cv.polygon([(40, 622), (92, 622), (86, 682), (46, 682)], INK)
    cv.polygon([(44, 626), (88, 626), (83, 678), (49, 678)], (52, 78, 150))
    cv.circle(66, 652, 11, CREAM)
    cv.circle(66, 652, 6, RED)
    for dx, tilt in ((-14, -8), (-4, -2), (6, 5), (15, 11)):
        cv.line(66 + dx, 626, 66 + dx + tilt, 578, 6, INK)
        cv.line(66 + dx, 626, 66 + dx + tilt, 578, 3.5, WOOD_L)
    # soy sauce bottle
    cv.shadow(128, 684, 22, 8, 80)
    cv.rect(114, 628, 28, 54, (44, 30, 26))
    cv.rect(122, 612, 12, 18, (44, 30, 26))
    cv.rect(120, 604, 16, 10, RED)
    cv.rect(117, 644, 22, 24, CREAM)
    cv.circle(128, 656, 6, RED)
    # tea glasses
    for gx in (296, 712):
        cv.shadow(gx, 684, 26, 8, 80)
        cv.polygon([(gx - 20, 636), (gx + 20, 636), (gx + 16, 682), (gx - 16, 682)], INK)
        cv.polygon([(gx - 17, 639), (gx + 17, 639), (gx + 13, 679), (gx - 13, 679)],
                   (196, 226, 232))
        cv.polygon([(gx - 17, 648), (gx + 17, 648), (gx + 13, 679), (gx - 13, 679)],
                   (150, 196, 90))
        cv.ellipse(gx, 648, 17, 5, (196, 230, 150))
        steam(cv, gx, 632, 40, 7, 7, 80, phase=gx)
    # small side plate with gyoza
    cv.shadow(486, 692, 40, 8, 80)
    cv.ellipse(486, 684, 42, 13, INK)
    cv.ellipse(486, 683, 39, 11, CREAM)
    for gx in (464, 486, 508):
        cv.arc(gx, 682, 13, 11, math.pi, math.tau, 13, INK)
        cv.arc(gx, 682, 13, 11, math.pi, math.tau, 9, (240, 206, 150))


def front_arms(cv):
    # ---- arm 7: wipes the counter ----
    tentacle(cv, (392, 568), (328, 612), (332, 656), (378, 678), 44, 18)
    cv.polygon([(340, 654), (432, 648), (442, 684), (348, 692)], INK)
    cv.polygon([(345, 657), (427, 652), (436, 681), (353, 688)], (238, 246, 250))
    cv.line(356, 668, 428, 663, 6, (120, 170, 220))
    cv.line(360, 679, 432, 674, 6, (120, 170, 220))
    cv.circle(378, 678, 15, OCTO)
    cv.arc(378, 678, 15, 15, 2.8, 6.5, 4, INK)
    for r in (34, 50):
        cv.arc(394, 672, r, r * 0.4, -2.9, -2.2, 5, WHITE, alpha=200)
    sparkle(cv, 458, 638, 12)
    sparkle(cv, 322, 634, 10)

    # ---- arm 6: serves the hero bowl toward the counter ----
    bowl(cv, 592, 636, 96, hero=True, steam_h=96)
    tentacle(cv, (486, 594), (452, 656), (498, 694), (554, 696), 42, 17)
    cv.circle(554, 696, 14, OCTO)
    cv.arc(554, 696, 14, 14, 0.2, 3.4, 4, INK)

    # ---- arm 4: sprinkles green onion over the hero bowl ----
    tentacle(cv, (684, 478), (736, 512), (736, 546), (712, 566), 42, 17)
    # small ingredient bowl in the tip
    cv.polygon([(676, 548), (748, 548), (732, 584), (692, 584)], INK)
    cv.polygon([(680, 551), (744, 551), (730, 580), (694, 580)], (150, 70, 60))
    cv.ellipse(712, 550, 36, 11, INK)
    cv.ellipse(712, 549, 33, 9, GREEN_D)
    for dx, dy in ((-20, -2), (-6, -5), (8, -3), (20, -1), (0, 2), (-14, 3)):
        cv.circle(712 + dx, 549 + dy, 6, GREEN)
        cv.circle(712 + dx, 549 + dy, 3, (190, 235, 170))
    cv.circle(712, 570, 14, OCTO)
    # falling sprinkle bits toward the hero bowl
    bits = [(688, 592), (664, 606), (700, 614), (640, 620), (676, 630),
            (618, 606), (652, 592), (706, 640), (628, 634), (690, 652)]
    for bx, by in bits:
        cv.circle(bx, by, 6, GREEN)
        cv.circle(bx, by, 3, (190, 235, 170))
    for bx, by in ((672, 584), (646, 600), (696, 628)):
        cv.line(bx, by - 12, bx, by - 4, 4, (190, 235, 170), alpha=200)

    # ---- service bell, rung by arm 8 ----
    cv.shadow(945, 686, 44, 10, 90)
    cv.ellipse(945, 680, 46, 13, INK)
    cv.ellipse(945, 678, 43, 11, (150, 104, 40))
    dome = []
    for i in range(21):
        a = math.pi + math.pi * i / 20
        dome.append((945 + 40 * math.cos(a), 678 + 42 * math.sin(a)))
    cv.polygon([(x + (3 if x > 945 else -3), y) for x, y in dome], INK)
    cv.polygon(dome, GOLD)
    cv.ellipse(929, 654, 15, 20, (255, 230, 150), alpha=200)
    cv.circle(945, 632, 10, INK)
    cv.circle(945, 632, 8, (200, 140, 52))
    cv.circle(937, 624, 13, OCTO)
    cv.arc(937, 624, 13, 13, 3.4, 6.6, 4, INK)
    for r in (60, 80):
        cv.arc(945, 656, r, r * 0.82, -2.55, -1.95, 6, (255, 214, 110))
        cv.arc(945, 656, r, r * 0.82, -1.20, -0.60, 6, (255, 214, 110))
    sparkle(cv, 888, 602, 13)
    sparkle(cv, 992, 612, 11)


def customers(cv):
    # stools
    for sx in (185, 512, 840):
        cv.shadow(sx, 1006, 96, 16, 100)
        cv.line(sx - 58, 946, sx - 70, 1008, 13, WOOD_D)
        cv.line(sx + 58, 946, sx + 70, 1008, 13, WOOD_D)
        cv.line(sx - 64, 986, sx + 64, 986, 8, WOOD_D)
        cv.ellipse(sx, 944, 86, 22, INK)
        cv.ellipse(sx, 941, 82, 20, (168, 60, 52))
        cv.ellipse(sx, 936, 62, 13, (196, 84, 70))

    # customer bowls on the counter
    bowl(cv, 196, 662, 74, steam_h=64)
    bowl(cv, 822, 662, 74, steam_h=64)

    # --- grey cat (left), lifting noodles with chopsticks ---
    cv.polygon([(104, 1024), (118, 918), (252, 918), (268, 1024)], INK)
    cv.polygon([(110, 1024), (124, 924), (246, 924), (262, 1024)], (44, 120, 124))
    cv.arc(185, 960, 58, 40, 0.2, math.pi - 0.2, 8, (70, 160, 160))
    # raised arm + paw + chopsticks + noodles
    cv.thick_line([(248, 936), (282, 828), (272, 716)], 34, INK)
    cv.thick_line([(248, 936), (282, 828), (272, 716)], 27, (44, 120, 124))
    cv.circle(272, 708, 19, INK)
    cv.circle(272, 708, 16, (150, 154, 164))
    cv.line(272, 708, 216, 650, 7, INK)
    cv.line(272, 708, 216, 650, 4, WOOD_L)
    cv.line(280, 716, 232, 652, 7, INK)
    cv.line(280, 716, 232, 652, 4, WOOD_L)
    for k, ox in enumerate((-8, 0, 8)):
        pts = []
        for i in range(11):
            t = i / 10
            pts.append((224 + ox + math.sin(t * 5 + k * 2) * 4,
                        652 + t * 26))
        cv.thick_line(pts, 6, INK)
        cv.thick_line(pts, 4, NOODLE)
    # head (back view) with ears
    cv.polygon([(126, 812), (118, 726), (182, 776)], INK)
    cv.polygon([(244, 812), (252, 726), (188, 776)], INK)
    cv.polygon([(132, 800), (128, 742), (174, 780)], (150, 154, 164))
    cv.polygon([(238, 800), (242, 742), (196, 780)], (150, 154, 164))
    cv.polygon([(140, 792), (138, 756), (166, 782)], PINK)
    cv.polygon([(230, 792), (232, 756), (204, 782)], PINK)
    cv.circle(185, 862, 82, INK)
    cv.circle(185, 862, 78, (150, 154, 164))
    cv.ellipse(158, 826, 40, 34, (178, 182, 192), alpha=160)
    for dx in (-30, 0, 30):
        cv.line(185 + dx, 792, 185 + dx, 818, 7, (104, 108, 120))
    cv.arc(185, 884, 56, 44, 0.5, math.pi - 0.5, 7, (104, 108, 120), alpha=160)

    # --- white rabbit (centre), paws up in amazement ---
    cv.polygon([(428, 1024), (442, 928), (582, 928), (598, 1024)], INK)
    cv.polygon([(434, 1024), (448, 934), (576, 934), (592, 1024)], (226, 120, 140))
    cv.arc(512, 972, 56, 38, 0.2, math.pi - 0.2, 8, (244, 164, 176))
    for sgn in (-1, 1):
        cv.thick_line([(512 + sgn * 66, 946), (512 + sgn * 108, 872),
                       (512 + sgn * 100, 806)], 32, INK)
        cv.thick_line([(512 + sgn * 66, 946), (512 + sgn * 108, 872),
                       (512 + sgn * 100, 806)], 25, (226, 120, 140))
        cv.circle(512 + sgn * 100, 798, 18, INK)
        cv.circle(512 + sgn * 100, 798, 15, (248, 244, 238))
    # long ears
    for sgn in (-1, 1):
        ex = 512 + sgn * 38
        cv.ellipse(ex, 772, 25, 78, INK)
        cv.ellipse(ex, 772, 21, 74, (248, 244, 238))
        cv.ellipse(ex, 780, 11, 56, PINK)
    cv.circle(512, 876, 76, INK)
    cv.circle(512, 876, 72, (248, 244, 238))
    cv.ellipse(486, 842, 36, 30, WHITE, alpha=170)
    # bow
    cv.polygon([(512, 812), (478, 792), (480, 828)], RED)
    cv.polygon([(512, 812), (546, 792), (544, 828)], RED)
    cv.circle(512, 812, 10, (170, 36, 34))

    # --- blue bird (right), wing raised toward its bowl ---
    cv.polygon([(758, 1024), (772, 926), (908, 926), (924, 1024)], INK)
    cv.polygon([(764, 1024), (778, 932), (902, 932), (918, 1024)], (232, 168, 52))
    cv.arc(840, 968, 54, 38, 0.2, math.pi - 0.2, 8, (250, 200, 96))
    cv.thick_line([(778, 940), (736, 856), (748, 772)], 32, INK)
    cv.thick_line([(778, 940), (736, 856), (748, 772)], 25, (232, 168, 52))
    cv.circle(750, 764, 17, INK)
    cv.circle(750, 764, 14, (96, 156, 216))
    # spoon in wing tip
    cv.line(750, 764, 792, 700, 7, INK)
    cv.line(750, 764, 792, 700, 4, (196, 204, 216))
    cv.ellipse(798, 692, 14, 10, INK)
    cv.ellipse(798, 692, 11, 8, (220, 228, 238))
    # crest + head
    for dx, dy, r in ((-26, -66, 17), (0, -78, 19), (26, -66, 17)):
        cv.circle(840 + dx, 866 + dy, r + 3, INK)
        cv.circle(840 + dx, 866 + dy, r, (96, 156, 216))
    cv.circle(840, 866, 74, INK)
    cv.circle(840, 866, 70, (96, 156, 216))
    cv.ellipse(814, 832, 36, 32, (140, 192, 238), alpha=170)
    cv.arc(840, 892, 48, 38, 0.5, math.pi - 0.5, 7, (64, 118, 180), alpha=170)
    # cheek tufts
    cv.polygon([(772, 884), (742, 906), (776, 918)], (64, 118, 180))
    cv.polygon([(908, 884), (938, 906), (904, 918)], (64, 118, 180))


def render():
    cv = Canvas()
    background(cv)
    pot(cv)
    octopus_head(cv)
    props_and_arms(cv)
    counter(cv)
    counter_items(cv)
    front_arms(cv)
    customers(cv)
    # warm light wash over the whole scene
    cv.glow(512, 420, 560, (255, 190, 96), 34)
    return cv


def downsample(cv):
    """2x2 box downsample with a warm vignette baked in."""
    src = array("I")
    src.frombytes(bytes(cv.buf))
    out = array("I", bytes(SIZE * SIZE * 4))
    mask = 0x00FEFEFE
    dx2 = [(x - 512) * (x - 512) for x in range(SIZE)]
    for y in range(SIZE):
        dy2 = (y - 440) * (y - 440)
        base = (y * 2) * W
        obase = y * SIZE
        for x in range(SIZE):
            i = base + x * 2
            a, b = src[i], src[i + 1]
            c, d = src[i + W], src[i + W + 1]
            ab = ((a & mask) + (b & mask)) >> 1
            cd = ((c & mask) + (d & mask)) >> 1
            avg = ((ab & mask) + (cd & mask)) >> 1
            f = 1.07 - 0.00000062 * (dx2[x] + dy2)
            r = int((avg & 255) * f * 1.02)
            g = int(((avg >> 8) & 255) * f)
            bl = int(((avg >> 16) & 255) * f * 0.96)
            if r > 255:
                r = 255
            if g > 255:
                g = 255
            if bl > 255:
                bl = 255
            out[obase + x] = (255 << 24) | (bl << 16) | (g << 8) | r
    return out.tobytes()


def write_png(path, rgba):
    raw = bytearray()
    stride = SIZE * 4
    for y in range(SIZE):
        raw.append(0)
        raw += rgba[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        c += struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF)
        return c

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
           chunk(b"IDAT", comp) + chunk(b"IEND", b""))
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    cv = render()
    rgba = downsample(cv)
    size = write_png(out_path, rgba)
    print("wrote %s (%d bytes, %dx%d)" % (out_path, size, SIZE, SIZE))


if __name__ == "__main__":
    main()
