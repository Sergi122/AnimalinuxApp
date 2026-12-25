"""
Las piezas con las que se arma la ventana: páginas, tarjetas, filas y escenas.

Una página por lugar («Mis mascotas», «Descubrir»…), todas con la misma forma:
título, una frase que dice para qué sirve y el contenido centrado. Lo que se
usa siempre está a la vista; lo demás, un clic más adentro.
"""
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ..editors.icons import icon_image  # noqa: E402

H, V = Gtk.Orientation.HORIZONTAL, Gtk.Orientation.VERTICAL


class _ClampLayout(Gtk.LayoutManager):
    """Un solo hijo, centrado y de `width` px como mucho: en una ventana ancha
    el interruptor no queda a dos palmos de su texto."""
    __gtype_name__ = "AnimaClampLayout"
    width = 900

    def do_get_request_mode(self, _w):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, w, orientation, for_size):
        c = w.get_first_child()
        if c is None:
            return 0, 0, -1, -1
        if orientation == H:
            low, nat = c.measure(H, -1)[:2]
            return low, max(low, min(nat, self.width)), -1, -1
        low, nat = c.measure(V, min(for_size, self.width) if for_size >= 0 else -1)[:2]
        return low, nat, -1, -1

    def do_allocate(self, w, width, height, _baseline):
        c = w.get_first_child()
        if c is None:
            return
        cw = min(width, max(self.width, c.measure(H, -1)[0]))
        from gi.repository import Graphene, Gsk
        c.allocate(cw, height, -1, Gsk.Transform().translate(Graphene.Point().init((width - cw) // 2, 0)))


class _SizedLayout(Gtk.LayoutManager):
    """Un hijo de tamaño fijo, pida lo que pida (un dibujo grande no
    ensancha su tarjeta)."""
    __gtype_name__ = "AnimaSizedLayout"
    size = (100, 100)

    def do_measure(self, _w, orientation, _for_size):
        n = self.size[0 if orientation == H else 1]
        return n, n, -1, -1

    def do_allocate(self, w, width, height, _baseline):
        c = w.get_first_child()
        if c is not None:
            c.measure(H, -1)
            c.measure(V, -1)
            c.allocate(width, height, -1, None)


def sized(child, w, h, **kw):
    box = Gtk.Box(**kw)
    lay = _SizedLayout()
    lay.size = (w, h)
    box.set_layout_manager(lay)
    box.append(child)
    return box


def clamp(child, width=900):
    box = Gtk.Box()
    lay = _ClampLayout()
    lay.width = width
    box.set_layout_manager(lay)
    box.append(child)
    return box


def label(text, *css, wrap=True, xalign=0.0, chars=0, center=False):
    lbl = Gtk.Label(label=text, xalign=0.5 if center else xalign, wrap=wrap)
    if center:
        lbl.set_justify(Gtk.Justification.CENTER)
    if chars:
        lbl.set_max_width_chars(chars)
    for c in css:
        lbl.add_css_class(c)
    return lbl


def button(text, cb, icon=None, css=("pill",), tip=None, color=None):
    """Botón con su texto siempre a la vista (y un icono, si ayuda)."""
    b = Gtk.Button()
    box = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
    if icon:
        box.append(icon_image(icon, 17, color or ("#0a0d16" if "suggested-action" in css else "#d5ddec")))
    box.append(Gtk.Label(label=text))
    b.set_child(box)
    for c in css:
        b.add_css_class(c)
    if tip:
        b.set_tooltip_text(tip)
    b.connect("clicked", lambda _b: cb())
    return b


def art(what, size=30, color=None):
    """Icono de la casa por su nombre, un emoji o un widget ya hecho."""
    if isinstance(what, Gtk.Widget):
        return what
    if what.isascii():
        return icon_image(what, size, color)
    lbl = Gtk.Label()
    lbl.set_markup(f"<span size='{int(size * 768)}'>{what}</span>")
    return lbl


def choice(title, text, cb, picture=None, tag=None, css=()):
    """Tarjeta grande que se pulsa: dibujo, nombre y una frase."""
    b = Gtk.Button()
    b.add_css_class("opt-card")
    for c in css:
        b.add_css_class(c)
    v = Gtk.Box(orientation=V, spacing=8, valign=Gtk.Align.CENTER)
    if picture is not None:
        p = art(picture, 34)
        p.set_halign(Gtk.Align.CENTER)
        v.append(p)
    v.append(label(title, "opt-title", center=True))
    if text:
        v.append(label(text, "dim-label", center=True, chars=26))
    if tag:
        g = label(tag, "chip", center=True, wrap=False)
        g.set_halign(Gtk.Align.CENTER)
        v.append(g)
    b.set_child(v)
    b.connect("clicked", lambda _b: cb())
    return b


def row(title, text=None, end=None, start=None):
    """Una línea de una lista: qué es, para qué sirve y su control a la derecha."""
    r = Gtk.Box(spacing=14)
    r.add_css_class("kit-row")
    if start is not None:
        s = art(start, 22)
        s.set_valign(Gtk.Align.CENTER)
        r.append(s)
    v = Gtk.Box(orientation=V, spacing=2, hexpand=True, valign=Gtk.Align.CENTER)
    v.append(label(title, "kit-row-title"))
    if text:
        v.append(label(text, "dim-label"))
    r.append(v)
    if end is not None:
        end.set_valign(Gtk.Align.CENTER)
        r.append(end)
    return r


def switch_row(title, text, active, on_change, start=None):
    """Fila con interruptor: pulsar en cualquier punto de la fila también vale."""
    sw = Gtk.Switch(active=bool(active), valign=Gtk.Align.CENTER)
    sw.connect("notify::active", lambda s, _p: on_change(s.get_active()))
    sw.update_property([Gtk.AccessibleProperty.LABEL], [title])
    r = row(title, text, sw, start)
    r.switch = sw
    g = Gtk.GestureClick()
    g.connect("released", lambda *_: sw.set_active(not sw.get_active()))
    r.get_last_child().get_prev_sibling().add_controller(g)
    return r


def group(title, *rows, text=None):
    """Filas que van juntas, dentro de una tarjeta y con su título encima."""
    v = Gtk.Box(orientation=V, spacing=8)
    if title:
        v.append(label(title, "section-head"))
    if text:
        v.append(label(text, "dim-label"))
    card = Gtk.Box(orientation=V)
    card.add_css_class("kit-group")
    for r in rows:
        card.append(r)
    v.append(card)
    v.card = card
    return v


def notice(text, action=None, cb=None):
    """Aviso dentro de la página, con el botón que lo resuelve."""
    b = Gtk.Box(spacing=12)
    b.add_css_class("notice")
    b.append(label(text))
    b.get_last_child().set_hexpand(True)
    if action:
        b.append(button(action, cb, css=("pill", "suggested-action")))
        b.get_last_child().set_valign(Gtk.Align.CENTER)
    return b


def children(box):
    c = box.get_first_child()
    while c is not None:
        yield c
        c = c.get_next_sibling()


class Page(Gtk.Box):
    """Un lugar de la ventana. `shell` es la ventana principal:
    shell.go(lugar, **datos) cambia de lugar, shell.set_back(texto, función)
    pone arriba el botón de volver y shell.toast(texto) da un aviso breve.
    Los hijos van en `self.box`."""
    narrow_at = 860          # px de la ventana por debajo de los que es «estrecha»
    _narrow = None

    def __init__(self, app, shell, title=None, text=None, actions=(), width=900, scroll=True):
        super().__init__(orientation=V)
        self.app, self.shell = app, shell
        self.box = Gtk.Box(orientation=V, spacing=22)
        self.box.add_css_class("page")
        if title:
            self.head = Gtk.Box(spacing=12)
            v = Gtk.Box(orientation=V, spacing=4, hexpand=True, valign=Gtk.Align.CENTER)
            v.append(label(title, "page-title"))
            if text:
                v.append(label(text, "page-sub"))
            self.head.append(v)
            for a in actions:
                a.set_valign(Gtk.Align.CENTER)
                self.head.append(a)
            self.box.append(self.head)
        body = clamp(self.box, width)
        if scroll:
            self.scroller = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
            self.scroller.set_child(body)
            self.append(self.scroller)
        else:
            body.set_vexpand(True)
            self.append(body)

    def opened(self, **kw):
        """Se empieza a ver (y con qué datos)."""

    def closed(self):
        """Se deja de ver."""

    def refresh(self):
        """Cambió la biblioteca de mascotas."""

    def set_narrow(self, narrow):
        """La ventana pasó a estrecha o a ancha."""

    def fit(self, width):
        if self._narrow != (width < self.narrow_at):
            self._narrow = width < self.narrow_at
            self.set_narrow(self._narrow)


class Scene(Gtk.DrawingArea):
    """Un dibujo que se mueve. `draw(cr, t, w, h)` pinta el instante `t`
    (segundos) en un lienzo de w×h, que se amplía a lo que haya. Solo corre
    mientras se ve; si el sistema pide no animar, enseña el instante `still`."""

    def __init__(self, draw, w=480, h=270, still=0.0, fps=30):
        super().__init__()
        self._fn, self._w, self._h, self._still = draw, w, h, still
        self._gap, self._t, self._t0, self._last, self._id = 1 / fps, still, None, 0.0, 0
        self.set_content_width(w)
        self.set_content_height(h)
        self.add_css_class("scene")
        self.set_overflow(Gtk.Overflow.HIDDEN)
        self.set_draw_func(self._paint)
        self.connect("map", lambda *_: self.restart())
        self.connect("unmap", lambda *_: self._stop())

    def restart(self):
        self._stop()
        st = Gtk.Settings.get_default()
        if st is not None and not st.get_property("gtk-enable-animations"):
            self._t = self._still
            self.queue_draw()
            return
        self._t0, self._last = None, 0.0
        self._id = self.add_tick_callback(self._step)

    def _stop(self):
        if self._id:
            self.remove_tick_callback(self._id)
            self._id = 0

    def _step(self, _w, clock):
        now = clock.get_frame_time() / 1e6
        if self._t0 is None:
            self._t0 = now
        if now - self._last >= self._gap * 0.9:
            self._last, self._t = now, now - self._t0
            self.queue_draw()
        return True

    def _paint(self, _a, cr, w, h):
        k = min(w / self._w, h / self._h)
        cr.translate((w - self._w * k) / 2, (h - self._h * k) / 2)
        cr.scale(k, k)
        self._fn(cr, self._t, self._w, self._h)
