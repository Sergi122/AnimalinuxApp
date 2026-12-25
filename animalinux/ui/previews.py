"""
Miniaturas animadas de la ventana principal.

Un solo reloj para todas, así se repintan juntas; solo se mueven las que se ven
y mientras la ventana está activa, y sus cuadros se guardan al tamaño de la
miniatura. Antes cada tarjeta tenía su temporizador y sus cuadros enteros: con
28 mascotas, la ventana abierta ocupaba un núcleo completo sin tarjeta gráfica
(y en Windows, siempre).
"""
import hashlib
import os
import time
from pathlib import Path

from gi.repository import Gdk, GLib, Gtk

# sin tarjeta gráfica cada repintado de la ventana cuesta mucho más
TICK_MS = 200 if os.environ.get("GSK_RENDERER") == "cairo" else 100
MAX_FRAMES = 60


def texture(path, box):
    """PNG → textura de `box` px como mucho. Los sprites chicos se amplían por
    un número entero, sin suavizar: así se ven sus píxeles y no una mancha."""
    try:
        from PIL import Image
        im = Image.open(path)
        k = box // max(im.size)
        if k == 1:
            return Gdk.Texture.new_from_filename(str(path))
        im = im.convert("RGBA")
        if k > 1:
            im = im.resize((im.width * k, im.height * k), Image.NEAREST)
        else:
            im.thumbnail((box, box), Image.LANCZOS)
        return Gdk.MemoryTexture.new(im.width, im.height, Gdk.MemoryFormat.R8G8B8A8,
                                     GLib.Bytes.new(im.tobytes()), im.width * 4)
    except Exception:  # noqa: BLE001
        return None


class _Item:
    def __init__(self, pic, files, textures, fps, box):
        self.pic, self.files, self.tex = pic, files, textures
        self.fps, self.box = fps, box
        self.t0 = time.monotonic()
        self.shown = None

    def load(self):
        seen = {}
        self.tex = []
        for f in self.files:
            try:
                key = hashlib.md5(Path(f).read_bytes(), usedforsecurity=False).digest()
            except OSError:
                continue
            if key not in seen:
                seen[key] = texture(f, self.box)
            if seen[key] is not None:
                self.tex.append(seen[key])

    def step(self, now):
        if len(self.tex) < 2:
            return
        t = self.tex[int((now - self.t0) * self.fps) % len(self.tex)]
        if t is not self.shown:
            self.shown = t
            self.pic.set_paintable(t)


class Previews:
    def __init__(self, window):
        self._win = window
        self._items = []
        self._id = 0
        window.connect("notify::is-active", lambda *_: self._update())

    def add(self, pic, size, fps, files=(), textures=None):
        """`files`: PNG de los cuadros (se cargan cuando la tarjeta se ve);
        `textures`: ya hechos."""
        box = size * max(1, self._win.get_scale_factor())
        files = list(files)[:MAX_FRAMES]
        first = textures[0] if textures else texture(files[0], box) if files else None
        if first is None:
            return
        pic.set_paintable(first)
        if len(textures or files) > 1:
            self._items.append(_Item(pic, files, textures, max(1, int(fps)), box))
            self._update()

    def clear(self):
        self._items = []
        self._update()

    def _update(self):
        want = bool(self._items) and self._win.is_active()
        if want and not self._id:
            self._id = GLib.timeout_add(TICK_MS, self._tick)
        elif not want and self._id:
            GLib.source_remove(self._id)
            self._id = 0

    @staticmethod
    def _visible(pic):
        if not pic.get_mapped():
            return False
        sw = pic.get_ancestor(Gtk.ScrolledWindow)
        if sw is None:
            return True
        ok, r = pic.compute_bounds(sw)
        return ok and r.get_y() < sw.get_height() and r.get_y() + r.get_height() > 0

    def _tick(self):
        now, loaded = time.monotonic(), False
        for it in self._items:
            if not self._visible(it.pic):
                continue
            if it.tex is None:            # de una en una, para no dar tirones
                if loaded:
                    continue
                it.load()
                loaded = True
            it.step(now)
        return True
