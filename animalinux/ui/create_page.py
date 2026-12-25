"""«Crear»: primero qué tipo de mascota y luego cómo hacerla."""
import math

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .. import projects  # noqa: E402
from ..i18n import N_, tr  # noqa: E402
from . import kit, pet_bits  # noqa: E402
from .tutorials import actors  # noqa: E402

# tipo → (qué es, tutorial que lo enseña, lo que reciben los editores en `guided`)
ABOUT = {
    "life": (N_("Camina, salta, duerme y te saluda ella sola."), "life", True),
    "counter": (N_("Se sienta en tu pantalla y teclea contigo."), "keyboard", "counter"),
    "gif": (N_("Una animación que se repite en su sitio. La más fácil."), "import", False),
}


# ── los tres tipos, en movimiento ───────────────────────────────────────────
def _life(cr, t, w, h):
    """Entra caminando, saluda, da un salto y se va."""
    t, x = t % 6.4, w / 2
    if t < 2.4:
        pose, i, x = "walk", t * 9, -40 + (w / 2 + 40) * t / 2.4
    elif t < 3.6:
        pose, i = "greet", (t - 2.4) * 7
    elif t < 4.5:
        pose, i = "jump", (t - 3.6) * 9
    else:
        pose, i, x = "walk", t * 9, w / 2 + (w / 2 + 40) * (t - 4.5) / 1.9
    actors.pet(cr, "Gato", pose, int(i) % 8, x, h - 6, 1.6)


def _typing(cr, t, w, h):
    """El gato teclea contigo y se le ilumina la tecla."""
    s = h / 318
    at = ((w - 440 * s) / 2, 0, s)
    word = ("KeyA", "KeyN", "KeyI", "KeyM", "KeyA", "Space", "KeyP", "Enter")
    late = t % 6 - 4.2                              # primero teclea; luego mueve el mouse y hace clic
    actors.cat_body(cr, *at, t)
    actors.cat_mouse(cr, *at, 14 * math.sin(late * math.tau / 1.3) if 0 < late < 1.3 else 0, 0,
                     1 if 1.45 < late < 1.65 else 0)
    actors.cat_types(cr, *at, word[int(t / 0.42) % len(word)] if t % 0.42 < 0.26 and late < 0 else None)


def _loop(cr, t, w, h):
    """Una sola animación, siempre en el mismo sitio."""
    actors.pet(cr, "Gato", "dance", int(t * 8) % 8, w / 2, h - 6, 1.6)


SCENES = {"life": _life, "counter": _typing, "gif": _loop}


class CreatePage(kit.Page):
    def __init__(self, app, shell):
        super().__init__(app, shell, tr("Crear una mascota"), width=980)
        self._body = Gtk.Box(orientation=kit.V, spacing=22)
        self.box.append(self._body)

    def opened(self, kind=None):
        self._clear()
        self.scroller.get_vadjustment().set_value(0)
        (self._how(kind) if kind in ABOUT else self._what())

    def set_narrow(self, narrow):
        self._cols = 2 if narrow else 3

    def _clear(self):
        while (c := self._body.get_first_child()) is not None:
            self._body.remove(c)

    def _grid(self, cards, cols=None):
        g = Gtk.Grid(column_spacing=16, row_spacing=16, column_homogeneous=True, row_homogeneous=True)
        cols = cols or self._cols
        for i, c in enumerate(cards):
            g.attach(c, i % cols, i // cols, 1, 1)
        return g

    # ── 1 · qué ─────────────────────────────────────────────────────────
    def _what(self):
        self.shell.set_back(None)
        self._body.append(kit.label(tr("1. ¿Qué quieres crear?"), "section-head"))
        self._body.append(self._grid([
            kit.choice(tr(pet_bits.KINDS[k]), tr(ABOUT[k][0]), lambda k=k: self.opened(k),
                       kit.Scene(SCENES[k], 220, 130, still=2.8, fps=15))
            for k in ABOUT], 3))
        saved = projects.list_projects()
        if saved:
            rows = [kit.row(p["name"], tr("Guardado el {fecha}", fecha=p["modified"]),
                            kit.button(tr("Seguir"), lambda p=p: self.app.show_paint_editor_project(p["path"])),
                            start="brush") for p in saved[:5]]
            rows.append(kit.row(tr("Todos tus dibujos a medias"), None,
                                kit.button(tr("Abrir la carpeta"), projects.open_folder)))
            self._body.append(kit.group(tr("Seguir con un dibujo a medias"), *rows))
        self._body.append(self._drop_note())

    def _drop_note(self):
        return kit.notice(tr("¿Ya tienes un archivo? Arrástralo a esta ventana y listo: GIF, vídeo, "
                             "foto, carpeta o .alpack."))

    # ── 2 · cómo ────────────────────────────────────────────────────────
    def _how(self, kind):
        self.shell.set_back(tr("Elegir otro tipo"), lambda: self.opened())
        guided, imp = ABOUT[kind][2], self.shell.importer
        self._body.append(kit.label(tr("2. ¿Cómo la quieres hacer?") + f"  ·  {tr(pet_bits.KINDS[kind])}",
                                    "section-head"))
        lesson = {"life": tr("Te enseño a dibujarla paso a paso"),
                  "counter": tr("Te enseño a conectarla con tu teclado"),
                  "gif": tr("Te enseño a traer un GIF, un vídeo o una foto")}[kind]
        self._body.append(kit.notice(tr("¿Es tu primera vez?") + " " + lesson + ".", tr("Ver el tutorial"),
                                     lambda: self.shell.go("learn", tutorial=ABOUT[kind][1])))
        cards = []
        if kind == "gif":
            cards.append(kit.choice(tr("Desde un archivo"), tr("Un GIF, un vídeo corto o una foto. Le quito el fondo si quieres."),
                                    lambda: imp.pick("media", tr("Elige un GIF, un vídeo o una foto")), "image",
                                    tr("Lo más rápido")))
        cards += [
            kit.choice(tr("Dibujarla en píxeles"), tr("Cuadrito a cuadrito, como un videojuego clásico."),
                       lambda: self.app.show_pixel_editor(guided=guided), "grid"),
            kit.choice(tr("Dibujarla a mano alzada"), tr("Con pinceles y capas, para mouse o tableta."),
                       lambda: self.app.show_paint_editor(guided=guided), "brush"),
        ]
        if kind == "life":
            cards.append(kit.choice(tr("Desde una imagen"), tr("Un dibujo, una foto o un GIF. Luego le dibujas los demás movimientos."),
                                    lambda: imp.pick("media", tr("Elige un GIF, un vídeo o una foto"), life=True), "image"))
        if kind != "gif":
            cards.append(kit.choice(tr("Ya tengo los dibujos"),
                                    tr("Una carpeta hecha en otro programa.") if kind == "counter"
                                    else tr("Una carpeta con sus movimientos."),
                                    imp.pick_folder, "folder_open"))
        self._body.append(self._grid(cards, 2 if len(cards) == 4 else None))
        rows = []
        if kind == "life":
            rows.append(kit.row(tr("Un pack de Shimeji"), tr("Elige la carpeta del pack: sus dibujos se ordenan solos."),
                                kit.button(tr("Elegir carpeta…"), imp.pick_folder)))
        if kind == "counter":
            rows.append(kit.row(tr("Un modelo de BongoCat"), tr("Elige la carpeta del modelo."),
                                kit.button(tr("Elegir carpeta…"), imp.pick_folder)))
        if kind != "counter":
            rows.append(kit.row(tr("Una hoja de sprites"), tr("Todos los dibujos en fila en una sola imagen: los separo yo."),
                                kit.button(tr("Elegir imagen…"), lambda: imp.pick("sheet", tr("Elige la hoja de sprites")))))
        rows.append(kit.row(tr("Un archivo .alpack"), tr("Una mascota que alguien te pasó o que descargaste."),
                            kit.button(tr("Elegir archivo…"), lambda: imp.pick("pack", tr("Elige un archivo .alpack")))))
        rows.append(kit.row(tr("¿Cómo ordeno las carpetas?"), tr("Te lo enseño y te doy una carpeta de ejemplo."),
                            kit.button(tr("Ver el tutorial"), lambda: self.shell.go("learn", tutorial="folders"),
                                       icon="book")))
        self._body.append(kit.group(tr("Traerla de otro sitio"), *rows))
