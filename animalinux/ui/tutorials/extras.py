"""Las listas de consulta que se abren debajo de un paso: los movimientos, las
piezas, los nombres de las teclas y los fallos típicos."""
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ...i18n import N_, tr  # noqa: E402
from .. import kit  # noqa: E402
from ..pet_bits import POSES  # noqa: E402

# pieza → (cuántos dibujos, qué se dibuja)
PIECES = {
    "default": ("1+", N_("El cuerpo sin manos y la mesa.")),
    "keyboard": ("1", N_("El teclado, si no lo dibujaste ya en la mesa.")),
    "paw": ("2", N_("La pata que teclea: levantada y pulsando.")),
    "mouse": ("3", N_("La mano con el mouse: normal, clic izquierdo y clic derecho.")),
    "mousepad": ("1", N_("La alfombrilla.")),
    "paw_left": ("2", N_("La mano del mouse cuando lo suelta para teclear. Con ella, el dibujo 3 de «mouse» es el mouse solo.")),
    "keys": ("*", N_("Una carpeta con un dibujo por tecla: el brazo encima.")),
    "keylit": ("*", N_("Una carpeta con cada tecla encendida, sola.")),
    "tablet": ("1", N_("La tableta de dibujo.")),
    "pen": ("2", N_("La mano con la pluma: normal y apretando.")),
    "paw_tablet": ("2", N_("La otra mano, en los botones de la tableta: suelta y pulsando.")),
    "gamepad": ("1", N_("El mando de juego.")),
    "stick": ("2", N_("Las palancas: la izquierda en un dibujo y la derecha en otro.")),
    "pad_left": ("2", N_("La mano izquierda en el mando: suelta y pulsando.")),
    "pad_right": ("2", N_("La mano derecha en el mando: suelta y pulsando.")),
    "key": ("2+", N_("Versión fácil: cada tecla pasa al dibujo siguiente.")),
    "key_left, key_right": ("2+", N_("Lo mismo, para cada mitad del teclado.")),
    "click": ("2+", N_("Versión fácil: cada clic pasa al dibujo siguiente.")),
}
KEYS = (
    (N_("Letras"), "KeyA, KeyB … KeyZ"),
    (N_("Números"), "Num0, Num1 … Num9"),
    (N_("Las grandes"), "Space, Enter, Backspace, Tab, CapsLock, Escape, Delete"),
    (N_("A los lados"), "ShiftLeft, ShiftRight, ControlLeft, ControlRight, AltLeft, AltRight, Meta"),
    (N_("Flechas"), "UpArrow, DownArrow, LeftArrow, RightArrow"),
    (N_("Signos"), "Minus, Equal, Comma, Period, Slash, Semicolon, Quote, BracketLeft, BracketRight, Backslash, BackQuote"),
    (N_("Botones del mando"), "South, East, West, North, LeftTrigger, RightTrigger, LeftTrigger2, RightTrigger2, LeftThumb, RightThumb, "
                              "Select, Start, Mode, DpadUp, DpadDown, DpadLeft, DpadRight"),
)
MISTAKES = (
    (N_("Falta «default»"), N_("Es la carpeta que nunca puede faltar: tu mascota quieta. Sin ella, la app usa otra en su lugar.")),
    (N_("Se mueve a trompicones"), N_("Los dibujos están desordenados. Numéralos con ceros: frame_0001, frame_0002… Sin ceros, el 10 va antes que el 2.")),
    (N_("Da saltitos"), N_("Hay dibujos de distinto tamaño. Guárdalos todos con el mismo lienzo.")),
    (N_("Los pies suben y bajan"), N_("Dibújalos siempre en la misma línea. En los saltos también: la app la levanta sola.")),
    (N_("No conoce una carpeta"), N_("Revisa el nombre: walk, jump, sleep… Las que no conoce no se usan.")),
    (N_("Sale con un cuadro blanco"), N_("Guárdala en PNG con el fondo transparente. El JPG no puede ser transparente.")),
)


def _table(rows):
    """Filas de textos; la primera columna, en negrita (y en letra de código si es un nombre de carpeta)."""
    grid = Gtk.Grid(column_spacing=18, row_spacing=9)
    grid.add_css_class("learn-table")
    for y, row in enumerate(rows):
        for x, cell in enumerate(row):
            lbl = kit.label(cell, "learn-code" if x == 0 and cell.isascii() and cell[:1].islower() else "learn-cell" if x else "learn-name",
                            wrap=x == len(row) - 1)
            lbl.set_valign(Gtk.Align.START)
            lbl.set_hexpand(x == len(row) - 1)
            grid.attach(lbl, x, y, 1, 1)
    return grid


def poses():
    return _table([(p, tr(name), tr(when)) for p, (_, name, when) in POSES.items()])


def pieces():
    return _table([(name, n, tr(what)) for name, (n, what) in PIECES.items()])


def keys():
    return _table([(tr(what), names) for what, names in KEYS])


def mistakes():
    return _table([(tr(what), tr(fix)) for what, fix in MISTAKES])
