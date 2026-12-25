"""
Cinnamon en Wayland (Linux Mint 27).

Cinnamon admite wlr-layer-shell, así que las mascotas usan el mismo overlay que
en Hyprland. Lo que Wayland no deja saber a una app —dónde están las ventanas y
dónde está el cursor— se le pregunta al propio Cinnamon por D-Bus:
org.Cinnamon.Eval corre una línea de JavaScript dentro del escritorio y
devuelve el resultado en JSON. En Cinnamon con X11 no hace falta (``x11win.py``).
"""
import json
import os
import time

from gi.repository import Gio, GLib

# ventanas normales a la vista en este espacio de trabajo, con su marco y sin sombra
_WINDOWS = """(function () {
    let T = imports.gi.Meta.WindowType, ws = global.workspace_manager.get_active_workspace(), out = [];
    global.get_window_actors().forEach(function (a) {
        let w = a.meta_window;
        if (!w || w.minimized || w.is_skip_taskbar() || !w.located_on_workspace(ws)) return;
        if (w.get_window_type() !== T.NORMAL && w.get_window_type() !== T.DIALOG) return;
        let r = w.get_frame_rect();
        out.push([r.x, r.y, r.x + r.width, r.y + r.height]);
    });
    return [global.screen_width, out];
})()"""
_POINTER = "[global.screen_width, global.get_pointer().slice(0, 2)]"
_EVERY = 0.15                       # s: lo más seguido que se pregunta por el cursor
_AGAIN = 30.0                       # s: si no contestó, cuándo volver a probar


def is_cinnamon_wayland():
    desk = os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
    return ("CINNAMON" in desk and bool(os.environ.get("WAYLAND_DISPLAY"))
            and not os.environ.get("ANIMALINUX_X11_FORCED"))


def new_surface_each_time(win):
    """Cinnamon no deja que una superficie escondida vuelva a salir en la capa
    de encima («Surface already has a role») y corta la conexión: la app se
    cerraba al empezar un partido o al quitar «No molestar». Al esconder la
    ventana se suelta su superficie, y al volver GTK crea otra."""
    win.connect_after("hide", lambda w: w.unrealize())


def _parse(answer, width):
    """El valor que devolvió Eval, en las unidades de GTK. `width`: ancho de
    todo el escritorio según GTK (con aumento, Cinnamon cuenta en píxeles reales)."""
    good, text = answer
    if not good:
        return None
    total, value = json.loads(text)
    k = total / width if width and total else 1.0
    return value, (k if k > 1.01 else 1.0)


def _args(code):
    return ("org.Cinnamon", "/org/Cinnamon", "org.Cinnamon", "Eval",
            GLib.Variant("(s)", (code,)), GLib.VariantType("(bs)"), Gio.DBusCallFlags.NO_AUTO_START, 1500, None)


def windows(width, bus=None):
    """[(x0, y0, x1, y1)] de las ventanas, o None si Cinnamon no contesta. Desde
    cualquier hilo."""
    try:
        bus = bus or Gio.bus_get_sync(Gio.BusType.SESSION)
        got = _parse(bus.call_sync(*_args(_WINDOWS)).unpack(), width)
        if got is None:
            return None
        rects, k = got
        return [tuple(int(v / k) for v in r) for r in rects[:200]]
    except (GLib.Error, ValueError, TypeError):
        return None


class _Pointer:
    """Dónde está el cursor, sin parar nunca a la ventana: se pregunta, se sigue
    y cuando llega la respuesta queda apuntada."""

    def __init__(self):
        self.last, self._asked, self._busy = None, 0.0, False

    def get(self, width):
        now = time.monotonic()
        if not self._busy and now - self._asked >= _EVERY:
            self._busy, self._asked = True, now
            try:
                bus = Gio.bus_get_sync(Gio.BusType.SESSION)
                bus.call(*_args(_POINTER), self._told, width)
            except GLib.Error:
                self._busy, self._asked = False, now + _AGAIN
        return self.last

    def _told(self, bus, res, width):
        self._busy = False
        try:
            got = _parse(bus.call_finish(res).unpack(), width)
            self.last = got and tuple(int(v / got[1]) for v in got[0])
        except (GLib.Error, ValueError, TypeError):
            self.last = None
        if self.last is None:
            self._asked += _AGAIN


_pointer = _Pointer()


def cursor_pos(width):
    return _pointer.get(width)
