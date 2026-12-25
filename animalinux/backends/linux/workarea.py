"""Área usable REAL de cada monitor: lo que queda libre después de barras,
docks y paneles (Waybar, Quickshell, AGS/Astal, eww, polybar, swaybar,
i3bar, panel de KDE, barra de GNOME, márgenes reservados del compositor...).

La mascota camina sobre el borde de abajo de esta área, rebota en sus
costados y no sube por encima de su borde de arriba, así nunca queda
escondida detrás de una barra ni se sale de la pantalla.

Cada escritorio lo cuenta de una forma distinta; se pregunta en este orden:

  * Hyprland   → socket de hyprctl, «j/monitors» → campo ``reserved``
                 (suma todas las zonas exclusivas de layer-shell y los
                 ``addreserved`` del monitor).
  * Sway / i3  → IPC «get_outputs» + «get_workspaces»: el ``rect`` del
                 espacio de trabajo visible ya descuenta swaybar/i3bar y
                 cualquier barra layer-shell.
  * KDE (Wayland) → puente de KWin (``kwin.py``), fuera de este módulo.
  * X11 (GNOME, Xfce, Cinnamon, MATE, Openbox...) → ``overlay/_x11_panel``
                 con los struts de cada panel y ``_NET_WORKAREA``.
  * Otros Wayland (Niri, LabWC, River, Wayfire...) → no hay a quién
                 preguntarle DÓNDE está cada barra, pero el compositor sabe
                 colocar una superficie dentro del hueco libre: allí las
                 ventanas de las mascotas piden zona exclusiva 0 (ver
                 ``own_zone``) y ``FreeArea`` dice cuánto mide ese hueco. Para
                 ellas el hueco ES la pantalla.

Las shells personalizadas (Quickshell, AGS, eww, Waybar...) suelen reservar su
sitio, y entonces ya vienen contadas arriba. Las que pintan la barra sin
reservarlo se reconocen en Hyprland por su forma (``loose_bars``).

Todo devuelve ``Insets`` en píxeles lógicos (los mismos de Gdk.Monitor) o
None si no se pudo medir; en ese caso quien llama conserva lo que tenía.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import struct
import subprocess
import time
from collections import namedtuple

Insets = namedtuple("Insets", "left top right bottom")

# Ningún panel real se come más de un tercio del monitor; si la medida dice
# otra cosa (monitor mal emparejado, dato a medio actualizar) se descarta.
MAX_FRACTION = 1 / 3

_CACHE_TTL = 2.0          # s; varias mascotas preguntan casi a la vez
_cache: dict = {}


def sane(ins, mon_w, mon_h):
    """None si los insets son disparatados para un monitor de ese tamaño."""
    if ins is None:
        return None
    l, t, r, b = (int(v) for v in ins)
    if min(l, t, r, b) < 0:
        return None
    if l + r > mon_w * MAX_FRACTION or t + b > mon_h * MAX_FRACTION:
        return None
    return Insets(l, t, r, b)


def _cached(key, fn):
    now = time.monotonic()
    hit = _cache.get(key)
    if hit and now - hit[0] < _CACHE_TTL:
        return hit[1]
    try:
        val = fn()
    except Exception:  # noqa: BLE001
        val = None
    _cache[key] = (now, val)
    return val


# ───────────────────────────── Hyprland ────────────────────────────────────
def _hypr_socket():
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    run = os.environ.get("XDG_RUNTIME_DIR")
    if not sig or not run:
        return None
    p = os.path.join(run, "hypr", sig, ".socket.sock")
    return p if os.path.exists(p) else None


def _hypr_ask(cmd):
    path = _hypr_socket()
    if not path:
        return None
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        s.connect(path)
        s.sendall(cmd)
        data = b""
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            data += chunk
    return json.loads(data.decode("utf-8", "replace"))


# superficies de una shell que NO son su barra aunque tengan forma de barra
_NOT_A_BAR = re.compile(r"animalinux|dock|corner|edge|trigger|hot|osd|notif|toast|popup|menu|launch|overview|lock|session|"
                        r"widget|wall|background|desktop|cheat|overlay|select|shot|cursor|catcher|scrim|backdrop", re.I)


def loose_bars(layers, mon_x, mon_y, mon_w, mon_h, reserved):
    """Barras de una shell personalizada que no reservan su sitio: pegadas a un
    borde (hasta 24 px), casi tan largas como él y finas. Solo en los bordes
    donde nadie reservó nada."""
    out = list(reserved)
    for s in layers or ():
        if _NOT_A_BAR.search(s.get("namespace") or ""):
            continue
        x0, y0 = s["x"] - mon_x, s["y"] - mon_y
        x1, y1 = x0 + s["w"], y0 + s["h"]
        if x0 < 0 or y0 < 0 or x1 > mon_w or y1 > mon_h:
            continue
        if s["w"] >= mon_w * .6 and 16 <= s["h"] <= mon_h * .12:
            if not reserved[1] and y0 <= 24:
                out[1] = max(out[1], y1)
            elif not reserved[3] and mon_h - y1 <= 24:
                out[3] = max(out[3], mon_h - y0)
        elif s["h"] >= mon_h * .6 and 16 <= s["w"] <= mon_w * .08:
            if not reserved[0] and x0 <= 24:
                out[0] = max(out[0], x1)
            elif not reserved[2] and mon_w - x1 <= 24:
                out[2] = max(out[2], mon_w - x0)
    return Insets(*out)


def hypr_insets(mon_x, mon_y, mon_w, mon_h, monitors=None, layers=None):
    if monitors is None:
        monitors = _cached("hypr", lambda: _hypr_ask(b"j/monitors"))
        layers = _cached("hypr-layers", lambda: _hypr_ask(b"j/layers"))
    for m in monitors or ():
        if int(m.get("x", -1)) == mon_x and int(m.get("y", -1)) == mon_y:
            res = m.get("reserved") or [0, 0, 0, 0]      # [izq, arriba, der, abajo]
            if len(res) != 4:
                return None
            levels = ((layers or {}).get(m.get("name")) or {}).get("levels") or {}
            shown = [s for k in ("2", "3") for s in levels.get(k) or ()]
            return sane(loose_bars(shown, mon_x, mon_y, mon_w, mon_h, res), mon_w, mon_h)
    return None


# ───────────────────────────── Sway / i3 ───────────────────────────────────
_I3_MAGIC = b"i3-ipc"
_GET_WORKSPACES, _GET_OUTPUTS, _GET_TREE = 1, 3, 4


def _i3_socket():
    for var in ("SWAYSOCK", "I3SOCK"):
        p = os.environ.get(var)
        if p and os.path.exists(p):
            return p
    # i3 no siempre exporta I3SOCK: se le pregunta a i3 (sale al instante)
    if os.environ.get("DISPLAY") and shutil.which("i3"):
        try:
            out = subprocess.run(["i3", "--get-socketpath"], capture_output=True,
                                 text=True, timeout=1).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return None
        if out and os.path.exists(out):
            return out
    return None


def _i3_query(sock_path, kind):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        s.connect(sock_path)
        s.sendall(_I3_MAGIC + struct.pack("=II", 0, kind))
        head = b""
        while len(head) < 14:
            chunk = s.recv(14 - len(head))
            if not chunk:
                return None
            head += chunk
        size = struct.unpack("=I", head[6:10])[0]
        body = b""
        while len(body) < size:
            chunk = s.recv(size - len(body))
            if not chunk:
                return None
            body += chunk
    return json.loads(body.decode("utf-8", "replace"))


def _i3_state():
    p = _i3_socket()
    if not p:
        return None
    return _i3_query(p, _GET_OUTPUTS), _i3_query(p, _GET_WORKSPACES)


def i3_insets(mon_x, mon_y, mon_w, mon_h, state=None):
    """Sway e i3 hablan el mismo IPC: el rect del espacio de trabajo VISIBLE
    en esa salida es el área usable."""
    st = state if state is not None else _cached("i3", _i3_state)
    if not st:
        return None
    outputs, workspaces = st
    name = None
    for o in outputs or []:
        r = o.get("rect") or {}
        if o.get("active", True) and r.get("x") == mon_x and r.get("y") == mon_y:
            name, orect = o.get("name"), r
            break
    if name is None:
        return None
    for ws in workspaces or []:
        if ws.get("output") == name and ws.get("visible"):
            w = ws.get("rect") or {}
            left = w["x"] - orect["x"]
            top = w["y"] - orect["y"]
            right = (orect["x"] + orect["width"]) - (w["x"] + w["width"])
            bottom = (orect["y"] + orect["height"]) - (w["y"] + w["height"])
            return sane((left, top, right, bottom), mon_w, mon_h)
    return None


# ───────────────────────────── genérico Wayland ────────────────────────────
def asks_nobody():
    """Wayland sin nadie que diga dónde están las barras (ni Hyprland, ni Sway, ni KDE)."""
    from . import kwin
    return not (kwin.is_kde_wayland() or _hypr_socket() or os.environ.get("SWAYSOCK"))


def own_zone():
    """Zona exclusiva de las ventanas de la app: -1 = el monitor entero;
    0 = que el compositor las ponga dentro de lo que dejan libre las barras."""
    return 0 if asks_nobody() else -1


class FreeArea:
    """Cuánto deja libre el compositor en un monitor. Son dos superficies
    invisibles de 1 px (una de lado a lado y otra de arriba abajo) que se
    quedan puestas: si una barra aparece, crece o se va, el compositor les
    cambia el tamaño y ``changed`` se llama al momento."""

    _all: dict = {}               # conector del monitor → FreeArea

    @classmethod
    def size(cls, monitor, changed):
        """(ancho, alto) libre, o None si aún no se sabe."""
        if monitor is None:
            return None
        key = monitor.get_connector()
        area = cls._all.get(key)
        if area is None:
            try:
                area = cls._all[key] = cls(monitor, changed, key)
            except Exception:  # noqa: BLE001
                return None
        geo = monitor.get_geometry()
        w, h = area.free
        ok = w > 1 and h > 1 and sane((0, 0, max(0, geo.width - w), max(0, geo.height - h)), geo.width, geo.height)
        return (min(w, geo.width), min(h, geo.height)) if ok else None

    def __init__(self, monitor, changed, key):
        import cairo
        import gi
        gi.require_version("Gtk", "4.0")
        gi.require_version("Gtk4LayerShell", "1.0")
        from gi.repository import Gtk
        from gi.repository import Gtk4LayerShell as LS
        self.free, self._changed, self._wins = [0, 0], changed, []
        if not LS.is_supported():
            return
        E = LS.Edge
        for axis, far in enumerate((E.RIGHT, E.BOTTOM)):
            win = Gtk.Window()
            win.set_decorated(False)
            win.add_css_class("animalinux-probe")
            LS.init_for_window(win)
            LS.set_layer(win, LS.Layer.BACKGROUND)
            LS.set_namespace(win, "animalinux-probe")
            LS.set_keyboard_mode(win, LS.KeyboardMode.NONE)
            LS.set_exclusive_zone(win, 0)       # respeta las zonas de las barras
            LS.set_monitor(win, monitor)
            for e in (E.LEFT, E.TOP, far):
                LS.set_anchor(win, e, True)
            win.set_default_size(1, 1)

            def on_map(w, axis=axis):
                surf = w.get_surface()
                surf.set_input_region(cairo.Region())
                surf.connect("layout", self._layout, axis)
            win.connect("map", on_map)
            win.connect("close-request", lambda _w: type(self)._all.pop(key, None) and False)   # se fue el monitor
            win.present()
            self._wins.append(win)

    def _layout(self, _surf, w, h, axis):
        v = (w, h)[axis]
        if v > 1 and v != self.free[axis]:
            self.free[axis] = v
            if min(self.free) > 1:
                self._changed()


# ───────────────────────────── punto de entrada ────────────────────────────
def wayland_insets(mon_x, mon_y, mon_w, mon_h):
    """Área usable en Wayland sin KDE (KDE la da el puente de KWin)."""
    if _hypr_socket():
        return hypr_insets(mon_x, mon_y, mon_w, mon_h)
    if os.environ.get("SWAYSOCK"):
        return i3_insets(mon_x, mon_y, mon_w, mon_h)
    return Insets(0, 0, 0, 0) if asks_nobody() else None    # la pantalla ya es el hueco libre (FreeArea)


def forget():
    """Algo cambió (una barra, un monitor): lo próximo se mide de nuevo."""
    _cache.clear()


def i3_running():
    return bool(os.environ.get("I3SOCK")) or (
        "i3" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower().split(":"))
