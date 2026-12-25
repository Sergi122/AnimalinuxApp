"""
Las ventanas del escritorio en X11 (Cinnamon, MATE, Xfce…), preguntadas al
gestor de ventanas por el estándar EWMH con python-xlib.

Sustituye a libwnck: es una biblioteca de GTK3 y no se puede cargar dentro de
una app GTK4 («Requiring namespace 'Gtk' version '3.0', but '4.0' is already
loaded»). El fallo se tragaba en silencio y, en esos escritorios, las mascotas
ni se subían a las ventanas ni descansaban con algo a pantalla completa.

snapshot(scale) -> (rects, fullscreen)
    rects       [(x0, y0, x1, y1)] de las ventanas normales a la vista, con su
                marco y sin la sombra que dibujan las apps GTK
    fullscreen  (x0, y0, x1, y1) de la ventana ACTIVA si está a pantalla
                completa y no es de AnimaLinux; si no, None

Usa una conexión propia, así que se puede llamar desde cualquier hilo.
"""
import os
import threading

_WANTED = ("_NET_WM_WINDOW_TYPE_NORMAL", "_NET_WM_WINDOW_TYPE_DIALOG")
_ALL_DESKTOPS = 0xFFFFFFFF


class _Desk:
    def __init__(self):
        from Xlib import display
        self.dpy = display.Display()
        self.root = self.dpy.screen().root
        self._atoms = {}

    def atom(self, name):
        a = self._atoms.get(name)
        if a is None:
            a = self._atoms[name] = self.dpy.intern_atom(name)
        return a

    def prop(self, win, name):
        p = win.get_full_property(self.atom(name), 0)      # 0 = de cualquier tipo
        return list(p.value) if p is not None and p.format == 32 else []

    def first(self, win, name, default=None):
        v = self.prop(win, name)
        return v[0] if v else default

    def rect(self, win):
        g = win.get_geometry()
        p = self.root.translate_coords(win, 0, 0)
        x0, y0, x1, y1 = p.x, p.y, p.x + g.width, p.y + g.height
        shadow = self.prop(win, "_GTK_FRAME_EXTENTS")       # izq, der, arriba, abajo
        if len(shadow) == 4:
            return x0 + shadow[0], y0 + shadow[2], x1 - shadow[1], y1 - shadow[3]
        frame = self.prop(win, "_NET_FRAME_EXTENTS")
        if len(frame) == 4:
            return x0 - frame[0], y0 - frame[2], x1 + frame[1], y1 + frame[3]
        return x0, y0, x1, y1

    def windows(self):
        from Xlib import error
        current = self.first(self.root, "_NET_CURRENT_DESKTOP")
        wanted = {self.atom(n) for n in _WANTED}
        skip = {self.atom("_NET_WM_STATE_SKIP_TASKBAR"), self.atom("_NET_WM_STATE_HIDDEN")}
        ids = (self.prop(self.root, "_NET_CLIENT_LIST_STACKING")
               or self.prop(self.root, "_NET_CLIENT_LIST"))
        out = []
        for xid in ids:
            win = self.dpy.create_resource_object("window", xid)
            try:
                if skip & set(self.prop(win, "_NET_WM_STATE")):
                    continue
                types = self.prop(win, "_NET_WM_WINDOW_TYPE")
                if types and not wanted & set(types):
                    continue
                desk = self.first(win, "_NET_WM_DESKTOP", current)
                if current is not None and desk not in (current, _ALL_DESKTOPS):
                    continue
                r = self.rect(win)
            except (error.BadWindow, error.BadDrawable):
                continue                                    # se cerró mientras tanto
            if r[2] - r[0] >= 80 and r[3] - r[1] >= 40:
                out.append(r)
        return out

    def fullscreen(self):
        from Xlib import error
        xid = self.first(self.root, "_NET_ACTIVE_WINDOW", 0)
        if not xid:
            return None
        win = self.dpy.create_resource_object("window", xid)
        try:
            if self.atom("_NET_WM_STATE_FULLSCREEN") not in self.prop(win, "_NET_WM_STATE"):
                return None
            # una cancha o un editor de AnimaLinux no cuenta
            if self.first(win, "_NET_WM_PID") == os.getpid():
                return None
            return self.rect(win)
        except (error.BadWindow, error.BadDrawable):
            return None


_desk = None
_lock = threading.Lock()


def snapshot(scale=1, windows=True):
    """(rects, fullscreen), en las mismas unidades que las mascotas (`scale`:
    aumento del monitor). None si no hay un X11 al que preguntar."""
    global _desk
    with _lock:
        try:
            if _desk is None:
                if not os.environ.get("DISPLAY"):
                    return None
                _desk = _Desk()
            rects = _desk.windows() if windows else []
            full = _desk.fullscreen()
        except Exception:  # noqa: BLE001 — se cortó la conexión: otra la próxima vez
            _desk = None
            return None
    s = max(1, scale or 1)
    if s != 1:
        rects = [tuple(int(v / s) for v in r) for r in rects]
        full = full and tuple(int(v / s) for v in full)
    return rects, full
