"""
Mascota «Contador con teclado» de ejemplo: «Gato tecleador» (el ejemplo
completo: teclado + mouse + tableta de dibujo).

Con la misma vista que los modelos de BongoCat (ayangweb/BongoCat): la mesa
se ve en diagonal (su borde baja hacia la derecha), el gato asoma detrás, y
el teclado y la alfombrilla están girados con la mesa; el teclado, de cara al
gato (las letras las lee él). Una pata teclea (un dibujo por tecla, la tecla
en celeste); la otra está siempre en lo suyo. En el panel se elige:

  · «Teclado y mouse»: la pata sobre el mouse, en su alfombrilla.
  · «Teclado y tableta de dibujo»: la pata con una pluma; lo que mueves con
    el mouse lo dibuja en la tableta, y al hacer clic se enciende su botón.

    default   gato + mesa + teclado (8 cuadros: respira, parpadea, oreja)
    paw       capa: la pata del teclado en reposo, levantada
    keys/     un dibujo por tecla (KeyQ.png, Num1.png, Space.png…)
    mouse     capa: pata sobre el mouse (normal / clic izq. / clic der.)
    mousepad  capa: la alfombrilla
    pen       capa: pata con la pluma (normal / apretando)
    tablet    capa: la tableta con su borde que brilla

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

W, H = 440, 262
UP = 1

OUT = (34, 28, 38, 255)
FUR = (250, 164, 76, 255)
FUR_L = (255, 202, 130, 255)
FUR_D = (226, 128, 52, 255)
STRIPE = (210, 108, 42, 255)
CREAM = (255, 240, 218, 255)
CREAM_D = (238, 212, 182, 255)
BEAN = (244, 132, 150, 255)
EAR_IN = (250, 170, 178, 255)
EYE = (36, 28, 40, 255)
SHINE = (255, 255, 255, 255)
BLUSH = (250, 150, 150, 255)
CLEAR = (0, 0, 0, 0)

TABLE = (252, 249, 243, 255)
TABLE_S = (238, 232, 222, 255)

BOARD = (208, 212, 222, 255)
BOARD_F = (164, 168, 182, 255)
CAP = (255, 255, 255, 255)
CAP_SIDE = (196, 200, 212, 255)
LEG = (30, 30, 36, 255)
LIT = (96, 228, 242, 255)
LIT_SIDE = (54, 178, 200, 255)

PAD = (178, 182, 190, 255)
PAD_L = (210, 214, 220, 255)
PAD_D = (150, 154, 162, 255)
MOUSE = (255, 255, 255, 255)
MOUSE_D = (206, 210, 220, 255)

TAB = (46, 48, 64, 255)
TAB_L = (70, 74, 96, 255)
TAB_AREA = (28, 30, 42, 255)
PEN = (50, 52, 68, 255)
PEN_L = (120, 126, 156, 255)
PEN_TIP = (120, 240, 255, 255)

# ── la vista en diagonal (como BongoCat) ──────────────────────────────────
# u: a lo largo de la mesa; v: hacia nosotros. El borde de la mesa es v = 0.
EDGE_Y0, SLOPE = 104, 0.18          # el borde baja hacia la derecha
DEPTH = (-0.75, 1.0)                # «hacia nosotros» va un poco a la izquierda


def P(u, v):
    return (u + DEPTH[0] * v, EDGE_Y0 + SLOPE * u + DEPTH[1] * v)


def edge_y(x):
    return EDGE_Y0 + SLOPE * x


def rect(u0, v0, u1, v1):
    return [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)]


PAD_Q = rect(66, 10, 206, 70)
# tableta de dibujo (modo «Tableta de dibujo», sin teclado): grande, al centro
TAB_Q = rect(128, 5, 384, 84)
AREA_Q = rect(140, 13, 318, 77)                 # zona activa (donde dibuja)
BTN_Q = {1: rect(330, 12, 350, 28), 3: rect(354, 12, 374, 28)}      # clic izq. / der.
KEYBTN_Q = [rect(330, 32, 350, 48), rect(354, 32, 374, 48)]          # los pulsa al teclear
PAWT_REST = P(352, 40)                          # la otra mano, sobre esos botones
KB_Q = rect(232, 7, 442, 79)                    # el teclado (con su marco)
KEYS_Q = rect(237, 11, 437, 75)                 # la zona de las teclas
# las 4 esquinas EN SU ORDEN (arriba-izq. del teclado = Esc visto por el gato)
QUAD = [KEYS_Q[2], KEYS_Q[3], KEYS_Q[0], KEYS_Q[1]]
LAYOUT = "60"
ROT = math.degrees(math.atan2(-(QUAD[1][1] - QUAD[0][1]), QUAD[1][0] - QUAD[0][0]))

HAND = P(138, 34)                               # la mano en reposo (mouse y pluma)
MOUSE_AT = (HAND[0] - 1, HAND[1] + 9)
PEN_REST = _c._lerp_quad(AREA_Q, 0.5, 0.5)
PEN_HAND = (PEN_REST[0] + 13, PEN_REST[1] - 15)
SHOULDER = (146, 124)
SHOULDER_T = (166, 126)                         # el hombro de la pluma (modo tableta)
PAW_REST = (322, 120)

FONT = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", 9)
SMALL = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSansCondensed-Bold.ttf", 7)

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
def new():
    return Image.new("RGBA", (W, H), CLEAR)


def outline(im, col=OUT):
    a = im.getchannel("A").point(lambda v: 255 if v > 0 else 0)
    grow = a
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        sh = Image.new("L", (W, H), 0)
        sh.paste(a, (dx, dy))                    # sin dar la vuelta por los bordes
        grow = ImageChops.lighter(grow, sh)
    ring = ImageChops.subtract(grow, a)
    out = new()
    out.paste(Image.new("RGBA", (W, H), col), (0, 0), ring)
    out.alpha_composite(im)
    return out


def poly(d, pts, col, outline_col=None):
    d.polygon([(round(x), round(y)) for x, y in pts], fill=col, outline=outline_col)


def ell(d, cx, cy, rx, ry, col):
    d.ellipse([round(cx - rx), round(cy - ry), round(cx + rx) - 1, round(cy + ry) - 1], fill=col)


def hsv(h, s=0.6, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return (int(r * 255), int(g * 255), int(b * 255), 255)


def shrink(q, k):
    cx = sum(p[0] for p in q) / 4
    cy = sum(p[1] for p in q) / 4
    return [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in q]


def inset(q, d):
    """El cuadrilátero, d píxeles hacia dentro (aprox.)."""
    out = []
    n = len(q)
    cx = sum(p[0] for p in q) / n
    cy = sum(p[1] for p in q) / n
    for x, y in q:
        vx, vy = cx - x, cy - y
        ln = math.hypot(vx, vy) or 1
        out.append((x + vx / ln * d * 1.4, y + vy / ln * d * 1.4))
    return out


def text_img(txt, font, col, angle):
    """Texto sin suavizar, girado de cara al gato."""
    l, t, r, b = font.getbbox(txt)
    im = Image.new("RGBA", (r - l + 2, b - t + 2), CLEAR)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    d.text((1 - l, 1 - t), txt, font=font, fill=col)
    return im.rotate(angle, resample=Image.NEAREST, expand=True)


def curve(p0, c, p1, n=40):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1])
            for t in (k / n for k in range(n + 1))]


def limb(points, width, end=None):
    im = new()
    d = ImageDraw.Draw(im)
    n = len(points) - 1
    for i, (x, y) in enumerate(points):
        w = width if end is None else width + (end - width) * i / max(1, n)
        ell(d, x, y, w / 2, w / 2, FUR)
    return im


def below_edge(im, pad=1):
    """Borra lo que queda por debajo del borde de la mesa (detrás de ella)."""
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([(0, EDGE_Y0 + pad), (W, edge_y(W) + pad), (W, H), (0, H)], fill=255)
    im.paste(CLEAR, (0, 0), m)
    return im


def above_edge(im, off=0):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([(0, 0), (W, 0), (W, edge_y(W) + off), (0, EDGE_Y0 + off)], fill=255)
    im.paste(CLEAR, (0, 0), m)
    return im


# ─────────────────────────── el gato ───────────────────────────────────────
def cat(i=0):
    breathe = 1 if i in (2, 3, 4) else 0
    blink = i == 6
    ear = 3 if i in (0, 1) else 0
    cx, cy = 236, 118 + breathe                 # el gato, algo inclinado como la mesa
    im = new()
    d = ImageDraw.Draw(im)
    poly(d, [(cx - 92, cy - 52), (cx - 80 - ear, cy - 110), (cx - 34, cy - 82)], FUR)
    poly(d, [(cx + 30, cy - 78), (cx + 86, cy - 98), (cx + 96, cy - 40)], FUR)
    ell(d, cx, cy, 118, 92, FUR)
    d.rectangle([cx - 118, cy, cx + 118, H], fill=FUR)
    im = below_edge(im, 3)
    im = outline(im)
    d = ImageDraw.Draw(im)
    poly(d, [(cx - 83, cy - 60), (cx - 76 - ear, cy - 98), (cx - 44, cy - 79)], EAR_IN)
    poly(d, [(cx + 40, cy - 76), (cx + 80, cy - 88), (cx + 86, cy - 50)], EAR_IN)
    ell(d, cx - 30, cy - 70, 44, 12, FUR_L)
    ell(d, cx - 54, cy - 74, 8, 4, (255, 224, 172, 255))
    for k in (-12, 0, 12):
        d.polygon([(cx + k - 3, cy - 91), (cx + k + 3, cy - 91), (cx + k, cy - 74 - abs(k) // 3)],
                  fill=STRIPE)
    for s in (-1, 1):
        for j in range(3):
            y = cy - 20 + j * 10
            d.line([(cx + s * 116, y), (cx + s * 102, y + 3)], fill=STRIPE, width=2)
    # la cara, un poco girada con la mesa
    fx, fy = cx + 4, cy - 22
    tilt = SLOPE * 0.6
    ell(d, fx, fy + 20, 30, 16, CREAM)
    for ex in (-40, 40):
        x, y = fx + ex, fy + ex * tilt
        if blink:
            d.line([(x - 9, y + 2), (x - 4, y + 6), (x + 4, y + 6), (x + 9, y + 2)], fill=EYE, width=2)
        else:
            ell(d, x, y, 9, 10.5, EYE)
            ell(d, x - 3, y - 4.5, 3, 3, SHINE)
            ell(d, x + 3.5, y + 4.5, 1.4, 1.4, SHINE)
    ny = fy + 14
    poly(d, [(fx - 5, ny), (fx + 5, ny), (fx, ny + 5)], BEAN)
    d.line([(fx, ny + 5), (fx, ny + 7)], fill=EYE)
    for s in (-1, 1):
        d.line([(fx, ny + 7), (fx + s * 3, ny + 10), (fx + s * 6, ny + 10), (fx + s * 9, ny + 6)],
               fill=EYE, width=2)
    for bx in (-64, 64):
        ell(d, fx + bx, fy + 14 + bx * tilt, 10, 5, BLUSH)
    for s in (-1, 1):
        for k in (-1, 1):
            x0 = fx + s * 34
            d.line([(x0, ny + 8 + k * 3), (x0 + s * 18, ny + 6 + k * 7)], fill=CREAM_D)
    return im


# ─────────────────────────── mesa y teclado ────────────────────────────────
def table():
    im = new()
    d = ImageDraw.Draw(im)
    top = [(0, EDGE_Y0), (W, edge_y(W)), (W, H), (0, H)]
    poly(d, top, TABLE)
    for k in range(1, 10):                                          # luz junto al borde
        d.line([(0, EDGE_Y0 + 1 + k), (W, edge_y(W) + 1 + k)], fill=TABLE if k > 3 else SHINE)
    d.line([(0, EDGE_Y0 - 1), (W, edge_y(W) - 1)], fill=OUT, width=3)
    for y in range(H - 18, H):
        d.line([(0, y), (W, y)], fill=TABLE_S)
    return im


def shadow(im, q, dx=4, dy=5):
    sh = new()
    poly(ImageDraw.Draw(sh), [(x + dx, y + dy) for x, y in q], (120, 100, 80, 55))
    im.alpha_composite(sh)


def cap(im, code, lit=False):
    q = KEYS[code]
    d = ImageDraw.Draw(im)
    q2 = shrink(q, 0.9)
    poly(d, q2, LIT_SIDE if lit else CAP_SIDE, OUT)
    face = [(x, y - 1) for x, y in shrink(q2, 0.8)]                   # la tapa, un poco arriba
    poly(d, face, LIT if lit else CAP)
    span = math.hypot(q[1][0] - q[0][0], q[1][1] - q[0][1])
    if code in LABELS:
        t = text_img(LABELS[code], FONT, LEG, 180)      # de cabeza: de cara al gato
    elif code in WORDS and span >= 20:
        t = text_img(WORDS[code], SMALL, LEG, 180)
    else:
        return
    cx = sum(p[0] for p in face) / 4
    cy = sum(p[1] for p in face) / 4
    im.alpha_composite(t, (round(cx - t.width / 2), round(cy - t.height / 2) - 1))


def keyboard(im):
    shadow(im, KB_Q)
    kb = new()
    d = ImageDraw.Draw(kb)
    q = KB_Q
    poly(d, [q[3], q[2], (q[2][0], q[2][1] + 5), (q[3][0], q[3][1] + 5)], BOARD_F)   # grosor
    poly(d, [q[1], q[2], (q[2][0], q[2][1] + 5), (q[1][0], q[1][1] + 5)], BOARD_F)
    poly(d, q, BOARD)
    kb = outline(kb)
    im.alpha_composite(kb)
    for code in KEYS:
        cap(im, code)
    d = ImageDraw.Draw(im)
    lp = P(432, 66)
    d.point((round(lp[0]), round(lp[1])), fill=LIT)
    return im


def scene(i):
    """El gato y la mesa; el teclado va en su capa (se esconde con la tableta)."""
    im = cat(i)
    im.alpha_composite(table())
    return im


def keyboard_layer():
    return keyboard(new())


# ─────────────────────────── alfombrilla, mouse, tableta, pluma ────────────
def mousepad():
    im = new()
    shadow(im, PAD_Q, 3, 4)
    pad = new()
    d = ImageDraw.Draw(pad)
    q = PAD_Q
    poly(d, [q[3], q[2], (q[2][0], q[2][1] + 3), (q[3][0], q[3][1] + 3)], PAD_D)
    poly(d, q, PAD)
    poly(d, [q[0], q[1], P(206, 13), P(66, 13)], PAD_L)
    im.alpha_composite(outline(pad))
    return im


def tablet():
    im = new()
    shadow(im, TAB_Q, 3, 4)
    body = new()
    d = ImageDraw.Draw(body)
    q = TAB_Q
    poly(d, [q[3], q[2], (q[2][0], q[2][1] + 4), (q[3][0], q[3][1] + 4)], (30, 32, 44, 255))
    poly(d, q, TAB)
    poly(d, [q[0], q[1], P(384, 8), P(128, 8)], TAB_L)
    im.alpha_composite(outline(body))
    d = ImageDraw.Draw(im)
    poly(d, AREA_Q, TAB_AREA)
    n = 480
    for k in range(n):                                               # borde arcoíris
        u = k / n
        side, f = int(u * 4), u * 4 - int(u * 4)
        p = [_c._lerp_quad(AREA_Q, f, 0), _c._lerp_quad(AREA_Q, 1, f),
             _c._lerp_quad(AREA_Q, 1 - f, 1), _c._lerp_quad(AREA_Q, 0, 1 - f)][min(side, 3)]
        d.point((round(p[0]), round(p[1])), fill=hsv(0.5 + u, 0.55, 1.0))
    for bq in list(BTN_Q.values()) + KEYBTN_Q:
        poly(d, bq, TAB_AREA, PEN_L)
    lp = P(134, 80)
    d.point((round(lp[0]), round(lp[1])), fill=LIT)
    return im


def btn_box(b):
    q = BTN_Q[b] if isinstance(b, int) else b
    xs = [p[0] for p in q]
    ys = [p[1] for p in q]
    return [min(xs) + 2, min(ys) + 2, max(xs) - 2, max(ys) - 2]


def paw_top(d, x, y):
    for k in (-4, 0, 4):
        d.line([(x + k, y + 4), (x + k + 1, y + 8)], fill=FUR_D)
    d.line([(x - 7, y - 4), (x + 4, y - 5)], fill=FUR_L)


def hand(x, y):
    im = new()
    ell(ImageDraw.Draw(im), x, y, 12, 10, FUR)
    im = outline(im)
    paw_top(ImageDraw.Draw(im), x, y - 1)
    return im


def mouse_frame(btn=0):
    mx, my = MOUSE_AT
    im = new()
    d = ImageDraw.Draw(im)
    ell(d, mx, my + 4, 12, 15, MOUSE)
    im = outline(im)
    d = ImageDraw.Draw(im)
    d.line([(mx, my - 10), (mx, my - 1)], fill=OUT)
    if btn:
        sx = -1 if btn == 1 else 1
        for y in range(round(my) - 10, round(my)):
            for x in range(1, 10):
                p = (round(mx + sx * x), y)
                if im.getpixel(p) == MOUSE:
                    d.point(p, fill=LIT)
    hx, hy = HAND[0], HAND[1] + (1 if btn else 0)
    im.alpha_composite(hand(hx, hy))
    if btn:
        d = ImageDraw.Draw(im)
        for dx, dy in ((-18, -2), (18, -2), (-20, 5), (20, 5)):
            d.point((round(hx + dx), round(hy + dy)), fill=LIT)
    return im


def pen_frame(down):
    tx, ty = PEN_REST
    ty += 1 if down else 0
    im = new()
    d = ImageDraw.Draw(im)
    top = (tx + 26, ty - 44)
    d.line([(tx, ty), top], fill=PEN, width=4)
    im = outline(im)
    d = ImageDraw.Draw(im)
    d.line([(tx + 2, ty - 4), (top[0] + 1, top[1] + 2)], fill=PEN_L)
    d.point((round(tx), round(ty)), fill=PEN_TIP if down else PEN_L)
    if down:
        for dx, dy in ((-3, 0), (3, 0), (0, 3), (-2, -2), (2, 2), (-2, 2)):
            d.point((round(tx + dx), round(ty + dy)), fill=PEN_TIP)
    hx, hy = tx + 13, ty - 15
    im.alpha_composite(hand(hx, hy))
    d = ImageDraw.Draw(im)
    d.line([(hx + 8, hy - 10), top], fill=PEN, width=3)
    return im


# ─────────────────────────── la pata del teclado ──────────────────────────
def rest_paw():
    x, y = PAW_REST
    im = limb(curve((x + 10, edge_y(x) + 6), (x + 14, y + 26), (x, y + 2)), 26)
    d = ImageDraw.Draw(im)
    ell(d, x, y, 15, 18, FUR)
    im = outline(im)
    d = ImageDraw.Draw(im)
    ell(d, x, y + 3, 10, 10, CREAM)
    ell(d, x, y + 6, 5, 4, BEAN)
    for dx, dy in ((-7, -4), (0, -8), (7, -4)):
        ell(d, x + dx, y + dy, 2.7, 2.7, BEAN)
    return below_edge(im, 1)


def key_frame(code):
    im = new()
    cap(im, code, lit=True)
    q = KEYS[code]
    tx = sum(p[0] for p in q) / 4
    ty = sum(p[1] for p in q) / 4
    if code == 57:
        tx, ty = _c._lerp_quad(QUAD, 0.42, 0.9)
    sx = min(334.0, max(258.0, tx + 14))
    sy = edge_y(sx) - 10
    arm = limb(curve((sx, sy), ((sx + tx) / 2 + 8, (sy + ty) / 2 - 4), (tx + 2, ty - 7)), 32, 20)
    ell(ImageDraw.Draw(arm), tx, ty - 4, 12, 9, FUR)
    arm = outline(arm)
    paw_top(ImageDraw.Draw(arm), tx, ty - 5)
    ad = ImageDraw.Draw(arm)
    for dx in (-16, 16):
        ad.point((round(tx + dx), round(ty - 1)), fill=LIT)
        ad.point((round(tx + dx * 1.2), round(ty - 6)), fill=LIT)
    im.alpha_composite(arm)
    return above_edge(im, -14)              # el brazo nace detrás del borde (dentro del gato)


def paw_tablet(down=False):
    """La otra mano, apoyada en los botones de la tableta (pulsa al teclear)."""
    x, y = PAWT_REST
    y += 2 if down else 0
    sx = x + 8
    im = limb(curve((sx, edge_y(sx) - 8), (sx + 4, (edge_y(sx) + y) / 2), (x + 2, y - 6)), 30, 22)
    ell(ImageDraw.Draw(im), x, y - 2, 12, 9, FUR)
    im = outline(im)
    paw_top(ImageDraw.Draw(im), x, y - 3)
    if down:
        d = ImageDraw.Draw(im)
        for dx, dy in ((-16, 0), (16, 0), (-18, -5), (18, -5)):
            d.point((round(x + dx), round(y + dy)), fill=LIT)
    return above_edge(im, -12)


def frames():
    return {
        "default": [scene(i) for i in range(8)],
        "keyboard": [keyboard_layer()],
        "paw": [rest_paw()],
        "paw_tablet": [paw_tablet(False), paw_tablet(True)],
        "mouse": [mouse_frame(0), mouse_frame(1), mouse_frame(3)],
        "mousepad": [mousepad()],
        "pen": [pen_frame(False), pen_frame(True)],
        "tablet": [tablet()],
    }


def key_frames():
    return {_c.KEY_NAMES[c]: key_frame(c) for c in KEYS if c in _c.KEY_NAMES}


def lit_frame(code):
    """Solo la tecla encendida (keylit/): varias a la vez al teclear rápido."""
    im = new()
    cap(im, code, lit=True)
    return im


def lit_frames():
    return {_c.KEY_NAMES[c]: lit_frame(c) for c in KEYS if c in _c.KEY_NAMES}


def rig(k=1):
    def Pt(p):
        return [round(p[0] * k, 2), round(p[1] * k, 2)]
    return {
        "tablet": [Pt(p) for p in AREA_Q],
        "pen_tip": Pt(PEN_REST),
        "buttons": {str(b): [round(v * k, 2) for v in btn_box(b)] for b in BTN_Q},
        "key_buttons": [[round(v * k, 2) for v in btn_box(q)] for q in KEYBTN_Q],
        "tablet_arm": {"shoulder": Pt(SHOULDER_T), "width": 22 * k, "bend": 8 * k,
                       "wrist": Pt((PEN_HAND[0] + 3, PEN_HAND[1] - 2))},
        "mouse_arm": {"shoulder": Pt(SHOULDER), "width": 22 * k, "bend": 8 * k,
                      "wrist": Pt((HAND[0] + 4, HAND[1] - 2))},
        "mouse_range": [30 * k, 14 * k],
    }


def pack(path):
    P_ = frames()
    meta = {"format": "animalinux-pack", "version": 1, "name": "Gato tecleador",
            "author": "AnimaLinux", "fps": 6, "poses": list(P_), "type": "counter",
            "counter": "both", "show_key": False, "device": "mouse", "rig": rig(UP)}

    def png(im):
        b = io.BytesIO()
        im.resize((W * UP, H * UP), Image.NEAREST).save(b, "PNG", optimize=True)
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
        sh, wr = SHOULDER, (HAND[0] + 4, HAND[1] - 2)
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
        sh, wr = SHOULDER_T, (PEN_HAND[0] + 3, PEN_HAND[1] - 2)
        if code is not None:
            ImageDraw.Draw(im).rectangle(btn_box(KEYBTN_Q[code % 2]), fill=(110, 236, 250, 220))
    wx, wy = wr[0] + ox, wr[1] + oy
    c = ((sh[0] + wx) / 2 - 6, (sh[1] + wy) / 2 + 6)
    im.alpha_composite(outline(limb(curve(sh, c, (wx, wy)), 22)))
    lay = new()
    lay.alpha_composite(layer, (round(ox), round(oy)))
    im.alpha_composite(lay)
    if dev == "mouse":
        im.alpha_composite(F["paw"][0] if code is None else key_frame(code))
    else:
        im.alpha_composite(F["paw_tablet"][1 if code is not None else 0])
    return im.resize((W * k, H * k), Image.NEAREST)


def sheet(path, k=2):
    tr = [(-0.7 + 1.4 * t, 0.5 * math.sin(t * 9)) for t in (i / 40 for i in range(40))]
    shots = [preview(), preview(16, pos=(0.6, -0.5), btn=1),
             preview(36, dev="tablet", pos=(0.7, 0.4), trail=tr),
             preview(57, dev="tablet", pos=(-0.6, -0.6), btn=3),
             preview(2, btn=3, pos=(-0.8, 0.8)), preview(28, dev="tablet")]
    out = Image.new("RGBA", (W * k * 2 + 8, (H * k + 8) * 3), (52, 62, 92, 255))
    for i, s in enumerate(shots):
        out.alpha_composite(s, ((i % 2) * (W * k + 8), (i // 2) * (H * k + 8)))
    out.save(path)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--sheet":
        sheet(Path(sys.argv[2]) / "keycat_sheet.png")
    elif len(sys.argv) > 2 and sys.argv[1] == "--pack":
        pack(sys.argv[2])
