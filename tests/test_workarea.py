"""Área usable: barras de Hyprland, Sway/i3, KDE y X11, y que la mascota
nunca quede debajo de una barra ni fuera de la pantalla."""
import types

from animalinux.backends.linux import workarea
from animalinux.overlay.companion import CompanionMixin


# ── lectura de cada escritorio ───────────────────────────────────────────────
def test_hyprland_reserved_es_izq_arriba_der_abajo():
    mons = [{"name": "eDP-1", "x": 0, "y": 0, "reserved": [0, 44, 0, 0]},
            {"name": "HDMI-A-1", "x": 1920, "y": 0, "reserved": [0, 0, 60, 32]}]
    assert workarea.hypr_insets(0, 0, 1920, 1080, mons) == (0, 44, 0, 0)
    assert workarea.hypr_insets(1920, 0, 2560, 1440, mons) == (0, 0, 60, 32)
    assert workarea.hypr_insets(5000, 0, 1920, 1080, mons) is None


def test_sway_i3_rect_del_espacio_visible():
    outputs = [{"name": "DP-1", "active": True, "rect": {"x": 0, "y": 0, "width": 1920, "height": 1080}},
               {"name": "DP-2", "active": True, "rect": {"x": 1920, "y": 0, "width": 1280, "height": 1024}}]
    workspaces = [
        {"output": "DP-1", "visible": False, "rect": {"x": 0, "y": 0, "width": 1920, "height": 1080}},
        {"output": "DP-1", "visible": True, "rect": {"x": 0, "y": 0, "width": 1920, "height": 1050}},   # swaybar abajo
        {"output": "DP-2", "visible": True, "rect": {"x": 1970, "y": 26, "width": 1230, "height": 998}},  # izq 50, arriba 26
    ]
    st = (outputs, workspaces)
    assert workarea.i3_insets(0, 0, 1920, 1080, st) == (0, 0, 0, 30)
    assert workarea.i3_insets(1920, 0, 1280, 1024, st) == (50, 26, 0, 0)


def test_medidas_disparatadas_se_descartan():
    assert workarea.sane((0, 0, 0, 900), 1920, 1080) is None      # "barra" de 900 px
    assert workarea.sane((-5, 0, 0, 0), 1920, 1080) is None
    assert workarea.sane((0, 30, 0, 48), 1920, 1080) == (0, 30, 0, 48)


def test_kwin_insets_4_bordes():
    from animalinux.backends.linux.kwin import KWinBridge
    b = KWinBridge.__new__(KWinBridge)
    b.areas = [(0, 0, 1920, 1080, 0, 0, 1920, 1036),        # panel abajo 44
               (1920, 0, 1920, 1080, 1980, 0, 1860, 1080)]   # dock a la izquierda 60
    assert b.insets(0, 0, 1920, 1080) == (0, 0, 0, 44)
    assert b.insets(1920, 0, 1920, 1080) == (60, 0, 0, 0)
    assert b.bottom_gap(0, 0, 1920, 1080) == 44


# ── la mascota respeta el área ───────────────────────────────────────────────
class Pet(CompanionMixin):
    def __init__(self, x, y):
        self._screen_w, self._screen_h = 1920, 1080
        self._cat_w, self._cat_h = 100, 120
        self._floor_offset_y = 0
        self._floor_y = self._ground_y = 1080 - 120
        self._x, self._y = x, y
        self.mode = "life"
        self._dragging = False
        self.moves = []

    def _set_position(self, x, y):
        self._x, self._y = x, y
        self.moves.append((x, y))


def test_barra_abajo_sube_el_suelo():
    p = Pet(500, 960)
    assert p._apply_insets((0, 0, 0, 48))
    assert p._floor_y == 1080 - 48 - 120
    assert (p._x, p._y) == (500, 912)          # se subió a la barra
    assert not p._apply_insets((0, 0, 0, 48))  # sin cambios → no se mueve


def test_barra_arriba_no_toca_el_suelo():
    p = Pet(500, 960)
    p._apply_insets((0, 44, 0, 0))
    assert p._floor_y == 960 and p._y_lo() == 44


def test_barras_laterales_hacen_de_pared():
    p = Pet(1900, 960)                         # quedó bajo un dock derecho
    p._apply_insets((70, 0, 64, 0))
    assert p._x_lo() == 70
    assert p._x_hi() == 1920 - 64 - 100
    assert p._x == p._x_hi()


def test_saltando_no_se_teletransporta_al_suelo():
    p = Pet(500, 400)                          # en el aire / sobre una ventana
    p._floor_y = p._ground_y = 960
    p._apply_insets((0, 0, 0, 40))
    assert p._y == 400                         # sigue donde estaba
    assert p._floor_y == 920


def test_arrastrando_no_la_mueve():
    p = Pet(1900, 960)
    p._dragging = True
    p._apply_insets((0, 0, 80, 40))
    assert (p._x, p._y) == (1900, 960)


# ── la pantalla cambia: el fallo de «salen por debajo de la pantalla» ───────
def test_pantalla_mas_baja_la_trae_al_suelo_nuevo():
    p = Pet(1800, 960)
    p._apply_insets(None)
    p._screen_w, p._screen_h = 1366, 768       # otra resolución, otra escala u otro monitor
    assert p._apply_insets(None)
    assert p._floor_y == p._ground_y == p._y == 768 - 120
    assert p._x == 1366 - 100
    p._screen_w, p._screen_h = 1920, 1080      # y al volver, al suelo de antes
    p._apply_insets(None)
    assert p._y == 960


def test_arrastrando_el_suelo_si_se_actualiza():
    p = Pet(500, 300)
    p._dragging = True
    p._apply_insets((0, 0, 0, 48))
    assert p._floor_y == 1080 - 48 - 120 and p._y == 300


def test_quieta_guardada_en_otra_pantalla_vuelve_a_verse():
    p = Pet(1700, 1000)
    p.mode = "gif"
    p._screen_w, p._screen_h = 1366, 768
    p._apply_insets(None)
    assert (p._x, p._y) == (1366 - 100, 768 - 120)
    p = Pet(-40, 700)                          # asomada por un borde a propósito: se queda
    p.mode = "gif"
    p._apply_insets((0, 0, 0, 48))
    assert (p._x, p._y) == (-40, 700)


# ── shells personalizadas en Hyprland ───────────────────────────────────────
def _hypr(*surfaces, reserved=(0, 0, 0, 0)):
    mons = [{"name": "DP-1", "x": 1920, "y": 0, "reserved": list(reserved)}]
    lay = {"DP-1": {"levels": {"0": [], "2": [dict(zip(("namespace", "x", "y", "w", "h"), s)) for s in surfaces], "3": []}}}
    return workarea.hypr_insets(1920, 0, 1920, 1080, mons, lay)


def test_barra_que_no_reserva_sitio():
    assert _hypr(("quickshell", 1920, 1032, 1920, 48)) == (0, 0, 0, 48)
    assert _hypr(("bar-0", 1930, 1024, 1900, 46)) == (0, 0, 0, 56)            # flotante, con margen
    assert _hypr(("ags", 1920, 0, 1920, 40), ("eww", 1920, 40, 60, 1040)) == (60, 40, 0, 0)


def test_lo_que_no_es_una_barra_no_mueve_el_suelo():
    assert _hypr(("quickshell:dock", 1920, 1000, 1920, 80)) == (0, 0, 0, 0)   # se esconde solo
    assert _hypr(("qs-floating-overlay", 1920, 0, 1920, 1080)) == (0, 0, 0, 0)
    assert _hypr(("quickshell", 2500, 1000, 700, 80)) == (0, 0, 0, 0)         # corta: no llega de lado a lado
    assert _hypr(("quickshell", 0, 1032, 1920, 48)) == (0, 0, 0, 0)           # de otro monitor
    assert _hypr(("animalinux-pitch", 1920, 1000, 1920, 80)) == (0, 0, 0, 0)


def test_lo_reservado_manda_sobre_la_forma():
    # la ventana de la barra mide más de lo que reserva (sombra, esquinas redondas)
    assert _hypr(("quickshell", 1920, 1000, 1920, 80), reserved=(0, 0, 0, 44)) == (0, 0, 0, 44)
