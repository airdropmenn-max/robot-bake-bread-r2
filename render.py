#!/usr/bin/env python3
"""Deterministic stdlib-only renderer: tiny robot hoisting a giant lopsided loaf.

Draws with analytic shapes (ellipses, capsules, polygons) with distance-based
anti-aliasing and continuous per-pixel gradients (no stepped banding), then
encodes a 1024x1024 PNG with zlib+struct only. Same bytes every run.
"""
import math, struct, zlib, random

W = H = 1024
px = bytearray(W * H * 3)

def clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v

def mix(c1, c2, t):
    return (c1[0] + (c2[0] - c1[0]) * t,
            c1[1] + (c2[1] - c1[1]) * t,
            c1[2] + (c2[2] - c1[2]) * t)

def shade(c, f):
    return (c[0] * f, c[1] * f, c[2] * f)

def blend(x, y, col, a):
    if a <= 0.0:
        return
    i = (y * W + x) * 3
    if a >= 1.0:
        px[i] = int(col[0]); px[i+1] = int(col[1]); px[i+2] = int(col[2])
    else:
        ia = 1.0 - a
        px[i]   = int(px[i]   * ia + col[0] * a)
        px[i+1] = int(px[i+1] * ia + col[1] * a)
        px[i+2] = int(px[i+2] * ia + col[2] * a)

def bbox(x0, y0, x1, y1):
    return (max(0, int(math.floor(x0))), max(0, int(math.floor(y0))),
            min(W - 1, int(math.ceil(x1))), min(H - 1, int(math.ceil(y1))))

def ellipse(cx, cy, rx, ry, col, rot=0.0, alpha=1.0, grad=None):
    """col: rgb tuple, or grad(u,v,x,y)->rgb with u,v in -1..1 local coords."""
    th = math.radians(rot); ct, st = math.cos(th), math.sin(th)
    ex = math.sqrt((rx * ct) ** 2 + (ry * st) ** 2) + 2
    ey = math.sqrt((rx * st) ** 2 + (ry * ct) ** 2) + 2
    x0, y0, x1, y1 = bbox(cx - ex, cy - ey, cx + ex, cy + ey)
    rmin = min(rx, ry)
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = (dx * ct + dy * st) / rx
            v = (-dx * st + dy * ct) / ry
            q = u * u + v * v
            if q > 1.21:
                continue
            d = (math.sqrt(q) - 1.0) * rmin
            cov = clamp(0.5 - d)
            if cov <= 0:
                continue
            c = grad(u, v, x, y) if grad else col
            blend(x, y, c, alpha * cov)

def capsule(xa, ya, xb, yb, r, col, alpha=1.0, grad=None):
    x0, y0, x1, y1 = bbox(min(xa, xb) - r - 2, min(ya, yb) - r - 2,
                          max(xa, xb) + r + 2, max(ya, yb) + r + 2)
    vx, vy = xb - xa, yb - ya
    L2 = vx * vx + vy * vy or 1.0
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            t = clamp(((x - xa) * vx + (y - ya) * vy) / L2)
            dx = x - (xa + vx * t); dy = y - (ya + vy * t)
            d = math.sqrt(dx * dx + dy * dy) - r
            cov = clamp(0.5 - d)
            if cov <= 0:
                continue
            c = grad(t, x, y) if grad else col
            blend(x, y, c, alpha * cov)

def polygon(pts, col, alpha=1.0, grad=None):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    x0, y0, x1, y1 = bbox(min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2)
    n = len(pts)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            inside = False; dmin = 1e9
            for i in range(n):
                ax, ay = pts[i]; bx, by = pts[(i + 1) % n]
                if (ay > y) != (by > y):
                    if x < (bx - ax) * (y - ay) / (by - ay) + ax:
                        inside = not inside
                vx, vy = bx - ax, by - ay
                L2 = vx * vx + vy * vy or 1.0
                t = clamp(((x - ax) * vx + (y - ay) * vy) / L2)
                dx = x - (ax + vx * t); dy = y - (ay + vy * t)
                dd = dx * dx + dy * dy
                if dd < dmin:
                    dmin = dd
            d = math.sqrt(dmin)
            cov = clamp(0.5 + d) if inside else clamp(0.5 - d)
            if cov <= 0:
                continue
            c = grad(x, y) if grad else col
            blend(x, y, c, alpha * cov)

def arc(cx, cy, rx, ry, a0, a1, r, col, alpha=1.0, rot=0.0):
    steps = max(8, int(abs(a1 - a0) / 6))
    th = math.radians(rot); ct, st = math.cos(th), math.sin(th)
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        lx, ly = rx * math.cos(a), ry * math.sin(a)
        p = (cx + lx * ct - ly * st, cy + lx * st + ly * ct)
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], r, col, alpha)
        prev = p

def rrect(cx, cy, hw, hh, rad, col, alpha=1.0, grad=None, rot=0.0):
    th = math.radians(rot); ct, st = math.cos(th), math.sin(th)
    ex = abs(hw * ct) + abs(hh * st) + 2; ey = abs(hw * st) + abs(hh * ct) + 2
    x0, y0, x1, y1 = bbox(cx - ex, cy - ey, cx + ex, cy + ey)
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = dx * ct + dy * st; v = -dx * st + dy * ct
            qx = abs(u) - (hw - rad); qy = abs(v) - (hh - rad)
            d = math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - rad
            cov = clamp(0.5 - d)
            if cov <= 0:
                continue
            c = grad(u / hw, v / hh, x, y) if grad else col
            blend(x, y, c, alpha * cov)

INK = (58, 36, 28)          # warm brown outline
CREAM = (255, 243, 219)

def form_grad(light, mid, dark):
    """Continuous form shading: light upper-left, crescent shade lower-right."""
    def g(u, v, x, y):
        t = clamp(0.5 + 0.42 * u + 0.38 * v)
        c = mix(light, mid, clamp(t * 1.6)) if t < 0.62 else mix(mid, dark, clamp((t - 0.62) / 0.38))
        rim = clamp((math.hypot(u, v) - 0.86) / 0.14) * clamp(0.5 + 0.5 * u)
        return shade(c, 1.0 - 0.18 * rim)
    return g

# ---------------------------------------------------------------- background
def background():
    top, bot = (30, 58, 72), (76, 110, 102)
    # vertical gradient + continuous radial spotlight (no stepped rings)
    for y in range(H):
        t = y / H
        base = mix(top, bot, t * t * 0.7 + t * 0.3)
        dy = (y - 490) / 560.0
        i = y * W * 3
        for x in range(W):
            dx = (x - 500) / 580.0
            glow = clamp(1.0 - (dx * dx + dy * dy))
            glow = glow * glow * 0.42
            px[i]   = int(base[0] + (255 - base[0]) * glow)
            px[i+1] = int(base[1] + (216 - base[1]) * glow)
            px[i+2] = int(base[2] + (152 - base[2]) * glow)
            i += 3
    # faint oven silhouette, right background (kitchen cue, no clutter)
    rrect(868, 724, 104, 142, 24, (24, 44, 54), alpha=0.42)
    rrect(868, 714, 68, 76, 16, (255, 158, 70), alpha=0.34)
    rrect(868, 722, 44, 48, 12, (255, 196, 110), alpha=0.30)
    capsule(806, 606, 930, 606, 6, (24, 44, 54), alpha=0.4)
    # floor
    for y in range(852, H):
        t = (y - 852) / (H - 852)
        c = mix((146, 88, 58), (96, 54, 38), t)
        px[y * W * 3:(y + 1) * W * 3] = bytes((int(c[0]), int(c[1]), int(c[2]))) * W
    ellipse(512, 856, 560, 26, (255, 205, 150), alpha=0.20)
    ellipse(450, 962, 300, 34, (40, 20, 14), alpha=0.38)   # ground shadow
    ellipse(450, 958, 215, 24, (40, 20, 14), alpha=0.30)

# ---------------------------------------------------------------- loaf
LOAF = dict(cx=588, cy=302, rx=345, ry=188, rot=13)
def loaf_local(u, v):
    th = math.radians(LOAF['rot']); ct, st = math.cos(th), math.sin(th)
    lx, ly = u * LOAF['rx'], v * LOAF['ry']
    return (LOAF['cx'] + lx * ct - ly * st, LOAF['cy'] + lx * st + ly * ct)

def loaf():
    def g(u, v, x, y):
        t = clamp(0.5 + 0.38 * (x - 560) / 360 + 0.44 * (y - 300) / 200)
        light, mid, dark = (255, 198, 112), (233, 145, 62), (166, 87, 37)
        return mix(light, mid, clamp(t * 1.6)) if t < 0.62 else mix(mid, dark, clamp((t - 0.62) / 0.38))
    # droop tail first (right side sags), then main dome, then high left bump
    ellipse(LOAF['cx'], LOAF['cy'], LOAF['rx'] + 7, LOAF['ry'] + 7, INK, rot=LOAF['rot'])
    ellipse(832, 438, 112, 92, INK, rot=30)
    ellipse(832, 438, 105, 85, None, rot=30, grad=g)
    ellipse(LOAF['cx'], LOAF['cy'], LOAF['rx'], LOAF['ry'], None, rot=LOAF['rot'], grad=g)
    ellipse(392, 218, 168, 118, None, rot=-12, grad=g)      # proud high dome
    # darker baked bottom band (continuous, follows loaf tilt)
    bx, by = loaf_local(0.05, 0.78)
    ellipse(bx, by, 300, 62, (150, 76, 34), rot=LOAF['rot'], alpha=0.28)
    # flour dusting on top
    for (u, v, r, a) in [(-0.45, -0.66, 72, .20), (-0.08, -0.8, 58, .17),
                         (0.3, -0.64, 50, .15), (-0.74, -0.38, 40, .16)]:
        x, y = loaf_local(u, v)
        ellipse(x, y, r, r * 0.42, (255, 240, 214), rot=LOAF['rot'], alpha=a)
    # scoring slashes: curved cream cuts with a toasted lip
    for (u, v, ln) in [(-0.52, -0.28, 0.34), (-0.08, -0.42, 0.4), (0.38, -0.3, 0.34)]:
        pts = []
        for i in range(13):
            t = i / 12
            uu = u + ln * (t - 0.5)
            vv = v + 0.07 * math.sin(t * math.pi) + 0.22 * (t - 0.5)
            pts.append(loaf_local(uu, vv))
        for (dx, dy, r, c, a) in [(2, 5, 9, (146, 74, 32), .75), (0, 0, 7.5, (255, 228, 175), 1.0)]:
            for i in range(len(pts) - 1):
                taper = 0.45 + 0.55 * math.sin(math.pi * (i + 0.5) / (len(pts) - 1))
                capsule(pts[i][0] + dx, pts[i][1] + dy, pts[i+1][0] + dx,
                        pts[i+1][1] + dy, r * taper, c, alpha=a)
    # crust stipple (deterministic)
    rng = random.Random(20261218)
    for _ in range(420):
        u = rng.uniform(-0.95, 0.98); v = rng.uniform(-0.9, 0.92)
        if u * u + v * v > 0.92:
            continue
        x, y = loaf_local(u, v)
        r = rng.uniform(2.2, 5.2)
        dark = rng.random() < 0.62
        ellipse(x, y, r, r * 0.7, (150, 80, 36) if dark else (255, 205, 130),
                rot=LOAF['rot'], alpha=0.35 if dark else 0.4)
    # glossy highlight sweep
    hx, hy = loaf_local(-0.42, -0.55)
    ellipse(hx, hy, 130, 34, (255, 236, 190), rot=LOAF['rot'] - 8, alpha=0.20)

# ---------------------------------------------------------------- robot
def limb(pts, r, col, grad=None):
    for i in range(len(pts) - 1):
        capsule(pts[i][0], pts[i][1], pts[i+1][0], pts[i+1][1], r + 6, INK)
    for i in range(len(pts) - 1):
        capsule(pts[i][0], pts[i][1], pts[i+1][0], pts[i+1][1], r, col, grad=grad)
    for p in pts[1:-1]:
        ellipse(p[0], p[1], r * 0.30, r * 0.30, shade(col, 0.86))

def robot():
    enamel = form_grad((214, 244, 232), (140, 205, 192), (84, 148, 146))
    enamel_c = (140, 205, 192)
    # legs: knees bent under the load, right foot tiptoe
    limb([(385, 862), (338, 908), (330, 940)], 30, enamel_c)
    limb([(505, 862), (552, 900), (578, 928)], 30, enamel_c)
    # shoes
    ellipse(322, 956, 58, 24, INK); ellipse(322, 952, 52, 20, None,
            grad=form_grad((255, 170, 96), (240, 116, 62), (190, 76, 44)))
    ellipse(596, 940, 54, 23, INK, rot=-24); ellipse(596, 936, 48, 19, None, rot=-24,
            grad=form_grad((255, 170, 96), (240, 116, 62), (190, 76, 44)))
    # arms reaching up (drawn before loaf hands, roots tucked behind body later)
    limb([(322, 742), (224, 598), (262, 458)], 34, enamel_c)
    limb([(548, 732), (652, 606), (642, 484)], 34, enamel_c)
    # body, leaning back against the weight
    ellipse(438, 792, 142, 122, INK, rot=-6)
    ellipse(438, 792, 135, 115, None, rot=-6, grad=enamel)
    # apron
    polygon([(368, 712), (512, 700), (540, 884), (352, 892)], INK)
    polygon([(376, 718), (504, 707), (530, 876), (362, 884)], None,
             grad=lambda x, y: mix((255, 250, 238), (232, 216, 192),
                                   clamp((y - 700) / 200)))
    capsule(392, 714, 452, 664, 11, (255, 250, 238))       # apron straps
    capsule(492, 706, 470, 662, 11, (255, 250, 238))
    rrect(448, 826, 54, 38, 12, (206, 184, 150))            # pocket
    rrect(448, 824, 48, 32, 10, (250, 242, 226))
    rrect(448, 824, 52, 36, 12, (210, 190, 158), alpha=0.0)
    capsule(398, 792, 498, 792, 4, (206, 184, 150))
    ellipse(448, 742, 13, 13, (240, 116, 62))               # heart-ish button
    ellipse(448, 742, 7, 7, (255, 170, 96))
    # head
    ellipse(272, 622, 34, 44, INK); ellipse(568, 610, 34, 44, INK)   # ear caps
    ellipse(272, 622, 27, 37, None, grad=form_grad((255, 183, 110), (242, 128, 70), (196, 84, 48)))
    ellipse(568, 610, 27, 37, None, grad=form_grad((255, 183, 110), (242, 128, 70), (196, 84, 48)))
    ellipse(420, 612, 158, 132, INK, rot=-4)
    ellipse(420, 612, 151, 125, None, rot=-4, grad=enamel)
    # face plate
    ellipse(428, 626, 122, 98, None, rot=-4,
             grad=form_grad((255, 248, 232), (252, 234, 204), (238, 210, 172)))
    # brows: raised, straining with pride
    arc(372, 542, 40, 26, 198, 332, 7, INK)
    arc(482, 534, 40, 26, 208, 342, 7, INK)
    # eyes looking up at the loaf
    for (ex, ey) in [(374, 602), (482, 594)]:
        ellipse(ex, ey, 37, 46, INK)
        ellipse(ex, ey, 32, 41, (255, 255, 252))
        ellipse(ex + 11, ey - 17, 17, 21, (44, 34, 40))
        ellipse(ex + 17, ey - 25, 6.5, 8, (255, 255, 255))
        ellipse(ex + 4, ey - 6, 3.2, 4, (255, 255, 255), alpha=0.9)
    # nose rivet + rosy cheeks
    ellipse(430, 640, 10, 7, (242, 128, 70))
    ellipse(338, 664, 30, 17, (255, 138, 128), alpha=0.65)
    ellipse(522, 652, 30, 17, (255, 138, 128), alpha=0.65)
    # gritted proud grin
    rrect(432, 692, 66, 27, 24, INK, rot=-3)
    rrect(432, 692, 59, 20, 18, (255, 255, 250), rot=-3)
    for dx in (-36, -12, 12, 36):
        capsule(432 + dx, 676, 432 + dx - 2, 706, 3.4, (196, 176, 152))
    capsule(378, 692, 486, 686, 3.4, (196, 176, 152))
    # red neckerchief (chef cue + colour pop)
    polygon([(404, 730), (474, 724), (440, 780)], INK)
    polygon([(411, 732), (467, 727), (440, 768)], None,
             grad=lambda x, y: mix((244, 96, 84), (206, 62, 58), clamp((y - 700) / 60)))
    ellipse(439, 730, 13, 10, (206, 62, 58))
    # flour dusted on face + body
    for (x, y, rx, ry, a) in [(330, 570, 22, 10, .55), (514, 564, 17, 8, .5),
                              (392, 812, 28, 12, .42), (496, 856, 23, 10, .4),
                              (306, 706, 14, 22, .38), (452, 760, 20, 9, .35)]:
        ellipse(x, y, rx, ry, (255, 252, 244), alpha=a)

def hands_and_flour():
    mitten = form_grad((255, 214, 170), (248, 178, 128), (222, 138, 96))
    for (hx, hy, rot) in [(262, 450, -24), (648, 476, 14)]:
        ellipse(hx, hy, 52, 40, INK, rot=rot)
        ellipse(hx, hy, 45, 33, None, rot=rot, grad=mitten)
        for k in (-1, 0, 1):
            capsule(hx + k * 24, hy - 26, hx + k * 26, hy - 4, 4, (206, 140, 96), alpha=0.8)
    # little flour puffs where the effort shows
    for (x, y, r, a) in [(238, 452, 26, .8), (206, 478, 18, .7), (690, 462, 22, .75),
                         (724, 488, 15, .65), (250, 966, 52, .22), (668, 968, 46, .2),
                         (330, 420, 16, .6)]:
        ellipse(x, y, r, r * (0.32 if y > 900 else 0.72), (255, 250, 238), alpha=a)
    # chef hat in the foreground, tilted and squashed under the loaf
    hat_g = form_grad((255, 255, 250), (247, 241, 229), (219, 207, 189))
    ellipse(344, 478, 88, 56, INK, rot=-20)
    ellipse(344, 478, 81, 49, None, rot=-20, grad=hat_g)
    ellipse(294, 448, 50, 42, INK); ellipse(294, 448, 44, 36, None, grad=hat_g)
    ellipse(384, 438, 54, 46, INK); ellipse(384, 438, 48, 40, None, grad=hat_g)
    ellipse(344, 478, 81, 49, None, rot=-20, grad=hat_g)
    rrect(366, 520, 90, 27, 14, INK, rot=-15)
    rrect(366, 520, 84, 21, 12, None, rot=-15,
          grad=lambda u, v, x, y: mix((255, 252, 244), (226, 214, 194), clamp(0.5 + 0.5 * v)))
    ellipse(322, 462, 26, 12, (255, 252, 244), alpha=0.7)   # flour on hat
    # steam S-curls above the loaf
    for (x, y) in [(470, 92), (700, 70)]:
        pts = [(x + 16 * math.sin(t * 2.6), y + 56 - 56 * t) for t in
               [i / 16 for i in range(17)]]
        for i in range(len(pts) - 1):
            capsule(pts[i][0], pts[i][1], pts[i+1][0], pts[i+1][1], 4.5,
                    (255, 244, 222), alpha=0.38)
    # a few sparkles of pride
    for (x, y, s) in [(150, 210, 17), (912, 250, 14), (120, 560, 12), (948, 392, 11)]:
        polygon([(x, y - s), (x + s * 0.28, y - s * 0.28), (x + s, y),
                 (x + s * 0.28, y + s * 0.28), (x, y + s), (x - s * 0.28, y + s * 0.28),
                 (x - s, y), (x - s * 0.28, y - s * 0.28)], (255, 224, 150), alpha=0.9)

def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += px[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

if __name__ == "__main__":
    import sys
    background()
    robot()          # arms + body + head; loaf overlaps the raised arms
    loaf()
    hands_and_flour()
    out = sys.argv[1] if len(sys.argv) > 1 else "entry.png"
    print(out, write_png(out), "bytes")
