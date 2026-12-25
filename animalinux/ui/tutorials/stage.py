"""
Las piezas con que se dibujan las escenas de los tutoriales: el fondo, los
textos, el cursor, las ventanas de mentira, el árbol de carpetas, las tiras de
dibujos… Todo en un lienzo de W×H que kit.Scene amplía, con los colores del
tema. Cada escena es una función `escena(cr, t, w, h)`; `t`, en segundos.
"""
import math
from collections import OrderedDict

import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402

from ...backends import current as backend  # noqa: E402
from ...i18n import N_, tr  # noqa: E402
from .. import theme  # noqa: E402

W, H = 560, 300
TAU = math.tau
dpr = 1.0                 # escala de la pantalla (la pone la página)
_zoom = 1.0               # a qué tamaño se está viendo la escena


# ── tiempo ───────────────────────────────────────────────────────────────────
def smooth(x):
    return x * x * (3 - 2 * x)


def back(x):
    """Llega, se pasa un poco y se queda."""
    return 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2


def go(t, a, b, ease=smooth):
    """0 antes de `a`, 1 después de `b` y, en medio, suave."""
    return ease(max(0.0, min(1.0, (t - a) / (b - a))))


def mix(a, b, k):
    if isinstance(a, tuple):
        return tuple(x + (y - x) * k for x, y in zip(a, b))
    return a + (b - a) * k


def path(t, *points):
    """Valor en `t` pasando por (instante, valor)…, parando con suavidad en cada uno."""
    if t <= points[0][0]:
        return points[0][1]
    for (t0, a), (t1, b) in zip(points, points[1:]):
        if t < t1:
            return mix(a, b, go(t, t0, t1))
    return points[-1][1]


def blink(t, every=3.4):
    return (t % every) < 0.13


def scene(T, still=0.6, fade=0.3):
    """Convierte `fn(cr, t)` en una escena de `T` segundos que vuelve a empezar
    con un fundido; `still` (0…1) es el instante que la representa quieta."""
    def deco(fn):
        def draw(cr, t, w=W, h=H):
            global _zoom
            _zoom = cr.get_matrix().xx * dpr
            t %= T
            stage(cr, w, h)
            fn(cr, t)
            veil = max(1 - t / fade, 1 - (T - t) / fade) if fade else 0
            if veil > 0:
                stage(cr, w, h, veil)
        draw.T, draw.still, draw.__name__ = T, T * still, fn.__name__
        return draw
    return deco


# ── color ────────────────────────────────────────────────────────────────────
def rgb(name):
    """Color del tema («ACCENT», «TEXT2»…) o «#rrggbb» → (r, g, b)."""
    v = (name if name.startswith("#") else getattr(theme, name)).lstrip("#")
    return tuple(int(v[i:i + 2], 16) / 255 for i in (0, 2, 4))


def color(cr, name, alpha=1.0):
    cr.set_source_rgba(*(name if isinstance(name, tuple) else rgb(name)), alpha)


# ── lo que no cambia se dibuja una vez y luego se copia ───────────────────────
_CACHE, _LIMIT = OrderedDict(), 48 << 20


def _baked(cr, key, w, h, fn):
    """`fn(cr)`, que pinta de (0, 0) a (w, h), guardado al tamaño con que se ve."""
    m = cr.get_matrix()
    k = math.hypot(m.xx, m.yx) * dpr
    k = _zoom if abs(k - _zoom) < 0.002 else max(1, math.ceil(k * 4)) / 4     # si se estira, basta uno parecido
    full = (key, round(k, 3), theme.ACCENT)
    surf = _CACHE.get(full)
    if surf is None:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, math.ceil(w * k) + 1, math.ceil(h * k) + 1)
        c = cairo.Context(surf)
        c.scale(k, k)
        fn(c)
        _CACHE[full] = surf
        while sum(s.get_stride() * s.get_height() for s in _CACHE.values()) > _LIMIT:
            _CACHE.popitem(last=False)
    else:
        _CACHE.move_to_end(full)
    return surf, k


def cached(cr, key, x, y, w, h, fn, alpha=1.0):
    """Copia lo que pinta `fn(cr)`, de (0, 0) a (w, h), con su esquina en (x, y)."""
    surf, k = _baked(cr, key, w, h, fn)
    cr.save()
    if not cr.get_matrix().yx:             # en un píxel justo: sale nítido y cuesta menos
        x, y = cr.device_to_user(*(round(v * dpr) / dpr for v in cr.user_to_device(x, y)))
    cr.translate(x, y)
    cr.scale(1 / k, 1 / k)
    cr.set_source_surface(surf, 0, 0)
    cr.paint_with_alpha(alpha) if alpha < 1 else cr.paint()
    cr.restore()


def forget():
    _CACHE.clear()
    _LAYOUTS.clear()


# ── formas ───────────────────────────────────────────────────────────────────
def rrect(cr, x, y, w, h, r=10):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def panel(cr, x, y, w, h, r=12, fill="CARD2", line="BORDER2", glow=0.0, shadow=True):
    if shadow:
        for i in (7, 4, 2):
            cr.set_source_rgba(0, 0, 0, 0.10)
            rrect(cr, x - i * 0.5, y - i * 0.2 + 2, w + i, h + i, r + i * 0.5)
            cr.fill()
    if glow:
        color(cr, "ACCENT2", 0.35 * glow)
        rrect(cr, x - 3, y - 3, w + 6, h + 6, r + 3)
        cr.fill()
    rrect(cr, x + 0.5, y + 0.5, w - 1, h - 1, r)
    color(cr, fill)
    cr.fill_preserve()
    color(cr, "ACCENT2" if glow else line, 0.9)
    cr.set_line_width(1.2)
    cr.stroke()


def line(cr, x0, y0, x1, y1, name="BORDER2", width=1.5, alpha=1.0, dash=()):
    cr.set_dash(dash)
    cr.set_line_width(width)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    color(cr, name, alpha)
    cr.move_to(x0, y0)
    cr.line_to(x1, y1)
    cr.stroke()
    cr.set_dash(())


def dot(cr, x, y, r, name="ACCENT2", alpha=1.0):
    color(cr, name, alpha)
    cr.new_sub_path()
    cr.arc(x, y, max(0, r), 0, TAU)
    cr.fill()


def ring(cr, x, y, r, name="ACCENT2", width=2.0, alpha=1.0):
    color(cr, name, alpha)
    cr.set_line_width(width)
    cr.new_sub_path()
    cr.arc(x, y, max(0, r), 0, TAU)
    cr.stroke()


def arrow(cr, x0, y0, x1, y1, name="ACCENT2", width=2.6, k=1.0, bend=0.0):
    """Flecha que crece con `k`; `bend` la curva."""
    if k <= 0.02:
        return
    mx, my = (x0 + x1) / 2 - (y1 - y0) * bend, (y0 + y1) / 2 + (x1 - x0) * bend

    def at(u):
        return ((1 - u) ** 2 * x0 + 2 * u * (1 - u) * mx + u * u * x1,
                (1 - u) ** 2 * y0 + 2 * u * (1 - u) * my + u * u * y1)
    color(cr, name)
    cr.set_line_width(width)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.move_to(x0, y0)
    for i in range(1, 13):
        cr.line_to(*at(k * i / 12))
    cr.stroke()
    (ax, ay), (bx, by) = at(max(0, k - 0.06)), at(k)
    a = math.atan2(by - ay, bx - ax)
    cr.move_to(bx - 8 * math.cos(a - 0.5), by - 8 * math.sin(a - 0.5))
    cr.line_to(bx, by)
    cr.line_to(bx - 8 * math.cos(a + 0.5), by - 8 * math.sin(a + 0.5))
    cr.stroke()


def tick(cr, x, y, r=11, ok=True, k=1.0):
    """Círculo con ✓ o ✗ que aparece con `k`."""
    if k <= 0:
        return
    cr.save()
    cr.translate(x, y)
    cr.scale(k, k)
    dot(cr, 0, 0, r, "GREEN" if ok else "RED")
    color(cr, "ON_ACCENT")
    cr.set_line_width(r * 0.24)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    u = r * 0.42
    if ok:
        cr.move_to(-u, u * 0.1)
        cr.line_to(-u * 0.2, u * 0.8)
        cr.line_to(u, -u * 0.7)
    else:
        cr.move_to(-u * 0.8, -u * 0.8)
        cr.line_to(u * 0.8, u * 0.8)
        cr.move_to(u * 0.8, -u * 0.8)
        cr.line_to(-u * 0.8, u * 0.8)
    cr.stroke()
    cr.restore()


def play(cr, x, y, r=11, name="GREEN"):
    """El triángulo de «reproducir»."""
    color(cr, name)
    cr.move_to(x - r * 0.7, y - r)
    cr.line_to(x + r, y)
    cr.line_to(x - r * 0.7, y + r)
    cr.close_path()
    cr.fill()


def heart(cr, x, y, s, alpha=1.0, name="#ff7a9c"):
    color(cr, name, alpha)
    cr.move_to(x, y + s * 0.9)
    cr.curve_to(x - s * 1.6, y - s * 0.2, x - s * 0.8, y - s * 1.2, x, y - s * 0.35)
    cr.curve_to(x + s * 0.8, y - s * 1.2, x + s * 1.6, y - s * 0.2, x, y + s * 0.9)
    cr.fill()


def star(cr, x, y, r, name="#ffd76a", alpha=1.0, turn=0.0):
    color(cr, name, alpha)
    for i in range(10):
        a, q = turn - math.pi / 2 + i * math.pi / 5, r if i % 2 == 0 else r * 0.45
        (cr.move_to if i == 0 else cr.line_to)(x + q * math.cos(a), y + q * math.sin(a))
    cr.close_path()
    cr.fill()


# ── texto ────────────────────────────────────────────────────────────────────
_LAYOUTS = OrderedDict()
_CTX = None


def _layout(s, size, bold, mono, width, align):
    global _CTX
    key = (s, size, bold, mono, width, align)
    got = _LAYOUTS.get(key)
    if got is None:
        if _CTX is None:
            _CTX = PangoCairo.FontMap.get_default().create_context()
        lay = Pango.Layout.new(_CTX)
        fd = Pango.FontDescription.from_string("Monospace" if mono else backend.FONT)
        fd.set_absolute_size(size * Pango.SCALE)
        fd.set_weight(Pango.Weight.BOLD if bold else Pango.Weight.MEDIUM)
        lay.set_font_description(fd)
        lay.set_text(s, -1)
        if width:
            if lay.get_pixel_size()[0] > width and " " not in s.strip():      # una palabra larga: encoger
                fd.set_absolute_size(size * Pango.SCALE * max(0.62, width / lay.get_pixel_size()[0]))
                lay.set_font_description(fd)
            lay.set_width(int(width * Pango.SCALE))
            lay.set_wrap(Pango.WrapMode.WORD_CHAR)
            lay.set_alignment({0: Pango.Alignment.LEFT, 0.5: Pango.Alignment.CENTER}.get(align, Pango.Alignment.RIGHT))
        got = _LAYOUTS[key] = (lay, *lay.get_pixel_size())
        if len(_LAYOUTS) > 300:
            _LAYOUTS.popitem(last=False)
    return got


def measure(s, size=13, bold=False, mono=False, width=0):
    return _layout(s, size, bold, mono, width, 0.5)[1:]


def text(cr, s, x, y, size=13, name="TEXT", bold=False, mono=False, align=0.5, width=0, alpha=1.0):
    """Texto centrado en vertical en `y`; `align` 0 izquierda, 0.5 centro, 1 derecha."""
    if alpha <= 0.01:
        return 0, 0
    lay, w, h = _layout(s, size, bold, mono, width, align)
    color(cr, name, alpha)
    cr.move_to(x - (width or w) * align, y - h / 2)
    PangoCairo.show_layout(cr, lay)
    return w, h


def tag(cr, s, x, y, fill="ACCENT", ink="ON_ACCENT", size=11.5, alpha=1.0, mono=False, align=0.5, width=0):
    """Etiqueta redonda. Devuelve su ancho."""
    w, h = measure(s, size, True, mono, width)
    w, h = w + 18, h + 7
    x -= w * align
    color(cr, fill, alpha)
    rrect(cr, x, y - h / 2, w, h, 12)
    cr.fill()
    text(cr, s, x + w / 2, y, size, ink, True, mono, alpha=alpha, width=width)
    return w


# ── el fondo y las cosas de la pantalla ───────────────────────────────────────
def stage(cr, w=W, h=H, alpha=1.0):
    def draw(c):
        g = cairo.LinearGradient(0, 0, 0, h)
        g.add_color_stop_rgb(0, *rgb("CARD2"))
        g.add_color_stop_rgb(1, *rgb("BG"))
        c.set_source(g)
        c.paint()
        g = cairo.RadialGradient(w / 2, h * 0.28, 10, w / 2, h * 0.28, w * 0.55)
        g.add_color_stop_rgba(0, *rgb("ACCENT"), 0.26)
        g.add_color_stop_rgba(1, *rgb("ACCENT"), 0)
        c.set_source(g)
        c.paint()
    cached(cr, ("stage", w, h), 0, 0, w, h, draw, alpha)


def ground(cr, x0, x1, y, alpha=0.55):
    line(cr, x0, y, x1, y, "TEXT2", 2, alpha)


def shadow(cr, x, y, r, alpha=0.32):
    cr.save()
    cr.translate(x, y)
    cr.scale(1, 0.26)
    cr.set_source_rgba(0, 0, 0, alpha)
    cr.new_sub_path()
    cr.arc(0, 0, max(0, r), 0, TAU)
    cr.fill()
    cr.restore()


def cursor(cr, x, y, press=0.0, s=1.0):
    """El puntero del ratón; `press` de 0 a 1 es el aro del clic."""
    if 0 < press < 1:
        ring(cr, x + 1, y + 1, 5 + 16 * press, "ACCENT2", 2.6, 1 - press)
    cr.save()
    cr.translate(x, y)
    cr.scale(s * (0.9 if 0 < press < 0.5 else 1), s * (0.9 if 0 < press < 0.5 else 1))
    cr.move_to(0, 0)
    for px, py in ((0, 18), (4.4, 14), (7.4, 20.6), (10.6, 19.2), (7.7, 12.8), (13.4, 12.4)):
        cr.line_to(px, py)
    cr.close_path()
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_source_rgb(1, 1, 1)
    cr.fill_preserve()
    cr.set_source_rgb(0.05, 0.06, 0.1)
    cr.set_line_width(1.5)
    cr.stroke()
    cr.restore()


def press(t, *clicks):
    """Avance del aro de clic si `t` cae justo tras uno de esos instantes."""
    return next(((t - c) / 0.45 for c in clicks if 0 <= t - c < 0.45), 0.0)


def window(cr, x, y, w, h, title="", inside=None):
    """Una ventana con su barra; el contenido empieza 24 más abajo. `inside(cr)`
    pinta una sola vez lo que no se mueve, con (0, 0) en su esquina."""
    def draw(c):
        c.translate(5, 4)
        panel(c, 0, 0, w, h, 12, "PANEL")
        line(c, 1, 24, w - 1, 24, "BORDER", 1)
        for i, col in enumerate(("#ff8f8f", "#ffd27a", "#8fe0a0")):
            dot(c, w - 14 - i * 12, 12.5, 3.6, col, 0.9)
        if title:
            text(c, title, 12, 12.5, 11, "TEXT2", True, align=0)
        if inside:
            inside(c)
    cached(cr, ("window", w, h, title, inside and (inside.__module__, inside.__qualname__)), x - 5, y - 4, w + 10, h + 12, draw)


def desktop(cr, w=W, h=H, bar=True):
    """Un escritorio con su barra; el suelo queda en h − 26."""
    def draw(c):
        g = cairo.LinearGradient(0, 0, w * 0.5, h)
        g.add_color_stop_rgb(0, *mix(rgb("BG"), rgb("ACCENT"), 0.42))
        g.add_color_stop_rgb(1, *mix(rgb("BG"), rgb("G2"), 0.30))
        c.set_source(g)
        c.paint()
        for i, (base, amp, a) in enumerate(((0.56, 26, 0.10), (0.70, 20, 0.12), (0.84, 14, 0.16))):
            c.move_to(0, h)
            for px in range(0, int(w) + 9, 8):
                c.line_to(px, h * base + amp * math.sin(px / (90 - i * 16) + i * 2.1))
            c.line_to(w, h)
            c.close_path()
            c.set_source_rgba(0, 0, 0.05, a)
            c.fill()
        if bar:
            c.set_source_rgba(0.03, 0.04, 0.09, 0.82)
            c.rectangle(0, h - 26, w, 26)
            c.fill()
            for i in range(4):
                rrect(c, w / 2 - 46 + i * 24, h - 21, 16, 16, 5)
                c.set_source_rgba(1, 1, 1, 0.16)
                c.fill()
            rrect(c, w - 62, h - 17, 46, 7, 3.5)
            c.set_source_rgba(1, 1, 1, 0.26)
            c.fill()
    cached(cr, ("desktop", w, h, bar), 0, 0, w, h, draw)


def button(cr, s, x, y, w, h=28, primary=True, down=0.0, size=12.5, ok=0.0):
    """Botón de mentira centrado en (x, y); con `ok` se vuelve verde con ✓."""
    k = 1 - 0.05 * math.sin(math.pi * max(0, min(1, down)))
    cr.save()
    cr.translate(x, y)
    cr.scale(k, k)
    color(cr, "GREEN" if ok > 0.5 else ("ACCENT" if primary else "WIDGET2"))
    rrect(cr, -w / 2, -h / 2, w, h, h / 2)
    cr.fill()
    if ok > 0.5:
        tick(cr, 0, 0, 9)
    else:
        text(cr, s, 0, 0, size, "ON_ACCENT" if primary else "TEXT", True, width=w - 14)
    cr.restore()


def switch(cr, x, y, on):
    """Interruptor centrado en (x, y); `on` de 0 a 1."""
    cr.set_source_rgb(*mix(rgb("BORDER2"), rgb("ACCENT"), on))
    rrect(cr, x - 19, y - 10.5, 38, 21, 10.5)
    cr.fill()
    dot(cr, x - 8.5 + 17 * on, y, 8, "TEXT")


def checks(c, w, h, q=9):
    """El ajedrezado de «transparente»."""
    color(c, "#dfe5f2")
    c.rectangle(0, 0, w, h)
    c.fill()
    color(c, "#b9c3d9")
    for j in range(int(h / q) + 1):
        for i in range(j % 2, int(w / q) + 1, 2):
            c.rectangle(i * q, j * q, q, q)
    c.fill()


def paper(cr, x, y, w, h, r=14, back=checks):
    """Un lienzo: ajedrezado, o el fondo que pinte `back(cr, w, h)`."""
    def draw(c):
        c.save()
        rrect(c, 1, 1, w - 2, h - 2, r)
        c.clip()
        back(c, w, h)
        c.restore()
        rrect(c, 1, 1, w - 2, h - 2, r)
        color(c, "BORDER2")
        c.set_line_width(3)
        c.stroke()
    cached(cr, ("paper", back.__qualname__, w, h, r), x, y, w, h, draw)


def field(cr, s, x, y, w, h=24, mono=False, caret=False, glow=0.0, size=12):
    """Casilla de texto, con su esquina de arriba a la izquierda en (x, y)."""
    panel(cr, x, y, w, h, 7, "BG2", glow=glow, shadow=False)
    tw = text(cr, s, x + 9, y + h / 2, size, "TEXT", False, mono, 0)[0] if s else 0
    if caret:
        line(cr, x + 11 + tw, y + 5, x + 11 + tw, y + h - 5, "ACCENT2", 1.6)


def keycap(cr, s, x, y, w=30, h=28, down=0.0, lit=0.0, size=13):
    """Una tecla vista de frente, centrada; `down` la hunde y `lit` la enciende."""
    d = 3.5 * down
    color(cr, "#0b0e18", 0.9)
    rrect(cr, x - w / 2, y - h / 2 + 4, w, h, 7)
    cr.fill()
    cr.set_source_rgb(*mix(rgb("WIDGET2"), rgb("ACCENT2"), max(lit, 0)))
    rrect(cr, x - w / 2, y - h / 2 + d, w, h, 7)
    cr.fill()
    color(cr, "#ffffff", 0.14)
    rrect(cr, x - w / 2 + 2, y - h / 2 + 1.5 + d, w - 4, h * 0.42, 5)
    cr.fill()
    if s:
        text(cr, s, x, y + d, size, "ON_ACCENT" if lit > 0.5 else "TEXT", True, width=w - 4)


# ── el editor de dibujo ───────────────────────────────────────────────────────
CANVAS = (170, 74, 220, 148)          # dónde queda el lienzo del editor de mentira


def editor(cr, pose, caret=False, glow=0.0, down=0.0, ok=0.0):
    """El editor: arriba, la casilla «Pose» y «Guardar pose»; en medio, el lienzo;
    abajo queda sitio para la tira de dibujos (y = 230)."""
    def inside(c):
        text(c, tr("Pose"), 16, 45, 12.5, "TEXT2", True, align=0, width=56)
        for i, col in enumerate(("#7fdcb2", "#f0934e", "#ff9db5", "#4b3a57", "#ffffff", "#ffd76a")):
            rrect(c, 20 + (i % 2) * 24, 74 + (i // 2) * 24, 19, 19, 5)
            color(c, col)
            c.fill()
    window(cr, 34, 10, 492, 280, tr("Editor de Píxeles — AnimaLinux"), inside)
    field(cr, pose, 108, 42, 190, 25, True, caret, glow, 13)
    button(cr, tr("Guardar pose"), 432, 54.5, 166, 27, down=down, ok=ok)
    paper(cr, *CANVAS, r=8)


def scribble(cr, key, x, y, w, h, fn, k, rows=9):
    """El dibujo `fn` aparece por donde pasa el lápiz. Devuelve dónde va la punta."""
    pts = [(x + (w * 0.86 if i % 2 else w * 0.14), y + h * (i + 0.35) / rows) for i in range(rows)]
    far = max(0.0, min(1.0, k)) * (rows - 1)
    n = min(rows - 2, int(far))
    tip = mix(pts[n], pts[n + 1], far - n)
    if k >= 1:
        cached(cr, key, x, y, w, h, fn)
        return tip
    if k > 0:
        surf, q = _baked(cr, key, w, h, fn)
        pat = cairo.SurfacePattern(surf)
        pat.set_matrix(cairo.Matrix(q, 0, 0, q, -x * q, -y * q))
        cr.set_source(pat)
        cr.set_line_width(h / rows * 2.1)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.move_to(*pts[0])
        for p in pts[1:n + 1]:
            cr.line_to(*p)
        cr.line_to(*tip)
        cr.stroke()
    return tip


def pencil(cr, x, y, s=1.0, name="G1"):
    """Un lápiz con la punta en (x, y)."""
    cr.save()
    cr.translate(x, y)
    cr.rotate(0.62)
    cr.scale(s, s)
    for pts, col in ((((0, 0), (-5, -12), (5, -12)), "#ffe2bd"), (((0, 0), (-1.9, -4.6), (1.9, -4.6)), "#2b2140"),
                     (((-5, -12), (5, -12), (5, -44), (-5, -44)), name), (((-5, -44), (5, -44), (5, -51), (-5, -51)), "#ff9db5")):
        cr.move_to(*pts[0])
        for p in pts[1:]:
            cr.line_to(*p)
        cr.close_path()
        color(cr, col)
        cr.fill()
    color(cr, "#ffffff", 0.3)
    cr.rectangle(-3.4, -44, 2.4, 32)
    cr.fill()
    cr.restore()


# ── carpetas ─────────────────────────────────────────────────────────────────
def folder(cr, x, y, s=1.0, name="#ffc46b"):
    """Carpeta de 22×17 con el centro en (x, y)."""
    cr.save()
    cr.translate(x, y)
    cr.scale(s, s)
    c = rgb(name)
    cr.set_source_rgb(*mix(c, (0, 0, 0), 0.24))
    rrect(cr, -11, -8.5, 11, 8, 2.4)
    cr.fill()
    rrect(cr, -11, -6, 22, 14, 2.6)
    cr.fill()
    cr.set_source_rgb(*c)
    rrect(cr, -11, -3, 22, 11.5, 2.6)
    cr.fill()
    cr.restore()


def picture(cr, x, y, s=1.0):
    """Icono de una imagen, 18×18."""
    cr.save()
    cr.translate(x, y)
    cr.scale(s, s)
    color(cr, "TEXT")
    rrect(cr, -9, -8, 18, 16, 3)
    cr.fill()
    color(cr, "G1")
    cr.move_to(-7, 6)
    cr.line_to(-2, -1)
    cr.line_to(1.5, 3)
    cr.line_to(4, 0.5)
    cr.line_to(7, 6)
    cr.close_path()
    cr.fill()
    dot(cr, 3.6, -3.8, 1.9, "#ffb347")
    cr.restore()


def tree(cr, x, y, rows, t, gap=23, every=0.35, size=13, hot=None):
    """Árbol que crece: `rows` = (nivel, nombre, nota, obligatoria). Devuelve
    cuántas filas se ven ya."""
    shown = 0
    last = {}
    for i, (level, name, note, must) in enumerate(rows):
        k = go(t, i * every, i * every + 0.4, back)
        ry = y + i * gap
        if k <= 0.02:
            break
        shown = i + 1
        rx = x + level * 24
        if level:
            py = last.get(level - 1, ry - gap)
            line(cr, rx - 13, py + 10, rx - 13, ry, "MUTED", 1.3)
            line(cr, rx - 13, ry, rx - 13 + 10 * k, ry, "MUTED", 1.3)
        last[level] = ry
        if hot == i:
            color(cr, "ACCENT", 0.28)
            rrect(cr, rx - 4, ry - gap / 2 + 1, 330 - level * 24, gap - 2, 7)
            cr.fill()
        is_file = "." in name
        if name != "…":
            (picture if is_file else folder)(cr, rx + 9, ry, (0.8 if is_file else 0.86) * min(1.1, max(0, k)))
        a = go(t, i * every + 0.1, i * every + 0.45)
        w = text(cr, name, rx + 26, ry, size, "TEXT" if must else "TEXT2", must, True, 0, alpha=a)[0]
        if note:
            text(cr, note, rx + 38 + w, ry, size - 1.5, "ACCENT2" if must else "MUTED", align=0, alpha=a)
    return shown


# ── tiras de dibujos ─────────────────────────────────────────────────────────
def strip(cr, x, y, n, cur, draw, size=46, gap=6, seen=None, labels=None, mark=()):
    """Los `n` dibujos de una pose en fila; `draw(cr, i, cx, abajo)` pinta uno.
    `cur` es el que se ve ahora y `seen`, cuántos hay ya. Centrada en x."""
    seen = n if seen is None else seen
    x0 = x - (n * (size + gap) - gap) / 2
    for i in range(n):
        cx, on = x0 + i * (size + gap) + size / 2, i == cur
        if i >= seen:
            color(cr, "MUTED", 0.5)
            cr.set_line_width(1.2)
            cr.set_dash((3, 3))
            rrect(cr, cx - size / 2, y, size, size, 8)
            cr.stroke()
            cr.set_dash(())
            continue
        color(cr, "CARD2" if not on else "ACCENT", 1 if not on else 0.5)
        rrect(cr, cx - size / 2, y, size, size, 8)
        cr.fill_preserve()
        color(cr, "ACCENT2" if on else "BORDER2")
        cr.set_line_width(2 if on else 1)
        cr.stroke()
        draw(cr, i, cx, y + size - 5)
        if i in mark:
            dot(cr, cx, y + size + 7, 2.6, "GREEN")
        if labels:
            text(cr, labels[i], cx, y + size + 12, 9.5, "TEXT" if on else "TEXT2", on, width=size + gap)


def versus(cr, without, with_, w=W, h=H):
    """La misma idea «sin» y «con»: dos escenarios iguales, uno al lado del otro.
    Cada función recibe (cr, x del centro, y del suelo)."""
    for i, (fn, name, fill) in enumerate(((without, N_("Sin"), "RED"), (with_, N_("Con"), "GREEN"))):
        x, pw = 16 + i * (w / 2 - 8), w / 2 - 24

        def frame(c, fill=fill, name=name, i=i, pw=pw):
            panel(c, 4, 4, pw, h - 32, 16, "PANEL")
            tick(c, 24, 25, 9, i == 1)
            text(c, tr(name), 40, 25, 13.5, fill, True, align=0)
        cached(cr, ("versus", i, name, w, h, tr(name)), x - 4, 12, pw + 8, h - 20, frame)
        cr.save()
        cr.rectangle(x + 1, 40, pw - 2, h - 66)
        cr.clip()
        ground(cr, x + 18, x + pw - 18, h - 62)
        fn(cr, x + pw / 2, h - 62)
        cr.restore()


def confetti(cr, t, w=W, h=H, n=46):
    for i in range(n):
        a = (i * 0.618) % 1
        T = 3.6 + (i % 7) * 0.35
        p = ((t + a * T) % T) / T
        x = w * ((i * 0.377) % 1) + 16 * math.sin(t * 2 + i)
        y = -12 + (h + 24) * p
        cr.save()
        cr.translate(x, y)
        cr.rotate(t * (1.5 + a * 2) + i)
        color(cr, ("ACCENT2", "G1", "G2L", "#ffd76a", "#ff9db5")[i % 5], 0.9)
        cr.rectangle(-3.2, -2, 6.4, 4)
        cr.fill()
        cr.restore()
