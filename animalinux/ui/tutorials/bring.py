"""Tutorial «De un GIF, un vídeo o una foto»: traer el archivo y quitarle el fondo."""
import math

import cairo

from ...i18n import N_, tr
from . import stage as st
from .actors import pet
from .base import Tutorial, done, pick_file, step


def _file(cr, x, y, name, who, f, s=1.0, turn=0.0):
    """Un archivo con su miniatura."""
    def draw(c):
        c.translate(38, 45)
        st.panel(c, -34, -42, 68, 84, 9, "TEXT", line="BORDER2")
        st.color(c, "ACCENT", 0.28)
        st.rrect(c, -28, -36, 56, 52, 6)
        c.fill()
        pet(c, who, "walk", f, 0, 15, 0.78)
        st.tag(c, name, 0, 29, "ACCENT", size=10.5)
    cr.save()
    cr.translate(x, y)
    cr.rotate(turn)
    cr.scale(s, s)
    st.cached(cr, ("file", name, int(f) % 8), -38, -45, 76, 92, draw)
    cr.restore()


@st.scene(7, 0.28)
def drop(cr, t):
    k = st.go(t, 3.6, 4.0)
    st.window(cr, 250, 24, 284, 252, tr("Mis mascotas"))
    hot = 1.4 < t < 3.7
    st.color(cr, "ACCENT2" if hot else "BORDER2", 0.9 * (1 - k))
    cr.set_line_width(2.2)
    cr.set_dash((8, 6), -t * 14 if hot else 0)
    st.rrect(cr, 272, 66, 240, 190, 16)
    cr.stroke()
    cr.set_dash(())
    st.text(cr, tr("Suéltalo aquí para añadirlo"), 392, 88, 13, "TEXT" if hot else "TEXT2", True, width=212, alpha=1 - k)
    files = (("GIF", "Zorro", 78, 66), ("MP4", "Panda", 160, 150), ("JPG", "Conejo", 72, 220))
    for i, (name, who, x, y) in enumerate(files):
        if i == 0 and t > 0.95:
            continue
        _file(cr, x, y + 3 * math.sin(t * 2 + i * 2), name, who, t * 8 if i < 2 else 0, turn=(-0.05, 0.06, -0.03)[i])
    cur = st.path(t, (0.2, (180, 262)), (0.85, (92, 76)), (1.0, (92, 76)), (2.6, (400, 178)), (3.6, (400, 178)), (5, (470, 262)))
    if 0.95 < t < 3.9:
        s = 1.05 if t < 3.5 else 1.05 * (1 - st.go(t, 3.5, 3.9))
        _file(cr, cur[0] - 14, cur[1] - 10, "GIF", "Zorro", t * 8, max(0.02, s), 0.06 * math.sin(t * 6))
    if t > 3.8:
        j = max(0.02, st.go(t, 3.8, 4.4, st.back))
        st.shadow(cr, 392, 236, 34 * min(1, j))
        pet(cr, "Zorro", "greet", t * 8, 392, 236, 2.2, sx=j, sy=j)
        for i in range(6):
            a, u = i * math.pi / 3, st.go(t, 3.9, 4.9)
            st.star(cr, 392 + 110 * u * math.cos(a), 170 + 74 * u * math.sin(a), 7 * (1 - u))
    st.cursor(cr, *cur, press=st.press(t, 0.95, 3.5), s=1.1)


def _meadow(c, w, h):
    """Una foto: cielo, sol, colinas y flores."""
    g = cairo.LinearGradient(0, 0, 0, h)
    g.add_color_stop_rgb(0, 0.45, 0.74, 0.98)
    g.add_color_stop_rgb(0.7, 0.86, 0.95, 1)
    c.set_source(g)
    c.paint()
    st.dot(c, w * 0.8, h * 0.2, 17, "#ffe58a")
    for base, col in ((0.56, "#8fd08a"), (0.72, "#66b56c")):
        c.move_to(0, h)
        for x in range(0, int(w) + 12, 10):
            c.line_to(x, h * base + 11 * math.sin(x / 38 + base * 9))
        c.line_to(w, h)
        st.color(c, col)
        c.fill()
    for i in range(11):
        st.dot(c, (i * 67 + 14) % w, h * 0.80 + (i * 29) % int(h * 0.17), 3, ("#ff9db5", "#ffffff", "#ffd76a")[i % 3])


def _photo(cr, x, y, w, h, back, who, t, k, s=2.0):
    """Una imagen con fondo que se borra de izquierda a derecha según `k`."""
    st.paper(cr, x, y, w, h)
    if k < 1:
        cr.save()
        cr.rectangle(x + w * k, y, w, h)
        cr.clip()
        st.paper(cr, x, y, w, h, back=back)
        cr.restore()
    pet(cr, who, "idle" if who in ("Gato", "Zorro") else "walk", t * 7, x + w / 2, y + h - 14, s)
    if 0 < k < 1:
        g = cairo.LinearGradient(x + w * k - 34, 0, x + w * k, 0)
        g.add_color_stop_rgba(0, 1, 1, 1, 0)
        g.add_color_stop_rgba(1, 1, 1, 1, 0.75)
        cr.rectangle(max(x, x + w * k - 34), y + 2, min(34, w * k), h - 4)
        cr.set_source(g)
        cr.fill()
        st.line(cr, x + w * k, y, x + w * k, y + h, "ACCENT2", 3)


def _green(c, _w, _h):
    st.color(c, "#6fd46f")
    c.paint()


@st.scene(6, 0.42)
def alone(cr, t):
    _photo(cr, 130, 20, 300, 206, _meadow, "Zorro", t, st.go(t, 1.2, 3.4), 2.3)
    st.tag(cr, tr("Quitarlo solo"), 280, 258, size=15)
    st.tick(cr, 430, 20, 15, k=st.go(t, 3.6, 4.0, st.back))


@st.scene(6.5, 0.6)
def flat(cr, t):
    k = st.go(t, 1.9, 3.0)
    _photo(cr, 30, 30, 238, 186, _green, "Gato", t, k, 2.0)
    for i in range(4):                               # mira el color de las cuatro esquinas
        x, y, p = 30 + 14 + (i % 2) * 210, 30 + 14 + (i // 2) * 158, st.go(t, 0.5 + i * 0.25, 0.9 + i * 0.25, st.back)
        st.ring(cr, x, y, 8 * p, "TEXT", 2.6, 1 - k)
    st.tag(cr, tr("Quitar un color liso"), 149, 250, size=13.5, width=196)
    _photo(cr, 292, 30, 238, 186, None, "Conejo", t, 1, 2.0)
    st.tag(cr, tr("Dejarla como está"), 411, 250, size=13.5, width=196)
    st.tick(cr, 268, 30, 13, k=st.go(t, 3.1, 3.5, st.back))
    st.tick(cr, 530, 30, 13, k=st.go(t, 3.4, 3.8, st.back))


def _spoiled(c):
    """El recorte que salió mal: le falta una oreja y quedó un trozo de cielo."""
    _photo(c, 0, 0, 238, 214, None, "Zorro", 0, 1, 2.6)
    c.save()
    c.move_to(66, 84)
    c.curve_to(78, 58, 118, 68, 110, 98)
    c.curve_to(104, 118, 74, 112, 66, 84)
    c.clip()
    st.checks(c, 238, 214)
    c.restore()
    for x, y, r in ((172, 126, 15), (184, 144, 11), (163, 148, 9)):
        st.dot(c, x, y, r, "#7cc2f5")


@st.scene(6, 0.5)
def edges(cr, t):
    st.cached(cr, "spoiled", 30, 24, 238, 214, _spoiled)
    _photo(cr, 292, 24, 238, 214, None, "Zorro", t, 1, 2.6)
    for i, x in enumerate((149, 411)):
        st.tick(cr, x, 262, 15, i == 1, st.go(t, 0.5 + i * 0.4, 0.9 + i * 0.4, st.back))
    x, y = st.path(t, (0.6, (120, 116)), (1.8, (120, 116)), (2.6, (202, 162)), (3.4, (202, 162)), (4.2, (384, 116)), (5.4, (384, 116)))
    st.line(cr, x + 23, y + 23, x + 42, y + 42, "TEXT", 8)      # la lupa
    st.ring(cr, x, y, 30, "TEXT", 5)
    st.dot(cr, x, y, 28, "#ffffff", 0.14)


@st.scene(6.5, 0.45)
def sheet(cr, t):
    cut, gap = st.go(t, 1.0, 1.8), 16 * st.go(t, 1.9, 2.5)
    n, q = 6, 72
    x0 = 280 - (n * q + (n - 1) * gap) / 2
    now = int(max(0, t - 2.6) * 9) % n
    if gap < 1:
        st.panel(cr, x0 - 8, 34, n * q + 16, 88, 10, "CARD2")
    for i in range(n):
        x = x0 + i * (q + gap)
        if gap >= 1:
            st.panel(cr, x, 38, q, 80, 9, "CARD2", glow=1 if i == now and t > 2.6 else 0, shadow=False)
        pet(cr, "Zorro", "walk", i * 8 // n, x + q / 2, 110, 1.05)
        if i and cut > 0 and gap < 1:                # por aquí se corta
            st.line(cr, x, 36, x, 36 + 84 * cut, "ACCENT2", 2, dash=(5, 4))
    if t > 2.5:
        k = st.go(t, 2.5, 2.9, st.back)
        st.arrow(cr, 280, 130, 280, 152, k=min(1, k))
        st.shadow(cr, 280, 272, 34)
        pet(cr, "Zorro", "walk", now * 8 // n, 280, 272, 1.75, sx=max(0.02, k), sy=max(0.02, k))


TUTORIAL = Tutorial(
    "import", N_("De un GIF, un vídeo o una foto"), N_("Convertirás una imagen que ya tienes en mascota."), 2, alone, (
        step(N_("Suéltalo en la ventana"),
             N_("Arrastra tu archivo hasta esta ventana. Sirven las fotos, los GIF y los vídeos de hasta 10 segundos. También puedes elegirlo en «{crear}»."),
             drop, do=((N_("Elegir un archivo"), "image", pick_file("media", N_("Elige un GIF, un vídeo o una foto"))),), crear="Crear"),
        step(N_("Quítale el fondo"),
             N_("La app te enseña la imagen y te pregunta por el fondo. «{solo}» busca al personaje y borra todo lo demás."),
             alone, tip=N_("La primera vez descarga lo que necesita (180 MB). Después ya no hace falta internet."), solo="Quitarlo solo"),
        step(N_("O elige otra manera"),
             N_("Si el fondo es de un solo color, «{liso}» es más rápido. Si ya es transparente, elige «{igual}»."),
             flat, liso="Quitar un color liso", igual="Dejarla como está"),
        step(N_("Mira bien los bordes"),
             N_("¿Le falta un trozo, o le quedaron manchas del fondo? Bórrala y prueba otra manera. Sale mejor con el personaje entero y un fondo sencillo."),
             edges),
        step(N_("¿Tienes una tira de dibujos?"),
             N_("Es una imagen con todos los dibujos en fila. En «{crear}» busca «{hoja}»: la app los separa sola si hay un hueco transparente entre uno y otro."),
             sheet, do=((N_("Elegir una tira"), "grid", pick_file("sheet", N_("Elige la hoja de sprites"))),),
             crear="Crear", hoja="Una hoja de sprites"),
        done(N_("¡Tu imagen ya es una mascota!"),
             N_("Las que vienen de un archivo se mueven en su sitio y dan un saltito al tocarlas. ¿La quieres caminando? Toca dibujarla, y es más fácil de lo que parece."), "Zorro"),
    ))
