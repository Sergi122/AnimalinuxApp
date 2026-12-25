"""
Brote, la mascota de ejemplo: cómo se dibuja y las carpetas ya hechas que la
app escribe para quien dibuja en otro programa, una «Con vida» y otra «De
teclado», con los nombres y el orden que espera folderimport.py.

Es también el protagonista de los tutoriales (ui/tutorials): se dibuja con
curvas, así que vale a cualquier tamaño y en cualquier instante. Sin GTK.
"""
import math
from pathlib import Path

import cairo

from . import counter

INK = (0.15, 0.11, 0.20)
BODY, BODY_D, BELLY = (0.50, 0.90, 0.75), (0.33, 0.74, 0.62), (0.86, 0.98, 0.91)
BOOT, BOOT_D = (1.0, 0.68, 0.38), (0.86, 0.47, 0.25)
LEAF, LEAF_D = (0.62, 0.90, 0.38), (0.42, 0.74, 0.30)
CHEEK = (1.0, 0.60, 0.66)
O = 3.0                 # grosor del contorno
TAU = math.tau


def _ell(cr, x, y, rx, ry, ang=0.0):
    cr.save()
    cr.translate(x, y)
    if ang:
        cr.rotate(ang)
    cr.scale(rx, ry)
    cr.new_sub_path()
    cr.arc(0, 0, 1, 0, TAU)
    cr.restore()


def _paint(cr, color, line=O, ink=INK):
    """Rellena el trazado y le pone contorno."""
    cr.set_source_rgb(*color)
    if line:
        cr.fill_preserve()
        cr.set_source_rgb(*ink)
        cr.set_line_width(line)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.stroke()
    else:
        cr.fill()


def _limb(cr, x0, y0, cx, cy, x1, y1, w, color):
    """Brazo o pierna: una curva gruesa con su contorno."""
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for width, c in ((w + 2 * O - 1, INK), (w, color)):
        cr.move_to(x0, y0)
        cr.curve_to(x0 + (cx - x0) * 0.67, y0 + (cy - y0) * 0.67, x1 + (cx - x1) * 0.67, y1 + (cy - y1) * 0.67, x1, y1)
        cr.set_line_width(width)
        cr.set_source_rgb(*c)
        cr.stroke()


def _boot(cr, x, y, ang, turn):
    """La bota: `turn` −1…1 es hacia dónde apunta."""
    cr.save()
    cr.translate(x, y - 12 * abs(math.sin(ang)))      # girada, apoya la punta o el talón
    cr.rotate(ang)
    cr.translate(turn * 4, 0)
    cr.new_path()
    cr.move_to(-11, 5)
    cr.curve_to(-13, -5, -9, -9, -3 + turn * -3, -9)
    cr.curve_to(4 + turn * 3, -9, 13, -6, 12, 5)
    cr.close_path()
    _paint(cr, BOOT)
    cr.set_source_rgb(*BOOT_D)
    cr.rectangle(-10, 2, 21, 2.4)
    cr.fill()
    cr.restore()


def _leaf(cr, ang, size=1.0):
    cr.save()
    cr.rotate(ang)
    cr.scale(size, size)
    cr.move_to(0, 0)
    cr.curve_to(4, -11, 15, -15, 27, -12)
    cr.curve_to(24, 0, 12, 6, 0, 0)
    cr.close_path()
    _paint(cr, LEAF)
    cr.move_to(3, -1)
    cr.curve_to(9, -5, 14, -7, 20, -9)
    cr.set_source_rgb(*LEAF_D)
    cr.set_line_width(2)
    cr.stroke()
    cr.restore()


def _face(cr, look, eyes, mouth, blush):
    fx = look * 9
    if blush:
        cr.set_source_rgba(*CHEEK, 0.85 * min(1, blush))
        for s in (-1, 1):
            _ell(cr, fx + s * 19, -49, 5.2, 3.2)
            cr.fill()
    cr.set_source_rgb(*INK)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_width(2.6)
    for s in (-1, 1):
        x, y = fx + s * 11.5, -59
        if eyes in ("closed", "happy"):
            cr.new_sub_path()
            if eyes == "closed":
                cr.arc(x, y - 1, 5, 0.25 * math.pi, 0.75 * math.pi)
            else:
                cr.arc(x, y + 3, 5, 1.2 * math.pi, 1.8 * math.pi)
            cr.stroke()
        elif eyes == "tight":                       # > <
            cr.move_to(x - s * 4, y - 4)
            cr.line_to(x + s * 3, y)
            cr.line_to(x - s * 4, y + 4)
            cr.stroke()
        else:
            k = {"wide": 1.22, "half": 1.0, "angry": 1.0}.get(eyes, 1.0)
            _ell(cr, x, y, 4.8 * k, (7.2 if eyes != "half" else 4.0) * k)
            cr.fill()
            cr.set_source_rgb(1, 1, 1)
            _ell(cr, x + 1.4, y - 2.6 * (k if eyes != "half" else 0.4), 1.7 * k, 2.1 * (k if eyes != "half" else 0.6))
            cr.fill()
            cr.set_source_rgb(*INK)
            if eyes == "angry":
                cr.move_to(x - s * 6, y - 8)
                cr.line_to(x + s * 6 - s * 1, y - 12)
                cr.stroke()
            elif eyes == "worried":
                cr.move_to(x - s * 5, y - 13)
                cr.line_to(x + s * 6, y - 10)
                cr.stroke()
    y = -48
    if mouth == "open":
        cr.move_to(fx - 5.5, y - 1.5)
        cr.curve_to(fx - 4, y + 9, fx + 4, y + 9, fx + 5.5, y - 1.5)
        cr.close_path()
        cr.fill()
        cr.set_source_rgb(*CHEEK)
        _ell(cr, fx, y + 3.6, 2.6, 1.7)
        cr.fill()
    elif mouth == "o":
        _ell(cr, fx, y + 1.5, 3, 3.8)
        cr.fill()
    elif mouth == "sad":
        cr.new_sub_path()
        cr.arc(fx, y + 5, 4.6, 1.2 * math.pi, 1.8 * math.pi)
        cr.stroke()
    elif mouth == "wave":
        cr.move_to(fx - 6, y + 2)
        cr.curve_to(fx - 3, y - 2, fx - 2, y + 4, fx, y + 1)
        cr.curve_to(fx + 2, y - 2, fx + 3, y + 4, fx + 6, y)
        cr.stroke()
    else:
        cr.new_sub_path()
        cr.arc(fx, y - 3.2, 4.8, 0.2 * math.pi, 0.8 * math.pi)
        cr.stroke()


def brote(cr, x, y, s=1.0, sx=1.0, sy=1.0, tilt=0.0, up=0.0, side=0.0, look=0.0, eyes="open",
          mouth="smile", arms=(18, 18), feet=((0, 0, 0), (0, 0, 0)), leaf=0.0, blush=1.0, legs=True):
    """Dibuja a Brote con los pies en (x, y). `up` sube el cuerpo, `sx`/`sy`
    lo aplastan, `tilt` lo inclina (grados), `side` lo pone de lado (−1…1),
    `arms` son los grados de cada brazo (0 abajo, 180 arriba) y `feet`, de
    cada pie, (adelante, arriba, giro). `leaf`: grados que se dobla la hoja."""
    cr.save()
    cr.translate(x, y)
    cr.scale(s, s)
    turn = abs(side)
    face = 1 if side >= 0 else -1
    hip = 13 * (1 - turn * 0.92)

    def leg(i, color):
        sgn = -1 if i == 0 else 1
        fx, fy, fa = feet[i]
        hx, hy = sgn * hip, -34 - up * 0.8
        ax, ay = sgn * hip + fx, -9 - fy
        knee = 5 * turn * face + (abs(fy) * 0.35 + max(0, up * -0.6)) * (face if turn else sgn)
        _limb(cr, hx, hy, (hx + ax) / 2 + knee, (hy + ay) / 2, ax, ay, 9, color)
        _boot(cr, ax, ay + 4, math.radians(fa), face if turn > 0.3 else sgn * 0.5)

    def arm(i):
        sgn = -1 if i == 0 else 1
        a = math.radians(arms[i])
        if turn > 0.3:                               # de lado los brazos van y vienen
            bx, by = (-17 if i == 0 else 20) * face, -44
            hx, hy = bx + math.sin(a) * 19 * face, by + math.cos(a) * 19
            ex, ey = bx + math.sin(a) * 7 * face - 3 * face, by + math.cos(a) * 12
        else:
            bx, by = sgn * 27, -50
            hx, hy = bx + sgn * math.sin(a) * 21, by + math.cos(a) * 21
            ex, ey = bx + sgn * (math.sin(a) * 12 + 3), by + math.cos(a) * 10
        _limb(cr, bx, by, ex, ey, hx, hy, 8, BODY if i == 0 or turn < 0.3 else BODY_D)

    def torso():
        cr.save()
        cr.translate(0, -30 - up)
        cr.rotate(math.radians(tilt))
        cr.scale(sx, sy)
        cr.translate(0, 22)
        # la hoja va detrás de la cabeza
        cr.save()
        cr.translate(0, -86)
        cr.rotate(math.radians(leaf * 0.5))
        cr.move_to(0, 4)
        cr.line_to(0, -7)
        cr.set_line_width(8)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgb(*INK)
        cr.stroke_preserve()
        cr.set_line_width(3.4)
        cr.set_source_rgb(*LEAF_D)
        cr.stroke()
        cr.translate(0, -6)
        _leaf(cr, math.radians(leaf * 0.7 - 12), 1.0)
        cr.scale(-1, 1)
        _leaf(cr, math.radians(-leaf * 0.7 - 6), 0.82)
        cr.restore()
        cr.move_to(0, -88)
        cr.curve_to(22, -88, 32, -70, 33, -50)
        cr.curve_to(34, -30, 22, -20, 0, -20)
        cr.curve_to(-22, -20, -34, -30, -33, -50)
        cr.curve_to(-32, -70, -22, -88, 0, -88)
        cr.close_path()
        path = cr.copy_path()
        cr.set_source_rgb(*BODY)
        cr.fill()
        cr.set_source_rgb(*BODY_D)                    # sombra a la derecha
        cr.move_to(0, -88)
        cr.curve_to(22, -88, 32, -70, 33, -50)
        cr.curve_to(34, -30, 22, -20, 0, -20)
        cr.curve_to(15, -21, 26, -34, 26, -51)
        cr.curve_to(26, -68, 17, -85, 0, -88)
        cr.fill()
        cr.set_source_rgb(*BELLY)
        _ell(cr, look * 6, -33, 18, 12)
        cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.55)
        _ell(cr, -16, -76, 7, 3.6, -0.6)
        cr.fill()
        cr.append_path(path)
        cr.set_source_rgb(*INK)
        cr.set_line_width(O)
        cr.stroke()
        _face(cr, look, eyes, mouth, blush)
        cr.restore()

    def body_arm(i):
        cr.save()
        cr.translate(0, -30 - up)
        cr.rotate(math.radians(tilt))
        cr.translate(0, 22 + (1 - sy) * 28)
        arm(i)
        cr.restore()

    if turn > 0.3 and arms:
        body_arm(1)
    if legs:
        leg(1, BODY_D)
        leg(0, BODY if turn > 0.3 else BODY_D)
    if arms and turn <= 0.3:
        body_arm(0)
        body_arm(1)
    torso()
    if turn > 0.3 and arms:
        body_arm(0)
    cr.restore()


# ── movimientos: `p` va de 0 a 1 y vuelve a empezar ───────────────────────────
STRIDE = 23.0            # lo que adelanta el pie; dos veces esto es un paso


def step(p, stride=STRIDE, lift=11.0):
    """Un pie en el ciclo de caminar: apoyado va hacia atrás; luego vuela adelante."""
    p %= 1.0
    if p < 0.5:
        u = p * 2
        ang = -16 * max(0, 1 - u * 5) + 24 * max(0, u * 4 - 3)      # talón al llegar, punta al irse
        return stride * (1 - 2 * u), 2.2 * max(0, u * 4 - 3), ang
    u = (p - 0.5) * 2
    e = u * u * (3 - 2 * u)
    return -stride + 2 * stride * e, lift * math.sin(math.pi * u), 24 * (1 - u) ** 2 - 16 * u ** 3


def walk(p, face=1, stride=STRIDE):
    """Los 8 dibujos salen de p = 0/8, 1/8… (contacto, abajo, paso, arriba y otra vez)."""
    a, b = step(p, stride), step(p + 0.5, stride)
    swing = math.cos(TAU * p) * 34
    bob = -2.6 * math.cos(2 * TAU * (p - 0.125))
    return dict(side=face, look=0.9 * face, up=bob, tilt=3 * face,
                feet=(tuple(v * (face if i != 1 else 1) for i, v in enumerate(a)),
                      tuple(v * (face if i != 1 else 1) for i, v in enumerate(b))),
                arms=(-swing, swing), leaf=-7 * math.cos(2 * TAU * (p - 0.23)) * face)


def _wave(p, k=1):
    return math.sin(TAU * p * k)


def jump(p):
    """Se agacha, se estira, flota, cae y se aplasta. Sin subir: eso lo pone la app."""
    keys = ((0.0, 1.0, 1.0, 18, 0), (0.17, 1.14, 0.80, 45, 0), (0.34, 0.90, 1.16, 150, 16), (0.5, 0.97, 1.04, 125, 10),
            (0.67, 0.94, 1.08, 150, 4), (0.84, 1.18, 0.76, 60, 0), (1.0, 1.0, 1.0, 18, 0))
    a = max((q for q in keys if q[0] <= p), key=lambda q: q[0])
    b = next((q for q in keys if q[0] > p), a)
    u = (p - a[0]) / ((b[0] - a[0]) or 1)
    sx, sy, arm, toe = (x + (y - x) * u for x, y in zip(a[1:], b[1:]))
    return dict(sx=sx, sy=sy, arms=(arm, arm), up=(sy - 1) * 18, feet=((0, toe * 0.2, toe), (0, toe * 0.2, -toe)),
                eyes="happy" if sy > 1.02 else "open", mouth="open" if sy > 1.02 else "smile", leaf=(1 - sy) * 60)


def _doing(pose, p):
    """Cómo está Brote en el instante `p` (0…1) de cada movimiento."""
    w = _wave(p)
    if pose == "walk":
        return walk(p)
    if pose == "jump":
        return jump(p)
    return {
        "idle": dict(sy=1 + 0.028 * w, sx=1 - 0.018 * w, leaf=6 * _wave(p - 0.15), eyes="closed" if 0.8 < p < 0.95 else "open"),
        "greet": dict(arms=(18, 140 + 24 * _wave(p, 2)), eyes="happy", mouth="open", tilt=4),
        "kiss": dict(eyes="closed", mouth="o", tilt=6 * math.sin(math.pi * p), arms=(18, 95 * math.sin(math.pi * p) + 18)),
        "angry": dict(eyes="angry", mouth="sad", arms=(42, 42), look=0.14 * _wave(p, 2), sy=0.97),
        "grab": dict(eyes="angry", mouth="open", arms=(96 + 8 * w, 96 - 8 * w), tilt=4 * w),
        "fall": dict(eyes="tight", mouth="wave", sy=0.8 + 0.08 * math.sin(math.pi * p), sx=1.14, arms=(70, 70), leaf=12 * w),
        "sleep": dict(eyes="closed", mouth="o", sy=0.93 + 0.03 * w, sx=1.05 - 0.02 * w, arms=(8, 8), leaf=24, tilt=-3),
        "dance": dict(eyes="happy", mouth="open", tilt=11 * w, arms=(120 + 45 * w, 120 - 45 * w), leaf=-18 * w,
                      feet=((0, max(0, w) * 9, 0), (0, max(0, -w) * 9, 0))),
        "tired": dict(eyes="half", mouth="wave", sy=0.94 + 0.03 * w, tilt=6, arms=(6, 6), leaf=40),
        "worried": dict(eyes="worried", mouth="wave", arms=(28 + 5 * w, 28 - 5 * w), look=0.25 * w),
        "surprised": dict(eyes="wide", mouth="o", sy=1.08, sx=0.95, arms=(115 + 6 * w, 115 + 6 * w), up=3),
        "stretch": dict(eyes="tight", mouth="open", sy=1 + 0.16 * math.sin(math.pi * p), sx=1 - 0.07 * math.sin(math.pi * p),
                        arms=(18 + 150 * math.sin(math.pi * p),) * 2),
    }.get(pose, {})


def _extra(cr, pose, p):
    """Lo que flota alrededor: un corazón, las zetas, una nota…"""
    cr.save()
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    if pose == "kiss":
        cr.translate(40 + 10 * p, -58 - 34 * p)
        cr.scale(0.8 + p * 0.5, 0.8 + p * 0.5)
        cr.move_to(0, 9)
        cr.curve_to(-16, -2, -8, -12, 0, -3.5)
        cr.curve_to(8, -12, 16, -2, 0, 9)
        _paint(cr, (1, 0.45, 0.58), 2.4)
    elif pose == "sleep":
        for i in range(2):
            u = (p + i * 0.5) % 1
            k = 4 + 4 * u
            x, y = 34 + 16 * u, -88 - 26 * u
            for wdt, c in ((5.4, INK), (2.6, (0.62, 0.72, 1.0))):
                cr.move_to(x - k, y - k)
                cr.line_to(x + k, y - k)
                cr.line_to(x - k, y + k)
                cr.line_to(x + k, y + k)
                cr.set_line_width(wdt)
                cr.set_source_rgb(*c)
                cr.stroke()
    elif pose == "dance":
        for s, q in ((-1, 0), (1, 0.5)):
            x, y = s * 46, -86 + 8 * _wave(p + q)
            for wdt, c in ((6, INK), (2.8, (0.78, 0.62, 1.0))):
                cr.set_line_width(wdt)
                cr.set_source_rgb(*c)
                cr.move_to(x + 3, y)
                cr.line_to(x + 3, y - 15)
                cr.line_to(x + 10, y - 12)
                cr.stroke()
                _ell(cr, x, y, 2 + wdt / 2, 1.2 + wdt / 2, -0.4)
                cr.fill()
    elif pose == "surprised":
        for wdt, c in ((9, INK), (4.6, (1, 0.84, 0.36))):
            cr.set_line_width(wdt)
            cr.set_source_rgb(*c)
            cr.move_to(46, -112)
            cr.line_to(44, -98)
            cr.move_to(43, -90)
            cr.line_to(43, -89.8)
            cr.stroke()
    elif pose in ("tired", "worried"):
        y = -78 + (14 * p if pose == "tired" else 3 * _wave(p))
        cr.move_to(36, y - 9)
        cr.curve_to(43, y, 41, y + 6, 36, y + 6)
        cr.curve_to(31, y + 6, 29, y, 36, y - 9)
        _paint(cr, (0.55, 0.82, 1.0), 2.2)
    elif pose == "angry":
        for s in (-1, 1):
            u = (p + (0.5 if s > 0 else 0)) % 1
            _ell(cr, s * (32 + 12 * u), -84 - 12 * u, 4 + 3 * u, 3.4 + 2.4 * u)
            _paint(cr, (0.95, 0.95, 1.0), 2)
    elif pose == "fall":
        for i in range(3):
            a = TAU * (p + i / 3)
            _ell(cr, math.cos(a) * 34, -92 + math.sin(a) * 7, 3.6, 3.6)
            _paint(cr, (1, 0.84, 0.36), 2)
    cr.restore()


def doing(cr, x, y, s, pose, p):
    """Brote haciendo `pose` en el instante `p` (0…1), con los pies en (x, y)."""
    brote(cr, x, y, s, **_doing(pose, p % 1.0))
    cr.save()
    cr.translate(x, y)
    cr.scale(s, s)
    _extra(cr, pose, p % 1.0)
    cr.restore()


# ── Brote en su mesa: una capa por carpeta, todas en el mismo lienzo ──────────
DESK = (320, 240)
QUAD = ((62, 150), (212, 150), (224, 204), (46, 204))       # su teclado: las 4 esquinas de lo que son teclas
SHOULDER, WRIST = (126, 128), (262, 176)                    # de donde salen los brazos y dónde está el mouse
WOOD, WOOD_D = (0.96, 0.84, 0.66), (0.82, 0.64, 0.46)


def desk_body(cr, p=0.0):
    """Capa «default»: el cuerpo SIN manos y la mesa."""
    w = _wave(p)
    brote(cr, 150, 176, 1.28, sy=1 + 0.016 * w, sx=1 - 0.01 * w, leaf=6 * _wave(p - 0.15), arms=None, legs=False,
          eyes="closed" if 0.8 < p < 0.92 else "open")
    cr.move_to(26, 138)
    cr.line_to(294, 138)
    cr.curve_to(300, 138, 303, 140, 304, 144)
    cr.line_to(316, 214)
    cr.line_to(4, 214)
    cr.line_to(16, 144)
    cr.curve_to(17, 140, 20, 138, 26, 138)
    cr.close_path()
    _paint(cr, WOOD)
    cr.rectangle(4, 214, 312, 14)
    _paint(cr, WOOD_D)


def _at(u, v):
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = QUAD
    return ((1 - u) * (1 - v) * ax + u * (1 - v) * bx + u * v * cx + (1 - u) * v * dx,
            (1 - u) * (1 - v) * ay + u * (1 - v) * by + u * v * cy + (1 - u) * v * dy)


def keys_of(layout="compact"):
    """[(código, u0, v0, u1, v1)] de cada tecla, de 0 a 1 dentro del teclado."""
    rows = counter.LAYOUTS[layout]
    width = max(sum(w for _c, w in r) for r in rows)
    out = []
    for i, r in enumerate(rows):
        u = 0.0
        for code, w in r:
            if code is not None:
                out.append((code, u / width, i / len(rows), (u + w) / width, (i + 1) / len(rows)))
            u += w
    return out


def _key(cr, k, color, gap=0.012):
    _c, u0, v0, u1, v1 = k
    pts = [_at(u0 + gap * 0.6, v0 + gap * 2), _at(u1 - gap * 0.6, v0 + gap * 2), _at(u1 - gap * 0.6, v1 - gap * 2), _at(u0 + gap * 0.6, v1 - gap * 2)]
    cr.move_to(*pts[0])
    for q in pts[1:]:
        cr.line_to(*q)
    cr.close_path()
    cr.set_source_rgb(*color)
    cr.fill_preserve()
    cr.set_line_width(1.6)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.stroke()


def desk_keyboard(cr):
    """Capa «keyboard»: solo el teclado."""
    a, b, c, d = QUAD
    cr.move_to(a[0] - 7, a[1] - 5)
    cr.line_to(b[0] + 7, b[1] - 5)
    cr.line_to(c[0] + 8, c[1] + 6)
    cr.line_to(d[0] - 8, d[1] + 6)
    cr.close_path()
    _paint(cr, (0.42, 0.42, 0.62))
    for k in keys_of():
        _key(cr, k, (0.93, 0.94, 1.0))


def key_center(code):
    k = next(k for k in keys_of() if k[0] == code)
    return _at((k[1] + k[3]) / 2, (k[2] + k[4]) / 2)


def desk_lit(cr, code):
    """Una tecla encendida, sola («keylit/»)."""
    _key(cr, next(k for k in keys_of() if k[0] == code), (1.0, 0.78, 0.30))


def desk_hand(cr, x, y, down=False, shoulder=SHOULDER):
    """El brazo que teclea, con la punta de la mano en (x, y)."""
    lift = 0 if down else 9
    hx, hy = x, y - 7 - lift
    sx, sy = shoulder
    _limb(cr, sx, sy, sx + (hx - sx) * 0.35, sy + (hy - sy) * 0.1 - 8, hx, hy, 11, BODY)
    _ell(cr, hx, hy, 9, 7.6 if down else 8.4)
    _paint(cr, BODY)
    if down:
        cr.set_line_width(2)
        cr.set_source_rgb(1.0, 0.70, 0.25)
        for s in (-1, 1):
            cr.move_to(x + s * 13, y - 3)
            cr.line_to(x + s * 18, y - 5)
            cr.stroke()


def desk_mouse(cr, click=0, dx=0.0, dy=0.0):
    """Capa «mouse»: la mano sobre el mouse; `click` 1 aprieta el izquierdo y 2 el derecho."""
    x, y = WRIST[0] + dx, WRIST[1] + dy
    _ell(cr, x, y, 15, 19)
    _paint(cr, (0.93, 0.94, 1.0))
    if click:
        cr.new_sub_path()
        side = math.pi if click == 1 else 1.5 * math.pi
        cr.save()
        cr.translate(x, y)
        cr.scale(13.4, 17.4)
        cr.arc(0, 0, 1, side, side + math.pi / 2)
        cr.line_to(0, 0)
        cr.close_path()
        cr.restore()
        cr.set_source_rgb(1.0, 0.72, 0.22)
        cr.fill()
    cr.move_to(x, y - 18)
    cr.line_to(x, y)
    cr.set_line_width(1.8)
    cr.set_source_rgb(*INK)
    cr.stroke()
    _limb(cr, 176, 128, 204 + dx * 0.4, 128, x, y + 11, 11, BODY)
    _ell(cr, x, y + 13, 10, 8.4)
    _paint(cr, BODY)


def desk_pad(cr):
    """Capa «mousepad»: la alfombrilla."""
    cr.move_to(238, 152)
    cr.line_to(292, 152)
    cr.line_to(300, 206)
    cr.line_to(238, 206)
    cr.close_path()
    _paint(cr, (0.42, 0.62, 0.92))


# ── las carpetas de ejemplo ───────────────────────────────────────────────────
LIFE = {"default": 1, "idle": 6, "walk": 8, "jump": 6, "greet": 6, "kiss": 6, "angry": 6, "grab": 4, "fall": 4,
        "sleep": 6, "dance": 8, "tired": 4, "worried": 4, "surprised": 4, "stretch": 6}
COUNTER = {"default": 6, "keyboard": 1, "paw": 2, "mouse": 3, "mousepad": 1}
NAMES = {"life": "brote", "counter": "brote_teclea"}


def _draw_life(cr, pose, i, n):
    doing(cr, 66, 152, 1.0, pose, i / n)


def _draw_counter(cr, pose, i, n):
    if pose == "default":
        desk_body(cr, i / n)
    elif pose == "keyboard":
        desk_keyboard(cr)
    elif pose == "mousepad":
        desk_pad(cr)
    elif pose == "mouse":
        desk_mouse(cr, i)
    else:
        desk_hand(cr, 126, 182, down=i == 1)


def _png(path, size, draw):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, *size)
    draw(cairo.Context(surf))
    with open(path, "wb") as f:              # con archivo abierto valen las rutas con tildes de Windows
        surf.write_to_png(f)


def write(kind, where):
    """Escribe en `where` la carpeta de ejemplo («life» o «counter») y
    devuelve su ruta. Si ya había una igual, hace otra con número."""
    base = Path(where) / NAMES[kind]
    root, n = base, 2
    while root.exists():
        root, n = base.with_name(f"{base.name}_{n}"), n + 1
    poses, size, draw = (LIFE, (132, 160), _draw_life) if kind == "life" else (COUNTER, DESK, _draw_counter)
    for pose, count in poses.items():
        (root / pose).mkdir(parents=True)
        for i in range(count):
            _png(root / pose / f"frame_{i:04d}.png", size, lambda cr, i=i: draw(cr, pose, i, count))
    if kind == "counter":                     # y un dibujo por tecla
        for sub in (counter.KEYS_DIR, counter.KEYLIT_DIR):
            (root / sub).mkdir()
        for code, *_ in keys_of():
            name = counter.KEY_NAMES[code]
            _png(root / counter.KEYS_DIR / f"{name}.png", size, lambda cr, c=code: desk_hand(cr, *key_center(c), down=True))
            _png(root / counter.KEYLIT_DIR / f"{name}.png", size, lambda cr, c=code: desk_lit(cr, c))
    return root
