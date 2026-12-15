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


def models(folder):
    """Carpetas de modelo dentro de folder (ella misma o sus hijas)."""
    folder = Path(folder)
    if _res(folder):
        return [folder]
    if not folder.is_dir():
        return []
    return [d for d in sorted(folder.iterdir()) if d.is_dir() and _res(d)]


def is_bongocat(folder):
    return bool(models(folder))


def _import_one(library, model, fps=8, name=None):
    from .core import counter as _counter
    from .core import image_processor as importer
    res = _res(model)
    base = res / "cover.png"
    if not base.is_file():
        base = res / "background.png"
    im = Image.open(base).convert("RGBA")
    w, h = im.size
    aid = library.new_id()
    fd = library.frames_dir(aid)
    fd.mkdir(parents=True, exist_ok=True)
    im.save(fd / "frame_0000.png")
    importer.ensure_flipped(fd)
    keys = fd / _counter.KEYS_DIR
    keys.mkdir(exist_ok=True)
    names = []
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
            k.save(keys / f.name)
            if f.stem not in names:
                names.append(f.stem)
    if not names:
        shutil.rmtree(fd, ignore_errors=True)
        raise RuntimeError(tr("El modelo de BongoCat no trae dibujos de teclas."))
    title = name or ("BongoCat · " + model.name)
    library.add(aid, title, 1, w, h)
    library.update(aid, fps=fps, poses=["default"], mode="counter", counter="keys",
                   show_key=False, key_images=names, author="BongoCat (ayangweb)")
    return aid, title


def import_bongocat(library, folder, fps=8, name=None):
    """[(anim_id, nombre)] — uno por modelo encontrado."""
    found = models(folder)
    if not found:
        raise RuntimeError(tr("No es un modelo de BongoCat."))
    return [_import_one(library, m, fps, name if len(found) == 1 else None) for m in found]
