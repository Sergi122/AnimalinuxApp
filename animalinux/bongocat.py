"""
Importar modelos de BongoCat (github.com/ayangweb/BongoCat) como mascotas
«Contador» de AnimaLinux.

Un modelo de BongoCat es una carpeta así:

    keyboard/
        cat.model3.json, *.moc3 …     ← el cuerpo en Live2D (no se usa)
        resources/
            cover.png                 ← el dibujo completo en reposo
            background.png            ← mesa + teclado, sin gato
            left-keys/KeyA.png …      ← la pata pulsando CADA tecla
            right-keys/UpArrow.png …

Los nombres de las teclas (KeyA, Num1, Space…) son los mismos que usa
AnimaLinux en keys/ (ver core/counter.py), así que cada tecla que pulses
muestra su dibujo. El cuerpo es Live2D, que no tiene motor libre para Linux:
se usa cover.png como cuadro quieto (la pata de la tecla tapa la levantada).

También vale la carpeta «models» entera (standard/, keyboard/, gamepad/):
importa uno por modelo.
"""
import shutil
from pathlib import Path

from PIL import Image

from .i18n import tr

KEY_DIRS = ("left-keys", "right-keys")


def _res(folder):
    folder = Path(folder)
    for d in (folder / "resources", folder):
        if any((d / k).is_dir() for k in KEY_DIRS) and \
                ((d / "cover.png").is_file() or (d / "background.png").is_file()):
            return d
    return None


def _candidates(folder):
    folder = Path(folder)
    if _res(folder):
        return [folder]
    if not folder.is_dir():
        return []
    return [d for d in sorted(folder.iterdir()) if d.is_dir() and _res(d)]


def is_gamepad(model):
    """El modelo «gamepad» dibuja botones de mando (DpadUp, South…), no
    teclas: AnimaLinux solo escucha teclado y mouse, así que nunca se movería."""
    from .core.counter import KEY_NAMES
    res = _res(model)
    known = set(KEY_NAMES.values())
    stems = {f.stem for kd in KEY_DIRS if (res / kd).is_dir() for f in (res / kd).glob("*.png")}
    return bool(stems) and not (stems & known)


def models(folder):
    """Carpetas de modelo (de teclado) dentro de folder (ella misma o sus hijas)."""
    return [d for d in _candidates(folder) if not is_gamepad(d)]


def skipped(folder):
    """Modelos que se dejan fuera (los de mando)."""
    return [d for d in _candidates(folder) if is_gamepad(d)]


def is_bongocat(folder):
    return bool(_candidates(folder))


def edge_fade(im, px=40):
    """Máscara que desvanece los bordes donde el dibujo toca el lienzo.

    Los modelos de BongoCat se pintan para una ventana con fondo: la mesa y
    el cuerpo llegan al borde del lienzo y, sobre el escritorio transparente,
    se veían cortados en seco. Devuelve una máscara «L» (o None si no hace
    falta) para multiplicar el alfa del dibujo y de cada tecla."""
    from PIL import ImageChops, ImageStat
    a = im.getchannel("A")
    w, h = im.size
    px = max(4, min(px, w // 6, h // 6))
    sides = {
        "l": a.crop((0, 0, 1, h)), "r": a.crop((w - 1, 0, w, h)),
        "t": a.crop((0, 0, w, 1)), "b": a.crop((0, h - 1, w, h)),
    }
    cut = [k for k, c in sides.items() if (ImageStat.Stat(c).mean[0] if c.width * c.height else 0) > 40]
    if not cut:
        return None
    mask = Image.new("L", (w, h), 255)
    for k in cut:
        horiz = k in ("l", "r")
        n = w if horiz else h
        ramp = [255] * n
        for i in range(px):
            v = int(255 * (i / px) ** 1.5)
            ramp[i if k in ("l", "t") else n - 1 - i] = v
        if horiz:
            g = Image.new("L", (w, 1)); g.putdata(ramp); g = g.resize((w, h))
        else:
            g = Image.new("L", (1, h)); g.putdata(ramp); g = g.resize((w, h))
        mask = ImageChops.multiply(mask, g)
    return mask


def apply_fade(im, mask):
    from PIL import ImageChops
    if mask is None or mask.size != im.size:
        return im
    im = im.copy()
    im.putalpha(ImageChops.multiply(im.getchannel("A"), mask))
    return im


def split_raised_paw(cover, side="right"):
    """Separa la pata levantada (la de las almohadillas rosadas a la derecha)
    del dibujo quieto de un modelo de BongoCat: (base_sin_pata, solo_pata) o None."""
    im = cover.convert("RGBA")
    w, h = im.size
    px = im.load()
    xr = range(w // 2, w) if side == "right" else range(0, w // 2)
    pink = [(x, y) for y in range(h) for x in xr
            if px[x, y][3] > 200 and px[x, y][0] > 200 and 60 < px[x, y][1] < 175
            and 70 < px[x, y][2] < 190 and px[x, y][0] - px[x, y][1] > 60]
    if len(pink) < 40:
        return None
    xs = [p[0] for p in pink]
    ys = [p[1] for p in pink]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    pw, ph = x1 - x0, y1 - y0
    if pw > w * 0.25 or ph > h * 0.35:
        return None
    # caja de la pata: alrededor de las almohadillas, sin bajar más que ellas
    bx0, bx1 = int(x0 - pw * 0.9), int(x1 + pw * 0.9)
    by0, by1 = int(y0 - ph * 1.6), int(y1)
    def dark(p):
        return p[3] > 128 and (p[0] + p[1] + p[2]) < 300
    # el contorno oscuro de la pata: el arco encima de las almohadillas
    cx = (x0 + x1) // 2
    start = None
    for y in range(y0, max(0, by0) - 1, -1):
        if dark(px[cx, y]):
            start = (cx, y)
            break
    if start is None:
        return None
    arc, st = set(), [start]
    while st:
        x, y = st.pop()
        if (x, y) in arc or not (bx0 <= x <= bx1 and by0 <= y <= by1) or not (0 <= x < w and 0 <= y < h):
            continue
        if not dark(px[x, y]):
            continue
        arc.add((x, y))
        st += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1), (x + 1, y + 1), (x - 1, y - 1), (x + 1, y - 1), (x - 1, y + 1)]
    if len(arc) < 30 or len(arc) > pw * ph * 3:
        return None
    from PIL import ImageFilter
    m = Image.new("L", (w, h))
    mp = m.load()
    for (x, y) in arc | set(pink):
        mp[x, y] = 255
    m = m.filter(ImageFilter.MaxFilter(7))
    mp = m.load()
    base = im.copy()
    bp = base.load()
    fur = (255, 255, 255, 255)
    for y in range(max(0, by0 - 3), min(h, by1 + 1)):
        for x in range(max(0, bx0 - 3), min(w, bx1 + 4)):
            if mp[x, y] and bp[x, y][3] > 0:
                bp[x, y] = fur
    for y in range(max(0, y0 - 4), min(h, y1 + 5)):        # restos rosados del borde de las almohadillas
        for x in range(max(0, x0 - 4), min(w, x1 + 5)):
            p = bp[x, y]
            if p[3] > 0 and p[0] - p[2] > 12 and p[0] > 150:
                bp[x, y] = fur
    _close_head_outline(im, base, arc, pink, (bx0, by0, bx1, by1), side)
    paw = Image.new("RGBA", (w, h))
    pp = paw.load()
    for y in range(max(0, by0), min(h, by1 + 1)):
        for x in range(max(0, bx0), min(w, bx1 + 1)):
            if px[x, y] != bp[x, y]:
                pp[x, y] = px[x, y]
    return base, paw


def _close_head_outline(cover, base, arc, pink, box, side):
    """Si la pata asoma FUERA de la cabeza (modelo «keyboard»), al quitarla
    quedaba una mancha blanca sin contorno. El contorno de la cabeza que la
    pata tapaba se aproxima con una recta: del punto donde la cabeza entra
    bajo la pata hasta el pie del arco por fuera; lo de fuera queda
    transparente y la recta se pinta con el color del contorno."""
    from PIL import ImageDraw
    w, h = cover.size
    px = cover.load()
    bx0, by0, bx1, by1 = box
    ys = [p[1] for p in pink]
    pad_top = min(ys)

    def dark(p):
        return p[3] > 128 and (p[0] + p[1] + p[2]) < 300
    near = set()
    for (x, y) in arc:
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                q = (x + dx, y + dy)
                if q not in arc and 0 <= q[0] < w and 0 <= q[1] < h and dark(px[q]):
                    near.add(q)
    # la cabeza entra por arriba, del lado del cuerpo (hacia el centro)
    inner = (lambda q: q[0] > (bx0 + bx1) / 2) if side == "left" else (lambda q: q[0] < (bx0 + bx1) / 2)
    cand = [q for q in near if q[1] < pad_top and inner(q)]
    if len(cand) < 3:
        return                                   # la pata está dentro del cuerpo: nada que cerrar
    e = min(cand, key=lambda q: q[1])            # el punto más alto donde se junta
    # el pie del arco por fuera (lado contrario al cuerpo)
    outer = [q for q in arc if not inner(q)]
    if not outer:
        return
    b = max(outer, key=lambda q: (q[1], -q[0] if side == "left" else q[0]))
    ex, ey = e
    bx, by = b

    def outside(x, y):                           # del lado de fuera de la recta E→B
        cross = (bx - ex) * (y - ey) - (by - ey) * (x - ex)
        return cross > 0 if side == "left" else cross < 0
    bp = base.load()
    for y in range(max(0, by0 - 3), min(h, by1 + 1)):
        for x in range(max(0, bx0 - 3), min(w, bx1 + 4)):
            if bp[x, y] != px[x, y] or (bp[x, y][3] > 0 and sum(bp[x, y][:3]) > 600):
                if outside(x, y) and y >= ey - 2:
                    bp[x, y] = (0, 0, 0, 0)
    col = min((px[q] for q in arc), key=lambda c: c[0] + c[1] + c[2])
    thick = 4
    ImageDraw.Draw(base).line([(ex, ey), (bx, by)], fill=col, width=thick)


def _import_one(library, model, fps=8, name=None):
    from .core import counter as _counter
    from .core import image_processor as importer
    res = _res(model)
    base = res / "cover.png"
    if not base.is_file():
        base = res / "background.png"
    im = Image.open(base).convert("RGBA")
    w, h = im.size
    fade = edge_fade(im)                     # sin cortes secos en el borde del lienzo
    im = apply_fade(im, fade)
    aid = library.new_id()
    fd = library.frames_dir(aid)
    fd.mkdir(parents=True, exist_ok=True)
    # la pata levantada de cada lado va en su capa: se esconde mientras se ve
    # el dibujo de una tecla de ese lado (si no, el gato tendría dos patas)
    extra_poses = []
    for side, pose in (("right", "paw"), ("left", "paw_idle_left")):
        try:
            sp = split_raised_paw(im, side)
        except Exception:  # noqa: BLE001
            sp = None
        if sp is not None:
            im, layer = sp
            (fd / pose).mkdir(exist_ok=True)
            layer.save(fd / pose / "frame_0000.png")
            extra_poses.append(pose)
    im.save(fd / "frame_0000.png")
    importer.ensure_flipped(fd)
    keys = fd / _counter.KEYS_DIR
    keys.mkdir(exist_ok=True)
    names = []
    sides = {}
    for kd in KEY_DIRS:
        for f in sorted((res / kd).glob("*.png")) if (res / kd).is_dir() else ():
            try:
                k = Image.open(f).convert("RGBA")
            except Exception:  # noqa: BLE001
                continue
            if k.size != (w, h):                 # mismo lienzo que el dibujo
                c = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                c.alpha_composite(k.crop((0, 0, min(w, k.width), min(h, k.height))))
                k = c
            apply_fade(k, fade).save(keys / f.name)
            if f.stem not in names:
                names.append(f.stem)
            # left-keys = la mano izquierda DEL GATO, que en el dibujo queda a la derecha
            sides[f.stem] = "right" if kd.startswith("left") else "left"
    if not names:
        shutil.rmtree(fd, ignore_errors=True)
        raise RuntimeError(tr("El modelo de BongoCat no trae dibujos de teclas."))
    title = name or ("BongoCat · " + model.name)
    library.add(aid, title, 1, w, h)
    library.update(aid, fps=fps, poses=["default"] + extra_poses, mode="counter", counter="keys",
                   show_key=False, key_images=names, key_sides=sides, author="BongoCat (ayangweb)")
    return aid, title


def import_bongocat(library, folder, fps=8, name=None):
    """[(anim_id, nombre)] — uno por modelo encontrado."""
    found = models(folder)
    if not found:
        if skipped(folder):
            raise RuntimeError(tr("Ese modelo de BongoCat es para mando (gamepad); AnimaLinux solo escucha el teclado y el mouse."))
        raise RuntimeError(tr("No es un modelo de BongoCat."))
    return [_import_one(library, m, fps, name if len(found) == 1 else None) for m in found]
