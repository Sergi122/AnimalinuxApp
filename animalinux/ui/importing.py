"""
Traer mascotas de fuera: un GIF, un vídeo, una foto, una hoja de sprites, una
carpeta con dibujos o un pack .alpack. Lo usan «Crear» y soltar archivos sobre
la ventana. Antes de convertir una imagen se enseña y se pregunta qué hacer con
su fondo.
"""
import os
import threading

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from .. import spritesheet  # noqa: E402
from ..core import components  # noqa: E402
from ..core import counter as _counter  # noqa: E402
from ..core import image_processor as importer  # noqa: E402
from ..i18n import N_, tr  # noqa: E402
from ..mainloop import on_main  # noqa: E402
from . import guide_widgets as gw  # noqa: E402
from . import kit  # noqa: E402
from .previews import Previews  # noqa: E402

VIDEO = ("*.mp4", "*.webm", "*.mov", "*.avi", "*.m4v", "*.mkv")
IMAGE = ("*.gif", "*.webp", "*.apng", "*.png", "*.jpg", "*.jpeg")
FILTERS = {
    "media": (N_("Imágenes, GIF y vídeos"), IMAGE + VIDEO),
    "pack": (N_("Mascotas de AnimaLinux (.alpack)"), ("*.alpack",)),
    "sheet": (N_("Hojas de sprites (PNG)"), ("*.png", "*.webp")),
}
BACKGROUNDS = (
    ("ai", N_("Quitarlo solo"), N_("Lo mejor para fotos, vídeos y dibujos con fondo.")),
    ("chroma", N_("Quitar un color liso"), N_("Más rápido, si el fondo es de un solo color.")),
    ("none", N_("Dejarla como está"), N_("Si ya tiene el fondo transparente, o si lo quieres.")),
)


def _any_case(pattern):
    return "".join(f"[{c}{c.upper()}]" if c.isalpha() else c for c in pattern)


class Importer:
    def __init__(self, app, shell):
        self.app, self.shell = app, shell

    # ── elegir ──────────────────────────────────────────────────────────
    def pick(self, what, title, life=False):
        """Abre el selector de archivos: «media», «pack» o «sheet». Con `life`,
        de la imagen sale una mascota Con vida, lista para dibujarle el resto."""
        name, patterns = FILTERS[what]
        dlg = Gtk.FileDialog(title=title)
        store = Gio.ListStore.new(Gtk.FileFilter)
        for label, pats in ((tr(name), patterns), (tr("Todos los archivos"), ("*",))):
            f = Gtk.FileFilter()
            f.set_name(label)
            for p in pats:
                f.add_pattern(_any_case(p))
            store.append(f)
        dlg.set_filters(store)

        def done(d, res):
            try:
                path = d.open_finish(res).get_path()
            except GLib.Error:
                return
            if path and what == "sheet" and not path.lower().endswith(".alpack"):
                SheetWindow(self, path).present()
            elif path and life:
                PrepareWindow(self, path, True).present()
            elif path:
                self.path(path)
        dlg.open(self.shell.win, None, done)

    def pick_folder(self):
        dlg = Gtk.FileDialog(title=tr("Elige la carpeta de la mascota"))

        def done(d, res):
            try:
                path = d.select_folder_finish(res).get_path()
            except GLib.Error:
                return
            if path:
                self.folder(path)
        dlg.select_folder(self.shell.win, None, done)

    def path(self, path):
        """Lo que sea: lo reconoce por lo que es."""
        if os.path.isdir(path):
            self.folder(path)
        elif path.lower().endswith(".alpack"):
            self.pack(path)
        else:
            PrepareWindow(self, path).present()

    def drop(self, files):
        paths = [p for p in (f.get_path() for f in files) if p]
        for p in paths:
            self.path(p)
        return bool(paths)

    # ── traer (en otro hilo) ────────────────────────────────────────────
    def _run(self, busy, work, done):
        self.shell.busy(busy)

        def run():
            try:
                out, err = work(), None
            except Exception as e:  # noqa: BLE001
                out, err = None, str(e) or type(e).__name__
            on_main(finish, out, err)

        def finish(out, err):
            self.shell.busy(None)
            if err:
                self.shell.error(tr("No se pudo traer"), err)
            else:
                done(out)
            return False
        threading.Thread(target=run, daemon=True).start()

    def _open_sheet(self, aid, text=None):
        self.app.library.save()
        name = self.app.library.animations.get(aid, {}).get("name", "")
        self.shell.refresh()
        self.shell.go("pet", id=aid)
        self.shell.toast(text or tr("«{name}» ya es tuya. Enciéndela para verla en tu escritorio.", name=name))

    def pack(self, path):
        def work():
            aid = self.app.import_pack(path)
            a = self.app.library.animations.get(aid, {})
            self.app.library.update(aid, mode=_counter.detect_mode(a.get("poses", []), a.get("mode")))
            return aid
        self._run(tr("Abriendo la mascota…"), work, self._open_sheet)

    def folder(self, path):
        def done(out):
            aid, problems = out
            self._open_sheet(aid)
            if problems:
                FolderReport(self.shell, self.app, aid, problems).present()
        self._run(tr("Leyendo la carpeta…"), lambda: self.app.import_life_folder(path), done)

    def sheet(self, path, cols=0):
        """Hoja de sprites: `cols` dibujos en fila (0: los separa solo)."""
        self._run(tr("Cortando la hoja…"), lambda: self.app.import_spritesheet(path, cols), self._open_sheet)

    def media(self, path, frames, method, life=False):
        """GIF, vídeo o imagen ya leídos → mascota de tipo GIF (o Con vida)."""
        def step(text, frac):
            on_main(self.shell.busy, tr("{texto}… {x1}%", texto=text, x1=int(frac * 100)))

        def work():
            lib = self.app.library
            aid = lib.new_id()
            n, w, h, fps = importer.import_animation(path, lib.frames_dir(aid), bg_method=method,
                                                     progress=step, pre_loaded=frames)
            return aid, n, w, h, fps

        def done(out):
            aid, n, w, h, fps = out
            self.app.library.add(aid, os.path.splitext(os.path.basename(path))[0], n, w, h)
            # un GIF o un vídeo trae su propia animación: no se edita cuadro a cuadro
            self.app.library.update(aid, fps=fps, source_animated=(n > 1 and not life), mode="life" if life else "gif")
            self._open_sheet(aid, tr("Ya la tienes. Ahora dibújale cómo camina y cómo salta, en «Dibujo».") if life else None)
        self._run(tr("Preparando la mascota…"), work, done)


class PrepareWindow(Gtk.Window):
    """Enseña lo elegido y pregunta qué se hace con el fondo."""

    def __init__(self, imp, path, life=False):
        super().__init__(title=tr("Preparar la mascota"), transient_for=imp.shell.win, modal=True)
        gw.close_header(self)
        self.set_default_size(620, 520)
        self.imp, self.path, self.life, self.frames = imp, path, life, None
        box = Gtk.Box(orientation=kit.V, spacing=16)
        for m in ("start", "end", "top", "bottom"):
            getattr(box, f"set_margin_{m}")(22)
        self.pic = Gtk.Picture(content_fit=Gtk.ContentFit.CONTAIN, vexpand=True)
        self.pic.add_css_class("sheet-stage")
        self.pic.set_size_request(-1, 200)
        box.append(self.pic)
        self.note = kit.label(tr("Leyendo {name}…", name=os.path.basename(path)), "dim-label")
        box.append(self.note)
        box.append(kit.label(tr("¿Qué hago con el fondo?"), "section-head"))
        card = Gtk.Box(orientation=kit.V)
        card.add_css_class("kit-group")
        self.checks, first = {}, None
        for key, name, text in BACKGROUNDS:
            c = Gtk.CheckButton(group=first)
            first = first or c
            c.set_child(kit.row(tr(name), tr(text)))
            self.checks[key] = c
            card.append(c)
        self.checks["ai"].connect("toggled", lambda *_: self._say())
        box.append(card)
        foot = Gtk.Box(spacing=10, halign=Gtk.Align.END)
        foot.append(kit.button(tr("Cancelar"), self.close))
        self.ok = kit.button(tr("Crear mascota"), self._create, css=("pill", "suggested-action"))
        self.ok.set_sensitive(False)
        foot.append(self.ok)
        box.append(foot)
        self.set_child(box)
        self.checks["ai"].set_active(True)
        threading.Thread(target=self._load, daemon=True).start()

    def _load(self):
        try:
            frames, err = importer.load_frames(self.path), None
            im = frames[0][0].copy()          # (cuadros RGBA, fps)
            im.thumbnail((720, 420))
            tex = Gdk.MemoryTexture.new(im.width, im.height, Gdk.MemoryFormat.R8G8B8A8,
                                        GLib.Bytes.new(im.tobytes()), im.width * 4)
            clear = importer.already_has_transparency(frames[0])
        except Exception as e:  # noqa: BLE001
            frames, err, tex, clear = None, str(e) or type(e).__name__, None, False
        on_main(self._loaded, frames, err, tex, clear)

    def _loaded(self, frames, err, tex, clear):
        if err:
            self.note.set_text(tr("No puedo leer este archivo: {e}", e=err))
            return False
        self.frames, self.clear = frames, clear
        self.pic.set_paintable(tex)
        if clear:                    # volver a recortar lo ya recortado estropea los bordes
            self.checks["none"].set_active(True)
        self.ok.set_sensitive(True)
        self._say()
        return False

    def _say(self):
        if self.frames is None:
            return
        n = len(self.frames[0])
        text = tr("Una imagen quieta.") if n == 1 else tr("Una animación de {n} dibujos.", n=n)
        if self.clear:
            text += " " + tr("Ya viene con el fondo transparente.")
        elif self.checks["ai"].get_active() and components.status("cutout") == "missing":
            text += " " + tr("La primera vez se descarga lo que hace falta para recortar (180 MB).")
        self.note.set_text(text)

    def _create(self):
        method = next(k for k, c in self.checks.items() if c.get_active())
        self.close()
        self.imp.media(self.path, self.frames, method, self.life)


class SheetWindow(Gtk.Window):
    """Enseña cómo queda cortada una hoja de sprites y deja corregirlo."""

    def __init__(self, imp, path):
        super().__init__(title=tr("Cortar la hoja de sprites"), transient_for=imp.shell.win, modal=True)
        gw.close_header(self)
        self.set_default_size(520, 480)
        self.imp, self.path, self._cols = imp, path, 0
        self._previews = Previews(self)
        self.connect("close-request", lambda *_: self._previews.clear())
        box = Gtk.Box(orientation=kit.V, spacing=16)
        for m in ("start", "end", "top", "bottom"):
            getattr(box, f"set_margin_{m}")(22)
        self.pic = Gtk.Picture(content_fit=Gtk.ContentFit.CONTAIN, vexpand=True)
        self.pic.add_css_class("sheet-stage")
        self.pic.set_size_request(-1, 220)
        box.append(self.pic)
        self.spin = Gtk.SpinButton(adjustment=Gtk.Adjustment(value=1, lower=1, upper=200, step_increment=1), numeric=True)
        self.note = kit.row(tr("Dibujos en la hoja"), " ", self.spin)
        box.append(kit.group(None, self.note))
        foot = Gtk.Box(spacing=10, halign=Gtk.Align.END)
        foot.append(kit.button(tr("Cancelar"), self.close))
        self.ok = kit.button(tr("Crear mascota"), self._create, css=("pill", "suggested-action"))
        foot.append(self.ok)
        box.append(foot)
        self.set_child(box)
        self._cut(0)
        self.spin.connect("value-changed", lambda s: self._cut(int(s.get_value())))

    def _cut(self, cols):
        self._cols = cols
        say = self.note.get_first_child().get_last_child()
        try:
            frames = spritesheet.slice_grid(self.path, cols, 1) if cols else spritesheet.auto_slice(self.path)
        except Exception as e:  # noqa: BLE001
            say.set_text(tr("No puedo leer este archivo: {e}", e=e))
            self.ok.set_sensitive(False)
            return
        if not cols:
            self.spin.set_value(len(frames))
        say.set_text(tr("Si la animación de arriba se ve cortada, cambia el número."))
        tex = []
        for f in frames[:60]:
            f = f.convert("RGBA")
            tex.append(Gdk.MemoryTexture.new(f.width, f.height, Gdk.MemoryFormat.R8G8B8A8,
                                             GLib.Bytes.new(f.tobytes()), f.width * 4))
        self._previews.clear()
        self._previews.add(self.pic, 220, 8, textures=tex)

    def _create(self):
        self.close()
        self.imp.sheet(self.path, self._cols)


class FolderReport(Gtk.Window):
    """Lo que faltó o no cuadra en una carpeta, con la forma de arreglarlo."""

    def __init__(self, shell, app, aid, problems):
        super().__init__(title=tr("Revisa tu carpeta"), transient_for=shell.win, modal=True)
        gw.close_header(self)
        self.set_default_size(520, 420)
        box = Gtk.Box(orientation=kit.V, spacing=14)
        for m in ("start", "end", "top", "bottom"):
            getattr(box, f"set_margin_{m}")(22)
        box.append(kit.label(tr("La mascota ya está en tu lista, pero encontré algo que mirar:")))
        rows = []
        for pose, notes in problems.items():
            for n in notes:
                rows.append(kit.row(n if pose == "_general" else f"{pose}/", None if pose == "_general" else n, start="⚠️"))
        sc = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        sc.set_child(kit.group(None, *rows))
        box.append(sc)
        foot = Gtk.Box(spacing=10, halign=Gtk.Align.END)
        foot.append(kit.button(tr("Cómo ordenar las carpetas"), lambda: (self.close(), shell.go("learn", tutorial="folders")), icon="book"))
        foot.append(kit.button(tr("Entendido"), self.close, css=("pill", "suggested-action")))
        box.append(foot)
        self.set_child(box)
