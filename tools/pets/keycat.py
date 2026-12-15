"""
Mascota «Contador» de ejemplo: el gato naranja sentado DE FRENTE detrás de un
tecladito y un mouse. Cuenta teclado Y clics.

    default    sentado, mira al frente, parpadea, mueve la cola; pata
               izquierda sobre el teclado y la derecha en el mouse
    key_left   tecla de la mitad izquierda: baja la pata izquierda (la tecla
               se ilumina)
    key_right  tecla de la mitad derecha: la pata derecha deja el mouse y
               pulsa en la derecha del teclado
    click      clic: la pata derecha aprieta el mouse («¡clic!»)

    python tools/pets/keycat.py --sheet DIR     → hoja de revisión
    python tools/pets/keycat.py --pack ARCHIVO  → .alpack para importarlo
"""
import io
import json
import math
import sys
import zipfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catmouse as cm  # noqa: E402

W, H = 64, 50
UP = 3
cm.W, cm.H = W, H                    # el lienzo de catmouse con este tamaño

FUR, FUR_D, FUR_L, CREAM = cm.FUR, cm.FUR_D, cm.FUR_L, cm.CREAM
EYE, PUPIL, NOSE, WHITE = cm.EYE, cm.PUPIL, cm.NOSE, cm.WHITE
WOOD = (176, 112, 70, 255)
WOOD_D = (138, 84, 52, 255)
WOOD_L = (204, 140, 92, 255)
KB = (92, 98, 124, 255)
KEY = (206, 212, 230, 255)
KEY_D = (150, 156, 180, 255)
LIT = (255, 214, 64, 255)
MOUSE = (236, 238, 246, 255)
MOUSE_D = (176, 180, 198, 255)
SPARK = (255, 236, 120, 255)

DESK_Y = 37                 # borde de la mesa
KB_X0, KB_X1 = 12, 45       # teclado
MS_X = 52                   # mouse


def scene(paw_l="rest", paw_r="mouse", lit=None, blink=False, tail=0.0, bob=0.0,
          click=False, ear=0):
    cv = cm.Canvas()
    by = bob
    # cola por detrás, asoma a la derecha
    for i in range(10):
        u = i / 9
        x = 20 - 7 * u - 2 * math.sin(tail + u * 2)
        y = 32 - 14 * u + 2 * math.cos(tail * 0.7 + u * 3)
        cv.ellipse(x, y + by, 1.6, 1.6, FUR_D if i in (3, 7) else FUR)
    # cuerpo
    cv.ellipse(32, 31 + by, 11, 9, FUR)
    cv.ellipse(32, 33 + by, 6.5, 6, CREAM)
    # mesa
    for x in range(W):
        for y in range(DESK_Y, DESK_Y + 6):
            c = WOOD_L if y == DESK_Y else (WOOD_D if y >= DESK_Y + 4 else WOOD)
            cv.put(x, y, c, "desk")
    for x in range(3, W, 11):                       # vetas
        cv.put(x, DESK_Y + 2, WOOD_D, "fx")
        cv.put(x + 1, DESK_Y + 2, WOOD_D, "fx")
    # teclado (visto de frente, un poco inclinado)
    for x in range(KB_X0, KB_X1 + 1):
        for y in range(DESK_Y - 6, DESK_Y + 1):
            cv.put(x, y, KB, "kb")
    for row in range(3):
        for k in range(8):
            kx = KB_X0 + 1 + k * 4 + (row % 2)
            ky = DESK_Y - 5 + row * 2
            on = lit is not None and (k, row) == lit
            col = LIT if on else KEY
            cv.put(kx, ky, col, "fx")
            cv.put(kx + 1, ky, col, "fx")
            cv.put(kx + 2, ky, col if on else KEY_D, "fx")
            if on:                                       # la tecla brilla
                for dx in (-1, 3):
                    cv.put(kx + dx, ky, SPARK, "fx")
    # mouse
    cv.ellipse(MS_X, DESK_Y - 2, 3.6, 2.8, MOUSE, "kb")
    cv.put(MS_X, DESK_Y - 3, MOUSE_D if not click else LIT, "fx")
    cv.put(MS_X, DESK_Y - 2, MOUSE_D, "fx")
    for i in range(4):                               # cable
        cv.put(MS_X - 1 - i, DESK_Y - 4 - (i % 2), MOUSE_D, "fx")
    # patas
    def paw(x, y):
        cv.ellipse(x, y, 2.6, 2.2, FUR)
        cv.ellipse(x, y + 0.8, 2, 1.2, CREAM)
        cv.put(x - 1, y + 1, FUR_D, "fx")
        cv.put(x + 1, y + 1, FUR_D, "fx")
    # pata izquierda (de la pantalla): sobre la izquierda del teclado
    def arm(x0, y0, x1, y1):
        for i in range(9):
            u = i / 8
            cv.ellipse(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, 2, 2, FUR)
    lx, ly = 19, (DESK_Y - 5 if paw_l == "down" else DESK_Y - 9)
    arm(24, 28 + by, lx, ly)
    paw(lx, ly)
    # pata derecha: en el mouse, o pulsando la derecha del teclado
    if paw_r in ("mouse", "click"):
        rx, ry = MS_X, DESK_Y - (3 if paw_r == "click" else 5)
    else:
        rx, ry = 38, DESK_Y - 5
    arm(40, 28 + by, rx, ry)
    paw(rx, ry)
    # cabeza
    hx, hy = 32, 17 + by
    cv.tri([(hx - 10, hy - 3), (hx - 8 - ear, hy - 13), (hx - 2, hy - 7)], FUR)
    cv.tri([(hx + 2, hy - 7), (hx + 8 + ear, hy - 13), (hx + 10, hy - 3)], FUR)
    cv.tri([(hx - 8, hy - 5), (hx - 7.5 - ear, hy - 10), (hx - 4, hy - 6.5)], NOSE)
    cv.tri([(hx + 4, hy - 6.5), (hx + 7.5 + ear, hy - 10), (hx + 8, hy - 5)], NOSE)
    cv.ellipse(hx, hy, 11, 8.5, FUR)
    cv.ellipse(hx, hy + 4, 6, 3.4, CREAM)
    for sx in (-2, 0, 2):                                # rayas de la frente
        cv.put(hx + sx, hy - 7, FUR_D)
        cv.put(hx + sx, hy - 6, FUR_D)
    cv.ellipse(hx - 6, hy - 4, 3, 1, FUR_L)
    for ex in (hx - 5, hx + 4):                          # ojos
        if blink:
            cv.put(ex, hy, PUPIL)
            cv.put(ex + 1, hy, PUPIL)
            cv.put(ex - 1, hy - 1, PUPIL, "fx")
            cv.put(ex + 2, hy - 1, PUPIL, "fx")
        else:
            for dy in (-1, 0, 1):
                cv.put(ex, hy + dy, EYE)
                cv.put(ex + 1, hy + dy, EYE)
            cv.put(ex, hy, PUPIL)
            cv.put(ex + 1, hy, PUPIL)
            cv.put(ex + 1, hy - 1, PUPIL)
            cv.put(ex, hy - 1, WHITE, "fx")
    cv.put(hx, hy + 3, NOSE)
    cv.put(hx - 1, hy + 3, NOSE)
    cv.put(hx - 2, hy + 5, PUPIL, "fx")                   # boquita «w»
    cv.put(hx - 1, hy + 4, PUPIL, "fx")
    cv.put(hx, hy + 5, PUPIL, "fx")
    cv.put(hx + 1, hy + 4, PUPIL, "fx")
    for k in (-1, 1):                                    # bigotes
        for s in (-1, 1):
            cv.put(hx + s * 12, hy + 3 + k, WHITE, "fx")
            cv.put(hx + s * 13, hy + 3 + 2 * k, WHITE, "fx")
    cv.put(hx - 7, hy + 3, (246, 160, 160, 255), "fx")   # mejillas
    cv.put(hx + 7, hy + 3, (246, 160, 160, 255), "fx")
    if click:                                            # destello del clic
        for dx, dy in ((0, -6), (-3, -5), (3, -5), (-4, -2), (4, -2)):
            cv.put(MS_X + dx, DESK_Y - 4 + dy, SPARK, "fx")
    return cv.image([])


def frames():
    P = {"default": [], "key_left": [], "key_right": [], "click": []}
    for i in range(8):
        P["default"].append(scene(tail=i / 8 * 2 * math.pi, blink=(i == 6),
                                  bob=1 if i in (3, 4) else 0))
    P["key_left"] = [scene(paw_l="down", lit=(1, 1), ear=1, bob=1),
                     scene(paw_l="down", lit=(2, 0), ear=1, bob=1)]
    P["key_right"] = [scene(paw_r="key", lit=(5, 1), ear=1, bob=1),
                      scene(paw_r="key", lit=(6, 0), ear=1, bob=1)]
    P["click"] = [scene(paw_r="click", click=True, ear=1, bob=1),
                  scene(paw_r="mouse")]
    return P


def pack(path):
    P = frames()
    meta = {"format": "animalinux-pack", "version": 1, "name": "Gato tecleador",
            "author": "AnimaLinux", "fps": 10, "poses": list(P), "type": "counter",
            "counter": "both", "show_key": True}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mascot.json", json.dumps(meta, indent=2, ensure_ascii=False))
        for name, ims in P.items():
            for i, im in enumerate(ims):
                b = io.BytesIO()
                im.resize((W * UP, H * UP), Image.NEAREST).save(b, "PNG")
                z.writestr(f"poses/{name}/frame_{i:04d}.png", b.getvalue())


def sheet(path, k=6):
    P = frames()
    cols = max(len(v) for v in P.values())
    s = Image.new("RGBA", (cols * W * k, len(P) * H * k), (70, 78, 100, 255))
    for r, ims in enumerate(P.values()):
        for c, im in enumerate(ims):
            s.alpha_composite(im.resize((W * k, H * k), Image.NEAREST), (c * W * k, r * H * k))
    s.save(path)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--sheet":
        sheet(Path(sys.argv[2]) / "keycat_sheet.png", 4)
    elif len(sys.argv) > 2 and sys.argv[1] == "--pack":
        pack(sys.argv[2])
