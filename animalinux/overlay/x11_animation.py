"""
Capa visible en X11 (GNOME, Cinnamon, MATE, Xfce...): una ventana normal de
GTK4, sin decorar, con hints EWMH de "siempre encima" (ver _x11_hints.py) en
vez de wlr-layer-shell (que es exclusivo de compositores wlroots como
Hyprland/Sway y no existe en X11).

Es la contraparte de normal_animation.py: MISMA interfaz pública (constructor,
start, set_fps, set_scale, set_mode, set_paused, center_x, destroy_window) para
que mascot_manager.py no necesite saber qué backend está usando. La lógica de
comportamiento (poses, arrastre, física, modo Vida) es idéntica: se reutiliza
LiveAnimationMixin tal cual.

IMPORTANTE: este módulo NO importa nada de normal_animation.py a propósito.
normal_animation.py hace gi.require_version("Gtk4LayerShell", ...) sin try/except
al cargarse, así que en una máquina sin gtk4-layer-shell instalado (cualquier
Mint/Ubuntu real) importarlo haría crashear también a este backend. Por eso
ScaledPaintable/_apply_transparency están duplicados aquí en vez de importados:
es la única forma de que el backend X11 quede totalmente aislado del wlroots.

Nota: igual que en Wayland, el truco de la ventana fullscreen-transparente con
el sprite movido por márgenes internos aplica sin cambios: Gdk.Surface.set_input_region
(click-through) ya es una API portable entre backends X11/Wayland de GDK4.
"""
import os

import random

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gdk, GLib, GObject, Graphene  # noqa: E402

from .live_animation import LiveAnimationMixin  # noqa: E402
from .poses import PoseLoaderMixin  # noqa: E402
from .toy import ToyMixin  # noqa: E402
from . import _x11_hints, _x11_panel
from .clock import Clock  # noqa: E402
from . import bubble as _bubble
from . import layers as _layers  # noqa: E402
from .. import settings
from ..mainloop import on_main, when_free

_CSS_APPLIED = False


class ScaledPaintable(GObject.GObject, Gdk.Paintable):
    """Envuelve una textura y reporta su tamaño intrínseco MULTIPLICADO por un
    factor de escala. Así GtkPicture toma como tamaño natural el escalado y el
    sprite puede agrandarse Y EMPEQUEÑECERSE (un size_request menor que el
    intrínseco no encoge un GtkPicture; esto sí). GTK escala al dibujar, sin
    re-rasterizar píxeles."""
    def __init__(self):
        super().__init__()
        self._tex = None
        self._scale = 1.0
        self._bw = 1
        self._bh = 1
        # deformación dinámica (squash&stretch + inclinación) ANCLADA en los
        # pies. No cambia el tamaño intrínseco (no thrashea el layout): solo
        # transforma el dibujo en do_snapshot.
        self._sx = 1.0
        self._sy = 1.0
        self._lean = 0.0   # grados
        self._bob = 0.0    # desplazamiento vertical, fracción de la altura (+ = arriba)
        self._mirror = False   # espejo horizontal (mirar a la izquierda)
        self._spin = 0.0       # giro sobre el CENTRO (juguetes que ruedan), grados
        self._bubble = None    # (textura, w, h, ancla) del globo/cartel, ver bubble.py
        self._layers = None    # capas de una Contador con teclado, ver layers.py

    def set_texture(self, tex):
        if tex is self._tex:
            return
        self._tex = tex
        if tex is not None:
            self._bw = tex.get_intrinsic_width()
            self._bh = tex.get_intrinsic_height()
        self.invalidate_contents()

    def set_scale_factor(self, s):
        self._scale = max(0.05, float(s))
        self.invalidate_size()

    def set_squash(self, sx, sy):
        if (sx, sy) != (self._sx, self._sy):
            self._sx, self._sy = sx, sy
            self.invalidate_contents()

    def set_mirror(self, on):
        on = bool(on)
        if on != self._mirror:
            self._mirror = on
            self.invalidate_contents()

    def set_bob(self, frac):
        if frac != self._bob:
            self._bob = frac
            self.invalidate_contents()

    def set_spin(self, deg):
        if deg != self._spin:
            self._spin = deg
            self.invalidate_contents()

    def set_layers(self, layers):
        self._layers = layers or None
        self.invalidate_contents()

    def set_bubble(self, bubble):
        self._bubble = bubble
        self.invalidate_contents()

    def set_lean(self, deg):
        if deg != self._lean:
            self._lean = deg
            self.invalidate_contents()

    def do_get_intrinsic_width(self):
        return max(1, int(self._bw * self._scale))

    def do_get_intrinsic_height(self):
        return max(1, int(self._bh * self._scale))

    def do_snapshot(self, snapshot, width, height):
        if self._tex is None:
            return
        sx, sy, lean, bob = self._sx, self._sy, self._lean, self._bob
        deform = (sx != 1.0 or sy != 1.0 or lean != 0.0 or bob != 0.0)
        if self._spin:
            snapshot.save()
            snapshot.translate(Graphene.Point().init(width / 2.0, height / 2.0))
            snapshot.rotate(self._spin)
            snapshot.translate(Graphene.Point().init(-width / 2.0, -height / 2.0))
        if deform:
            snapshot.save()
            snapshot.translate(Graphene.Point().init(width / 2.0, height - bob * height))
            if lean:
                snapshot.rotate(lean)
            if sx != 1.0 or sy != 1.0:
                snapshot.scale(sx, sy)
            snapshot.translate(Graphene.Point().init(-width / 2.0, -height))
        if self._mirror:
            snapshot.save()
            snapshot.translate(Graphene.Point().init(width / 2.0, 0))
            snapshot.scale(-1.0, 1.0)
            snapshot.translate(Graphene.Point().init(-width / 2.0, 0))
            self._tex.snapshot(snapshot, width, height)
            _layers.draw(snapshot, self._layers, width, height)
            snapshot.restore()
        else:
            self._tex.snapshot(snapshot, width, height)
            _layers.draw(snapshot, self._layers, width, height)
        if deform:
            snapshot.restore()
        if self._spin:
            snapshot.restore()
        if self._bubble is not None:
            _bubble.snapshot_any(snapshot, self._bubble, width, height)


def _apply_transparency(display):
    global _CSS_APPLIED
    if _CSS_APPLIED:
        return
    provider = Gtk.CssProvider()
    css = (
        "window.animalinux-mascot {"
        "  background: transparent;"
        "  background-color: transparent;"
        "  background-image: none;"
        "  box-shadow: none;"
        "}"
        "window.animalinux-mascot * {"
        "  background: transparent;"
        "  background-color: transparent;"
        "  background-image: none;"
        "}"
    )
    if hasattr(provider, "load_from_string"):
        provider.load_from_string(css)
    else:
        provider.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_display(
        display, provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1
    )
    _CSS_APPLIED = True


class MascotWindow(PoseLoaderMixin, ToyMixin, LiveAnimationMixin, Gtk.Window):
    BAKE = False   # en X11 las texturas se dejan a resolución original
    FORCE_COMPACT = False   # los backends derivados (Windows) siempre usan ventana del tamaño del sprite

    # Hacia dónde mira: se espeja al dibujar (sin texturas «flip» duplicadas en memoria).
    @property
    def _facing_left(self):
        return self._face_left_v

    @_facing_left.setter
    def _facing_left(self, v):
        v = bool(v)
        self._face_left_v = v
        pt = getattr(self, "_paintable", None)
        if pt is not None:
            pt.set_mirror(v)

    def __init__(self, app, anim, frames_dir, on_moved):
        super().__init__(application=app)
        self._app = app
        self.anim = anim
        self.on_moved = on_moved
        self._frames_dir = str(frames_dir)
        self.mode = anim.get("mode", "gif")

        # poses: nombre -> {"normal":[tex], "flip":[tex]}
        self._poses = {}
        self._pose = "default"
        self._facing_left = False
        self._index = 0
        self._anim_id = None
        self._behavior_id = None
        self._tick_id = None
        self._paused = False
        self._dragging = False
        self._grabbing = False   # True mientras sigue el cursor (modo grab)
        self._xlib_disp = None   # conexión perezosa para sondear el cursor global
        # Modo compacto (experimental, opción compact_x11 en library.json): la
        # ventana mide lo que el sprite (+ holgura para squash/bob) y se MUEVE
        # por Xlib, en vez de una ventana transparente del tamaño del monitor.
        # Con 8 mascotas evita 8 superficies ARGB a pantalla completa que el
        # compositor tiene que mezclar en cada fotograma.
        self._compact = self.FORCE_COMPACT or bool(app.library.config.get("compact_x11", False))
        self._pad = 0
        self._xdpy = None
        self._xwin = None
        self._xpos = None
        # Dónde quedó de verdad la ventana fullscreen respecto del monitor. GNOME
        # (Mutter) no deja una ventana normal encima de su barra superior y la
        # baja (p. ej. a y=29): sin restar esto, todo se dibuja más abajo y las
        # mascotas quedan tapadas por la barra de abajo. Ver _measure_win_offset.
        self._win_dx = 0
        self._win_dy = 0
        self._cursor_task = None
        self._drag_ptr0 = None

        # estado de comportamiento
        self._state = "idle"
        self._state_ttl = 0
        self._dir = 1
        self._speed = 0
        self._floor_y = 0      # borde inferior fijo (nunca cambia salvo al reescalar)
        self._jump_vy = 0
        self._greet_ttl = 0
        self._screen_w, self._screen_h = 1920, 1080
        # px libres bajo el área de trabajo (_NET_WORKAREA) que install.sh
        # midió una vez: el hueco que deja la barra de tareas u otro panel
        # anclado abajo. El suelo se calcula por encima de esto para que la
        # mascota no camine tapada por la barra.
        # saneado: valores >120px no pueden ser una barra de tareas real (ver
        # install.sh) — si settings.json quedó con un valor disparatado de una
        # detección multi-monitor defectuosa, se ignora en vez de clavar la
        # mascota en el borde superior de la pantalla.
        floor_offset = settings.get("floor_offset_px", 0)
        self._floor_offset_y = floor_offset if 0 <= floor_offset <= 120 else 0

        # física del tiro (parabólica)
        self._toss_vx = 0.0
        self._toss_vy = 0.0    # velocidad vertical durante el tiro

        self.add_css_class("animalinux-mascot")
        self.set_decorated(False)
        self.set_resizable(False)

        # Sin layer-shell: la ventana es una GtkWindow normal. El tipo de
        # ventana (UTILITY, sin foco automático, sin decorar) hay que
        # fijarlo ANTES de mapear (xfwm4 lo ignora si se hace después, ver
        # _x11_hints.py); el estado always-on-top/skip-taskbar/sticky va por
        # ClientMessage EWMH tras el mapeo, que es cuando ese protocolo
        # exige mandarlo.
        self.connect("realize", lambda *_: _x11_hints.apply_ewmh_hints_early(self))
        self.connect("map", lambda *_: _x11_hints.apply_ewmh_hints_late(self))

        self._load_poses()
        scale = anim.get("scale", 1.0)
        w = int(anim.get("width", 100) * scale)
        h = int(anim.get("height", 100) * scale)
        self._cat_w = w
        self._cat_h = h
        self._pad = self._calc_pad()

        # El sprite se muestra a través de un ScaledPaintable: una sola vez se
        # asigna al picture y luego sólo cambiamos su textura (cada frame) y su
        # factor de escala (al hacer zoom). Esto permite empequeñecer el sprite,
        # cosa que size_request por sí solo NO logra en un GtkPicture.
        self._paintable = ScaledPaintable()
        self._paintable.set_scale_factor(scale)
        self.picture = Gtk.Picture()
        self.picture.set_can_shrink(True)
        self.picture.set_content_fit(Gtk.ContentFit.FILL)
        self.picture.set_halign(Gtk.Align.START)
        self.picture.set_valign(Gtk.Align.START)
        # overflow visible: el squash&stretch/lean puede dibujar fuera de la
        # caja del sprite (estirado o inclinado) sin que se recorte.
        self.picture.set_overflow(Gtk.Overflow.VISIBLE)
        self.picture.set_paintable(self._paintable)
        first = self._frames_for("default")
        if first:
            self._paintable.set_texture(first[0])

        # contenedor que se mueve dentro de la ventana fullscreen vía márgenes
        # (la ventana nunca se mueve ni se redimensiona). NO se ponen botones ni
        # opciones encima del sprite: la gestión se hace desde la ventana de
        # control / bandeja, no sobre la mascota.
        self._overlay = Gtk.Box()
        # SIN halign/valign=START aquí: combinado con el Box (horizontal por
        # defecto) es un bug real de GTK4 que le da alto=0 en la asignación
        # aunque el tamaño natural medido sea correcto (reproducido de forma
        # aislada), dejando el picture en 0x0 y sin dibujar nunca (do_snapshot
        # no se llega a invocar). El Box se queda con su FILL por defecto —
        # el posicionamiento ya lo dan los márgenes (_set_position) y el
        # propio picture (start/start) dentro de él.
        self._overlay.set_overflow(Gtk.Overflow.VISIBLE)
        self._overlay.append(self.picture)
        self.set_child(self._overlay)

        # posición inicial del sprite (márgenes de la picture)
        self._set_position(anim.get("x", 100), anim.get("y", 100))
        # refrescar la región de input al mapear/redibujar (evita bloquear clics)
        self._region_key = None      # última zona clicable enviada
        self.connect("map", self._on_map_region)
        self.connect("map", lambda *_: self._update_screen_size())     # pudo cambiar mientras estaba escondida
        self.connect("map", lambda *_: self._move_x11() if self._compact else None)
        # el gestor de ventanas coloca la ventana un poco DESPUÉS del map
        self.connect("map", lambda *_: [GLib.timeout_add(t, self._measure_win_offset)
                                        for t in (300, 1500)])

        _apply_transparency(self.get_display() or Gdk.Display.get_default())

        # arrastrar (botón izquierdo Y derecho).
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self._on_drag_begin)
        drag.connect("drag-update", self._on_drag_update)
        drag.connect("drag-end", self._on_drag_end)
        self.add_controller(drag)

        drag_right = Gtk.GestureDrag()
        drag_right.set_button(3)
        drag_right.connect("drag-begin", self._on_drag_begin)
        drag_right.connect("drag-update", self._on_drag_update)
        drag_right.connect("drag-end", self._on_drag_end)
        self.add_controller(drag_right)

        # cursor encima -> saludar (en la picture, solo pixels opacos)
        motion = Gtk.EventControllerMotion()
        motion.connect("enter", self._on_cursor_enter)
        self.picture.add_controller(motion)

        # tocarla (click) -> reaccionar / enojarse
        click = Gtk.GestureClick()
        click.connect("pressed", self._on_click)
        self.picture.add_controller(click)

        # motion en la VENTANA fullscreen: en modo grab el sprite sigue el cursor
        # por todo el escritorio (la región de input cubre toda la pantalla).
        win_motion = Gtk.EventControllerMotion()
        win_motion.connect("motion", lambda c, x, y: None if self._compact
                           else self._on_grab_motion(c, x + self._win_dx, y + self._win_dy))
        self.add_controller(win_motion)

        # estado de interacción
        self._anger = 0          # sube al tocarla repetido
        self._react_ttl = 0      # ticks de reacción (jitter)
        self._jitter_base = 0    # x base mientras tiembla
        self._last_drag = None   # (t, ox, oy) para medir velocidad de arrastre
        self._grab_ttl  = 0      # ticks en estado "agarra el ratón"
        self._grab_anchor = None # ancla (mx,my,x,y) para seguir el cursor relativo
        self._rest_ttl  = 0      # ticks de reposo tras aterrizar
        self._greet_cd  = 0      # cooldown anti-bucle de saludos

        # ── mejoras modo Vida ───────────────────────────────────────────────
        self._walk_phase = 0.0   # fase de caminado ligada a la DISTANCIA (idea 2)
        self._sq_sx = 1.0        # squash & stretch dinámico (idea 1)
        self._sq_sy = 1.0
        self._lean = 0.0         # inclinación al lanzarse/caer (idea 10)
        self._lean_target = 0.0
        self._last_cursor_x = None  # última X del cursor sobre la mascota (idea 6)
        self._phys_k = 1.0       # factor de física según tamaño (idea 3)
        self._gravity = 2.0      # = live_animation.GRAVITY; se recalcula en _enter_life
        self._idle_accum = 0     # acumulador para dormirse (idea 4)
        self._sleep_phase = 0
        self._mon_x = 0          # offset del monitor (idea 5/8)
        self._mon_y = 0
        self._ground_y = 0       # y-tope del sprite cuando está apoyado (idea 5)
        self._climb_target = None  # (x, y_tope, altura) al trepar a una ventana
        self._retreat_from = None  # X de la otra mascota tras saludarse (idea 7)
        # berrinche por aburrimiento (idea 11)
        self._last_interaction = GLib.get_monotonic_time()
        self._orig_scale = anim.get("scale", 1.0)

    # ---------- posición ----------
    def _set_position(self, x, y):
        self._x = max(0, int(x))
        self._y = max(0, int(y))
        if self._compact:
            self._overlay.set_margin_start(self._pad)
            self._overlay.set_margin_top(self._pad)
            self._move_x11()
        else:
            self._overlay.set_margin_start(max(0, self._x - self._win_dx))
            self._overlay.set_margin_top(max(0, self._y - self._win_dy))
        self._update_input_region()

    def _measure_win_offset(self):
        """Lee por Xlib dónde está la ventana fullscreen y guarda su desplazamiento
        respecto del monitor (ver _win_dy en __init__)."""
        if self._compact:
            return False
        try:
            r = _x11_hints._x11_window(self)
            if r is None:
                return False
            dpy, xwin = r
            try:
                pos = dpy.screen().root.translate_coords(xwin, 0, 0)
                dx, dy = pos.x - self._mon_x, pos.y - self._mon_y
            finally:
                dpy.close()
        except Exception:  # noqa: BLE001
            return False
        if not (0 <= dx <= 200 and 0 <= dy <= 200):
            return False
        if (dx, dy) != (self._win_dx, self._win_dy):
            self._win_dx, self._win_dy = dx, dy
            self._set_position(self._x, self._y)
        return False

    # ---------- modo compacto ----------
    def _calc_pad(self):
        if not self._compact:
            return 0
        return max(int(0.45 * max(self._cat_w, self._cat_h)) + 6, self._deco_pad)

    def _deco_changed(self):
        """Hay (o se quitó) un globo encima: la ventana compacta se agranda."""
        if self._compact:
            pad = self._calc_pad()
            if pad != self._pad:
                self._pad = pad
                self._apply_win_size()
                self._xpos = None
        self._set_position(self._x, self._y)

    def _set_behind_windows(self, on):
        """Escondidas: por debajo del resto de ventanas (EWMH BELOW)."""
        _x11_hints.set_below(self, on)

    def _cursor_global(self):
        return self._global_pointer()

    def _win_dims(self):
        if self._compact:
            return (self._cat_w + 2 * self._pad, self._cat_h + 2 * self._pad)
        return (self._screen_w, self._win_h())

    def _apply_win_size(self):
        w, h = self._win_dims()
        self.set_size_request(w, h)
        self.set_default_size(w, h)

    def _move_x11(self):
        """Coloca la ventana compacta en coordenadas globales (Xlib)."""
        try:
            if self._xwin is None:
                r = _x11_hints._x11_window(self)
                if r is None:
                    return
                self._xdpy, self._xwin = r
            pos = (int(self._mon_x + self._x - self._pad),
                   int(self._mon_y + self._y - self._pad))
            if pos == self._xpos:
                return   # sin cambio: evita un viaje al servidor X por tick
            self._xpos = pos
            self._xwin.configure(x=pos[0], y=pos[1])
            self._xdpy.flush()
        except Exception:  # noqa: BLE001
            pass

    def _on_map_region(self, *_):
        self._region_key = None      # ventana nueva: hay que volver a mandarla
        self._update_input_region()

    def _update_input_region(self):
        """Limita lo clicable a la caja del sprite. Antes, en modo grab, esto
        se expandía a TODA la pantalla para poder recibir eventos de motion
        del cursor en cualquier punto — pero de paso volvía la ventana
        (invisible, sin decorar, cubriendo el monitor entero) opaca a
        CUALQUIER click del resto del escritorio mientras duraba el agarre
        (~5s tras 4 toques seguidos), dejando sin efecto los clics con los
        que el usuario intentaba llevarse el foco a otra ventana — se sentía
        como si el teclado se hubiese quedado atrapado. Ahora el seguimiento
        del cursor durante el agarre se hace sondeando su posición global vía
        Xlib (ver _poll_grab_cursor), así que la región de input ya no
        necesita cubrir más que el propio sprite en ningún estado."""
        surf = self.get_surface()
        if surf is None:
            return
        try:
            import cairo
            ix, iy = ((self._pad, self._pad) if self._compact
                      else (self._x - self._win_dx, self._y - self._win_dy))
            box = (ix, iy, self._cat_w, self._cat_h)
            if box == self._region_key:
                return      # repetirla obliga a GTK a hacer otro cuadro
            surf.set_input_region(cairo.Region(cairo.RectangleInt(*box)))
            self._region_key = box
        except Exception:  # noqa: BLE001
            pass

    def _on_drag_begin(self, gesture, sx, sy):
        if self._state == "grab":
            gesture.set_state(Gtk.EventSequenceState.DENIED)
            return
        if self.mode == "life":
            self._wake()          # idea 4: arrastrarla la despierta
        self._dragging = True
        self._drag_origin = (self._x, self._y)
        self._toss_vx = 0.0
        self._toss_vy = 0.0
        # cancela un temblor/saludo pendiente para que no actúe al soltar
        self._react_ttl = 0
        self._greet_ttl = 0
        self._last_drag = (GLib.get_monotonic_time(), 0.0, 0.0)
        if self._compact:
            # la ventana se mueve con el puntero: los offsets del gesto no
            # sirven; se sigue el puntero global por Xlib
            self._drag_ptr0 = self._global_pointer()
            self._cursor_task = Clock.get().every(16, self._drag_poll)

    def _global_pointer(self):
        try:
            from Xlib import display as xlib_display
            if self._xlib_disp is None:
                self._xlib_disp = xlib_display.Display()
            ptr = self._xlib_disp.screen().root.query_pointer()
            return ptr.root_x, ptr.root_y
        except Exception:  # noqa: BLE001
            return None

    def _drag_poll(self):
        if not self._dragging:
            self._cursor_task = None
            return False
        p = self._global_pointer()
        if p is not None and self._drag_ptr0 is not None:
            self._drag_follow(p[0] - self._drag_ptr0[0], p[1] - self._drag_ptr0[1])
        return True

    def _drag_follow(self, ox, oy):
        x0, y0 = self._drag_origin
        self._set_position(x0 + ox, y0 + oy)
        now = GLib.get_monotonic_time()
        if self._last_drag:
            t0, ox0, oy0 = self._last_drag
            dt = (now - t0) / 1_000_000.0
            if dt > 0.01:
                self._drag_vx = (ox - ox0) / dt
                self._drag_vy = (oy - oy0) / dt
                self._last_drag = (now, ox, oy)

    def _on_drag_update(self, gesture, ox, oy):
        if self._state == "grab" or self._compact:
            return
        x0, y0 = self._drag_origin
        self._set_position(x0 + ox, y0 + oy)
        now = GLib.get_monotonic_time()
        if self._last_drag:
            t0, ox0, oy0 = self._last_drag
            dt = (now - t0) / 1_000_000.0
            if dt > 0.01:
                self._drag_vx = (ox - ox0) / dt
                self._drag_vy = (oy - oy0) / dt
                self._last_drag = (now, ox, oy)

    def _on_drag_end(self, gesture, ox, oy):
        self._dragging = False
        if self._cursor_task is not None:
            Clock.get().cancel(self._cursor_task)
            self._cursor_task = None
        if self.mode in ("life", "toy") and self._state != "grab":
            vx = getattr(self, "_drag_vx", 0.0)   # px/seg (medido en drag-update)
            vy = getattr(self, "_drag_vy", 0.0)
            # si el último movimiento fue hace rato, soltaste PARADO → sin impulso
            last = getattr(self, "_last_drag", None)
            if last is not None:
                age = (GLib.get_monotonic_time() - last[0]) / 1_000_000.0
                if age > 0.08:
                    vx = vy = 0.0
            speed = (vx * vx + vy * vy) ** 0.5
            if self.mode == "toy":
                self.toy_throw(vx, vy)
            elif speed > 250:
                # LANZAR: impulso horizontal → arco parabólico. px/seg → px/tick
                # con factor pequeño y ACOTADO (máx 14 px/tick) para que sea un
                # lanzamiento creíble y NUNCA un salto/teletransporte.
                self._toss_vx = max(-14.0, min(14.0, vx * 0.012))
                self._toss_vy = max(-18.0, min(2.0,  vy * 0.012))
                self._state = "toss"
            else:
                # soltar parado → cae recto al suelo, X no cambia
                self._toss_vx = 0.0
                self._toss_vy = 0.0
                self._state = "falling"
            if self.mode == "life":
                self._pose = "jump" if self._has_pose("jump") else "default"
        if self.on_moved:
            self.on_moved(self.anim["id"], self._x, self._y)
        self._drag_vx = 0.0
        self._drag_vy = 0.0

    def _on_cursor_enter(self, controller, x, y):
        if self.mode == "life" and self._state != "grab":
            self._wake()              # pasar el cursor por encima = atención
            self.trigger_greet()

    def _on_click(self, gesture, n_press, x, y):
        if self.annoy_click():
            return                            # ya se va, enojada
        if self.mode == "life":
            self._react_to_touch()
        elif self.mode == "toy":
            if n_press >= 2:
                on_main(self._app.manager.remove_toy, self.anim["id"])
            else:
                self.kick(random.choice((-1, 1)), 0.6)
        else:
            self.poke()                       # GIF: saltito y corazón

    def _poll_grab_cursor(self):
        """Durante el agarre por enojo (no el berrinche por aburrimiento, que
        no persigue el cursor), sigue el puntero sondeando su posición
        GLOBAL vía Xlib en cada tick en vez de depender de eventos de motion
        de GTK — esos solo llegan si la región de input de la ventana cubre
        el punto, y ya no la expandimos a toda la pantalla (ver
        _update_input_region). Reusa la lógica de anclaje de
        _on_grab_motion pasándole coordenadas relativas al monitor."""
        try:
            from Xlib import display as xlib_display
            if self._xlib_disp is None:
                self._xlib_disp = xlib_display.Display()
            ptr = self._xlib_disp.screen().root.query_pointer()
            gx, gy = ptr.root_x, ptr.root_y
        except Exception:  # noqa: BLE001
            return
        self._on_grab_motion(None, gx - self._mon_x, gy - self._mon_y)

    # ---------- poses / texturas ----------
    def _win_h(self):
        """Alto REAL pedido para la ventana: 1px más que el monitor.
        Algunos compositores (xfwm4, Muffin) "desredirigen" automáticamente
        cualquier ventana sin decorar que coincide EXACTAMENTE con la
        geometría del monitor, tratándola como un juego/vídeo a pantalla
        completa — deja de componerse un instante (se ve parpadear al
        aterrizar de un salto, cuando hay más actividad de redibujado) hasta
        que el compositor se estabiliza. _NET_WM_BYPASS_COMPOSITOR=2 (ver
        _x11_hints.py) pide no hacerlo, pero no todos los compositores lo
        respetan para ventanas normales. Pedir 1px de más rompe la
        coincidencia exacta sin que se note (el sprite se sigue posicionando
        con self._screen_h, que es el alto REAL del monitor)."""
        return self._screen_h + 1

    # ---------- arranque ----------
    def start(self):
        # Tamaño fullscreen ANTES de mapear: en xfwm4 (a diferencia de
        # Muffin/Cinnamon) una GtkWindow tipo NORMAL recién mapeada recibe
        # una geometría/decoración "de aplicación normal" del gestor de
        # ventanas que un set_size_request/set_default_size POSTERIOR al
        # mapeo no siempre logra revertir del todo (se veía como una
        # ventana chica, no fullscreen). Al pedir ya aquí el tamaño real del
        # monitor (con la pantalla primaria como estimación previa al
        # mapeo) evitamos depender de ese resize tardío.
        self._update_screen_size()
        self._apply_win_size()
        self.present()
        # Refinar tras mapear: el monitor real (si hay varios, o difiere del
        # supuesto por defecto) solo se conoce con certeza una vez la
        # superficie está asociada a uno concreto.
        self._update_screen_size()
        self._apply_win_size()
        self.queue_resize()
        if self._compact:
            self._move_x11()
        if self.mode == "life":
            self._enter_life()
        elif self.mode == "toy":
            self._set_position(self._x, self._y)
            self._enter_toy()
        else:
            self._set_position(self._x, self._y)
        self._schedule_anim()
        when_free(self._update_input_region)
        # Mantener vivo el frame clock en modo CONTINUO (ver normal_animation.py
        # para el porqué: evita que la mascota se congele bajo fullscreen ajeno).
        # (Probado desactivarlo para descartar que saturara al compositor: no
        # arregla las desapariciones y además introduce congelados propios de
        # la app — se mantiene activo.)
        # Reloj continuo de GTK: costaba 5-13 % de CPU por mascota en una sesión X11 sin GPU
        # (medido en MATE/GNOME/Cinnamon) y las animaciones siguen fluidas sin él porque el
        # reloj compartido pide el repintado cuando cambia la textura. Se puede volver al
        # comportamiento anterior con ANIMALINUX_KEEP_TICK=1.
        if self._tick_id is None and os.environ.get("ANIMALINUX_KEEP_TICK"):
            self._tick_id = self.add_tick_callback(self._keep_clock_alive)

    def _keep_clock_alive(self, widget, clock):
        return GLib.SOURCE_CONTINUE

    def _update_screen_size(self):
        try:
            display = self.get_display() or Gdk.Display.get_default()
            mon = None
            surf = self.get_surface()
            if surf is not None and hasattr(display, "get_monitor_at_surface"):
                mon = display.get_monitor_at_surface(surf)
            mons = display.get_monitors()
            if mon is None and mons.get_n_items() > 0:
                mon = mons.get_item(0)
            if mon is not None:
                geo = mon.get_geometry()
                was = self._screen_w, self._screen_h, self._mon_x, self._mon_y
                self._screen_w, self._screen_h = geo.width, geo.height
                self._mon_x, self._mon_y = geo.x, geo.y
                if was != (geo.width, geo.height, geo.x, geo.y) and self.get_mapped():
                    self._move_x11() if self._compact else self._apply_win_size()
        except Exception:  # noqa: BLE001
            pass
        self._refresh_floor_offset()

    def refresh_floor_gap(self):
        self._refresh_floor_offset()

    def _refresh_floor_offset(self):
        """Mide en vivo el panel anclado ABAJO (struts EWMH, ver _x11_panel)
        para que la mascota se pose encima de la barra y no detrás. Con el
        panel arriba/al lado el hueco es 0; si no se puede medir se conserva
        el valor de install.sh."""
        ins = self._measure_insets(getattr(self, "_mon_x", 0), getattr(self, "_mon_y", 0),
                                   self._screen_w, self._screen_h)
        if self._floor_y or self.mode not in ("life", "toy"):
            self._apply_insets(ins)
        elif ins is not None:                # aún sin suelo: solo guardar
            self._inset_l, self._inset_t, self._inset_r = ins[:3]
            self._floor_offset_y = ins[3]

    def _measure_insets(self, *mon):
        from ..backends.linux import workarea
        ins = workarea.i3_insets(*mon) if workarea.i3_running() else None   # i3: su IPC sabe de i3bar y gaps
        if ins is None:                      # una medida para todas las mascotas del monitor
            ins = workarea.sane(workarea._cached(("x11", *mon), lambda: _x11_panel.insets(*mon)), *mon[2:])
        return ins

    # ---------- animación de frames ----------
    def _schedule_anim(self):
        if self._anim_id:
            Clock.get().cancel(self._anim_id)
            self._anim_id = None
        if self._paused:
            return
        fps = max(1, int(self.anim.get("fps", 12)))
        self._anim_id = Clock.get().every(1000.0 / fps, self._anim_tick,
                                          tol_ms=min(15, 120 / fps))

    def _anim_tick(self):
        frames = self._frames_for(self._pose)
        if self._paused or len(frames) == 0:
            return True
        if self.mode == "counter" and self._counter_tick(frames):
            return True
        if self.mode == "life" and self._pose == "walk" and self._state == "walk":
            self._index = self._walk_frame(len(frames))
        else:
            # «loop_from»: la pose tiene una INTRO que se ve una sola vez (ej. acostarse
            # antes de dormir); al terminar vuelve al cuadro indicado, no al 0.
            nxt = self._index + 1
            if nxt >= len(frames):
                nxt = int(self.anim.get("loop_from", {}).get(self._pose, 0)) if self.mode == "life" else 0
                nxt = nxt if 0 <= nxt < len(frames) else 0
            self._index = nxt
        self._paintable.set_texture(frames[self._index])
        return True

    # ---------- ajustes en vivo ----------
    def set_fps(self, fps):
        self.anim["fps"] = fps
        self._schedule_anim()

    def set_scale(self, scale):
        self.anim["scale"] = scale
        w = int(self.anim.get("width", 100) * scale)
        h = int(self.anim.get("height", 100) * scale)
        self._cat_w = w
        self._cat_h = h
        self._pad = self._calc_pad()
        if self._compact:
            self._apply_win_size()
        self._paintable.set_scale_factor(scale)
        self.picture.queue_resize()
        self._overlay.queue_resize()
        self.queue_resize()
        if self.mode == "life":
            self._floor_y = max(self._inset_t, self._screen_h - self._floor_offset_y - h)
            self._set_position(min(max(self._x, self._x_lo()), self._x_hi(w)), self._floor_y)
        else:
            self._set_position(self._x, self._y)

    def set_mode(self, mode):
        was = self.mode
        self.mode = mode
        self.anim["mode"] = mode
        if mode == "life":
            self._update_screen_size()
            self._enter_life()
        else:
            self._exit_life()
        if was == "counter" and mode != "counter":
            self.counter_off()
        if mode == "counter" or was == "counter":
            self._pose, self._index = "default", 0

    def set_paused(self, paused):
        if paused == self._paused:
            return
        self._paused = paused
        # en pausa no queda ningún temporizador vivo (el proceso duerme del todo)
        if paused:
            if self._anim_id:
                Clock.get().cancel(self._anim_id)
                self._anim_id = None
            self._stop_behavior_clock()
        else:
            self._schedule_anim()
            if self.mode == "life":
                self._start_behavior_clock()
            elif self.mode == "toy":
                self._enter_toy()

    def center_x(self):
        scale = self.anim.get("scale", 1.0)
        return self._x + int(self.anim.get("width", 100) * scale) / 2

    def destroy_window(self):
        if self._anim_id:
            Clock.get().cancel(self._anim_id)
            self._anim_id = None
        self._stop_behavior_clock()   # el comportamiento usa el reloj compartido (overlay/clock.py)
        if self._tick_id is not None:
            self.remove_tick_callback(self._tick_id)
            self._tick_id = None
        if self._cursor_task is not None:
            Clock.get().cancel(self._cursor_task)
            self._cursor_task = None
        try:
            if self._xdpy is not None:
                self._xdpy.close()
        except Exception:  # noqa: BLE001
            pass
        self.destroy()
