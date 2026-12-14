"""
Mascota «Contador» de ejemplo: un gato naranja pixel art acechando a un ratón.

    default  el gato agazapado mueve la cola; el ratón olfatea delante
    click    cada clic: el gato BAJA LA PATA, el ratón da un brinco («!») y sale
             corriendo; si no haces más clics termina de huir, el gato mira su
             pata vacía y el ratón se asoma otra vez

Cuenta los clics del mouse (solo tiene pose «click»).

    python tools/pets/catmouse.py --sheet DIR     → hoja de revisión (x6)
    python tools/pets/catmouse.py --pack ARCHIVO  → .alpack para importarlo
    python tools/pets/catmouse.py DIR             → carpeta default/ + click/

Dibujado a 1x en una rejilla de 62×30 y exportado a 3x con vecino más cercano
(los píxeles quedan nítidos al mostrarse en el escritorio).
"""
import json
import math
import sys
import zipfile
from pathlib import Path

from PIL import Image

W, H = 62, 30
GROUND = 27
UP = 3                    # escala de exportación

OUT = (44, 30, 40, 255)
FUR = (236, 150, 66, 255)
FUR_D = (196, 108, 46, 255)
FUR_L = (252, 196, 116, 255)
CREAM = (252, 230, 196, 255)
EYE = (126, 206, 92, 255)
PUPIL = (30, 26, 34, 255)
NOSE = (240, 128, 146, 255)
M_FUR = (158, 156, 174, 255)
M_D = (116, 114, 134, 255)
M_EAR = (240, 160, 176, 255)
WHITE = (255, 255, 255, 255)
BANG = (255, 214, 64, 255)
DUST = (214, 206, 196, 255)
SHADOW = (20, 16, 30, 70)


class Canvas:
    def __init__(self):
        self.px = {}          # (x, y) -> color (capa de color, sin contorno)
        self.tag = {}         # (x, y) -> "cat" | "mouse" | "fx" (para el contorno)

    def put(self, x, y, c, tag="cat"):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < W and 0 <= y < H:
            self.px[(x, y)] = c
            self.tag[(x, y)] = tag

    def ellipse(self, cx, cy, rx, ry, c, tag="cat"):
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                    self.put(x, y, c, tag)

    def tri(self, pts, c, tag="cat"):
        (x0, y0), (x1, y1), (x2, y2) = pts
        for y in range(int(min(y0, y1, y2)), int(max(y0, y1, y2)) + 1):
            for x in range(int(min(x0, x1, x2)), int(max(x0, x1, x2)) + 1):
                px, py = x + 0.5, y + 0.5
                d1 = (px - x1) * (y0 - y1) - (x0 - x1) * (py - y1)
                d2 = (px - x2) * (y1 - y2) - (x1 - x2) * (py - y2)
                d3 = (px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)
                if not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0)):
                    self.put(x, y, c, tag)

    def image(self, shadows=()):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for (sx, sy, rx) in shadows:                         # sombras en el suelo
            for x in range(int(sx - rx), int(sx + rx) + 1):
                if 0 <= x < W:
                    im.putpixel((x, sy), SHADOW)
                    if abs(x - sx) < rx * 0.7 and sy + 1 < H:
                        im.putpixel((x, sy + 1), SHADOW)
        # contorno: todo píxel vacío junto a uno pintado (4 vecinos)
        for (x, y), tag in list(self.tag.items()):
            if tag == "fx":
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                q = (x + dx, y + dy)
                if q not in self.px and 0 <= q[0] < W and 0 <= q[1] < H:
                    im.putpixel(q, OUT)
        for (x, y), c in self.px.items():
            im.putpixel((x, y), c)
        return im


# ── el gato (mira a la izquierda) ─────────────────────────────────────────
def cat(cv, t=0.0, paw="rest", look=0, tail=0.0, blink=False, crouch=0.0):
    """paw: rest | up | slam ; look: -1 izquierda, 0 frente ; tail: -1..1."""
    by = 21 + crouch
    # cola: arco que sube por detrás y se mece
    for i in range(11):
        u = i / 10
        a = math.radians(-70 + 120 * u + 25 * tail * u)
        x = 49 + 4 * math.cos(math.radians(-20)) + 6 * math.sin(a) * u + 2 * u
        y = by - 1 - 9 * u + 2 * math.cos(a) * u
        cv.ellipse(x, y, 1.6, 1.6, FUR_D if i % 4 == 3 else FUR)
    # cuerpo y anca
    cv.ellipse(39, by, 10.5, 5.5, FUR)
    cv.ellipse(45.5, by - 0.5, 5.5, 5.8, FUR)
    cv.ellipse(39, by + 2.5, 8, 2.6, CREAM)                   # panza
    for sx in (36, 40, 44):                                   # rayas
        for k in range(3):
            cv.put(sx + (k == 2), by - 5 + k, FUR_D)
    cv.ellipse(42, by - 3.2, 6, 1.2, FUR_L)                   # brillo del lomo
    # pata trasera
    cv.ellipse(47, GROUND - 1.2, 3.2, 1.4, FUR)
    cv.put(45, GROUND - 1, FUR_D)
    # pata delantera
    if paw == "rest":
        cv.ellipse(30, GROUND - 2.5, 1.6, 2.6, FUR)
        cv.ellipse(29, GROUND - 1, 2.4, 1.2, CREAM)
    elif paw == "up":
        cv.ellipse(28, by - 4, 1.6, 3.2, FUR)
        cv.ellipse(26.5, by - 7, 2.4, 1.6, CREAM)
    else:                                                     # slam: estirada hacia el ratón
        for i in range(6):
            cv.ellipse(30 - 2 * i, GROUND - 3 + i * 0.3, 1.7, 1.7, FUR)
        cv.ellipse(19, GROUND - 1, 2.8, 1.3, CREAM)
    # cabeza
    hx, hy = 27, by - 4
    cv.tri([(hx - 5, hy - 2), (hx - 3.5, hy - 9), (hx - 0.5, hy - 4)], FUR)      # oreja izq.
    cv.tri([(hx + 1, hy - 4), (hx + 3.5, hy - 9), (hx + 5, hy - 2)], FUR)        # oreja der.
    cv.tri([(hx - 3.6, hy - 4), (hx - 3.4, hy - 7), (hx - 1.8, hy - 4.5)], NOSE)
    cv.tri([(hx + 2.4, hy - 4.5), (hx + 3.4, hy - 7), (hx + 3.8, hy - 4)], NOSE)
    cv.ellipse(hx, hy, 6.2, 5.2, FUR)
    cv.ellipse(hx - 2.4, hy + 2.2, 3.4, 2.2, CREAM)                             # hocico
    cv.ellipse(hx + 2.5, hy - 3.2, 2.5, 0.9, FUR_L)
    cv.put(hx - 4, hy + 1, NOSE)
    cv.put(hx - 5, hy + 1, NOSE)
    for ex in (hx - 3, hx + 1):                                                  # ojos
        if blink:
            cv.put(ex, hy - 1, PUPIL)
            cv.put(ex + 1, hy - 1, PUPIL)
        else:
            cv.put(ex, hy - 2, EYE)
            cv.put(ex + 1, hy - 2, EYE)
            cv.put(ex, hy - 1, EYE)
            cv.put(ex + 1, hy - 1, EYE)
            cv.put(ex + (0 if look < 0 else 1), hy - 2 + (1 if look <= 0 else 0), PUPIL)
            cv.put(ex + (0 if look < 0 else 1), hy - 1, PUPIL)
    # bigotes
    for k in (-1, 1):
        cv.put(hx - 7, hy + 1 + k, WHITE, "fx")
        cv.put(hx - 8, hy + 1 + 2 * k, WHITE, "fx")


# ── el ratón ─────────────────────────────────────────────────────────────
def mouse(cv, x, face=1, hop=0, sniff=0, legs=0):
    """x = centro del cuerpo; face 1 = mira a la derecha (al gato)."""
    y = GROUND - 2.4 - hop
    f = face
    # cola
    for i in range(7):
        tx = x - f * (3 + i)
        ty = y + 1 - (i * 0.35) + (0.6 * math.sin(i + sniff)) if i > 2 else y + 1
        cv.put(tx, ty, M_EAR, "mouse")
    cv.ellipse(x, y, 3.4, 2.4, M_FUR, "mouse")
    cv.ellipse(x - f * 0.5, y + 1.2, 2.4, 1, M_D, "mouse")
    cv.ellipse(x + f * 3.3, y - 0.3, 2, 1.7, M_FUR, "mouse")      # cabeza
    cv.put(x + f * 5.2 + (f * 0.6 if sniff else 0), y, NOSE, "mouse")
    cv.ellipse(x + f * 1.8, y - 2.6, 1.4, 1.4, M_FUR, "mouse")    # oreja
    cv.put(x + f * 1.8, y - 2.6, M_EAR, "mouse")
    cv.put(x + f * 3.8, y - 0.8, PUPIL, "mouse")                  # ojo
    # patitas
    for k, lx in enumerate((x - f * 1.5, x + f * 1.5)):
        lift = (legs and (k % 2 == legs % 2))
        cv.put(lx, GROUND - 1 - lift, M_D, "mouse")


def bang(cv, x, y):
    for k in range(3):
        cv.put(x, y + k, BANG, "fx")
    cv.put(x, y + 4, BANG, "fx")


def dust(cv, x, k):
    for i in range(3):
        cv.put(x + i * 2 + k, GROUND - 1 - (i % 2) - k * 0.5, DUST, "fx")


# ── poses ────────────────────────────────────────────────────────────────
def frames():
    P = {"default": [], "click": []}
    # quieto: la cola se mece, el ratón olfatea; un parpadeo
    for i in range(8):
        cv = Canvas()
        mouse(cv, 11 + (1 if i in (3, 4) else 0), sniff=i % 2, hop=0)
        cat(cv, tail=math.sin(i / 8 * 2 * math.pi), look=-1, blink=(i == 5),
            crouch=0.4 * (i in (2, 3, 4)))
        P["default"].append(cv.image([(39, GROUND, 13), (12, GROUND, 4)]))
    # clic: zarpazo, el ratón brinca y huye, la pata vacía, se asoma
    steps = [
        dict(paw="slam", mx=12, mhop=3, mface=1, bang=True, crouch=-0.6),
        dict(paw="slam", mx=7, mhop=1, mface=-1, legs=1, dust=1),
        dict(paw="slam", mx=1, mhop=0, mface=-1, legs=2, dust=2),
        dict(paw="rest", mx=None, look=-1),
        dict(paw="rest", mx=None, look=0, blink=True),
        dict(paw="rest", mx=-1, mface=1, look=-1),
    ]
    for i, s in enumerate(steps):
        cv = Canvas()
        if s.get("mx") is not None:
            mouse(cv, s["mx"], face=s.get("mface", 1), hop=s.get("mhop", 0), legs=s.get("legs", 0))
        if s.get("bang"):
            bang(cv, 14, 13)
        if s.get("dust"):
            dust(cv, 10 + 4 * s["dust"], s["dust"])
        cat(cv, paw=s["paw"], look=s.get("look", -1), tail=0.8 if i < 3 else -0.3 * (i % 2),
            blink=s.get("blink", False), crouch=s.get("crouch", 0))
        sh = [(39, GROUND, 13)]
        if s.get("mx") is not None and s["mx"] > 0:
            sh.append((s["mx"], GROUND, 3))
        P["click"].append(cv.image(sh))
    return P


def export(out_dir):
    out = Path(out_dir)
    P = frames()
    for name, ims in P.items():
        d = out if name == "default" else out / name
        d.mkdir(parents=True, exist_ok=True)
        for f in d.glob("frame_*.png"):
            f.unlink()
        for i, im in enumerate(ims):
            im.resize((W * UP, H * UP), Image.NEAREST).save(d / f"frame_{i:04d}.png")
    return list(P)


def pack(path):
    P = frames()
    meta = {"format": "animalinux-pack", "version": 1, "name": "Gato cazador",
            "author": "AnimaLinux", "fps": 10, "poses": list(P), "type": "counter",
            "counter": "clicks", "show_key": False}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mascot.json", json.dumps(meta, indent=2, ensure_ascii=False))
        import io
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
        sheet(Path(sys.argv[2]) / "catmouse_sheet.png")
    elif len(sys.argv) > 2 and sys.argv[1] == "--pack":
        pack(sys.argv[2])
    else:
        print(export(sys.argv[1] if len(sys.argv) > 1 else "out_catmouse"))
