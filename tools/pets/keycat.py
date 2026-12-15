"""
Mascota «Contador con teclado» de ejemplo, armada como Bongo Cat Mver /
CatTuber / BongoCat: el gato asoma detrás de la mesa; sobre la mesa, a la
izquierda la alfombrilla con el mouse (y una pata encima) y a la derecha un
teclado DE CARA AL GATO (para nosotros, las letras quedan del revés: es él
quien teclea). No se estira ningún brazo: hay un dibujo por tecla.

    default     el gato detrás de la mesa + mesa + teclado + alfombrilla, sin
                patas (8 cuadros: respira, parpadea, mueve las orejas)
    paw         capa: la pata del teclado en reposo, levantada junto a la cara
    keys/       un dibujo por tecla, con los nombres de BongoCat (KeyQ.png,
                Num1.png, Space.png…): la pata pulsando ESA tecla, con la tecla
                encendida. La pata sale del borde de la mesa justo detrás de la
                tecla, así que es corta
    mouse       capa: el mouse con la pata encima (1 normal, 2 apretando); la
                app la mueve con tu mouse y dibuja el brazo curvo hasta el hombro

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

W, H = 140, 100
UP = 2
cm.W, cm.H = W, H

OUT, FUR, FUR_D, FUR_L, CREAM = cm.OUT, cm.FUR, cm.FUR_D, cm.FUR_L, cm.CREAM
EYE, PUPIL, NOSE, WHITE = cm.EYE, cm.PUPIL, cm.NOSE, cm.WHITE
BEAN = (244, 150, 160, 255)
BLUSH = (246, 160, 160, 255)
TABLE = (246, 236, 220, 255)
TABLE_D = (222, 206, 184, 255)
PAD = (148, 160, 186, 255)
PAD_L = (174, 186, 210, 255)
KB = (96, 104, 136, 255)
KB_D = (70, 76, 104, 255)
KEY = (238, 240, 248, 255)
KEY_D = (186, 190, 210, 255)
INK = (64, 70, 100, 255)
LIT = (110, 226, 236, 255)        # tecla pulsada (celeste, como Bongo Cat)
MOUSE = (252, 252, 255, 255)
MOUSE_D = (190, 196, 214, 255)

EDGE = 52                          # borde de la mesa (el gato queda detrás)
# teclado de cara al gato. Sus esquinas EN SU ORDEN (arriba-izq. = donde empieza
# la fila de números visto por el gato) → en la imagen, abajo a la derecha
KB_IMG = {"near_l": (68, 56), "near_r": (116, 56), "far_r": (121, 80), "far_l": (63, 80)}
QUAD = [KB_IMG["far_r"], KB_IMG["far_l"], KB_IMG["near_l"], KB_IMG["near_r"]]
LAYOUT = "compact"
PAD_Q = [(8, 58), (46, 58), (50, 88), (4, 88)]
MOUSE_AT = (27, 72)
SHOULDER_MOUSE = (38, 49)
PAW_REST = (104, 40)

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
CELLS = _c.key_cells(QUAD, LAYOUT)


def fill_quad(cv, q, col, tag="kb"):
    cv.tri([q[0], q[1], q[2]], col, tag)
    cv.tri([q[0], q[2], q[3]], col, tag)


def glyph_flipped(cv, ch, x, y, col=INK, rows=(0, 1, 2, 3, 4)):
    """Letra girada 180°: el teclado mira al gato (no a nosotros)."""
    bits = FONT.get(ch)
    if bits:
        for k, r in enumerate(rows):
            for cx in range(3):
                if bits[r * 3 + cx] == "1":
                    cv.put(x + 2 - cx, y + len(rows) - 1 - k, col, "fx")


def table(cv):
    for x in range(W):
        for y in range(EDGE, H):
            cv.put(x, y, TABLE if y < H - 3 else TABLE_D, "desk")
    # alfombrilla
    fill_quad(cv, PAD_Q, PAD, "fx")
    for i in range(30):
        x, y = _c._lerp_quad(PAD_Q, i / 29, 0.0)
        cv.put(x, y + 1, PAD_L, "fx")
    # teclado: base con grosor hacia nosotros
    q = [KB_IMG["near_l"], KB_IMG["near_r"], KB_IMG["far_r"], KB_IMG["far_l"]]
    fill_quad(cv, [(q[3][0] + 1, q[3][1]), (q[2][0] - 1, q[2][1]),
                   (q[2][0] - 1, q[2][1] + 3), (q[3][0] + 1, q[3][1] + 3)], KB_D, "fx")
    big = [(q[0][0] - 2, q[0][1] - 2), (q[1][0] + 2, q[1][1] - 2), (q[2][0] + 2, q[2][1] + 1),
           (q[3][0] - 2, q[3][1] + 1)]
    fill_quad(cv, big, KB, "fx")
    for code, (x0, y0, x1, y1) in CELLS.items():
        a, b = int(round(x0)) + 1, int(round(y0)) + 1
        c, d = int(round(x1)), int(round(y1))
        for x in range(a, c):
            for y in range(b, d):
                cv.put(x, y, KEY if y > b else KEY_D, "fx")     # canto (lado del gato)
        ch = LABELS.get(code)
        if ch:
            glyph_flipped(cv, ch, a + (c - a - 3) // 2, b, rows=(0, 1, 3, 4))


def cat_body(cv, i=0):
    breathe = 1 if i in (3, 4, 5) else 0
    blink = i == 6
    ear = 1 if i in (1, 2) else 0
    cy = 46 - breathe
    # orejas
    cv.tri([(44, cy - 24), (46 - ear, cy - 44), (62, cy - 32)], FUR)
    cv.tri([(80, cy - 32), (95 + ear, cy - 44), (98, cy - 24)], FUR)
    cv.tri([(48, cy - 28), (49 - ear, cy - 39), (58, cy - 32)], BEAN)
    cv.tri([(84, cy - 32), (93 + ear, cy - 39), (94, cy - 28)], BEAN)
    # cuerpo-cabeza (gato pan, asoma detrás de la mesa)
    for y in range(int(cy - 36), EDGE):
        for x in range(26, 116):
            dx = (x + 0.5 - 71) / 40
            dy = (y + 0.5 - cy) / 34 if y < cy else 0
            if dx * dx + dy * dy <= 1:
                cv.put(x, y, FUR)
    for sx in (-4, 0, 4):                                   # rayas
        for dy in range(4):
            cv.put(71 + sx, cy - 33 + dy, FUR_D)
    cv.ellipse(52, cy - 22, 6, 2, FUR_L)
    # cara
    for ex in (58, 82):
        if blink:
            for dx in range(-2, 3):
                cv.put(ex + dx, cy - 12 + (abs(dx) == 2), PUPIL)
        else:
            cv.ellipse(ex, cy - 13, 2.6, 3.4, PUPIL)
            cv.put(ex, cy - 15, WHITE, "fx")
            cv.put(ex - 1, cy - 14, WHITE, "fx")
    cv.put(70, cy - 9, NOSE)
    cv.put(71, cy - 9, NOSE)
    for dx, dy in ((-3, -7), (-2, -6), (-1, -7), (0, -7), (1, -6), (2, -7)):
        cv.put(71 + dx, cy + dy, PUPIL, "fx")
    for dx in (-19, -18, 16, 17):
        cv.put(70 + dx, cy - 9, BLUSH, "fx")
    for s in (-1, 1):
        for k in (-1, 1):
            for j in range(4):
                cv.put(71 + s * (30 + j), cy - 8 + k * (1 + j // 2), WHITE, "fx")


def body_frame(i):
    cv = cm.Canvas()
    cat_body(cv, i)
    table(cv)
    im = cv.image([])
    d = ImageDraw.Draw(im)
    d.line([(0, EDGE), (W, EDGE)], fill=OUT)               # el borde de la mesa
    return im


def paw(cv, x, y, rx=5.2, ry=4.4):
    cv.ellipse(x, y, rx, ry, FUR)
    cv.ellipse(x, y + 1, rx - 1.6, ry - 1.8, CREAM)
    for dx in (-2, 0, 2):
        cv.put(x + dx, y + ry - 2, BEAN, "fx")
    cv.ellipse(x, y - 0.5, 1.3, 1, BEAN, "fx")


def rest_paw():
    """La pata del teclado levantada, junto a la cara (como Bongo Cat)."""
    cv = cm.Canvas()
    x, y = PAW_REST
    cv.ellipse(x, y + 6, 5.5, 8, FUR)                       # antebrazo detrás
    cv.ellipse(x, y, 6, 7, FUR)
    cv.ellipse(x, y + 1, 4, 4.6, CREAM)
    for dx, dy in ((-2, -2), (0, -3), (2, -2)):
        cv.put(x + dx, y + dy, BEAN, "fx")
    cv.ellipse(x, y + 2, 1.8, 1.4, BEAN, "fx")
    im = cv.image([])
    # lo que queda bajo la mesa no se ve
    ImageDraw.Draw(im).rectangle([0, EDGE, W, H], fill=(0, 0, 0, 0))
    return im


def key_frame(code):
    """La pata pulsando una tecla: sale del borde de la mesa detrás de la tecla."""
    x0, y0, x1, y1 = CELLS[code]
    tx = (x0 + x1) / 2
    ty = y0 + 1.5                                           # la punta apoya en el canto de la tecla
    sx = max(70.0, min(110.0, tx))                          # sale justo detrás (el gato se inclina)
    sy = EDGE - 3
    cv = cm.Canvas()
    # tecla encendida
    for x in range(int(round(x0)) + 1, int(round(x1))):
        for y in range(int(round(y0)) + 1, int(round(y1))):
            cv.put(x, y, LIT, "fx")
    ch = LABELS.get(code)
    if ch:
        a, b = int(round(x0)) + 1, int(round(y0)) + 1
        c, d = int(round(x1)), int(round(y1))
        glyph_flipped(cv, ch, a + (c - a - 3) // 2, b, rows=(0, 1, 3, 4))
    im = cv.image([])
    cv2 = cm.Canvas()
    n = 10
    for j in range(n):                                       # antebrazo gordito
        u = j / (n - 1)
        cv2.ellipse(sx + (tx - sx) * u, sy + (ty - 3 - sy) * u, 4.6, 4.6, FUR)
    paw(cv2, tx, ty - 2)
    im.alpha_composite(cv2.image([]))
    return im


def mouse_frame(down):
    cv = cm.Canvas()
    mx, my = MOUSE_AT
    cv.ellipse(mx, my + 3, 5.5, 7, MOUSE, "kb")
    for y in range(my - 3, my + 2):
        cv.put(mx, y, MOUSE_D, "fx")
    if down:
        for x in range(mx - 4, mx):
            for y in range(my - 3, my + 1):
                cv.put(x, y, LIT, "fx")
    paw(cv, mx, my + (1 if down else 0) - 1, 5.2, 4.2 if not down else 3.6)
    if down:
        for dx, dy in ((-8, -4), (8, -4), (-9, 0), (9, 0)):
            cv.put(mx + dx, my + dy, LIT, "fx")
    return cv.image([])


def frames():
    return {
        "default": [body_frame(i) for i in range(8)],
        "paw": [rest_paw()],
        "mouse": [mouse_frame(False), mouse_frame(True)],
    }


def key_frames():
    return {_c.KEY_NAMES[c]: key_frame(c) for c in CELLS if c in _c.KEY_NAMES}


def rig(k=1):
    def P(p):
        return [round(p[0] * k, 2), round(p[1] * k, 2)]
    return {"mouse_arm": {"shoulder": P(SHOULDER_MOUSE), "width": 9 * k, "bend": 4 * k,
                          "wrist": P((MOUSE_AT[0], MOUSE_AT[1] - 4))},
            "mouse_range": [14 * k, 9 * k]}


def pack(path):
    P = frames()
    meta = {"format": "animalinux-pack", "version": 1, "name": "Gato tecleador",
            "author": "AnimaLinux", "fps": 6, "poses": list(P), "type": "counter",
            "counter": "both", "show_key": False, "rig": rig(UP)}

    def png(im):
        b = io.BytesIO()
        im.resize((W * UP, H * UP), Image.NEAREST).save(b, "PNG")
        return b.getvalue()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mascot.json", json.dumps(meta, indent=2, ensure_ascii=False))
        for name, ims in P.items():
            for i, im in enumerate(ims):
                z.writestr(f"poses/{name}/frame_{i:04d}.png", png(im))
        for name, im in key_frames().items():
            z.writestr(f"keys/{name}.png", png(im))


def preview(code=None, mouse=(0, 0), down=False, k=4):
    P = frames()
    im = P["default"][0].copy()
    mx, my = mouse
    arm = Image.new("RGBA", im.size)
    d = ImageDraw.Draw(arm)
    p0, p1 = SHOULDER_MOUSE, (MOUSE_AT[0] + mx, MOUSE_AT[1] - 4 + my)
    vx, vy = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(vx, vy)
    c = ((p0[0] + p1[0]) / 2 - vy / ln * 4, (p0[1] + p1[1]) / 2 + vx / ln * 4)
    pts = [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0],
            (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1])
           for t in [i / 40 for i in range(41)]]
    for col, r in ((OUT, 5.5), (FUR, 4.5)):
        for x, y in pts:
            d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    im.alpha_composite(arm)
    ml = Image.new("RGBA", im.size)
    ml.alpha_composite(P["mouse"][1 if down else 0], (mx, my))
    im.alpha_composite(ml)
    if code is None:
        im.alpha_composite(P["paw"][0])
    else:
        im.alpha_composite(key_frame(code))
    return im.resize((W * k, H * k), Image.NEAREST)


def sheet(path, k=4):
    shots = [preview(), preview(16), preview(25), preview(57, mouse=(-12, 6), down=True),
             preview(2, mouse=(12, -8)), preview(50)]
    out = Image.new("RGBA", (W * k * 2 + 8, (H * k + 8) * 3), (64, 70, 92, 255))
    for i, s in enumerate(shots):
        out.alpha_composite(s, ((i % 2) * (W * k + 8), (i // 2) * (H * k + 8)))
    out.save(path)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--sheet":
        sheet(Path(sys.argv[2]) / "keycat_sheet.png")
    elif len(sys.argv) > 2 and sys.argv[1] == "--pack":
        pack(sys.argv[2])
