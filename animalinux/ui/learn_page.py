"""
«Aprender»: los tutoriales. Primero, la lista; al abrir uno, sus pasos de uno
en uno, cada uno con una escena que se mueve y enseña lo que hay que hacer.
El contenido está en ui/tutorials/.
"""
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Graphene, Gsk, Gtk  # noqa: E402

from .. import settings  # noqa: E402
from ..editors.icons import icon_image  # noqa: E402
from ..i18n import tr  # noqa: E402
from . import kit, theme  # noqa: E402
from .tutorials import BY_ID, TUTORIALS, stage  # noqa: E402


class Moving(kit.Scene):
    """Una escena con temporizador en vez del reloj de la pantalla. Sin tarjeta
    gráfica GTK repinta toda la ventana en cada dibujo: ahí van menos por segundo."""
    fps = 15, 24             # sin tarjeta gráfica y con ella

    def restart(self):
        self._stop()
        self._t = self._still
        self.queue_draw()
        st = Gtk.Settings.get_default()
        if st is not None and not st.get_property("gtk-enable-animations"):
            return
        native = self.get_native()
        slow = native is None or isinstance(native.get_renderer(), Gsk.CairoRenderer)
        self._t0 = time.monotonic()
        self._id = GLib.timeout_add(1000 // self.fps[not slow], self._tick)

    def _stop(self):
        if self._id:
            GLib.source_remove(self._id)
            self._id = 0

    def _tick(self):
        self._t = time.monotonic() - self._t0
        self.queue_draw()
        return True


class Cover(Moving):
    """El dibujo de una tarjeta: quieto hasta que le toca moverse."""
    fps = 12, 15
    playing = False

    def __init__(self, scene):
        super().__init__(scene, stage.W, stage.H, scene.still)

    def restart(self):
        if self.playing:
            super().restart()
        else:
            self._stop()
            self._t = self._still
            self.queue_draw()

    def play(self, on):
        self.playing = on
        self.restart()


class _RatioLayout(Gtk.LayoutManager):
    """Un hijo con la forma de una escena: ocupa el ancho que haya y, si no
    cabe de alto, se encoge sin deformarse."""
    __gtype_name__ = "AnimaRatioLayout"
    low = 400                # px de ancho por debajo de los que no baja
    stiff = False            # si no se encoge aunque falte alto

    def do_get_request_mode(self, _w):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, w, orientation, for_size):
        w.get_first_child().measure(orientation, -1)
        if orientation == kit.H:
            return self.low, self.low, -1, -1
        low = self.low * stage.H // stage.W
        full = max(low, for_size * stage.H // stage.W)
        return full if self.stiff else low, full, -1, -1

    def do_allocate(self, w, width, height, _baseline):
        cw = min(width, height * stage.W // stage.H)
        at = Graphene.Point().init((width - cw) // 2, 0)
        w.get_first_child().allocate(cw, cw * stage.H // stage.W, -1, Gsk.Transform().translate(at))


def _framed(scene, low, stiff=False, **kw):
    """La escena a todo el ancho, de `low` px como poco."""
    scene.set_content_width(0)
    scene.set_content_height(0)
    box = Gtk.Box(**kw)
    lay = _RatioLayout()
    lay.low, lay.stiff = low, stiff
    box.set_layout_manager(lay)
    box.append(scene)
    return box


class LearnPage(kit.Page):
    def __init__(self, app, shell):
        super().__init__(app, shell, tr("Aprender"), tr("Tutoriales cortos, paso a paso y con dibujos que se mueven."), width=1000)
        self._tut, self._step, self._here, self._next = None, 0, False, None
        self._first, self._moving = None, None
        self._list = Gtk.Box(orientation=kit.V, spacing=22)
        self.box.append(self._list)
        self._player = Gtk.Box(orientation=kit.V, visible=False, vexpand=True)
        self.append(self._player)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)

    # ── entrar y salir ──────────────────────────────────────────────────
    def opened(self, tutorial=None, step=0):
        """Sin `tutorial`: la lista; o el paso donde estabas, si vuelves de otro lugar."""
        stage.dpr = self.get_scale_factor()
        back, self._here = not self._here and self._tut is not None, True
        if tutorial in BY_ID:
            self._show(BY_ID[tutorial], step)
        elif back and self._step < len(self._tut.steps) - 1:
            self._show(self._tut, self._step)
        else:
            self._show_list()

    def closed(self):
        self._here = False
        stage.forget()

    # ── la lista ────────────────────────────────────────────────────────
    def _show_list(self):
        self._tut = self._first = self._moving = None
        self.shell.set_back(None)
        for w in list(kit.children(self._list)):
            self._list.remove(w)
        ready = settings.get("learn_done", [])
        now = next((t for t in TUTORIALS if t.id not in ready), None)
        if now is not None:
            self._list.append(self._big(now, tr("Sigue por aquí") if ready else tr("Empieza por aquí")))
        grid = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, column_spacing=16, row_spacing=16,
                           min_children_per_line=1, max_children_per_line=3)
        for t in TUTORIALS:
            if t is not now:
                grid.append(self._card(t, t.id in ready))
                grid.get_last_child().set_focusable(False)
        self._list.append(grid)
        self._play(self._first)
        self._player.set_visible(False)
        self.scroller.set_visible(True)
        self.scroller.get_vadjustment().set_value(0)

    def _play(self, cover):
        """Solo se mueve un dibujo a la vez: el que señalas o, si no, el grande."""
        cover = cover or self._first
        if cover is not self._moving:
            if self._moving is not None:
                self._moving.play(False)
            self._moving = cover
            if cover is not None:
                cover.play(True)

    def _open_button(self, tut, inside, *css):
        """Una tarjeta que se pulsa entera."""
        b = Gtk.Button(child=inside)
        for c in ("opt-card", "learn-card", *css):
            b.add_css_class(c)
        b.connect("clicked", lambda _b: self._show(tut, 0))
        return b

    def _info(self, tut, ready):
        """Los minutos y, si ya lo hizo, la marca."""
        row = Gtk.Box(spacing=7)
        if ready:
            row.append(icon_image("check", 16, theme.GREEN))
            row.append(kit.label(tr("Terminado"), "learn-ready", wrap=False))
        else:
            row.append(icon_image("clock", 15, theme.TEXT2))
            row.append(kit.label(tr("{n} min", n=tut.minutes), "dim-label", wrap=False))
        return row

    def _big(self, tut, over):
        row = Gtk.Box(spacing=24)
        self._first = Cover(tut.cover)
        row.append(_framed(self._first, 300, valign=Gtk.Align.CENTER))
        v = Gtk.Box(orientation=kit.V, spacing=7, valign=Gtk.Align.CENTER, hexpand=True)
        v.append(kit.label(over, "learn-over"))
        v.append(kit.label(tr(tut.title), "learn-big-title"))
        v.append(kit.label(tr(tut.promise), "learn-promise"))
        v.append(self._info(tut, False))
        go = Gtk.Label(label=tr("Empezar"), halign=Gtk.Align.START, margin_top=8)
        go.add_css_class("learn-go")
        v.append(go)
        row.append(v)
        return self._open_button(tut, row, "learn-big")

    def _card(self, tut, ready):
        v = Gtk.Box(orientation=kit.V, spacing=6)
        cover = Cover(tut.cover)
        v.append(_framed(cover, 244, True))
        v.append(kit.label(tr(tut.title), "opt-title", chars=20))
        v.append(kit.label(tr(tut.promise), "dim-label", chars=20))
        info = self._info(tut, ready)
        info.set_valign(Gtk.Align.END)
        info.set_vexpand(True)
        v.append(info)
        b = self._open_button(tut, v)
        over = Gtk.EventControllerMotion()
        over.connect("enter", lambda *_: self._play(cover))
        over.connect("leave", lambda *_: self._play(cover if b.has_focus() else None))
        b.add_controller(over)
        b.connect("notify::has-focus", lambda *_: self._play(cover if b.has_focus() else None))
        return b

    # ── los pasos ───────────────────────────────────────────────────────
    def _show(self, tut, step):
        self._tut, self._step = tut, max(0, min(int(step), len(tut.steps) - 1))
        self.shell.set_back(tr("Todos los tutoriales"), self._show_list)
        last = self._step == len(tut.steps) - 1
        if last:
            ready = settings.get("learn_done", [])
            if tut.id not in ready:
                settings.set_val("learn_done", [*ready, tut.id])
        for w in list(kit.children(self._player)):
            self._player.remove(w)
        self._player.append(kit.clamp(self._progress(), 1000))
        scroller = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroller.set_child(kit.clamp(self._content(tut.steps[self._step]), 1000))
        self._player.append(scroller)
        self._player.append(kit.clamp(self._foot(last), 1000))
        self.scroller.set_visible(False)
        self._player.set_visible(True)
        self._next.grab_focus()

    def _progress(self):
        """El nombre del tutorial, por dónde vas y una barra con un trozo por paso."""
        v = Gtk.Box(orientation=kit.V, spacing=2)
        v.add_css_class("learn-top")
        n = len(self._tut.steps)
        row = Gtk.Box(spacing=12)
        row.append(kit.label(tr(self._tut.title), "learn-name"))
        row.get_last_child().set_hexpand(True)
        row.append(kit.label(tr("Paso {i} de {n}", i=self._step + 1, n=n), "learn-count", wrap=False))
        v.append(row)
        bar = Gtk.Box(spacing=5, homogeneous=True)
        for i, s in enumerate(self._tut.steps):
            b = Gtk.Button(tooltip_text=s.say(s.title))
            b.set_child(Gtk.Box())
            b.add_css_class("learn-seg")
            if i <= self._step:
                b.add_css_class("on")
            b.update_property([Gtk.AccessibleProperty.LABEL], [f"{i + 1}. {s.say(s.title)}"])
            b.connect("clicked", lambda _b, i=i: self._show(self._tut, i))
            bar.append(b)
        v.append(bar)
        return v

    def _content(self, s):
        v = Gtk.Box(orientation=kit.V, spacing=10, valign=Gtk.Align.CENTER)
        v.add_css_class("learn-step")
        v.append(_framed(Moving(s.scene, stage.W, stage.H, s.scene.still), 400))
        v.append(kit.label(s.say(s.title), "learn-title"))
        v.append(kit.label(s.say(s.text), "learn-text"))
        if s.tip:
            tip = Gtk.Box(spacing=10)
            tip.add_css_class("learn-tip")
            bulb = kit.art("💡", 18)
            bulb.set_valign(Gtk.Align.START)
            tip.append(bulb)
            tip.append(kit.label(s.say(s.tip)))
            tip.get_last_child().set_hexpand(True)
            v.append(tip)
        if s.do:
            row = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=10, row_spacing=8, halign=Gtk.Align.START,
                              max_children_per_line=3)
            for text, icon, fn in s.do:
                row.append(kit.button(tr(text), lambda fn=fn: fn(self), icon=icon))
                row.get_last_child().set_focusable(False)
            v.append(row)
        if s.more:
            title, make = s.more
            box = Gtk.Expander(label=tr(title))
            box.add_css_class("learn-more")
            box.connect("notify::expanded", lambda e, _p: e.get_child() is None and e.set_child(make()))
            v.append(box)
        return v

    def _foot(self, last):
        row = Gtk.Box(spacing=12)
        row.add_css_class("learn-foot")
        i, tut = self._step, self._tut
        if i:
            row.append(kit.button(tr("Atrás"), lambda: self._show(tut, i - 1), icon="back"))
        row.append(Gtk.Box(hexpand=True))
        main = ("pill", "suggested-action")
        if not last:
            self._next = kit.button(tr("Siguiente"), lambda: self._show(tut, i + 1), css=main)
            row.append(self._next)
            return row
        k = TUTORIALS.index(tut) + 1
        if k < len(TUTORIALS):
            row.append(kit.button(tr("Todos los tutoriales"), self._show_list))
            self._next = kit.button(tr("Siguiente: {nombre}", nombre=tr(TUTORIALS[k].title)), lambda: self._show(TUTORIALS[k], 0), css=main)
        else:
            self._next = kit.button(tr("Crear mi mascota"), lambda: self.shell.go("create"), css=main)
        row.append(self._next)
        return row

    def _on_key(self, _c, key, _code, mods):
        """← y → pasan de paso."""
        if self._tut is None or mods & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SHIFT_MASK):
            return False
        to = self._step + {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1}.get(key, 0)
        if to == self._step:
            return False
        if 0 <= to < len(self._tut.steps):
            self._show(self._tut, to)
        return True
