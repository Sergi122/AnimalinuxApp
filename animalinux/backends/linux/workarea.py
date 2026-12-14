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
  * Otros Wayland (Niri, LabWC, River, Wayfire...) → ``LayerProbe``: una
                 superficie layer-shell invisible anclada a los 4 bordes y con
                 zona exclusiva 0; el compositor le da justo el tamaño del área
                 libre. Solo dice el TAMAÑO, no de qué lado está la barra: lo
                 que falta en vertical se cuenta abajo (la mascota nunca queda
                 tapada; como mucho flota la altura de una barra de arriba).

Todo devuelve ``Insets`` en píxeles lógicos (los mismos de Gdk.Monitor) o
None si no se pudo medir; en ese caso quien llama conserva lo que tenía.
"""
from __future__ import annotations

import json
import os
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


def _hypr_monitors():
    path = _hypr_socket()
    if not path:
        return None
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        s.connect(path)
        s.sendall(b"j/monitors")
        data = b""
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            data += chunk
    return json.loads(data.decode("utf-8", "replace"))


def hypr_insets(mon_x, mon_y, mon_w, mon_h, monitors=None):
    mons = monitors if monitors is not None else _cached("hypr", _hypr_monitors)
    if not mons:
        return None
    for m in mons:
        if int(m.get("x", -1)) == mon_x and int(m.get("y", -1)) == mon_y:
            res = m.get("reserved") or [0, 0, 0, 0]      # [izq, arriba, der, abajo]
            if len(res) != 4:
                return None
            return sane(res, mon_w, mon_h)
    return None


# ───────────────────────────── Sway / i3 ───────────────────────────────────
_I3_MAGIC = b"i3-ipc"
_GET_WORKSPACES, _GET_OUTPUTS = 1, 3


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
class LayerProbe:
    """Mide el área libre en compositores sin IPC propio (Niri, LabWC, River,
    Wayfire, COSMIC...). La superficie es transparente, no recibe clics ni
    teclado y se destruye en cuanto el compositor le da tamaño."""

    _results: dict = {}           # (mon_x, mon_y) → Insets
    _pending: set = set()

    @classmethod
    def get(cls, monitor, mon_x, mon_y, mon_w, mon_h, on_done=None):
        key = (mon_x, mon_y)
        if key in cls._results:
            return cls._results[key]
        if key not in cls._pending:
            cls._pending.add(key)
            try:
                cls._start(monitor, key, mon_w, mon_h, on_done)
            except Exception:  # noqa: BLE001
                cls._pending.discard(key)
        return None

    @classmethod
    def forget(cls):
        cls._results.clear()

    @classmethod
    def _start(cls, monitor, key, mon_w, mon_h, on_done):
        import gi
        gi.require_version("Gtk", "4.0")
        gi.require_version("Gtk4LayerShell", "1.0")
        from gi.repository import GLib, Gtk
        from gi.repository import Gtk4LayerShell as LS
        if not LS.is_supported():
            cls._pending.discard(key)
            return
        win = Gtk.Window()
        win.set_decorated(False)
        win.add_css_class("animalinux-probe")
        LS.init_for_window(win)
        LS.set_layer(win, LS.Layer.BACKGROUND)
        LS.set_namespace(win, "animalinux-probe")
        LS.set_keyboard_mode(win, LS.KeyboardMode.NONE)
        LS.set_exclusive_zone(win, 0)       # respeta las zonas de las barras
        if monitor is not None:
            LS.set_monitor(win, monitor)
        for e in (LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
            LS.set_anchor(win, e, True)
        win.set_default_size(1, 1)
        state = {"done": False}

        def finish(w, h):
            if state["done"]:
                return False
            state["done"] = True
            cls._pending.discard(key)
            if w > 1 and h > 1:
                ins = sane((0, 0, max(0, mon_w - w), max(0, mon_h - h)), mon_w, mon_h)
                if ins is not None:
                    cls._results[key] = ins
                    if on_done:
                        on_done(ins)
            win.destroy()
            return False

        def check():
            if state["done"]:
                return False
            w, h = win.get_width(), win.get_height()
            if w > 1 and h > 1:
                return finish(w, h)
            return True

        def on_map(_w):
            surf = win.get_surface()
            if surf is not None:
                surf.set_input_region(_empty_region())
        win.connect("map", on_map)
        GLib.timeout_add(50, check)
        GLib.timeout_add(3000, lambda: finish(0, 0))   # el compositor no respondió
        win.present()


def _empty_region():
    import cairo
    return cairo.Region()


# ───────────────────────────── punto de entrada ────────────────────────────
def wayland_insets(monitor, mon_x, mon_y, mon_w, mon_h, on_done=None):
    """Área usable en Wayland sin KDE (KDE la da el puente de KWin)."""
    if _hypr_socket():
        return hypr_insets(mon_x, mon_y, mon_w, mon_h)
    if os.environ.get("SWAYSOCK"):
        return i3_insets(mon_x, mon_y, mon_w, mon_h)
    return LayerProbe.get(monitor, mon_x, mon_y, mon_w, mon_h, on_done)


def i3_running():
    return bool(os.environ.get("I3SOCK")) or (
        "i3" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower().split(":"))
