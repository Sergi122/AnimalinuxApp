"""
MascotWindow de Windows: la MISMA clase que X11 (poses, modo Vida, arrastre,
física, berrinches) con las piezas del sistema cambiadas por Win32:

  - siempre la ventana compacta (del tamaño del sprite + holgura), movida con
    SetWindowPos: nada de una superficie transparente del tamaño del monitor
    por mascota, que es lo que más cuesta en CPU/RAM;
  - estilo TOOLWINDOW|NOACTIVATE|TOPMOST (sin barra de tareas ni foco robado);
  - región de la ventana recortada a la caja del sprite (clic-through fuera);
  - puntero global con GetCursorPos; suelo = área de trabajo (sobre la barra).
"""
import os
import sys

from gi.repository import GLib

from ...overlay import x11_animation as _base
from . import win32

_DEBUG = bool(os.environ.get("ANIMALINUX_DEBUG"))


class MascotWindow(_base.MascotWindow):
    FORCE_COMPACT = True
    # la clase base llama a _set_position/_move_x11 dentro de su __init__:
    # estos valores deben existir ANTES de que corra
    _hwnd = None

    @property
    def _k(self):                  # lógico (GDK) -> físico (Win32)
        return win32.system_scale()

    def __init__(self, app, anim, frames_dir, on_moved):
        super().__init__(app, anim, frames_dir, on_moved)
        self.connect("map", lambda *_: GLib.idle_add(self._init_native))

    def present(self):
        """Solo enseñarla: el present() de GTK pide además el foco (SetFocus)
        y se lo quitaba a la ventana de la app en la que estabas escribiendo."""
        self.set_visible(True)

    def do_show(self):
        """GTK enseña las ventanas activándolas (SW_SHOWNORMAL no hace caso de
        WS_EX_NOACTIVATE): aparecía una mascota y lo que estabas escribiendo
        dejaba de llegar a tu programa. Se enseña antes, ya en su sitio y sin
        activar; si ya está a la vista, GTK no lo vuelve a hacer."""
        self.realize()                  # aquí nace la ventana de Windows
        h = win32.hwnd_from_gtk(self)
        if h is not None:
            win32.make_overlay_window(h)
            win32.show_without_focus(h, *self._native_pos())
        _base.MascotWindow.do_show(self)

    # ---- posición: nunca fuera de la pantalla ----
    def _set_position(self, x, y):
        """Las posiciones guardadas pueden venir de otra resolución o monitor
        (p.ej. x=1466 en una pantalla de 1024): la mascota quedaría invisible
        y sin forma de recuperarla. Se recorta a la pantalla visible."""
        x = min(int(x), max(0, self._screen_w - self._cat_w))
        y = min(int(y), max(0, self._screen_h - self._floor_offset_y - self._cat_h))
        if _DEBUG:
            print(f"[win32] {self.anim.get('name')}: pos=({x},{y}) "
                  f"screen=({self._screen_w}x{self._screen_h}) "
                  f"cat=({self._cat_w}x{self._cat_h})", file=sys.stderr, flush=True)
        super()._set_position(x, y)

    # ---- ventana nativa ----
    def _init_native(self):
        h = win32.hwnd_from_gtk(self)
        if h is None:
            return False
        self._hwnd = h
        win32.make_overlay_window(h)
        self._xpos = None
        self._move_x11()
        self._update_input_region()
        return False

    def _native_pos(self):
        return (int((self._mon_x + self._x - self._pad) * self._k),
                int((self._mon_y + self._y - self._pad) * self._k))

    def _move_x11(self):          # mismo nombre: la clase base lo llama
        if self._hwnd is None:
            return
        pos = self._native_pos()
        if pos == self._xpos:
            return                 # sin cambio: ni una llamada al sistema
        self._xpos = pos
        win32.move_window(self._hwnd, pos[0], pos[1])

    def _update_input_region(self):
        """SetWindowRgn recorta lo clicable Y TAMBIÉN lo que se pinta: con el
        recorte al sprite, los globos/nubes de encima quedaban invisibles.
        Mientras haya uno, la región se amplía hasta cubrirlo."""
        if self._hwnd is None:
            return
        k = self._k
        x, y, w, h = self._pad, self._pad, self._cat_w, self._cat_h
        extra = getattr(self, "_deco_pad", 0) if getattr(self._paintable, "_bubble", None) else 0
        if extra:
            top = max(0, self._pad - extra)
            x, w = 0, self._cat_w + 2 * self._pad
            h += y - top
            y = top
        win32.set_window_shape(self._hwnd, x * k, y * k, w * k, h * k)

    def _deco_changed(self):
        super()._deco_changed()
        self._update_input_region()

    def _set_behind_windows(self, on):
        if self._hwnd is not None:
            win32.set_bottom(self._hwnd, on)

    # ---- puntero global ----
    def _global_pointer(self):
        p = win32.cursor_pos()
        if p is None:
            return None
        return int(p[0] / self._k), int(p[1] / self._k)

    def _poll_grab_cursor(self):
        p = self._global_pointer()
        if p is not None:
            self._on_grab_motion(None, p[0] - self._mon_x, p[1] - self._mon_y)

    # ---- suelo: encima de la barra de tareas (o de la de otra shell) ----
    def _measure_insets(self, x, y, w, h):
        k = self._k
        ins = win32.monitor_insets((x + w / 2) * k, (y + h / 2) * k)
        if ins is None:
            return None
        l, t, r, b = (int(v / k) for v in ins)
        return (l, t, r, b) if min(l, t, r, b) >= 0 and l + r < w / 3 and t + b < h / 3 else None
