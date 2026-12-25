"""
Los que salen en las escenas: las mascotas de píxeles (mascotas.png, una fila
por movimiento), el gato tecleador por capas (tecleador.png) y Brote, que se
dibuja solo (core/examples.py).
"""
import io
import math
from pathlib import Path

import cairo

from ...core import examples as ex
from . import stage as st

_ASSETS = Path(__file__).resolve().parents[1] / "assets" / "tutorial"
_FILES = {}

# (mascota, movimiento) → fila de 8 cuadros de 64×64, con los pies abajo del todo
ROWS = {k: i for i, k in enumerate((
    ("Gato", "idle"), ("Gato", "walk"), ("Gato", "jump"), ("Gato", "greet"), ("Gato", "sleep"), ("Gato", "dance"),
    ("Gato", "angry"), ("Gato", "grab"), ("Gato", "surprised"),
    ("Zorro", "idle"), ("Zorro", "walk"), ("Zorro", "jump"), ("Zorro", "greet"),
    ("Conejo", "walk"), ("Panda", "walk"), ("Perro", "walk"), ("Koala", "walk"), ("Oso", "walk"), ("Ratón", "walk")))}
CATS = (440, 318)           # lienzo del gato tecleador
# capa → (x, y, ancho, alto en la hoja, x, y en su lienzo)
PARTS = {
    "base": (0, 199, 440, 174, 0, 144), "gamepad": (0, 495, 186, 104, 153, 187),
    "head0": (203, 0, 202, 197, 140, 7), "head12": (406, 0, 202, 193, 140, 11), "head5": (0, 0, 202, 198, 140, 6),
    "keyboard": (267, 374, 256, 114, 163, 190), "keylit/Enter": (579, 687, 32, 16, 191, 219),
    "keylit/KeyA": (39, 755, 18, 13, 350, 248), "keylit/KeyI": (0, 755, 18, 14, 253, 243),
    "keylit/KeyM": (58, 755, 18, 13, 274, 221), "keylit/KeyN": (612, 687, 18, 14, 287, 223),
    "keylit/KeyP": (77, 755, 18, 13, 227, 239), "keylit/KeyQ": (19, 755, 19, 14, 344, 260),
    "keylit/Space": (451, 687, 78, 24, 277, 209), "keys/Enter": (427, 600, 110, 70, 185, 165),
    "keys/KeyA": (370, 495, 92, 92, 294, 169), "keys/KeyI": (463, 495, 67, 89, 240, 168),
    "keys/KeyM": (0, 687, 49, 67, 261, 167), "keys/KeyN": (538, 600, 49, 68, 274, 169),
    "keys/KeyP": (0, 600, 87, 86, 214, 166), "keys/KeyQ": (524, 374, 88, 105, 293, 169),
    "keys/Space": (50, 687, 78, 66, 277, 167), "mouse0": (306, 687, 38, 53, 92, 186),
    "mouse1": (345, 687, 52, 52, 85, 187), "mouse2": (398, 687, 52, 52, 85, 187),
    "mousepad": (187, 495, 182, 95, 10, 169), "pad_left0": (265, 687, 40, 60, 289, 170),
    "pad_left1": (215, 687, 49, 62, 287, 170), "pad_right0": (129, 600, 37, 85, 163, 152),
    "pad_right1": (583, 495, 49, 87, 158, 152), "paw": (129, 687, 40, 64, 324, 145),
    "paw_tablet0": (88, 600, 40, 85, 288, 172), "paw_tablet1": (531, 495, 51, 87, 282, 172),
    "pen0": (170, 687, 44, 63, 195, 170), "pen1": (588, 600, 45, 67, 194, 171),
    "stick0": (530, 687, 24, 23, 262, 234), "stick1": (555, 687, 23, 23, 209, 222),
    "tablet": (0, 374, 266, 120, 93, 179), "tail0": (167, 600, 64, 76, 76, 92),
    "tail14": (362, 600, 64, 76, 76, 92), "tail3": (232, 600, 64, 76, 76, 92), "tail6": (297, 600, 64, 76, 76, 92),
}


def _file(name):
    if name not in _FILES:
        _FILES[name] = cairo.ImageSurface.create_from_png(io.BytesIO((_ASSETS / name).read_bytes()))
    return _FILES[name]


def _cut(name, x, y, w, h, k=1):
    """Un trozo de una hoja, ampliado `k` veces sin suavizar."""
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, w * k, h * k)
    cr = cairo.Context(out)
    cr.scale(k, k)
    cr.set_source_surface(_file(name), -x, -y)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    return out


def pet(cr, who, pose, i, x, y, s=1.5, left=False, sx=1.0, sy=1.0, turn=0.0, alpha=1.0):
    """El cuadro `i` de una mascota de píxeles, con los pies en (x, y)."""
    row, i = ROWS[who, pose], int(i) % 8

    def draw(c):                       # ×4 a píxel gordo y luego al tamaño justo: nítido a cualquier escala
        c.scale(s / 4, s / 4)
        c.set_source_surface(_cut("mascotas.png", i * 64, row * 64, 64, 64, 4), 0, 0)
        c.get_source().set_filter(cairo.FILTER_GOOD)
        c.paint()
    cr.save()
    cr.translate(x, y)
    if turn:
        cr.rotate(turn)
    if left or sx != 1 or sy != 1:
        cr.scale(-sx if left else sx, sy)
    st.cached(cr, ("pet", row, i, s), -32 * s, -64 * s, 64 * s, 64 * s, draw, alpha)
    cr.restore()


# ── el gato tecleador ─────────────────────────────────────────────────────────
def part(cr, name, x, y, s, dx=0.0, dy=0.0, alpha=1.0):
    """Una capa del gato, en su sitio dentro del lienzo que empieza en (x, y)."""
    px, py, w, h, ox, oy = PARTS[name]

    def draw(c):
        c.scale(s, s)
        c.set_source_surface(_cut("tecleador.png", px, py, w, h), 0, 0)
        c.get_source().set_filter(cairo.FILTER_BEST)
        c.paint()
    st.cached(cr, ("part", name, s), x + (ox + dx) * s, y + (oy + dy) * s, w * s, h * s, draw, alpha)


def cat_body(cr, x, y, s, t):
    """El cuerpo sin manos y la mesa: respira, parpadea y mueve la cola."""
    tail = "tail" + ("0", "3", "6", "3", "0", "14")[int(t * 2.2) % 6]
    head = "head12" if st.blink(t + 1) else ("head0", "head5")[int(t * 1.3) % 2]

    def draw(c):                       # juntos antes de reducirlos: así no se ve la unión
        whole = cairo.ImageSurface(cairo.FORMAT_ARGB32, *CATS)
        w = cairo.Context(whole)
        for name in ("base", tail, head):
            px, py, pw, ph, ox, oy = PARTS[name]
            w.set_source_surface(_cut("tecleador.png", px, py, pw, ph), ox, oy)
            w.paint()
        c.scale(s, s)
        c.set_source_surface(whole, 0, 0)
        c.get_source().set_filter(cairo.FILTER_BEST)
        c.paint()
    st.cached(cr, ("cat", tail, head, s), x, y, CATS[0] * s, CATS[1] * s, draw)


def _arm(cr, x, y, s, *curve):
    """Un brazo del gato: del hombro a la mano, por dos puntos de control."""
    cr.save()
    cr.translate(x, y)
    cr.scale(s, s)
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    for w, c in ((27, "#2a1c2a"), (23, "#faa856")):
        cr.move_to(*curve[0])
        cr.curve_to(*curve[1], *curve[2], *curve[3])
        cr.set_line_width(w)
        st.color(cr, c)
        cr.stroke()
    cr.restore()


def cat_mouse(cr, x, y, s, dx=0.0, dy=0.0, click=0, pad=True):
    """La alfombrilla y la mano con el mouse, corrida (dx, dy)."""
    if pad:
        part(cr, "mousepad", x, y, s)
    _arm(cr, x, y, s, (181, 162), (150, 160), (122, 170), (111 + dx, 202 + dy))
    part(cr, f"mouse{click}", x, y, s, dx, dy)


def cat_types(cr, x, y, s, key=None):
    """El teclado y la pata, en su sitio o sobre la tecla `key` («KeyA»), que se enciende."""
    part(cr, "keyboard", x, y, s)
    if key:
        part(cr, f"keylit/{key}", x, y, s)
        part(cr, f"keys/{key}", x, y, s)
    else:
        part(cr, "paw", x, y, s)


def key_at(key):
    """El centro de una tecla del gato, en su lienzo."""
    _, _, w, h, ox, oy = PARTS[f"keylit/{key}"]
    return ox + w / 2, oy + h / 2


TABLET = ((150, 190), (293, 216), (251, 272), (108, 246))    # las esquinas de su tableta
PEN_TIP = (200.75, 231.2)


def on_tablet(u, v):
    """Un punto de la tableta (0…1, 0…1) en el lienzo del gato."""
    a, b, c, d = TABLET
    return st.mix(st.mix(a, b, u), st.mix(d, c, u), v)


def cat_draws(cr, x, y, s, u, v, down=False, button=False):
    """La tableta, la pluma en el punto (u, v) y la otra mano en los botones."""
    px, py = on_tablet(u, v)
    dx, dy = px - PEN_TIP[0], py - PEN_TIP[1]
    part(cr, f"paw_tablet{int(button)}", x, y, s)
    _arm(cr, x, y, s, (181, 163.6), (186, 176), (206 + dx * 0.6, 186 + dy * 0.6), (215.75 + dx, 211.2 + dy))
    part(cr, f"pen{int(down)}", x, y, s, dx, dy)


def cat_plays(cr, x, y, s, stick=(0, 0), left=False, right=False):
    """El mando: las palancas y las dos manos, sueltas o pulsando."""
    part(cr, "gamepad", x, y, s)
    for i in (0, 1):
        part(cr, f"stick{i}", x, y, s, *(stick if i == 0 else (0, 0)))
    part(cr, f"pad_left{int(left)}", x, y, s)
    part(cr, f"pad_right{int(right)}", x, y, s)


# ── Brote ────────────────────────────────────────────────────────────────────
def doing(cr, pose, p, x, y, s=1.0, n=12, alpha=1.0):
    """Brote haciendo un movimiento; `p` (0…1) se redondea a `n` dibujos."""
    i = int(p * n + 1e-6) % n
    w, h = 180 * s, 170 * s
    st.cached(cr, ("doing", pose, i, n, s), x - w / 2, y - h + 14 * s, w, h,
              lambda c: ex.doing(c, w / 2, h - 14 * s, s, pose, i / n), alpha)


def brote(cr, x, y, s=1.0, **how):
    """Brote al vuelo, con la postura que se le pida."""
    ex.brote(cr, x, y, s, **how)


def posed(cr, key, x, y, s, how, alpha=1.0):
    """Brote con la postura que devuelve `how()`; `key` la distingue de las demás."""
    st.cached(cr, ("posed", key, s), x - 95 * s, y - 175 * s, 190 * s, 190 * s,
              lambda c: ex.brote(c, 95 * s, 175 * s, s, **how()), alpha)


def desk(cr, x, y, s, t=0.0, key=None, click=0, layers=("body", "pad", "keyboard", "mouse", "hand"), hand=True):
    """Brote en su mesa (320×240): cada capa se puede quitar. `key`: la tecla
    que pulsa; con `hand=False` la tecla se enciende pero la mano no llega."""
    w, h = ex.DESK
    for name in layers:
        if name == "body":
            i = int(t * 12) % 12
            fn, tag = (lambda c: ex.desk_body(c, i / 12)), i
        elif name == "mouse":
            fn, tag = (lambda c: ex.desk_mouse(c, click)), click
        elif name == "hand":
            down = key if hand else None
            at = ex.key_center(down) if down else (126, 182)
            fn, tag = (lambda c: ex.desk_hand(c, *at, down=bool(down))), down
        else:
            fn, tag = {"pad": ex.desk_pad, "keyboard": ex.desk_keyboard}[name], 0
        st.cached(cr, ("desk", name, tag, s), x, y, w * s, h * s, lambda c, fn=fn: (c.scale(s, s), fn(c)))
        if name == "keyboard" and key:
            st.cached(cr, ("lit", key, s), x, y, w * s, h * s, lambda c: (c.scale(s, s), ex.desk_lit(c, key)))
