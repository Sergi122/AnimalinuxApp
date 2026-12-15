"""
Mascota «Contador con teclado» de ejemplo, al estilo de esos videos de
escritorio: un gato chibi sentado detrás de un aparatito en perspectiva (con
grosor), con la zona del mouse a la izquierda y un teclado compacto con sus
letras a la derecha. Una pata teclea y la otra lleva el mouse.

Cómo se arma para que la app la entienda (ver core/counter.py):

    default     cuerpo + aparato, SIN las manos (8 cuadros: parpadea, cola, orejas)
    key_left    (opcional) 1 cuadro: inclina la cabeza y mira a la izquierda
    key_right   (opcional) 1 cuadro: mira a la derecha
    paw         capa: la pata que teclea, en su sitio (1 arriba, 2 pulsando)
    mouse       capa: el mouse con la mano encima (1 normal, 2 apretando)
    rig         4 esquinas del teclado + distribución «compact», los hombros
                (la app dibuja los brazos) y cuánto se mueve el mouse

    python tools/pets/keycat.py --sheet DIR     → hoja de revisión
    python tools/pets/keycat.py --pack ARCHIVO  → .alpack para importarlo
"""
import io
import json
import math
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT))
import catmouse as cm  # noqa: E402
from animalinux.core import counter as _c  # noqa: E402

W, H = 132, 120
UP = 2
cm.W, cm.H = W, H

OUT, FUR, FUR_D, FUR_L, CREAM = cm.OUT, cm.FUR, cm.FUR_D, cm.FUR_L, cm.CREAM
EYE, PUPIL, NOSE, WHITE = cm.EYE, cm.PUPIL, cm.NOSE, cm.WHITE
BLUSH = (246, 160, 160, 255)
BODY = (120, 196, 214, 255)       # el aparato: celeste como el del video
BODY_L = (170, 226, 238, 255)
BODY_D = (72, 136, 168, 255)
BODY_DD = (52, 100, 132, 255)
ZONE = (150, 214, 230, 255)       # zona del mouse
KEY = (236, 244, 250, 255)
KEY_D = (168, 196, 214, 255)
GOLD = (240, 200, 96, 255)
GOLD_D = (190, 146, 60, 255)
INK = (60, 92, 120, 255)
MOUSE = (252, 252, 255, 255)
MOUSE_D = (190, 204, 220, 255)
LIT = (255, 214, 64, 255)

# el aparato (cara de arriba): atrás más estrecho que adelante → profundidad
SLAB = [(20, 69), (114, 69), (125, 107), (9, 107)]
THICK = 7
KEYS_S = (0.335, 0.885)           # qué parte del ancho ocupan las teclas
KEYS_T = (0.06, 0.97)
GOLD_S = (0.895, 0.975)           # teclas doradas al borde (decoración)
SHOULDER_TYPE = (83, 72)          # hombro de la pata que teclea (la derecha de la pantalla)
SHOULDER_MOUSE = (47, 72)
PAW_REST = (80, 80)
PAWL_REST = (56, 80)              # la mano del mouse cuando teclea la mitad izquierda
MOUSE_AT = (31, 90)


def lerp(q, s, t):
    return _c._lerp_quad(q, s, t)


def sub_quad(q, s0, s1, t0, t1):
    return [lerp(q, s0, t0), lerp(q, s1, t0), lerp(q, s1, t1), lerp(q, s0, t1)]


KEY_QUAD = sub_quad(SLAB, KEYS_S[0], KEYS_S[1], KEYS_T[0], KEYS_T[1])

FONT = {
    "A": "010101111101101", "B": "110101110101110", "C": "011100100100011",
    "D": "110101101101110", "E": "111100110100111", "F": "111100110100100",
    "G": "011100101101011", "H": "101101111101101", "I": "111010010010111",
    "J": "001001001101010", "K": "101101110101101", "L": "100100100100111",
    "M": "101111111101101", "N": "110101101101101", "O": "010101101101010",
    "P": "110101110100100", "Q": "010101101110011", "R": "110101110101101",
    "S": "011100010001110", "T": "111010010010010", "U": "101101101101111",
    "V": "101101101101010", "W": "101101111111101", "X": "101101010101101",
    "Y": "101101010010010", "Z": "111001010100111", "Ñ": "111000110101101",
    "0": "010101101101010", "1": "010110010010111", "2": "110001010100111",
    "3": "110001010001110", "4": "101101111001001", "5": "111100110001110",
    "6": "011100110101010", "7": "111001010010010", "8": "010101010101010",
    "9": "010101011001110", ",": "000000000010100", ".": "000000000000010",
}
LABELS = {**{c: ch for c, ch in zip(range(16, 26), "QWERTYUIOP")},
          **{c: ch for c, ch in zip(range(30, 39), "ASDFGHJKL")}, 39: "Ñ",
          **{c: ch for c, ch in zip(range(44, 51), "ZXCVBNM")}, 51: ",", 52: ".",
          **{c: ch for c, ch in zip(range(2, 12), "1234567890")}}


def fill_quad(cv, q, col, tag="kb"):
    cv.tri([q[0], q[1], q[2]], col, tag)
    cv.tri([q[0], q[2], q[3]], col, tag)


def glyph(cv, ch, x, y, col=INK):
    bits = FONT.get(ch)
    if bits:
        for i, b in enumerate(bits):
            if b == "1":
                cv.put(x + i % 3, y + i // 3, col, "fx")


def device(cv):
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = SLAB
    # grosor (frente y costados) → profundidad
    fill_quad(cv, [(dx, dy), (cx, cy), (cx - 1, cy + THICK), (dx + 1, dy + THICK)], BODY_D)
    for x in range(int(dx) + 3, int(cx) - 2):
        cv.put(x, dy + THICK, BODY_DD, "kb")
    fill_quad(cv, [(bx, by), (cx, cy), (cx - 1, cy + THICK), (bx - 1, by + 2)], BODY_DD)
    fill_quad(cv, SLAB, BODY)
    for x in range(int(ax) + 1, int(bx)):                 # brillo del borde de atrás
        cv.put(x, ay, BODY_L, "fx")
    for t in (0.0, 0.03):                                 # canto delantero claro
        x0, y0 = lerp(SLAB, 0.01, 1 - t)
        x1, y1 = lerp(SLAB, 0.99, 1 - t)
        for x in range(int(x0) + 1, int(x1)):
            cv.put(x, y0 - 1, BODY_L, "fx")
    # zona del mouse (alfombrilla hundida)
    fill_quad(cv, sub_quad(SLAB, 0.05, 0.30, 0.14, 0.88), ZONE, "fx")
    zq = sub_quad(SLAB, 0.05, 0.30, 0.14, 0.88)
    for i in range(12):
        x, y = lerp(zq, i / 11, 0)
        cv.put(x, y, BODY_D, "fx")
    # teclas redondeadas, en perspectiva, con su letra
    for code, box in _c.key_cells(KEY_QUAD, "compact").items():
        x0, y0, x1, y1 = box
        a, b = int(round(x0)) + 1, int(round(y0))
        c, d = int(round(x1)) - 1, int(round(y1)) - 1
        for x in range(a, c):
            for y in range(b, d):
                corner = (x in (a, c - 1)) and (y in (b, d - 1))
                if not corner:
                    cv.put(x, y, KEY if y < d - 1 else KEY_D, "fx")
        ch = LABELS.get(code)
        if ch:
            glyph(cv, ch, a + (c - a - 3) // 2, b)
    # teclas doradas al borde (TAB / SHIFT / CTRL del video)
    for i in range(3):
        q = sub_quad(SLAB, GOLD_S[0], GOLD_S[1], 0.14 + i * 0.27, 0.14 + i * 0.27 + 0.22)
        fill_quad(cv, q, GOLD, "fx")
        x, y = lerp(q, 0.5, 1.0)
        for xx in range(int(lerp(q, 0, 1)[0]) + 1, int(lerp(q, 1, 1)[0])):
            cv.put(xx, y - 1, GOLD_D, "fx")
        cx_, cy_ = lerp(q, 0.5, 0.5)
        for dx_ in (-2, -1, 0, 1, 2):
            cv.put(cx_ + dx_, cy_, GOLD_D, "fx")


def head(cv, hx, hy, blink=False, ear=0, look=0):
    cv.tri([(hx - 21, hy - 4), (hx - 18 - ear, hy - 25), (hx - 6, hy - 15)], FUR)
    cv.tri([(hx + 6, hy - 15), (hx + 18 + ear, hy - 25), (hx + 21, hy - 4)], FUR)
    cv.tri([(hx - 18, hy - 8), (hx - 16.5 - ear, hy - 20), (hx - 10, hy - 14)], NOSE)
    cv.tri([(hx + 10, hy - 14), (hx + 16.5 + ear, hy - 20), (hx + 18, hy - 8)], NOSE)
    cv.ellipse(hx, hy, 23, 17.5, FUR)
    cv.ellipse(hx, hy + 8, 11.5, 6.5, CREAM)
    for sx in (-3, 0, 3):
        for dy in range(3):
            cv.put(hx + sx, hy - 15 + dy, FUR_D)
    cv.ellipse(hx - 13, hy - 7, 4.5, 1.5, FUR_L)
    for ex in (hx - 11, hx + 7):                          # ojos grandes, miran al teclado
        if blink:
            for dx in range(5):
                cv.put(ex + dx, hy + 2 - (dx in (0, 4)), PUPIL)
            continue
        for dy in range(-3, 4):
            for dx in range(5):
                if not (dy in (-3, 3) and dx in (0, 4)):
                    cv.put(ex + dx, hy + dy, EYE)
        px = ex + 1 + max(0, min(2, 1 + look))
        for dy in range(-1, 4):
            cv.put(px, hy + dy, PUPIL)
            cv.put(px + 1, hy + dy, PUPIL)
        cv.put(px + 1, hy - 1, WHITE, "fx")
        cv.put(px, hy, WHITE, "fx")
    cv.put(hx - 1, hy + 5, NOSE)
    cv.put(hx, hy + 5, NOSE)
    for dx, dy in ((-3, 7), (-2, 8), (-1, 7), (0, 7), (1, 8), (2, 7)):
        cv.put(hx + dx, hy + dy, PUPIL, "fx")
    for dx in (-15, -14, 13, 14):
        cv.put(hx + dx, hy + 5, BLUSH, "fx")
    for s in (-1, 1):
        for k in (-1, 1):
            for i in range(3):
                cv.put(hx + s * (24 + i) - (1 if s > 0 else 0), hy + 5 + k * (1 + i // 2), WHITE, "fx")


def body(i=0, look=0, tilt=0):
    cv = cm.Canvas()
    t = i / 8 * 2 * math.pi
    bob = 1 if i in (3, 4) else 0
    for j in range(12):                                   # cola por detrás
        u = j / 11
        x = 92 + 11 * u + 2.5 * math.sin(t + u * 2.2)
        y = 66 - 24 * u + 2 * math.cos(t * 0.8 + u * 3)
        cv.ellipse(x, y, 2.6, 2.6, FUR_D if j in (4, 8) else FUR)
    cv.ellipse(65, 68 + bob, 21, 13, FUR)                 # cuerpo (sale detrás del aparato)
    cv.ellipse(65, 70 + bob, 11, 9, CREAM)
    head(cv, 65 + tilt, 37 + bob, blink=(i == 6), ear=1 if i in (2, 3) else 0, look=look)
    device(cv)
    return cv.image([])


def paw_frame(down, rest=PAW_REST):
    cv = cm.Canvas()
    x, y = rest[0], rest[1] + (2 if down else 0)
    cv.ellipse(x, y, 4.2, 3.4, FUR)
    cv.ellipse(x, y + 1, 2.8, 1.8, CREAM)
    cv.put(x - 1, y + 2, FUR_D, "fx")
    cv.put(x + 1, y + 2, FUR_D, "fx")
    return cv.image([])


def mouse_frame(down, hand=True):
    cv = cm.Canvas()
    mx, my = MOUSE_AT
    cv.ellipse(mx, my + 1, 6, 7.5, MOUSE, "kb")           # el mouse
    for y in range(my - 6, my - 1):
        cv.put(mx, y, MOUSE_D, "fx")
    for x in range(mx - 5, mx + 6):
        cv.put(x, my + 7, MOUSE_D, "fx")
    if not hand:
        return cv.image([])
    if down:
        for x in range(mx - 4, mx):
            for y in range(my - 5, my - 1):
                cv.put(x, y, LIT, "fx")
    px, py = mx, my - 2 + (1 if down else 0)              # la mano encima
    cv.ellipse(px, py, 4.2, 3.4, FUR)
    cv.ellipse(px, py + 1, 2.8, 1.8, CREAM)
    for dx in (-1, 1):
        cv.put(px + dx, py + 2, FUR_D, "fx")
    if down:
        for dx, dy in ((-7, -6), (-8, -2), (7, -6), (8, -2), (0, -9)):
            cv.put(mx + dx, my + dy, LIT, "fx")
    return cv.image([])


def frames():
    return {
        "default": [body(i) for i in range(8)],
        "key_left": [body(0, look=-1, tilt=-1)],
        "key_right": [body(0, look=1, tilt=1)],
        "paw": [paw_frame(False), paw_frame(True)],
        "paw_left": [paw_frame(False, PAWL_REST), paw_frame(True, PAWL_REST)],
        "mouse": [mouse_frame(False), mouse_frame(True), mouse_frame(False, hand=False)],
    }


def rig(k=1):
    def P(p):
        return [round(p[0] * k, 2), round(p[1] * k, 2)]
    return {"keyboard": [P(p) for p in KEY_QUAD], "layout": "compact",
            "arm": {"shoulder": P(SHOULDER_TYPE), "width": 8 * k,
                    "wrist": P((PAW_REST[0], PAW_REST[1] - 2))},
            "mouse_arm": {"shoulder": P(SHOULDER_MOUSE), "width": 8 * k,
                          "wrist": P((MOUSE_AT[0], MOUSE_AT[1] - 4))},
            "arm_left": {"shoulder": P(SHOULDER_MOUSE), "width": 8 * k,
                         "wrist": P((PAWL_REST[0], PAWL_REST[1] - 2))},
            "mouse_range": [6 * k, 3.5 * k]}


def pack(path):
    P = frames()
    meta = {"format": "animalinux-pack", "version": 1, "name": "Gato tecleador",
            "author": "AnimaLinux", "fps": 6, "poses": list(P), "type": "counter",
            "counter": "both", "show_key": False, "rig": rig(UP)}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mascot.json", json.dumps(meta, indent=2, ensure_ascii=False))
        for name, ims in P.items():
            for i, im in enumerate(ims):
                b = io.BytesIO()
                im.resize((W * UP, H * UP), Image.NEAREST).save(b, "PNG")
                z.writestr(f"poses/{name}/frame_{i:04d}.png", b.getvalue())


def _arm(im, shoulder, wrist, w=8):
    d = ImageDraw.Draw(im)
    d.line([shoulder, wrist], fill=OUT, width=w + 2)
    for p in (shoulder, wrist):
        d.ellipse([p[0] - w / 2 - 1, p[1] - w / 2 - 1, p[0] + w / 2 + 1, p[1] + w / 2 + 1], fill=OUT)
    d.line([shoulder, wrist], fill=FUR, width=w)
    for p in (shoulder, wrist):
        d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=FUR)


def preview(code=17, k=4, mouse=(0, 0), mouse_down=False, base="default"):
    """Aproximación de lo que dibuja la app (para revisar sin abrirla)."""
    P = frames()
    im = P[base][0].copy()
    cells = _c.key_cells(KEY_QUAD, "compact")
    box = _c.key_cell(cells, code, "compact") if code else None
    tip = (PAW_REST[0], PAW_REST[1] + 2 + 3)
    dx = dy = 0
    if box:
        ov = Image.new("RGBA", im.size)
        ImageDraw.Draw(ov).rectangle([round(box[0]), round(box[1]), round(box[2]) - 1,
                                      round(box[3]) - 1], fill=(255, 219, 64, 158))
        im.alpha_composite(ov)
        dx = round((box[0] + box[2]) / 2 - tip[0])
        dy = round(box[1] + (box[3] - box[1]) * 0.2 - tip[1])
    mx, my = mouse
    split = sum((b[0] + b[2]) / 2 for b in cells.values()) / len(cells)
    left = box is not None and (box[0] + box[2]) / 2 < split
    if left:                                   # la mano del mouse teclea
        ldx, ldy = dx + PAW_REST[0] - PAWL_REST[0], dy
        ml = Image.new("RGBA", im.size)
        ml.alpha_composite(P["mouse"][2], (mx, my))
        im.alpha_composite(ml)
        _arm(im, SHOULDER_MOUSE, (PAWL_REST[0] + ldx, PAWL_REST[1] - 2 + ldy))
        pw = Image.new("RGBA", im.size)
        pw.alpha_composite(P["paw_left"][1], (ldx, ldy))
        im.alpha_composite(pw)
        dx = dy = 0
    else:
        _arm(im, SHOULDER_MOUSE, (MOUSE_AT[0] + mx, MOUSE_AT[1] - 4 + my))
        ml = Image.new("RGBA", im.size)
        ml.alpha_composite(P["mouse"][1 if mouse_down else 0], (mx, my))
        im.alpha_composite(ml)
    _arm(im, SHOULDER_TYPE, (PAW_REST[0] + dx, PAW_REST[1] - 2 + dy))
    pw = Image.new("RGBA", im.size)
    pw.alpha_composite(P["paw"][1 if box and not left else 0], (dx, dy))
    im.alpha_composite(pw)
    if box:
        ring = Image.new("RGBA", im.size)
        ImageDraw.Draw(ring).rectangle([round(box[0]) - 1, round(box[1]) - 1, round(box[2]),
                                        round(box[3])], outline=(255, 199, 31, 242))
        im.alpha_composite(ring)
    return im.resize((W * k, H * k), Image.NEAREST)


def sheet(path, k=4):
    shots = [preview(None, k), preview(16, k, base="key_left"), preview(25, k, base="key_right"),
             preview(57, k, mouse=(-6, 3), mouse_down=True), preview(3, k), preview(50, k, mouse=(6, -3))]
    out = Image.new("RGBA", (W * k * 2 + 8, (H * k + 8) * 3), (64, 70, 92, 255))
    for i, s in enumerate(shots):
        out.alpha_composite(s, ((i % 2) * (W * k + 8), (i // 2) * (H * k + 8)))
    out.save(path)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--sheet":
        sheet(Path(sys.argv[2]) / "keycat_sheet.png")
    elif len(sys.argv) > 2 and sys.argv[1] == "--pack":
        pack(sys.argv[2])
