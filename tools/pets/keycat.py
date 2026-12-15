"""
Mascota «Contador con teclado» de ejemplo: el gato naranja detrás de un
teclado completo (con sus letras) y un mouse. Muestra cómo se arma una para
que la app la entienda (ver core/counter.py):

    default   cuerpo + teclado + alfombrilla, SIN las dos manos (8 cuadros:
              parpadea, mueve la cola y las orejas)
    paw       capa: la pata que teclea, en su sitio de descanso
              (cuadro 1 levantada, cuadro 2 pulsando)
    mouse     capa: la mano con el mouse (cuadro 1 normal, cuadro 2 apretando)
    rig       las 4 esquinas del teclado (la app ilumina cada tecla en su
              sitio y lleva la pata hasta ella), el hombro (la app estira el
              brazo) y cuánto se mueve la mano del mouse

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

W, H = 136, 100
UP = 2
cm.W, cm.H = W, H

OUT, FUR, FUR_D, FUR_L, CREAM = cm.OUT, cm.FUR, cm.FUR_D, cm.FUR_L, cm.CREAM
EYE, PUPIL, NOSE, WHITE = cm.EYE, cm.PUPIL, cm.NOSE, cm.WHITE
BLUSH = (246, 160, 160, 255)
CASE = (84, 92, 126, 255)
CASE_L = (112, 122, 160, 255)
KEY = (232, 236, 248, 255)
KEY_D = (178, 184, 210, 255)
MOD = (196, 202, 228, 255)
INK = (70, 76, 108, 255)
PAD = (244, 176, 196, 255)
PAD_D = (214, 140, 166, 255)
MOUSE = (250, 250, 255, 255)
MOUSE_D = (196, 200, 220, 255)
LIT = (255, 214, 64, 255)

KB = (6, 62, 96, 97)                       # teclado: x0, y0, x1, y1 (las teclas)
QUAD = [(KB[0], KB[1]), (KB[2], KB[1]), (KB[2], KB[3]), (KB[0], KB[3])]
SHOULDER = (52, 58)                        # hombro de la pata que teclea
PAW_REST = (50, 61)
MOUSE_AT = (115, 82)

# letras de 3×5 para las teclas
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
    "9": "010101011001110", "-": "000000111000000", "'": "010010000000000",
    ",": "000000000010100", ".": "000000000000010", "º": "010101010000000",
}
# distribución española (lo que lleva escrito cada tecla)
LABELS = {**{c: ch for c, ch in zip(range(16, 26), "QWERTYUIOP")},
          **{c: ch for c, ch in zip(range(30, 39), "ASDFGHJKL")}, 39: "Ñ",
          **{c: ch for c, ch in zip(range(44, 51), "ZXCVBNM")}, 51: ",", 52: ".", 53: "-",
          **{c: ch for c, ch in zip(range(2, 12), "1234567890")}, 12: "'", 41: "º"}


def glyph(cv, ch, x, y, col=INK):
    bits = FONT.get(ch)
    if not bits:
        return
    for i, b in enumerate(bits):
        if b == "1":
            cv.put(x + i % 3, y + i // 3, col, "fx")


def keyboard(cv):
    for x in range(KB[0] - 2, KB[2] + 2):
        for y in range(KB[1] - 2, KB[3] + 2):
            edge = y >= KB[3] or x in (KB[0] - 2, KB[2] + 1)
            cv.put(x, y, CASE if edge else CASE_L, "kb")
    cells = _c.key_cells(QUAD, "60")
    for code, (x0, y0, x1, y1) in cells.items():
        a, b = int(round(x0)), int(round(y0))
        c, d = int(round(x1)) - 1, int(round(y1)) - 1
        face = KEY if code in LABELS or code == 57 else MOD
        for x in range(a, c):
            for y in range(b, d):
                cv.put(x, y, face if y < d - 1 else KEY_D, "fx")
        ch = LABELS.get(code)
        if ch:
            glyph(cv, ch, a + (c - a - 3) // 2, b)
    for code in (33, 36):                            # el puntito de la F y la J
        x0, y0, x1, y1 = cells[code]
        cv.put(int(round((x0 + x1) / 2)) - 1, int(round(y1)) - 2, INK, "fx")


def mousepad(cv):
    for x in range(101, 134):
        for y in range(68, 97):
            if not ((x in (101, 133)) and (y in (68, 96))):
                cv.put(x, y, PAD_D if y >= 95 else PAD, "kb")
    for i in range(3):                                   # patitas estampadas
        cv.ellipse(106 + i * 4, 92 - (i % 2), 1.2, 1.2, PAD_D, "fx")


def head(cv, hx, hy, blink=False, ear=0):
    cv.tri([(hx - 18, hy - 4), (hx - 15 - ear, hy - 22), (hx - 5, hy - 13)], FUR)
    cv.tri([(hx + 5, hy - 13), (hx + 15 + ear, hy - 22), (hx + 18, hy - 4)], FUR)
    cv.tri([(hx - 15, hy - 7), (hx - 14 - ear, hy - 17), (hx - 8, hy - 12)], NOSE)
    cv.tri([(hx + 8, hy - 12), (hx + 14 + ear, hy - 17), (hx + 15, hy - 7)], NOSE)
    cv.ellipse(hx, hy, 19.5, 15, FUR)
    cv.ellipse(hx, hy + 7, 10, 5.5, CREAM)
    for sx in (-3, 0, 3):                                # rayas de la frente
        for dy in (0, 1, 2):
            cv.put(hx + sx, hy - 13 + dy, FUR_D)
    cv.ellipse(hx - 11, hy - 6, 4, 1.4, FUR_L)
    for ex in (hx - 9, hx + 6):                          # ojos grandes
        if blink:
            for dx in range(4):
                cv.put(ex + dx, hy + 1 - (dx in (0, 3)), PUPIL)
        else:
            for dy in range(-3, 3):
                for dx in range(4):
                    if not (dy in (-3, 2) and dx in (0, 3)):
                        cv.put(ex + dx, hy + dy, EYE)
            for dy in range(-2, 3):
                cv.put(ex + 1, hy + dy, PUPIL)
                cv.put(ex + 2, hy + dy, PUPIL)
            cv.put(ex + 2, hy - 2, WHITE, "fx")
            cv.put(ex + 1, hy - 1, WHITE, "fx")
    cv.put(hx - 1, hy + 4, NOSE)
    cv.put(hx, hy + 4, NOSE)
    for dx, dy in ((-3, 6), (-2, 7), (-1, 6), (0, 6), (1, 7), (2, 6)):   # boquita «w»
        cv.put(hx + dx, hy + dy, PUPIL, "fx")
    for dx in (-13, -12, 11, 12):
        cv.put(hx + dx, hy + 4, BLUSH, "fx")
    for s in (-1, 1):                                    # bigotes
        for k in (-1, 1):
            for i in range(3):
                cv.put(hx + s * (21 + i), hy + 4 + k * (1 + i // 2), WHITE, "fx")


def body_frame(i):
    cv = cm.Canvas()
    t = i / 8 * 2 * math.pi
    bob = 1 if i in (3, 4) else 0
    for j in range(12):                                  # cola por detrás, a la derecha
        u = j / 11
        x = 80 + 10 * u + 2.5 * math.sin(t + u * 2.2)
        y = 56 - 22 * u + 2 * math.cos(t * 0.8 + u * 3)
        cv.ellipse(x, y, 2.4, 2.4, FUR_D if j in (4, 8) else FUR)
    cv.ellipse(64, 54 + bob, 18, 12, FUR)                # cuerpo
    cv.ellipse(64, 57 + bob, 10, 8, CREAM)
    head(cv, 64, 29 + bob, blink=(i == 6), ear=1 if i in (2, 3) else 0)
    keyboard(cv)
    mousepad(cv)
    return cv.image([])


def paw_frame(down):
    cv = cm.Canvas()
    x, y = PAW_REST[0], PAW_REST[1] + (2 if down else 0)
    cv.ellipse(x, y, 3.9, 3.2, FUR)
    cv.ellipse(x, y + 1, 2.6, 1.6, CREAM)
    cv.put(x - 1, y + 2, FUR_D, "fx")
    cv.put(x + 1, y + 2, FUR_D, "fx")
    return cv.image([])


def mouse_frame(down):
    cv = cm.Canvas()
    mx, my = MOUSE_AT
    cv.ellipse(mx, my, 6.5, 8.5, MOUSE, "kb")
    for y in range(my - 8, my - 1):
        cv.put(mx, y, MOUSE_D, "fx")
    if down:
        for x in range(mx - 4, mx):
            for y in range(my - 6, my - 2):
                cv.put(x, y, LIT, "fx")
    sx, sy = 77, 57                                      # brazo desde el hombro derecho
    px, py = mx - 1, my - 4 + (1 if down else 0)
    for j in range(16):
        u = j / 15
        cv.ellipse(sx + (px - sx) * u, sy + (py - sy) * u, 3.6, 3.6, FUR)
    cv.ellipse(px, py, 4.6, 3.8, FUR)
    cv.ellipse(px, py + 1, 3.2, 2, CREAM)
    for dx in (-1, 1):
        cv.put(px + dx, py + 2, FUR_D, "fx")
    if down:
        for dx, dy in ((0, -11), (-4, -10), (4, -10), (-6, -7), (6, -7)):
            cv.put(mx + dx, my + dy, LIT, "fx")
    return cv.image([])


def frames():
    return {
        "default": [body_frame(i) for i in range(8)],
        "paw": [paw_frame(False), paw_frame(True)],
        "mouse": [mouse_frame(False), mouse_frame(True)],
    }


def rig(k=1):
    return {"keyboard": [[x * k, y * k] for x, y in QUAD], "layout": "60",
            "arm": {"shoulder": [SHOULDER[0] * k, SHOULDER[1] * k], "width": 7 * k},
            "mouse_range": [13 * k, 7 * k]}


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


def preview(code=17, down=True, k=4, mouse_down=False):
    """Cómo se ve con una tecla pulsada (para revisar sin la app)."""
    P = frames()
    im = P["default"][0].copy()
    cells = _c.key_cells(QUAD, "60")
    box = _c.key_cell(cells, code)
    tip = (PAW_REST[0], PAW_REST[1] + 2 + 3)
    dx = dy = 0
    if box:
        ov = Image.new("RGBA", im.size)
        for x in range(int(round(box[0])), int(round(box[2])) - 1):
            for y in range(int(round(box[1])), int(round(box[3])) - 1):
                ov.putpixel((x, y), (255, 219, 64, 158))
        im.alpha_composite(ov)
        dx = round((box[0] + box[2]) / 2 - tip[0])
        dy = round(box[1] + (box[3] - box[1]) * 0.2 - tip[1])
    im.alpha_composite(P["mouse"][1 if mouse_down else 0])
    arm = Image.new("RGBA", im.size)
    d = ImageDraw.Draw(arm)
    p1 = (PAW_REST[0] + dx, PAW_REST[1] - 3 + dy)
    d.line([SHOULDER, p1], fill=OUT, width=9)
    d.line([SHOULDER, p1], fill=FUR, width=7)
    im.alpha_composite(arm)
    pw = Image.new("RGBA", im.size)
    pw.alpha_composite(P["paw"][1 if down else 0], (dx, dy))
    im.alpha_composite(pw)
    if box:
        ring = Image.new("RGBA", im.size)
        ImageDraw.Draw(ring).rectangle([round(box[0]) - 1, round(box[1]) - 1, round(box[2]) - 1,
                                        round(box[3]) - 1], outline=(255, 199, 31, 242))
        im.alpha_composite(ring)
    return im.resize((W * k, H * k), Image.NEAREST)


def sheet(path, k=4):
    shots = [frames()["default"][0], frames()["default"][6]]
    shots = [s.resize((W * k, H * k), Image.NEAREST) for s in shots]
    shots += [preview(17, k=k), preview(25, k=k), preview(57, k=k, mouse_down=True)]
    out = Image.new("RGBA", (W * k * 2 + 8, (H * k + 8) * 3), (64, 70, 92, 255))
    for i, s in enumerate(shots):
        out.alpha_composite(s, ((i % 2) * (W * k + 8), (i // 2) * (H * k + 8)))
    out.save(path)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--sheet":
        sheet(Path(sys.argv[2]) / "keycat_sheet.png")
    elif len(sys.argv) > 2 and sys.argv[1] == "--pack":
        pack(sys.argv[2])
