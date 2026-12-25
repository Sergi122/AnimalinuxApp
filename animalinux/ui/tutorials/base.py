"""Cómo está hecho un tutorial: sus datos, el final y lo que hacen los botones."""
from dataclasses import dataclass, field

from ...i18n import N_, tr
from . import stage as st


@dataclass(frozen=True)
class Step:
    title: str
    text: str
    scene: object                 # escena(cr, t, w, h)
    tip: str = ""
    do: tuple = ()                # botones: (texto, icono, función(página))
    more: tuple = ()              # (título, función() → widget): una lista de consulta que se despliega debajo
    names: dict = field(default_factory=dict)    # {marcador: nombre de un botón de la app, en español}

    def say(self, s):
        """El texto en el idioma del usuario, con los nombres de los botones tal como los ve."""
        return tr(s, **{k: tr(v) for k, v in self.names.items()}) if s else ""


@dataclass(frozen=True)
class Tutorial:
    id: str
    title: str
    promise: str                  # lo que sabrá hacer al terminar
    minutes: int
    cover: object
    steps: tuple


def step(title, text, scene, tip="", do=(), more=(), **names):
    return Step(title, text, scene, tip, do, more, names)


def go_to(place, **data):
    """Botón que lleva a un lugar de la ventana."""
    def run(page):
        page.shell.go(place, **data)
    run.place, run.data = place, data
    return run


def pick_file(what, title):
    """Botón que abre el selector de archivos: «media», «sheet» o «pack»."""
    def run(page):
        page.shell.importer.pick(what, tr(title))
    return run


def pick_folder(page):
    page.shell.importer.pick_folder()


def draw_it(guided):
    """Los dos botones que abren un editor nuevo con su guía."""
    def pixel(page):
        page.app.show_pixel_editor(guided=guided)

    def paint(page):
        page.app.show_paint_editor(guided=guided)
    return ((N_("Dibujar en píxeles"), "grid", pixel), (N_("Dibujar a mano alzada"), "brush", paint))


def done(title, text, who, **names):
    """El último paso: lo que has conseguido, con fiesta."""
    from .actors import doing, pet

    @st.scene(4, 0.3, fade=0)
    def party(cr, t):
        st.ground(cr, 150, 410, 236)
        st.shadow(cr, 280, 238, 46)
        if who == "Brote":
            doing(cr, "dance", t / 1.0, 280, 236, 1.45)
        else:
            pet(cr, who, "dance" if who == "Gato" else "greet", t * 8, 280, 236, 2.6)
        st.confetti(cr, t)
    party.__name__ = "party"
    return Step(title, text, party, names=names)
