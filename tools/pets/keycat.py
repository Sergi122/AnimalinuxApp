"""
Mascota «Contador con teclado» de ejemplo: «Gato tecleador» (el ejemplo
completo: teclado + mouse + tableta de dibujo + mando de juego).

Un gato atigrado con ojos verdes, collar de cascabel y calcetines crema, sentado
detrás de su mesa: se ve en diagonal (el borde baja hacia la derecha), y el
teclado y la alfombrilla están girados con ella; el teclado, de cara al gato
(las letras las lee él). Una pata teclea (un dibujo por tecla, la tecla
en celeste); la otra está siempre en lo suyo. En el panel se elige:

  · «Teclado y mouse»: la pata sobre el mouse, en su alfombrilla.
  · «Teclado y tableta de dibujo»: la pata con una pluma; lo que mueves con
    el mouse lo dibuja en la tableta, y al hacer clic se enciende su botón.

    default   gato + mesa (18 cuadros: respira, parpadea, mueve la oreja y la cola)
    paw       capa: la pata del teclado en reposo, levantada
    keys/     un dibujo por tecla (KeyQ.png, Num1.png, Space.png…)
    mouse     capa: pata sobre el mouse (normal / clic izq. / clic der.)
    mousepad  capa: la alfombrilla
    pen       capa: pata con la pluma (normal / apretando)
    tablet    capa: la tableta con su borde que brilla
    gamepad   capa: el mando de juego (aparece al tocar el tuyo)
    stick     capa: sus dos palancas; pad_left / pad_right, las patas que lo sujetan

    python tools/pets/keycat.py --sheet DIR     → hoja de revisión
    python tools/pets/keycat.py --pack ARCHIVO  → .alpack para importarlo
"""
import colorsys
import io
import json
import math
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from animalinux.core import counter as _c  # noqa: E402

W, H = 440, 318
S = 4                               # se dibuja a 4× y se reduce: bordes limpios a cualquier tamaño
LINE = 2.0                          # grosor del contorno

OUT = (64, 38, 46, 255)
FUR = (250, 168, 86, 255)
FUR_L = (255, 200, 128, 255)
FUR_D = (229, 134, 62, 255)
STRIPE = (207, 104, 48, 255)
CREAM = (255, 245, 230, 255)
CREAM_D = (238, 214, 194, 255)
BEAN = (246, 140, 152, 255)
EAR_IN = (252, 172, 172, 255)
PUPIL = (40, 26, 40, 255)
IRIS = (52, 128, 104, 255)
IRIS_L = (142, 218, 142, 255)
SHINE = (255, 255, 255, 255)
BLUSH = (248, 122, 112, 110)
COLLAR = (44, 152, 160, 255)
COLLAR_D = (30, 116, 128, 255)
GOLD = (252, 208, 88, 255)
GOLD_D = (222, 158, 48, 255)
CLEAR = (0, 0, 0, 0)

TABLE = (242, 220, 188, 255)
TABLE_L = (252, 236, 210, 255)
TABLE_D = (214, 180, 142, 255)
GRAIN = (226, 198, 162, 255)

BOARD = (226, 230, 238, 255)
BOARD_F = (170, 176, 192, 255)
CAP = (255, 255, 255, 255)
CAP_B = (222, 227, 238, 255)        # las teclas de los lados
CAP_SIDE = (186, 192, 208, 255)
LEG = (58, 56, 74, 255)
LIT = (96, 228, 242, 255)
LIT_SIDE = (44, 168, 192, 255)

PAD = (74, 142, 150, 255)
PAD_L = (104, 172, 178, 255)
PAD_D = (48, 104, 114, 255)
MOUSE = (250, 251, 255, 255)
MOUSE_D = (206, 212, 226, 255)

TAB = (62, 64, 84, 255)
TAB_L = (92, 96, 122, 255)
TAB_AREA = (30, 32, 46, 255)
PEN = (44, 152, 160, 255)
PEN_L = (150, 222, 224, 255)
PEN_TIP = (120, 240, 255, 255)

# ── la vista en diagonal ──────────────────────────────────────────────────
# u: a lo largo de la mesa; v: hacia nosotros. El borde de la mesa es v = 0.
EDGE_Y0, SLOPE = 144, 0.18          # el borde baja hacia la derecha
DEPTH = (-0.75, 1.0)                # «hacia nosotros» va un poco a la izquierda


def P(u, v):
    return (u + DEPTH[0] * v, EDGE_Y0 + SLOPE * u + DEPTH[1] * v)


def edge_y(x):
    return EDGE_Y0 + SLOPE * x


def rect(u0, v0, u1, v1):
    return [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)]


PAD_Q = rect(66, 14, 202, 76)

TAB_Q = rect(152, 9, 366, 80)
AREA_Q = rect(163, 17, 306, 73)                 # zona activa (donde dibuja)
BTN_Q = {1: rect(314, 15, 332, 29), 3: rect(337, 15, 355, 29)}      # clic izq. / der.
KEYBTN_Q = [rect(314, 33, 332, 47), rect(337, 33, 355, 47)]          # los pulsa al teclear
PAWT_REST = P(336, 38)                          # la otra mano, sobre esos botones
KB_Q = rect(218, 8, 424, 74)                   # el teclado (con su marco)
KEYS_Q = rect(223, 12, 419, 70)                 # la zona de las teclas
# para el gato, que mira desde atrás: arriba-izq. es abajo-der. nuestra
QUAD = [KEYS_Q[2], KEYS_Q[3], KEYS_Q[0], KEYS_Q[1]]
LAYOUT = "60"

ARM_W = 27                                      # brazos: ni palillos ni salchichas
HAND = P(138, 36)                               # la mano en reposo (mouse y pluma)
MOUSE_AT = (HAND[0] - 2, HAND[1] + 11)
PEN_REST = _c._lerp_quad(AREA_Q, 0.5, 0.5)
PEN_HAND = (PEN_REST[0] + 13, PEN_REST[1] - 16)
CX = 242                                        # el centro del gato
SHOULDER = (CX - 60, edge_y(CX - 60) - 16)
SHOULDER_T = (CX - 61, edge_y(CX - 61) - 13)    # el hombro de la pluma (modo tableta)
SHOULDER_K = (CX + 58, edge_y(CX + 58) - 16)    # el del teclado
PAW_REST = (CX + 102, edge_y(CX + 102) - 40)

FONT = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", 60)

LABELS = {**{c: ch for c, ch in zip(range(16, 26), "QWERTYUIOP")},
          **{c: ch for c, ch in zip(range(30, 39), "ASDFGHJKL")}, 39: "Ñ",
          **{c: ch for c, ch in zip(range(44, 51), "ZXCVBNM")}, 51: ",", 52: ".", 53: "-",
          **{c: ch for c, ch in zip(range(2, 12), "1234567890")}, 12: "'", 13: "¡",
          41: "º", 26: "`", 27: "+", 40: "´", 43: "Ç"}
WORDS = {14: "Back", 15: "Tab", 58: "Caps", 28: "Enter", 42: "Shift", 54: "Shift",
         29: "Ctrl", 97: "Ctrl", 56: "Alt", 100: "Alt", 57: "Space", 125: "Win", 127: "Fn",
         126: "Win"}


def key_polys():
    """{código: 4 esquinas} — cada tecla girada con el teclado."""
    rows = _c.LAYOUTS[LAYOUT]
    width = max(sum(w for _k, w in r) for r in rows)
    out = {}
    for ri, row in enumerate(rows):
        u = 0.0
        t0, t1 = ri / len(rows), (ri + 1) / len(rows)
        for code, w in row:
            if code is not None:
                s0, s1 = u / width, (u + w) / width
                out[code] = [_c._lerp_quad(QUAD, s, t) for s, t in
                             ((s0, t0), (s1, t0), (s1, t1), (s0, t1))]
            u += w
    return out


KEYS = key_polys()


# ─────────────────────────── utilidades ────────────────────────────────────
# ─────────────────────────── trazos ────────────────────────────────────────
def new():
    return Image.new("RGBA", (W * S, H * S), CLEAR)


def small(im):
    return im.reduce(S)


def poly(im, pts, col):
    ImageDraw.Draw(im).polygon([(x * S, y * S) for x, y in pts], fill=col)


def ell(im, cx, cy, rx, ry, col):
    ImageDraw.Draw(im).ellipse([(cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S], fill=col)


def line(im, pts, col, w, w1=None):
    """Un trazo de puntas redondas; de `w` a `w1` si se afina."""
    pts = dense(pts)
    for i, (x, y) in enumerate(pts):
        r = (w if w1 is None else w + (w1 - w) * i / (len(pts) - 1)) / 2
        ell(im, x, y, r, r, col)


def dense(pts, step=0.6):
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / step))
        out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n + 1)]
    return out


def curve(p0, c, p1, n=30):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1])
            for t in (k / n for k in range(n + 1))]


def smooth(pts, n=10):
    """Curva cerrada que pasa por los puntos."""
    out, m = [], len(pts)
    for i in range(m):
        p = [pts[(i + k) % m] for k in (-1, 0, 1, 2)]
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * (2 * p[1][j] + (p[2][j] - p[0][j]) * t
                                    + (2 * p[0][j] - 5 * p[1][j] + 4 * p[2][j] - p[3][j]) * t * t
                                    + (3 * p[1][j] - p[0][j] - 3 * p[2][j] + p[3][j]) * t ** 3) for j in (0, 1)))
    return out


def rounded(q, r):
    """Un polígono con las esquinas redondeadas."""
    out = []
    for i, p in enumerate(q):
        a, b = q[i - 1], q[(i + 1) % len(q)]
        def toward(t):
            ln = math.hypot(t[0] - p[0], t[1] - p[1]) or 1
            k = min(r / ln, 0.5)
            return (p[0] + (t[0] - p[0]) * k, p[1] + (t[1] - p[1]) * k)
        out += curve(toward(a), p, toward(b), 8)
    return out


def inked(im, shapes, o=LINE):
    """Varias formas con UN contorno común, como si fueran una sola."""
    for pts, _col in shapes:
        line(im, list(pts) + [pts[0]], OUT, 2 * o)
    for pts, col in shapes:
        poly(im, pts, col)


def clipped(im, shapes, paint):
    """Pinta con `paint(capa)` solo dentro de las formas."""
    m = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(m)
    for pts in shapes:
        d.polygon([(x * S, y * S) for x, y in pts], fill=255)
    lay = new()
    paint(lay)
    lay.putalpha(ImageChops.multiply(lay.getchannel("A"), m))
    im.alpha_composite(lay)


def shaded(im, pts, dx, dy, dark, light=None):
    """Sombra por abajo a la derecha y luz por arriba a la izquierda."""
    def edge(sx, sy, col):
        lay = new()
        poly(lay, pts, col)
        poly(lay, [(x + sx, y + sy) for x, y in pts], CLEAR)
        im.alpha_composite(lay)
    edge(-dx, -dy, dark)
    if light:
        edge(dx * 0.6, dy * 0.6, light)


def shrink(q, k):
    cx = sum(p[0] for p in q) / len(q)
    cy = sum(p[1] for p in q) / len(q)
    return [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in q]


def hsv(h, s=0.6, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return (int(r * 255), int(g * 255), int(b * 255), 255)


def cut(im, off, above=False):
    """Borra lo que queda detrás (o por encima) del borde de la mesa."""
    pts = ([(-9, -9), (W + 9, -9), (W + 9, edge_y(W + 9) + off), (-9, edge_y(-9) + off)] if above else
           [(-9, edge_y(-9) + off), (W + 9, edge_y(W + 9) + off), (W + 9, H + 9), (-9, H + 9)])
    poly(im, pts, CLEAR)
    return im


def ribbon(pts, w):
    """Una cinta de ancho `w` a lo largo de una curva, con los extremos rectos."""
    a, b = [], []
    for i, (x, y) in enumerate(pts):
        (x0, y0), (x1, y1) = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
        ln = math.hypot(x1 - x0, y1 - y0) or 1
        nx, ny = -(y1 - y0) / ln * w / 2, (x1 - x0) / ln * w / 2
        a.append((x + nx, y + ny))
        b.append((x - nx, y - ny))
    return a + b[::-1]


def arm(im, p0, c, p1, w=ARM_W):
    """Un brazo, igual que los que mueve la app (overlay/layers.py)."""
    pts = curve(p0, c, p1)
    poly(im, ribbon(pts, w + 2 * LINE), OUT)
    poly(im, ribbon(pts, w), FUR_D)
    (x0, y0), (x1, y1) = pts[0], pts[1]                 # la luz empieza antes: se funde con el cuerpo
    k = 4 / (math.hypot(x1 - x0, y1 - y0) or 1)
    lit = [(x0 - (x1 - x0) * k, y0 - (y1 - y0) * k)] + pts
    poly(im, ribbon([(x - w * 0.08, y - w * 0.09) for x, y in lit], w * 0.8), FUR)


# ─────────────────────────── el gato ───────────────────────────────────────
HEAD = [(0, -55), (30, -53), (56, -38), (72, -12), (78, 14), (72, 36), (52, 52), (26, 59), (0, 61)]
HEAD = HEAD + [(-x, y) for x, y in HEAD[-2:0:-1]]
FRAMES = 18


def head(i):
    """La cabeza, en su propio lienzo, con el centro en (CX, 104)."""
    im = new()
    cx, cy = CX, 104

    def at(pts):
        return [(cx + x, cy + y) for x, y in pts]
    skull = at(smooth(HEAD))
    twitch = {3: 5, 4: 2}.get(i, 0)
    ears = []
    for s in (-1, 1):
        t = twitch if s > 0 else 0
        tip = (s * (60 + t), -91 + t * 0.6)
        ears.append((at(curve((s * 73, -14), (s * 78, -58), tip) + curve(tip, (s * 38, -76), (s * 18, -50))),
                     at(curve((s * 64, -26), (s * 69, -58), (s * (58 + t), -78 + t * 0.6))
                        + curve((s * (58 + t), -78 + t * 0.6), (s * 42, -68), (s * 29, -48)))))
    inked(im, [(e, FUR) for e, _in in ears] + [(skull, FUR)])
    for e, inner in ears:
        poly(im, inner, EAR_IN)
        clipped(im, [e], lambda lay, inner=inner: line(lay, inner[:len(inner) // 2], FUR_D, 2.4))
    for s in (-1, 1):                                   # mechones de las orejas
        for k in range(3):
            x = s * (34 + k * 9)
            poly(im, at([(x - 5, -36 + k * 5), (x + 5, -36 + k * 5), (x + s * 5, -58 + k * 5)]), CREAM)
    poly(im, skull, FUR)
    shaded(im, skull, 5, 7, FUR_D, FUR_L)

    def marks(lay):
        line(lay, at([(3, -58), (3, -30)]), STRIPE, 9, 2.5)
        for s in (-1, 1):
            line(lay, at(curve((3 + s * 17, -57), (3 + s * 18, -44), (3 + s * 12, -34))), STRIPE, 7.5, 2)
            line(lay, at(curve((s * 82, -4), (s * 70, 0), (s * 60, -1))), STRIPE, 7, 2)
            line(lay, at(curve((s * 84, 13), (s * 70, 15), (s * 62, 13))), STRIPE, 6.5, 2)
    clipped(im, [skull], marks)
    # la cara mira un poco hacia el teclado
    fx, fy = cx + 3, cy + 3

    def f(pts):
        return [(fx + x, fy + y) for x, y in pts]
    for s in (-1, 1):
        lay = new()
        ell(lay, fx + s * 50, fy + 24, 11, 6.5, BLUSH)
        im.alpha_composite(lay)
    for x, y, rx, ry in ((-10, 27, 14, 11), (10, 27, 14, 11), (0, 32, 14, 9.5)):
        ell(im, fx + x, fy + y, rx, ry, CREAM)
    lid = {12: 1.0, 11: 0.5, 13: 0.45}.get(i, 0.0)      # parpadeo
    for s in (-1, 1):
        x, y = fx + s * 32, fy + 5
        if lid == 1.0:
            line(im, curve((x - 13, y + 3), (x, y + 12), (x + 13, y + 3)), OUT, 3.4)
            continue
        eye = new()
        ell(eye, x, y, 13.5, 16.5, OUT)
        ell(eye, x, y + 1, 11.6, 14.4, IRIS)
        ell(eye, x, y + 8, 8.6, 7, IRIS_L)
        ell(eye, x, y - 0.5, 7.6, 11.5, PUPIL)
        ell(eye, x - 4.2, y - 6, 4.6, 5.4, SHINE)
        ell(eye, x + 4.6, y + 6.5, 2.3, 2.3, SHINE)
        if lid:
            top = y - 16.5 + 33 * lid
            poly(eye, [(x - 20, y - 20), (x + 20, y - 20), (x + 20, top)] + curve((x + 20, top), (x, top - 5), (x - 20, top)), CLEAR)
            line(eye, curve((x - 13, top + 1), (x, top - 4), (x + 13, top + 1)), OUT, 3.2)
        im.alpha_composite(eye)
    poly(im, rounded(f([(-6.5, 16), (6.5, 16), (0, 23.5)]), 3), BEAN)
    line(im, f([(0, 22), (0, 27)]), OUT, 1.8)
    for s in (-1, 1):
        line(im, f(curve((0, 27), (s * 2, 33), (s * 7, 32)) + curve((s * 7, 32), (s * 11, 31), (s * 12, 27))), OUT, 2)
        for y0, y1 in ((25, 21), (31, 33)):
            line(im, f(curve((s * 57, y0), (s * 74, y0 - 1), (s * 92, y1))), OUT, 1.5, 0.7)
    return im


def tail(im, sway):
    pts = curve((CX - 66, 200), (CX - 128 - sway * 0.3, 196), (CX - 122 + sway * 0.5, 146)) + \
          curve((CX - 122 + sway * 0.5, 146), (CX - 118 + sway, 116), (CX - 142 + sway * 1.5, 104))
    w = 23
    line(im, pts, OUT, w + 2 * LINE, w - 4 + 2 * LINE)
    line(im, pts, FUR_D, w, w - 4)
    line(im, [(x - 1.8, y - 1.8) for x, y in pts], FUR, w * 0.74, (w - 4) * 0.74)
    d = dense(pts)
    n = len(d)
    for k in (0.52, 0.66, 0.8):
        x, y = d[int(n * k)]
        x2, y2 = d[int(n * k) + 6]
        ln = math.hypot(x2 - x, y2 - y)
        nx, ny = -(y2 - y) / ln, (x2 - x) / ln
        r = w / 2 - 2.6
        line(im, curve((x + nx * r, y + ny * r), (x + (x2 - x) * 1.2, y + (y2 - y) * 1.2), (x - nx * r * 0.7, y - ny * r * 0.7)), STRIPE, 6.5, 3)


def cat(i=0):
    ph = 2 * math.pi * i / FRAMES
    up = 1.3 * math.sin(ph)                             # respira
    im = new()
    tail(im, 6 * math.sin(ph - 0.6))
    body = smooth([(CX - 44, 138 - up), (CX + 44, 138 - up), (CX + 70, 152 - up), (CX + 82, 184), (CX + 87, 226),
                   (CX, 240), (CX - 87, 226), (CX - 82, 184), (CX - 70, 152 - up)])
    inked(im, [(body, FUR)])
    shaded(im, body, 5, 0, FUR_D)

    def chest(lay):
        poly(lay, smooth([(CX - 34, 150), (CX + 40, 150), (CX + 36, 188), (CX + 4, 214), (CX - 30, 188)]), CREAM)
        ell(lay, CX + 2, 150 - up, 62, 24, FUR_D)       # la sombra de la barbilla
    clipped(im, [body], chest)
    neck = curve((CX - 54, 148 - up), (CX + 2, 197 - up), (CX + 58, 148 - up))
    line(im, neck, OUT, 9 + 2 * LINE)
    line(im, neck, COLLAR_D, 9)
    line(im, [(x, y - 1.4) for x, y in neck], COLLAR, 5.6)
    h = head(i).rotate(-3.0 - 1.1 * math.sin(ph + 0.7), Image.BICUBIC, center=(CX * S, 160 * S), translate=(0, round((-1.6 * math.sin(ph) + 0.5) * S)))
    im.alpha_composite(h)
    bx, by = CX + 3, 180 - up                           # el cascabel
    ell(im, bx, by, 9.5 + LINE, 9.5 + LINE, OUT)
    ell(im, bx, by, 9.5, 9.5, GOLD_D)
    ell(im, bx - 0.8, by - 1, 8, 8, GOLD)
    ell(im, bx - 3.4, by - 4, 2.4, 2, SHINE)
    line(im, [(bx - 7.6, by + 1.2), (bx + 7.6, by + 1.2)], OUT, 1.6)
    line(im, [(bx, by + 3), (bx, by + 7.5)], OUT, 2.2)
    return cut(im, 2)


# ─────────────────────────── mesa y teclado ────────────────────────────────
def table():
    im = new()
    m = LINE + 0.6
    q = [(m, edge_y(m)), (W - m, edge_y(W - m)), (W - m, H - m), (m, H - m)]
    top = rounded(q, 12)
    inked(im, [(top, TABLE)])

    def wood(lay):
        for u, v in ((-20, 34), (120, 58), (40, 96), (230, 120), (330, 100), (-60, 128)):
            line(lay, curve(P(u, v), P(u + 70, v + 5), P(u + 170, v - 1)), GRAIN, 1.6, 0.6)
        line(lay, [P(-20, 2.6), P(W + 20, 2.6)], TABLE_L, 3.2)
        poly(lay, [(0, H - 15), (W, H - 15), (W, H), (0, H)], TABLE_D)
        line(lay, [(0, H - 15), (W, H - 15)], GRAIN, 1.6)
    clipped(im, [top], wood)
    return im


def shadow(im, q, dx=3, dy=5):
    lay = new()
    poly(lay, [(x + dx, y + dy) for x, y in q], (120, 74, 50, 70))
    im.alpha_composite(lay)


def slab(im, q, thick, col, light, dark, r=7):
    """Un objeto plano con grosor, apoyado en la mesa."""
    shadow(im, rounded([(x, y + thick) for x, y in q], r))
    top = rounded(q, r)
    inked(im, [(rounded([(x, y + thick) for x, y in q], r), dark), (top, col)])
    poly(im, top, col)
    lay = new()
    poly(lay, top, light)
    poly(lay, [(x + 0.4, y + 2.2) for x, y in top], CLEAR)
    im.alpha_composite(lay)


def word(im, txt, q, col, fill=0.62):
    """Un texto tumbado sobre el cuadrilátero, de cara al gato."""
    l, t, r, b = FONT.getbbox(txt)
    cap_h = FONT.getbbox("H")[3] - FONT.getbbox("H")[1]
    src = Image.new("RGBA", (r - l + 8, 84), col[:3] + (0,))
    ImageDraw.Draw(src).text((4 - l, 42 - cap_h / 2 - FONT.getbbox("H")[1]), txt, font=FONT, fill=col)
    ux, uy = q[1][0] - q[0][0], q[1][1] - q[0][1]
    vx, vy = q[3][0] - q[0][0], q[3][1] - q[0][1]
    k = min(math.hypot(vx, vy) * fill / cap_h, math.hypot(ux, uy) * 0.8 / src.width)   # px por punto de letra
    ku, kv = k / math.hypot(ux, uy), k / math.hypot(vx, vy)
    ax, ay, bx, by = ux * ku * S, uy * ku * S, vx * kv * S, vy * kv * S
    cx, cy = sum(p[0] for p in q) / 4 * S, sum(p[1] for p in q) / 4 * S
    det = ax * by - ay * bx
    x0, y0 = int(cx - 60 * S), int(cy - 30 * S)
    A, B, D, E = by / det, -bx / det, -ay / det, ax / det
    box = (120 * S, 60 * S)
    lay = src.transform(box, Image.AFFINE, (A, B, A * (x0 - cx) + B * (y0 - cy) + src.width / 2,
                                            D, E, D * (x0 - cx) + E * (y0 - cy) + src.height / 2), Image.BICUBIC)
    full = new()
    full.paste(lay, (x0, y0))
    im.alpha_composite(full)


def cap(im, code, lit=False):
    q = shrink(KEYS[code], 0.88)
    face = [(x, y - 1.7) for x, y in shrink(q, 0.9)]
    poly(im, rounded(q, 2.6), LIT_SIDE if lit else CAP_SIDE)
    poly(im, rounded(face, 2.4), LIT if lit else CAP if code in LABELS or code == 57 else CAP_B)
    if code in LABELS:
        word(im, LABELS[code], face, LEG)
    elif code in WORDS and math.hypot(q[1][0] - q[0][0], q[1][1] - q[0][1]) >= 17:
        word(im, WORDS[code], face, LEG, 0.46)


def keyboard_layer():
    im = new()
    slab(im, KB_Q, 5, BOARD, SHINE, BOARD_F, 8)
    for code in KEYS:
        cap(im, code)
    return im


# ─────────────────────────── alfombrilla, mouse, tableta, pluma ────────────
def mousepad():
    im = new()
    slab(im, PAD_Q, 3, PAD, PAD_L, PAD_D, 9)
    # una huella, para que no sea un rectángulo vacío
    lay = new()
    for u, v, r in ((84, 60, 6), (76, 51, 2.6), (83, 48, 2.8), (91, 49, 2.8), (96, 55, 2.6)):
        ell(lay, *P(u, v), r * 1.25, r * 0.85, PAD_L)
    im.alpha_composite(lay)
    return im


def tablet():
    im = new()
    slab(im, TAB_Q, 5, TAB, TAB_L, (36, 38, 52, 255), 9)
    poly(im, rounded(AREA_Q, 5), TAB_AREA)
    n = 480
    for k in range(n):                                  # borde arcoíris
        u = k / n
        side, f = int(u * 4), u * 4 - int(u * 4)
        p = [_c._lerp_quad(AREA_Q, f, 0), _c._lerp_quad(AREA_Q, 1, f),
             _c._lerp_quad(AREA_Q, 1 - f, 1), _c._lerp_quad(AREA_Q, 0, 1 - f)][min(side, 3)]
        ell(im, p[0], p[1], 0.9, 0.9, hsv(0.5 + u, 0.55, 1.0))
    for bq in list(BTN_Q.values()) + KEYBTN_Q:
        poly(im, rounded(bq, 3), TAB_L)
        poly(im, rounded(shrink(bq, 0.86), 3), TAB_AREA)
    ell(im, *P(158, 76), 1.4, 1.4, LIT)
    return im


def btn_box(b):
    q = BTN_Q[b] if isinstance(b, int) else b
    xs = [p[0] for p in q]
    ys = [p[1] for p in q]
    return [min(xs) + 2, min(ys) + 2, max(xs) - 2, max(ys) - 2]


def mitten(im, x, y, rx=16.5, ry=13.8):
    """Una pata vista desde arriba: calcetín crema con sus dedos."""
    pts = smooth([(x - rx, y - 2), (x - rx * 0.55, y - ry), (x + rx * 0.55, y - ry), (x + rx, y - 2),
                  (x + rx * 0.82, y + ry * 0.72), (x + rx * 0.3, y + ry), (x - rx * 0.3, y + ry), (x - rx * 0.82, y + ry * 0.72)])
    inked(im, [(pts, CREAM)])
    shaded(im, pts, 2.2, 3, CREAM_D)
    for k in (-0.34, 0.34):
        line(im, [(x + rx * k, y + ry * 0.42), (x + rx * k * 1.04, y + ry * 0.94)], OUT, 1.7, 1.3)


def sparks(im, x, y, r):
    for a in (-160, -20, 200, -40, -140):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        line(im, [(x + ca * r, y + sa * r * 0.8), (x + ca * (r + 5), y + sa * (r + 5) * 0.8)], LIT, 2.2, 1.2)


def mouse_frame(btn=0):
    mx, my = MOUSE_AT
    im = new()
    lay = new()
    ell(lay, mx + 2, my + 6, 14, 17, (20, 50, 60, 80))
    im.alpha_composite(lay)
    shell = smooth([(mx, my - 16), (mx + 11, my - 11), (mx + 13.5, my + 2), (mx + 9.5, my + 14), (mx, my + 17.5),
                    (mx - 9.5, my + 14), (mx - 13.5, my + 2), (mx - 11, my - 11)])
    inked(im, [(shell, MOUSE)])
    shaded(im, shell, 2.6, 2.6, MOUSE_D)
    if btn:
        s = -1 if btn == 1 else 1
        clipped(im, [shell], lambda la: poly(la, [(mx, my + 2), (mx + s * 20, my + 2), (mx + s * 20, my + 30), (mx, my + 30)], LIT))
    line(im, [(mx, my + 3), (mx, my + 17)], OUT, 1.5)
    ell(im, mx, my + 9, 2, 3.4, COLLAR)
    hx, hy = HAND[0], HAND[1] - 1 + (1.4 if btn else 0)
    mitten(im, hx, hy)
    if btn:
        sparks(im, hx, hy - 1, 21)
    return im


def pen_frame(down):
    tx, ty = PEN_REST
    ty += 1 if down else 0
    im = new()
    top = (tx + 34, ty - 57)
    if down:
        lay = new()
        ell(lay, tx, ty, 6, 5, PEN_TIP[:3] + (120,))
        im.alpha_composite(lay)
    line(im, [(tx, ty), (tx + 4, ty - 6.7)], OUT, 1.6, 7)
    line(im, [(tx + 4, ty - 6.7), top], OUT, 8.4)
    line(im, [(tx + 4, ty - 6.7), top], PEN, 5)
    line(im, [(tx + 4.6, ty - 9.5), (top[0] - 1, top[1])], PEN_L, 1.4)
    ell(im, tx, ty, 1.5, 1.5, PEN_TIP if down else PEN_L)
    mitten(im, tx + 13, ty - 16)
    line(im, [(tx + 21.5, ty - 36), top], OUT, 8.4)        # la pluma asoma por detrás de la pata
    line(im, [(tx + 20.5, ty - 34.4), top], PEN, 5)
    line(im, [(tx + 20.4, ty - 35), (top[0] - 1, top[1])], PEN_L, 1.4)
    return im


# ─────────────────────────── el mando de juego ─────────────────────────────
PAD_BODY = (92, 84, 128, 255)
PAD_BODY_L = (126, 118, 166, 255)
PAD_SIDE = (60, 54, 90, 255)
PAD_WELL = (54, 48, 80, 255)
PAD_BTN = (222, 220, 238, 255)
STICK = (74, 70, 98, 255)
STICK_L = (140, 134, 176, 255)
ABXY = {"a": (122, 212, 126, 255), "b": (244, 112, 112, 255), "x": (110, 172, 250, 255), "y": (252, 210, 92, 255)}
PAD_HALF = [(0, -25), (22, -26), (40, -30), (55, -25), (64, -7), (71, 18), (70, 37), (60, 45), (49, 38), (38, 24), (23, 17), (0, 16)]
STICKS = ((-36, -9), (17, 6))                   # izquierda y derecha, como en un mando de Xbox
DPAD, FACE = (-17, 6), (36, -9)
PAD_HAND = (56, 21)
PAD_DROP = {"t": 5.5, "b": 2.5}                 # cuánto más abajo asoman los gatillos y los de arriba
PAD_RANGE = (5.0, 3.6)
PAD_AT, PAD_TURN = (271, 46), math.radians(14)  # girado hacia el gato, no paralelo a la mesa


def G(x, y):
    """Un punto del mando como lo ve el gato (x hacia su derecha, y hacia él) → la mesa."""
    c, n = math.cos(PAD_TURN), math.sin(PAD_TURN)
    return P(PAD_AT[0] - x * c - y * n, PAD_AT[1] + x * n - y * c)


def disc(x, y, r, n=28):
    return [G(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def pad_parts():
    """{botón: su contorno en la mesa}."""
    fx, fy = FACE
    dx, dy = DPAD
    w, a, b = 2.9, 3.0, 9.6                     # la cruceta: medio ancho, y desde dónde hasta dónde

    def box(x0, y0, x1, y1):
        return [G(x0, y0), G(x1, y0), G(x1, y1), G(x0, y1)]
    out = {"a": disc(fx, fy + 8.6, 4.5), "b": disc(fx + 8.6, fy, 4.5), "x": disc(fx - 8.6, fy, 4.5),
           "y": disc(fx, fy - 8.6, 4.5),
           "up": box(dx - w, dy - b, dx + w, dy - a), "down": box(dx - w, dy + a, dx + w, dy + b),
           "left": box(dx - b, dy - w, dx - a, dy + w), "right": box(dx + a, dy - w, dx + b, dy + w),
           "select": rounded(box(-11.5, -8.2, -5.5, -5), 1.4), "start": rounded(box(5.5, -8.2, 11.5, -5), 1.4),
           "guide": disc(0, -16.5, 5), "ls": disc(*STICKS[0], 7.6), "rs": disc(*STICKS[1], 7.6)}
    for s, l in ((-1, "l"), (1, "r")):          # los de arriba: es el borde que mira hacia nosotros
        out[l + "b"] = rounded(box(s * 24, -33.5, s * 57, -26), 3)
        out[l + "t"] = rounded(box(s * 31, -38, s * 52, -31), 3)
    return out


def gamepad():
    im = new()
    T = 6
    top = smooth([G(x, y) for x, y in PAD_HALF] + [G(-x, y) for x, y in PAD_HALF[-2:0:-1]])
    low = [(x, y + T) for x, y in top]
    parts = pad_parts()
    shadow(im, low, 3, 5)
    for b in ("lt", "rt", "lb", "rb"):
        q = [(x, y + PAD_DROP[b[1]]) for x, y in parts[b]]
        inked(im, [([(x, y + 2) for x, y in q], PAD_SIDE), (q, STICK if b[1] == "t" else PAD_BODY_L)])
    inked(im, [(low, PAD_SIDE), (top, PAD_BODY)])
    poly(im, top, PAD_BODY)
    shaded(im, top, 2.4, 3.2, PAD_SIDE, PAD_BODY_L)
    for x, y in STICKS:
        poly(im, disc(x, y, 12), PAD_WELL)
    poly(im, disc(*DPAD, 12), PAD_WELL)
    poly(im, disc(*FACE, 15), PAD_WELL)
    cross = {b: parts[b] for b in ("up", "down", "left", "right")}
    dx, dy = DPAD
    for q in list(cross.values()) + [[G(dx - 3, dy - 3), G(dx + 3, dy - 3), G(dx + 3, dy + 3), G(dx - 3, dy + 3)]]:
        line(im, list(q) + [q[0]], OUT, 1.6)
    for q in list(cross.values()) + [[G(dx - 3.4, dy - 3.4), G(dx + 3.4, dy - 3.4), G(dx + 3.4, dy + 3.4), G(dx - 3.4, dy + 3.4)]]:
        poly(im, q, PAD_BTN)
    for b, col in ABXY.items():
        q = parts[b]
        line(im, q + [q[0]], OUT, 1.6)
        poly(im, q, col)
        cx, cy = sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q)
        ell(im, cx - 1.2, cy - 1.3, 1.5, 1.1, SHINE[:3] + (190,))
    for b in ("select", "start"):
        poly(im, parts[b], PAD_BTN)
    gx, gy = G(0, -16.5)                        # el botón central: una huella
    ell(im, gx, gy + 1.5, 2.9, 2.2, PAD_BTN)
    for ox, oy in ((-3.6, -0.6), (-1.3, -2.6), (1.3, -2.6), (3.6, -0.6)):
        ell(im, gx + ox, gy + oy, 1.15, 1.25, PAD_BTN)
    return im


def pad_stick(i):
    im = new()
    x, y = G(*STICKS[i])
    lay = new()
    ell(lay, x + 1.5, y + 2, 10.4, 9, (20, 16, 40, 110))
    im.alpha_composite(lay)
    ell(im, x, y - 1.5, 9.6 + 1.2, 8.4 + 1.2, OUT)
    ell(im, x, y - 1.5, 9.6, 8.4, STICK)
    ell(im, x - 0.6, y - 2.4, 8, 6.7, STICK_L)
    ell(im, x, y - 1.6, 5.6, 4.6, STICK)
    return im


def pad_hand(left, down):
    """La pata que sujeta un lado del mando; la izquierda del gato queda a nuestra derecha."""
    s = -1 if left else 1
    x, y = G(s * PAD_HAND[0], PAD_HAND[1])
    y += 2.2 if down else 0
    sx = CX + (60 if left else -58)
    im = new()
    arm(im, (sx, edge_y(sx) - 15), ((sx + x) / 2 + (8 if left else -8), (edge_y(sx) + y) / 2 - 10), (x, y - 4))
    mitten(im, x, y, 15.6, 13)
    if down:
        sparks(im, x, y, 20)
    return im


# ─────────────────────────── la pata del teclado ──────────────────────────
def rest_paw():
    """Levantada, enseñando las almohadillas."""
    x, y = PAW_REST
    im = new()
    pts = curve((x - 6, edge_y(x) + 10), (x + 6, y + 26), (x, y + 6))
    line(im, pts, OUT, ARM_W - 1 + 2 * LINE)
    line(im, pts, FUR_D, ARM_W - 1)
    line(im, [(a - 2, b) for a, b in pts], FUR, (ARM_W - 1) * 0.74)
    pad = smooth([(x - 17, y + 2), (x - 14, y - 12), (x - 5, y - 18), (x + 5, y - 18), (x + 14, y - 12), (x + 17, y + 2), (x + 11, y + 14), (x, y + 17), (x - 11, y + 14)])
    inked(im, [(pad, CREAM)])
    shaded(im, pad, 2.4, 2.6, CREAM_D)
    poly(im, smooth([(x, y - 1.5), (x + 7, y + 3.5), (x + 6, y + 9), (x, y + 8), (x - 6, y + 9), (x - 7, y + 3.5)]), BEAN)
    for dx, dy in ((-10.5, -4), (-3.8, -9.5), (3.8, -9.5), (10.5, -4)):
        ell(im, x + dx, y + dy, 2.9, 3.4, BEAN)
    return cut(im, 0.5)


def key_frame(code):
    im = new()
    cap(im, code, lit=True)
    q = KEYS[code]
    tx, ty = (_c._lerp_quad(QUAD, 0.42, 0.9) if code == 57 else
              (sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4))
    hx, hy = tx + 3, ty - 11                             # la pata, detrás de la tecla: se ve cuál es
    sx = min(CX + 68.0, max(CX + 36.0, SHOULDER_K[0] + (tx - 300) * 0.1))
    sy = edge_y(sx) - 16
    side = 1 if hx > sx else -1
    a = new()
    arm(a, (sx, sy), ((sx + hx) / 2 + side * 9, (sy + hy) / 2 - 9), (hx, hy - 3))
    mitten(a, hx, hy, 15.4, 12.8)
    sparks(a, hx, hy, 20)
    im.alpha_composite(a)
    return im


def paw_tablet(down=False):
    """La otra mano, apoyada en los botones de la tableta (pulsa al teclear)."""
    x, y = PAWT_REST
    y += 1.6 if down else 0
    im = new()
    sx = CX + 62
    arm(im, (sx, edge_y(sx) - 15), ((sx + x) / 2 + 12, (edge_y(sx) + y) / 2 - 14), (x, y - 5))
    mitten(im, x, y - 2)
    if down:
        sparks(im, x, y - 2, 21)
    return im


def scene(i):
    """El gato y la mesa; el teclado va en su capa (se esconde con la tableta)."""
    im = cat(i)
    im.alpha_composite(table())
    return im


def frames():
    out = {
        "default": [scene(i) for i in range(FRAMES)],
        "keyboard": [keyboard_layer()],
        "paw": [rest_paw()],
        "paw_tablet": [paw_tablet(False), paw_tablet(True)],
        "mouse": [mouse_frame(0), mouse_frame(1), mouse_frame(3)],
        "mousepad": [mousepad()],
        "pen": [pen_frame(False), pen_frame(True)],
        "tablet": [tablet()],
        "gamepad": [gamepad()],
        "stick": [pad_stick(0), pad_stick(1)],
        "pad_left": [pad_hand(True, False), pad_hand(True, True)],
        "pad_right": [pad_hand(False, False), pad_hand(False, True)],
    }
    return {k: [small(im) for im in v] for k, v in out.items()}


def key_frames():
    return {_c.KEY_NAMES[c]: small(key_frame(c)) for c in KEYS if c in _c.KEY_NAMES}


def lit_frame(code):
    """Solo la tecla encendida (keylit/): varias a la vez al teclear rápido."""
    im = new()
    cap(im, code, lit=True)
    return small(im)


def lit_frames():
    return {_c.KEY_NAMES[c]: lit_frame(c) for c in KEYS if c in _c.KEY_NAMES}


def rig():
    def Pt(p):
        return [round(p[0], 2), round(p[1], 2)]

    def limb(shoulder, wrist):
        return {"shoulder": Pt(shoulder), "wrist": Pt(wrist), "width": ARM_W, "bend": 9, "smooth": True,
                "line_width": LINE, "color": list(FUR[:3]), "shade": list(FUR_D[:3])}
    return {
        "tablet": [Pt(p) for p in AREA_Q],
        "pen_tip": Pt(PEN_REST),
        "buttons": {str(b): [round(v, 2) for v in btn_box(b)] for b in BTN_Q},
        "key_buttons": [[round(v, 2) for v in btn_box(q)] for q in KEYBTN_Q],
        "tablet_arm": limb(SHOULDER_T, (PEN_HAND[0] + 2, PEN_HAND[1] - 4)),
        "mouse_arm": limb(SHOULDER, (HAND[0] + 2, HAND[1] - 4)),
        "mouse_range": [30, 14],
        "pad_range": list(PAD_RANGE),
        "pad_buttons": {b: pad_box(b, q) for b, q in pad_parts().items()},
    }


def pad_box(b, q):
    """La caja de un botón del mando, para encenderlo (los de arriba asoman por delante)."""
    dy = PAD_DROP[b[1]] if b in ("lt", "rt", "lb", "rb") else 0
    xs, ys = [p[0] for p in q], [p[1] + dy for p in q]
    return [round(v, 2) for v in (min(xs), min(ys), max(xs), max(ys))]


def pack(path):
    P_ = frames()
    meta = {"format": "animalinux-pack", "version": 1, "name": "Gato tecleador",
            "author": "AnimaLinux", "fps": 6, "poses": list(P_), "type": "counter",
            "counter": "both", "show_key": False, "device": "mouse", "rig": rig()}

    def png(im):
        b = io.BytesIO()
        im.save(b, "PNG", optimize=True)
        return b.getvalue()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mascot.json", json.dumps(meta, indent=2, ensure_ascii=False))
        for name, ims in P_.items():
            for i, im in enumerate(ims):
                z.writestr(f"poses/{name}/frame_{i:04d}.png", png(im))
        for name, im in key_frames().items():
            z.writestr(f"keys/{name}.png", png(im))
        for name, im in lit_frames().items():
            z.writestr(f"keylit/{name}.png", png(im))


# ─────────────────────────── revisión ──────────────────────────────────────
_F = None


def preview(code=None, dev="mouse", pos=(0.0, 0.0), btn=0, trail=(), k=2):
    global _F
    if _F is None:
        _F = frames()
    F = _F
    im = F["default"][0].copy()
    if dev == "mouse":
        im.alpha_composite(F["mousepad"][0])
        im.alpha_composite(F["keyboard"][0])
        ox, oy = pos[0] * 30, pos[1] * 14
        layer = F["mouse"][{0: 0, 1: 1, 3: 2}[btn]]
        sh, wr = SHOULDER, (HAND[0] + 2, HAND[1] - 4)
    else:
        im.alpha_composite(F["tablet"][0])
        px, py = _c._lerp_quad(AREA_Q, (pos[0] + 1) / 2, (pos[1] + 1) / 2)
        ox, oy = px - PEN_REST[0], py - PEN_REST[1]
        if trail:
            pts = [_c._lerp_quad(AREA_Q, (a + 1) / 2, (b + 1) / 2) for a, b in trail] + [(px, py)]
            ImageDraw.Draw(im).line(pts, fill=(150, 248, 255, 255), width=1)
        if btn:
            ImageDraw.Draw(im).rectangle(btn_box(btn), fill=(110, 236, 250, 220))
        layer = F["pen"][1 if btn else 0]
        sh, wr = SHOULDER_T, (PEN_HAND[0] + 2, PEN_HAND[1] - 4)
        if code is not None:
            ImageDraw.Draw(im).rectangle(btn_box(KEYBTN_Q[code % 2]), fill=(110, 236, 250, 220))
    wx, wy = wr[0] + ox, wr[1] + oy
    vx, vy = wx - sh[0], wy - sh[1]
    ln = math.hypot(vx, vy)
    a = new()
    arm(a, sh, ((sh[0] + wx) / 2 - vy / ln * 9, (sh[1] + wy) / 2 + vx / ln * 9), (wx, wy))
    im.alpha_composite(small(a))
    lay = Image.new("RGBA", (W, H))
    lay.paste(layer, (round(ox), round(oy)))
    im.alpha_composite(lay)
    if dev == "mouse":
        im.alpha_composite(F["paw"][0] if code is None else small(key_frame(code)))
    else:
        im.alpha_composite(F["paw_tablet"][1 if code is not None else 0])
    return im.resize((W * k, H * k), Image.LANCZOS)


def preview_pad(down=(), sticks=((0, 0), (0, 0)), k=2):
    """Como lo dibuja la app (overlay/counter.py, _pad_layers)."""
    global _F
    _F = _F or frames()
    im = _F["default"][0].copy()

    def put(layer, dx=0.0, dy=0.0):
        lay = Image.new("RGBA", (W, H))
        lay.paste(layer, (round(dx), round(dy)))
        im.alpha_composite(lay)
    put(_F["gamepad"][0])
    boxes = rig()["pad_buttons"]
    for b in down:
        lay = Image.new("RGBA", (W, H))
        x0, y0, x1, y1 = boxes[b]
        ImageDraw.Draw(lay).rounded_rectangle([x0, y0, x1, y1], min(x1 - x0, y1 - y0) / 2, (115, 242, 255, 200))
        im.alpha_composite(lay)
    for i, (x, y) in enumerate(sticks):
        put(_F["stick"][i], x * PAD_RANGE[0], y * PAD_RANGE[1])
    for i, name in enumerate(("pad_left", "pad_right")):
        on = any((b in ("lb", "lt", "ls", "select", "up", "down", "left", "right")) == (i == 0) for b in down)
        put(_F[name][1 if on else 0], sticks[i][0] * PAD_RANGE[0] * 0.45, sticks[i][1] * PAD_RANGE[1] * 0.45)
    return im.resize((W * k, H * k), Image.LANCZOS)


def sheet(path, k=2):
    tr = [(-0.7 + 1.4 * t, 0.5 * math.sin(t * 9)) for t in (i / 40 for i in range(40))]
    shots = [preview(), preview(16, pos=(0.6, -0.5), btn=1),
             preview(36, dev="tablet", pos=(0.7, 0.4), trail=tr),
             preview(57, dev="tablet", pos=(-0.6, -0.6), btn=3),
             preview(2, btn=3, pos=(-0.8, 0.8)), preview(28, dev="tablet"),
             preview_pad(), preview_pad(("a", "up", "rt"), ((-0.8, 0.5), (0.7, -0.6)))]
    out = Image.new("RGBA", (W * k * 2 + 8, (H * k + 8) * 4), (52, 62, 92, 255))
    for i, s in enumerate(shots):
        out.alpha_composite(s, ((i % 2) * (W * k + 8), (i // 2) * (H * k + 8)))
    out.save(path)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--sheet":
        sheet(Path(sys.argv[2]) / "keycat_sheet.png")
    elif len(sys.argv) > 2 and sys.argv[1] == "--pack":
        pack(sys.argv[2])
