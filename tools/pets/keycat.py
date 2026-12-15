"""
Mascota «Contador con teclado» de ejemplo: «Gato tecleador» (el ejemplo
completo: teclado + mouse + tableta de dibujo).

Armada como los modelos de BongoCat (ayangweb/BongoCat): el gato asoma detrás
de la mesa; una pata en el teclado (un dibujo por tecla, la tecla en celeste),
la otra siempre en lo suyo. En el panel se elige qué usa la otra mano:

  · «Teclado y mouse»: la pata sobre el mouse, en su alfombrilla; se mueve con
    tu mouse y aprieta el botón que aprietas (izquierdo / derecho).
  · «Teclado y tableta de dibujo»: la pata con una pluma; lo que mueves con el
    mouse lo dibuja en la tableta, y al hacer clic se enciende su botón.

Pixel art a 380×230 para que el teclado (60 %, 5 filas) tenga teclas grandes
con su letra bien legible, como en BongoCat: de cara al gato, que es quien
teclea (para ti, del revés).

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

W, H = 380, 230
UP = 2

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

TABLE = (252, 248, 240, 255)
TABLE_S = (238, 230, 218, 255)
TABLE_F = (214, 202, 186, 255)
TABLE_F2 = (188, 174, 158, 255)

BOARD = (206, 210, 220, 255)
BOARD_F = (160, 164, 178, 255)
CAP = (255, 255, 255, 255)
CAP_SIDE = (196, 200, 212, 255)
LEG = (30, 30, 36, 255)
LIT = (96, 228, 242, 255)
LIT_SIDE = (54, 178, 200, 255)

PAD = (178, 182, 190, 255)
PAD_L = (206, 210, 216, 255)
MOUSE = (255, 255, 255, 255)
MOUSE_D = (206, 210, 220, 255)

TAB = (46, 48, 64, 255)
TAB_L = (70, 74, 96, 255)
TAB_AREA = (28, 30, 42, 255)
PEN = (50, 52, 68, 255)
PEN_L = (120, 126, 156, 255)
PEN_TIP = (120, 240, 255, 255)

EDGE = 118                                  # borde de la mesa: el gato queda detrás
TABLE_BOX = (4, EDGE, W - 4, 208)

PAD_Q = [(38, 128), (160, 128), (165, 200), (32, 200)]
TAB_Q = [(26, 126), (170, 126), (175, 204), (20, 204)]
AREA_Q = [(35, 134), (140, 134), (143, 196), (31, 196)]
BTN = {1: (149, 140, 163, 156), 3: (151, 164, 165, 180)}

# teclado de cara al gato: arriba en la imagen = su lado. Esquinas EN SU
# ORDEN (arriba-izq. del teclado = Esc visto por el gato) → abajo a la derecha
KB_TOP = (190, 368, 125)
KB_BOT = (184, 374, 198)
QUAD = [(KB_BOT[1], KB_BOT[2]), (KB_BOT[0], KB_BOT[2]), (KB_TOP[0], KB_TOP[2]), (KB_TOP[1], KB_TOP[2])]
LAYOUT = "60"
CELLS = _c.key_cells(QUAD, LAYOUT)

HAND = (102, 150)                           # la mano en reposo (mouse y pluma)
MOUSE_AT = (100, 160)
PEN_REST = _c._lerp_quad(AREA_Q, 0.5, 0.5)
SHOULDER = (158, 112)
PAW_REST = (290, 92)

FONT = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", 10)
SMALL = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSansCondensed-Bold.ttf", 7)

LABELS = {**{c: ch for c, ch in zip(range(16, 26), "QWERTYUIOP")},
          **{c: ch for c, ch in zip(range(30, 39), "ASDFGHJKL")}, 39: "Ñ",
          **{c: ch for c, ch in zip(range(44, 51), "ZXCVBNM")}, 51: ",", 52: ".", 53: "-",
          **{c: ch for c, ch in zip(range(2, 12), "1234567890")}, 12: "'", 13: "¡",
          41: "º", 26: "`", 27: "+", 40: "´", 43: "Ç"}
WORDS = {14: "Back", 15: "Tab", 58: "Caps", 28: "Enter", 42: "Shift", 54: "Shift",
         29: "Ctrl", 97: "Ctrl", 56: "Alt", 100: "Alt", 57: "Space", 125: "Win", 127: "Fn",
         126: "Win"}


# ─────────────────────────── utilidades ────────────────────────────────────
def new():
    return Image.new("RGBA", (W, H), CLEAR)


def outline(im, col=OUT):
    """Contorno de 1 px por fuera de lo pintado (4 vecinos)."""
    a = im.getchannel("A").point(lambda v: 255 if v > 0 else 0)
    grow = a
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        grow = ImageChops.lighter(grow, ImageChops.offset(a, dx, dy))
    ring = ImageChops.subtract(grow, a)
    out = new()
    out.paste(Image.new("RGBA", (W, H), col), (0, 0), ring)
    out.alpha_composite(im)
    return out


def poly(d, pts, col):
    d.polygon([(round(x), round(y)) for x, y in pts], fill=col)


def ell(d, cx, cy, rx, ry, col):
    d.ellipse([round(cx - rx), round(cy - ry), round(cx + rx) - 1, round(cy + ry) - 1], fill=col)


def hsv(h, s=0.6, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return (int(r * 255), int(g * 255), int(b * 255), 255)


def text_img(txt, font, col):
    """Texto sin suavizar, girado 180° (de cara al gato)."""
    l, t, r, b = font.getbbox(txt)
    im = Image.new("RGBA", (r - l + 2, b - t + 2), CLEAR)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    d.text((1 - l, 1 - t), txt, font=font, fill=col)
    return im.rotate(180)


def curve(p0, c, p1, n=36):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1])
            for t in (k / n for k in range(n + 1))]


def limb(points, width, end=None):
    """Brazo gordito; si end, se afina desde width (hombro) hasta end (muñeca)."""
    im = new()
    d = ImageDraw.Draw(im)
    n = len(points) - 1
    for i, (x, y) in enumerate(points):
        w = width if end is None else width + (end - width) * i / max(1, n)
        ell(d, x, y, w / 2, w / 2, FUR)
    return im


# ─────────────────────────── el gato ───────────────────────────────────────
def cat(i=0):
    breathe = 1 if i in (2, 3, 4) else 0
    blink = i == 6
    ear = 3 if i in (0, 1) else 0
    top = 24 + breathe
    cx = 226
    im = new()
    d = ImageDraw.Draw(im)
    poly(d, [(cx - 70, top + 34), (cx - 64 - ear, top - 14), (cx - 24, top + 8)], FUR)
    poly(d, [(cx + 24, top + 8), (cx + 64, top - 14), (cx + 70, top + 34)], FUR)
    ell(d, cx, top + 66, 86, 66, FUR)
    d.rectangle([cx - 86, top + 66, cx + 86, EDGE + 2], fill=FUR)
    im = outline(im)
    d = ImageDraw.Draw(im)
    poly(d, [(cx - 61, top + 26), (cx - 58 - ear, top - 2), (cx - 33, top + 11)], EAR_IN)
    poly(d, [(cx + 33, top + 11), (cx + 58, top - 2), (cx + 61, top + 26)], EAR_IN)
    ell(d, cx - 24, top + 18, 32, 9, FUR_L)                         # luz de arriba
    ell(d, cx - 40, top + 14, 6, 3, (255, 222, 170, 255))
    for k in (-10, 0, 10):                                          # rayas de la frente
        d.polygon([(cx + k - 2, top + 2), (cx + k + 2, top + 2), (cx + k, top + 15 - abs(k) // 3)],
                  fill=STRIPE)
    for s in (-1, 1):                                               # rayas de los lados
        for j in range(3):
            y = top + 66 + j * 8
            d.line([(cx + s * 85, y), (cx + s * 74, y + 2)], fill=STRIPE, width=2)
    for y in range(top + 80, EDGE):                                 # sombra a los lados
        for x in (cx - 85, cx - 84, cx + 83, cx + 84):
            if im.getpixel((x, y)) == FUR:
                d.point((x, y), fill=FUR_D)
    ell(d, cx, top + 80, 26, 15, CREAM)                             # hocico claro
    ey = top + 62
    for ex in (cx - 34, cx + 34):
        if blink:
            d.line([(ex - 8, ey + 2), (ex - 4, ey + 5), (ex + 4, ey + 5), (ex + 8, ey + 2)],
                   fill=EYE, width=2)
        else:
            ell(d, ex, ey, 7.5, 9, EYE)
            ell(d, ex - 2.5, ey - 4, 2.6, 2.6, SHINE)
            ell(d, ex + 3, ey + 4, 1.2, 1.2, SHINE)
    ny = top + 74
    poly(d, [(cx - 4, ny), (cx + 4, ny), (cx, ny + 4)], BEAN)
    d.line([(cx, ny + 4), (cx, ny + 6)], fill=EYE)
    for s in (-1, 1):                                               # boca «ω»
        d.line([(cx, ny + 6), (cx + s * 2, ny + 8), (cx + s * 5, ny + 8), (cx + s * 8, ny + 5)],
               fill=EYE, width=1)
    for bx in (cx - 54, cx + 54):
        ell(d, bx, ey + 12, 8, 4, BLUSH)
    for s in (-1, 1):
        for k in (-1, 1):
            x0 = cx + s * 30
            d.line([(x0, ny + 6 + k * 3), (x0 + s * 16, ny + 4 + k * 6)], fill=CREAM_D)
    return im


# ─────────────────────────── mesa y teclado ────────────────────────────────
def table():
    im = new()
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = TABLE_BOX
    d.rounded_rectangle([x0, y0, x1, y1 + 10], 8, fill=TABLE_F)
    d.rectangle([x0 + 3, y1 + 6, x1 - 3, y1 + 10], fill=TABLE_F2)
    d.rounded_rectangle([x0, y0, x1, y1], 8, fill=TABLE)
    for y in range(y1 - 12, y1 + 1):
        d.line([(x0 + 3, y), (x1 - 3, y)], fill=TABLE_S)
    d.line([(x0 + 8, y0 + 2), (x1 - 8, y0 + 2)], fill=SHINE)
    im = outline(im)
    ImageDraw.Draw(im).line([(x0, y0), (x1, y0)], fill=OUT)
    return im


def cap(im, code, box, lit=False):
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = (round(v) for v in box)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return
    d.rounded_rectangle([x0, y0, x1, y1], 2, fill=OUT)                  # borde negro
    d.rounded_rectangle([x0 + 1, y0 + 1, x1 - 1, y1 - 1], 1, fill=LIT_SIDE if lit else CAP_SIDE)
    d.rounded_rectangle([x0 + 1, y0 + 3, x1 - 1, y1 - 1], 1, fill=LIT if lit else CAP)
    col = LEG
    if code in LABELS:
        t = text_img(LABELS[code], FONT, col)
    elif code in WORDS and (x1 - x0) >= 18:
        t = text_img(WORDS[code], SMALL, col)
    else:
        return
    tx = x0 + 1 + (x1 - x0 - 1 - t.width) // 2
    ty = y0 + 3 + (y1 - y0 - 3 - t.height) // 2
    im.alpha_composite(t, (tx, ty))


def keyboard(im):
    d = ImageDraw.Draw(im)
    pad = 4
    tl = (KB_TOP[0] - pad, KB_TOP[2] - pad)
    tr = (KB_TOP[1] + pad, KB_TOP[2] - pad)
    br = (KB_BOT[1] + pad, KB_BOT[2] + pad)
    bl = (KB_BOT[0] - pad, KB_BOT[2] + pad)
    kb = new()
    kd = ImageDraw.Draw(kb)
    poly(kd, [bl, br, (br[0], br[1] + 4), (bl[0], bl[1] + 4)], BOARD_F)
    poly(kd, [tl, tr, br, bl], BOARD)
    kb = outline(kb)
    sh = new()
    poly(ImageDraw.Draw(sh), [(x + 3, y + 4) for x, y in (tl, tr, (br[0], br[1] + 4), (bl[0], bl[1] + 4))],
         (120, 100, 80, 60))
    im.alpha_composite(sh)
    im.alpha_composite(kb)
    for code, box in CELLS.items():
        cap(im, code, box)
    d.point((tl[0] + 6, tl[1] + 1), fill=LIT)                         # lucecita
    return im


def scene(i):
    im = cat(i)
    im.alpha_composite(table())
    keyboard(im)
    return im


# ─────────────────────────── alfombrilla, mouse, tableta, pluma ────────────
def mousepad():
    im = new()
    d = ImageDraw.Draw(im)
    poly(d, [(x + 3, y + 3) for x, y in PAD_Q], (120, 100, 80, 50))
    pad = new()
    pd = ImageDraw.Draw(pad)
    poly(pd, PAD_Q, PAD)
    poly(pd, [PAD_Q[0], PAD_Q[1], (PAD_Q[1][0] + 0.5, PAD_Q[1][1] + 3), (PAD_Q[0][0] - 0.5, PAD_Q[0][1] + 3)],
         PAD_L)
    im.alpha_composite(outline(pad))
    return im


def tablet():
    im = new()
    sh = ImageDraw.Draw(im)
    poly(sh, [(x + 3, y + 3) for x, y in TAB_Q], (120, 100, 80, 50))
    body = new()
    d = ImageDraw.Draw(body)
    poly(d, TAB_Q, TAB)
    poly(d, [TAB_Q[0], TAB_Q[1], (TAB_Q[1][0], TAB_Q[1][1] + 3), (TAB_Q[0][0], TAB_Q[0][1] + 3)], TAB_L)
    body = outline(body)
    im.alpha_composite(body)
    d = ImageDraw.Draw(im)
    poly(d, AREA_Q, TAB_AREA)
    n = 400
    for k in range(n):                                               # borde arcoíris
        u = k / n
        q = u * 4
        side = int(q)
        f = q - side
        p = [_c._lerp_quad(AREA_Q, f, 0), _c._lerp_quad(AREA_Q, 1, f),
             _c._lerp_quad(AREA_Q, 1 - f, 1), _c._lerp_quad(AREA_Q, 0, 1 - f)][min(side, 3)]
        col = hsv(0.5 + u, 0.55, 1.0)
        d.point((round(p[0]), round(p[1])), fill=col)
        d.point((round(p[0]), round(p[1]) + (1 if side == 0 else -1 if side == 2 else 0)),
                fill=col[:3] + (90,))
    for b in BTN.values():
        d.rounded_rectangle(b, 3, fill=TAB_AREA, outline=PEN_L)
    d.point((TAB_Q[0][0] + 8, TAB_Q[0][1] + 5), fill=LIT)
    return im


def paw_top(d, x, y, big=False):
    """La mano vista desde arriba: dedos marcados."""
    s = 4 if big else 3
    for k in (-s, 0, s):
        d.line([(x + k, y + 4), (x + k, y + 7)], fill=FUR_D)
    d.line([(x - 6, y - 3), (x + 4, y - 4)], fill=FUR_L)


def hand(x, y):
    im = new()
    ell(ImageDraw.Draw(im), x, y, 10, 8.5, FUR)
    im = outline(im)
    paw_top(ImageDraw.Draw(im), x, y - 1, big=True)
    return im


def mouse_frame(btn=0):
    """La pata sobre el mouse. btn: 0 nada, 1 izquierdo, 3 derecho."""
    mx, my = MOUSE_AT
    im = new()
    d = ImageDraw.Draw(im)
    ell(d, mx, my + 4, 10, 13, MOUSE)
    im = outline(im)
    d = ImageDraw.Draw(im)
    d.line([(mx, my - 8), (mx, my - 1)], fill=OUT)
    if btn:
        sx = -1 if btn == 1 else 1
        for y in range(my - 8, my):
            for x in range(1, 8):
                if im.getpixel((mx + sx * x, y)) == MOUSE:
                    d.point((mx + sx * x, y), fill=LIT)
    d.line([(mx - 6, my + 12), (mx + 4, my + 14)], fill=MOUSE_D)
    hx, hy = HAND[0], HAND[1] + (1 if btn else 0)
    im.alpha_composite(hand(hx, hy + 6))
    if btn:
        d = ImageDraw.Draw(im)
        for dx, dy in ((-16, -2), (16, -2), (-18, 4), (18, 4)):
            d.point((round(hx + dx), round(hy + dy)), fill=LIT)
    return im


def pen_frame(down):
    tx, ty = PEN_REST
    ty += 1 if down else 0
    im = new()
    d = ImageDraw.Draw(im)
    top = (tx + 24, ty - 40)
    d.line([(tx, ty), top], fill=PEN, width=4)
    im = outline(im)
    d = ImageDraw.Draw(im)
    d.line([(tx + 2, ty - 4), (top[0] + 1, top[1] + 2)], fill=PEN_L)
    d.point((round(tx), round(ty)), fill=PEN_TIP if down else PEN_L)
    if down:
        for dx, dy in ((-3, 0), (3, 0), (0, 3), (-2, -2), (2, 2), (-2, 2)):
            d.point((round(tx + dx), round(ty + dy)), fill=PEN_TIP)
    hx, hy = tx + 12, ty - 14
    im.alpha_composite(hand(hx, hy))
    d = ImageDraw.Draw(im)
    d.line([(hx + 7, hy - 9), top], fill=PEN, width=3)               # asoma por encima
    d.point((round(top[0]), round(top[1])), fill=PEN_L)
    return im


# ─────────────────────────── la pata del teclado ──────────────────────────
def rest_paw():
    x, y = PAW_REST
    im = limb(curve((x + 8, EDGE + 4), (x + 12, y + 22), (x, y + 2)), 22)
    d = ImageDraw.Draw(im)
    ell(d, x, y, 13, 15, FUR)
    im = outline(im)
    d = ImageDraw.Draw(im)
    ell(d, x, y + 2, 9, 9, CREAM)
    ell(d, x, y + 5, 4.5, 3.6, BEAN)
    for dx, dy in ((-6, -4), (0, -7), (6, -4)):
        ell(d, x + dx, y + dy, 2.4, 2.4, BEAN)
    ImageDraw.Draw(im).rectangle([0, EDGE + 1, W, H], fill=CLEAR)
    return im


def key_frame(code):
    box = CELLS[code]
    im = new()
    cap(im, code, box, lit=True)
    x0, y0, x1, y1 = box
    tx = (x0 + x1) / 2
    if code == 57:
        tx = 286
    ty = y0 + (y1 - y0) * 0.45
    sx = min(300.0, max(250.0, tx + 6))
    sy = EDGE - 8
    arm = limb(curve((sx, sy), ((sx + tx) / 2 + 6, (sy + ty) / 2 - 6), (tx, ty - 6)), 30, 18)
    ell(ImageDraw.Draw(arm), tx, ty - 3, 10, 8, FUR)
    arm = outline(arm)
    paw_top(ImageDraw.Draw(arm), tx, ty - 4, big=True)
    ad = ImageDraw.Draw(arm)
    for dx in (-14, 14):
        ad.point((round(tx + dx), round(ty - 1)), fill=LIT)
        ad.point((round(tx + dx * 1.2), round(ty - 5)), fill=LIT)
    im.alpha_composite(arm)
    ImageDraw.Draw(im).rectangle([0, 0, W, sy - 1], fill=CLEAR)
    return im


def frames():
    return {
        "default": [scene(i) for i in range(8)],
        "paw": [rest_paw()],
        "mouse": [mouse_frame(0), mouse_frame(1), mouse_frame(3)],
        "mousepad": [mousepad()],
        "pen": [pen_frame(False), pen_frame(True)],
        "tablet": [tablet()],
    }


def key_frames():
    return {_c.KEY_NAMES[c]: key_frame(c) for c in CELLS if c in _c.KEY_NAMES}


def rig(k=1):
    def P(p):
        return [round(p[0] * k, 2), round(p[1] * k, 2)]
    return {
        "tablet": [P(p) for p in AREA_Q],
        "pen_tip": P(PEN_REST),
        "buttons": {str(b): [round(v * k, 2) for v in (x0 + 1, y0 + 1, x1 - 1, y1 - 1)]
                    for b, (x0, y0, x1, y1) in BTN.items()},
        "mouse_arm": {"shoulder": P(SHOULDER), "width": 20 * k, "bend": 8 * k,
                      "wrist": P((HAND[0] + 4, HAND[1] - 2))},
        "mouse_range": [34 * k, 18 * k],
    }


def pack(path):
    P = frames()
    meta = {"format": "animalinux-pack", "version": 1, "name": "Gato tecleador",
            "author": "AnimaLinux", "fps": 6, "poses": list(P), "type": "counter",
            "counter": "both", "show_key": False, "device": "mouse", "rig": rig(UP)}

    def png(im):
        b = io.BytesIO()
        im.resize((W * UP, H * UP), Image.NEAREST).save(b, "PNG", optimize=True)
        return b.getvalue()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mascot.json", json.dumps(meta, indent=2, ensure_ascii=False))
        for name, ims in P.items():
            for i, im in enumerate(ims):
                z.writestr(f"poses/{name}/frame_{i:04d}.png", png(im))
        for name, im in key_frames().items():
            z.writestr(f"keys/{name}.png", png(im))


# ─────────────────────────── revisión ──────────────────────────────────────
_P = None


def preview(code=None, dev="mouse", pos=(0.0, 0.0), btn=0, trail=(), k=2):
    global _P
    if _P is None:
        _P = frames()
    P = _P
    im = P["default"][0].copy()
    if dev == "mouse":
        im.alpha_composite(P["mousepad"][0])
        ox, oy = pos[0] * 34, pos[1] * 18
        layer = P["mouse"][{0: 0, 1: 1, 3: 2}[btn]]
    else:
        im.alpha_composite(P["tablet"][0])
        u, v = (pos[0] + 1) / 2, (pos[1] + 1) / 2
        px, py = _c._lerp_quad(AREA_Q, u, v)
        ox, oy = px - PEN_REST[0], py - PEN_REST[1]
        if trail:
            pts = [_c._lerp_quad(AREA_Q, (a + 1) / 2, (b + 1) / 2) for a, b in trail] + [(px, py)]
            ImageDraw.Draw(im).line(pts, fill=(150, 248, 255, 255), width=1)
        if btn:
            ImageDraw.Draw(im).rounded_rectangle(BTN[btn], 3, fill=(110, 236, 250, 220))
        layer = P["pen"][1 if btn else 0]
    wx, wy = HAND[0] + 4 + ox, HAND[1] - 2 + oy
    c = ((SHOULDER[0] + wx) / 2 - 6, (SHOULDER[1] + wy) / 2 + 6)
    im.alpha_composite(outline(limb(curve(SHOULDER, c, (wx, wy)), 20)))
    lay = new()
    lay.alpha_composite(layer, (round(ox), round(oy)))
    im.alpha_composite(lay)
    im.alpha_composite(P["paw"][0] if code is None else key_frame(code))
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
