"""Tutorial «Tu primera mascota»: elegirla, encenderla, jugar con ella y ajustarla."""
import math

from ...i18n import N_, tr
from . import stage as st
from .actors import pet
from .base import Tutorial, done, go_to, step

FLOOR = st.H - 26


def _pointer(cr, t, clicks, *points):
    st.cursor(cr, *st.path(t, *points), press=st.press(t, *clicks))


def _cards(c):
    for i in range(6):
        x, y = 82 + (i % 3) * 164, 34 + (i // 3) * 117
        st.panel(c, x - 72, y, 144, 108, 12, "CARD2", shadow=False)
        st.button(c, tr("Añadir"), x, y + 90, 108, 23, size=11.5)


@st.scene(6.5, 0.45)
def pick(cr, t):
    st.window(cr, 34, 16, 492, 268, tr("Descubrir"), _cards)
    if t > 1.2:
        st.panel(cr, 372, 50, 144, 108, 12, "CARD2", glow=st.go(t, 1.2, 1.6), shadow=False)
        st.button(cr, tr("Añadir"), 444, 140, 108, 23, down=st.go(t, 1.75, 2.05), size=11.5, ok=t > 2.1)
    for i, name in enumerate(("Zorro", "Conejo", "Gato", "Panda", "Perro", "Koala")):
        pose, f = ("greet", t * 9) if i == 2 and t > 2.1 else ("walk", t * 5 + i)
        pet(cr, name, pose, f, 116 + (i % 3) * 164, 124 + (i // 3) * 117, 1.0)
    if t > 2.1:
        for i in range(3):
            u = ((t - 2.1) * 0.55 + i / 3) % 1
            st.heart(cr, 444 + (i - 1) * 26 + 5 * math.sin(6 * u + i), 74 - 34 * u, 6, 1 - u)
    _pointer(cr, t, (1.75,), (0.3, (250, 250)), (1.6, (452, 138)), (3.6, (452, 138)), (5, (400, 262)))


@st.scene(8, 0.5)
def turn_on(cr, t):
    st.desktop(cr)
    on = st.go(t, 1.5, 1.75)
    st.window(cr, 26, 24, 214, 214, tr("Mis mascotas"))
    st.panel(cr, 44, 60, 178, 164, 14, "CARD2", glow=on, shadow=False)
    pet(cr, "Gato", "idle", t * 7, 133, 160, 1.45)
    st.switch(cr, 72, 196, on)
    st.text(cr, tr("Encendida") if on > 0.5 else tr("Apagada"), 100, 196, 12.5, "GREEN" if on > 0.5 else "TEXT2", True, align=0, width=118)
    # sale al escritorio: cae, se aplasta al llegar y se va a pasear
    if t > 1.75:
        u = min(1, (t - 1.75) / 0.6)
        y = FLOOR if u >= 1 else -30 + (FLOOR + 30) * u * u
        squash = max(0, 1 - abs(t - 2.45) / 0.16)
        x = st.path(t, (2.9, 350), (4.6, 500), (4.8, 500), (7.4, 290))
        going = 2.9 < t < 4.6 or t > 4.8
        st.shadow(cr, x, FLOOR, 24 * u)
        pet(cr, "Gato", "jump" if u < 1 else "walk" if going else "idle", 3 if u < 1 else t * 11, x, y, 1.5,
            left=t > 4.7, sx=1 + 0.22 * squash, sy=1 - 0.2 * squash)
    _pointer(cr, t, (1.45,), (0.2, (190, 270)), (1.3, (74, 198)), (2.4, (74, 198)), (3.4, (150, 262)))


@st.scene(10.5, 0.13)
def touch(cr, t):
    st.desktop(cr)
    names = (N_("Encima"), N_("1 clic"), N_("2 clics"), N_("4 clics"))
    now = 0 if t < 2.7 else 1 if t < 4.6 else 2 if t < 7.2 else 3
    for i, n in enumerate(names):
        st.tag(cr, tr(n), 88 + i * 128, 30, "ACCENT" if i == now else "CARD2", "ON_ACCENT" if i == now else "TEXT2", 13, width=104)
    x, pose, f, left = 280, "idle", t * 7, False
    spots = ((0.1, (430, 120)), (0.9, (292, 218)), (4.7, (292, 218)), (5.0, (306, 214)))
    clicks = (2.8, 4.8, 5.05, 7.7, 7.95, 8.2, 8.45)
    cur = st.path(t, *spots)
    if 0.8 < t < 2.7:
        pose, f = "greet", t * 9
    elif 2.8 < t < 4.6:
        pose, f = "angry", t * 10
        x += 2 * math.sin(t * 50) * max(0, 1 - (t - 2.8))
    elif 5.1 < t < 7.2:
        pose, f, left = "walk", t * 14, t < 6.2
        x = st.path(t, (5.1, 280), (6.1, 130), (6.3, 130), (7.2, 280))
    elif t > 8.5:                                     # atrapa el cursor y se lo lleva
        pose, f = "grab", t * 9
        x = 280 + 110 * math.sin((t - 8.5) * 2.4)
        cur = (x + 14, 196)
    st.shadow(cr, x, FLOOR, 24)
    pet(cr, "Gato", pose, f, x, FLOOR, 1.7, left)
    if 1 < t < 2.7:
        for i in range(3):
            u = ((t - 1) * 0.6 + i / 3) % 1
            st.heart(cr, x + (i - 1) * 30, 160 - 40 * u, 7, 1 - u)
    if t > 8.5:
        for i in range(3):
            a = t * 5 + i * 2.1
            st.star(cr, cur[0] + 26 * math.cos(a), cur[1] + 16 * math.sin(a), 5)
    st.cursor(cr, *cur, press=st.press(t, *clicks), s=1.15)


@st.scene(6.4, 0.4)
def throw(cr, t):
    st.desktop(cr)

    def fly(u):
        return 210 + 262 * u, 96 - 118 * u + 296 * u * u
    x, y, pose, f, spin = 100, FLOOR, "idle", t * 7, 0
    cur = st.path(t, (0.2, (220, 60)), (1.0, (108, 236)), (1.3, (108, 236)), (2.3, (130, 100)), (2.75, (210, 74)), (3.6, (330, 120)))
    if 1.2 < t <= 2.75:
        x, y, pose, f = cur[0] - 8, cur[1] + 40, "grab", t * 8
        spin = 0.25 * math.sin(t * 7)
    elif t > 2.75:
        u = min(1, (t - 2.75) / 1.05)
        x, y = fly(u)
        for i in range(1, 15):                        # por dónde ha pasado
            q = i / 15
            if q < u:
                st.dot(cr, *(lambda p: (p[0], p[1] - 34))(fly(q)), 2.4, "TEXT", 0.5 * (1 - st.go(t, 4.2, 5)))
        pose, f = ("jump", 3 + u * 2) if u < 1 else ("idle", t * 7)
        y = min(y, FLOOR)
        if u >= 1:
            y = FLOOR - 22 * abs(math.sin((t - 3.8) * 6)) * max(0, 1 - (t - 3.8) * 1.6)
    if y > FLOOR - 60:
        st.shadow(cr, x, FLOOR, 24)
    pet(cr, "Gato", pose, f, x, y, 1.6, turn=spin)
    st.cursor(cr, *cur, press=st.press(t, 1.2), s=1.15)


@st.scene(6.5, 0.38)
def size(cr, t):
    st.desktop(cr)
    v = st.path(t, (1.2, 1.0), (2.6, 2.1), (3.4, 2.1), (4.8, 0.6), (5.4, 0.6), (6.2, 1.0))
    st.window(cr, 26, 40, 262, 128, tr("Mis mascotas"))
    for i, (name, pos, val) in enumerate(((N_("Tamaño"), v / 2.4, f"{round(v * 100)} %"), (N_("Velocidad"), 0.42, "12"))):
        y = 92 + i * 44
        st.text(cr, tr(name), 42, y - 9, 12.5, "TEXT", True, align=0, width=120)
        st.text(cr, val, 272, y - 9, 12, "ACCENT2", True, align=1)
        st.line(cr, 44, y + 10, 270, y + 10, "BORDER2", 4)
        st.line(cr, 44, y + 10, 44 + 226 * pos, y + 10, "ACCENT", 4)
        st.dot(cr, 44 + 226 * pos, y + 10, 7.5, "TEXT")
    st.shadow(cr, 420, FLOOR, 26 * v ** 0.7)
    pet(cr, "Gato", "idle", t * 8, 420, FLOOR, 1.4 * v if v == 1 else 1.4, sx=1 if v == 1 else v, sy=1 if v == 1 else v)
    _pointer(cr, t, (1.0,), (0.2, (200, 220)), (0.9, (44 + 226 / 2.4, 104)), (1.2, (44 + 226 / 2.4, 104)),
             (2.6, (44 + 226 * 2.1 / 2.4, 106)), (3.4, (44 + 226 * 2.1 / 2.4, 106)), (4.8, (44 + 226 * 0.25, 104)),
             (5.4, (44 + 226 * 0.25, 104)), (6.2, (44 + 226 / 2.4, 104)))


@st.scene(8, 0.55)
def stay(cr, t):
    st.desktop(cr)
    gone = st.go(t, 1.6, 2.0)
    if gone < 1:
        cr.save()
        cr.translate(200, 120)
        cr.scale(1 - 0.25 * gone, 1 - 0.25 * gone)
        cr.push_group()
        st.window(cr, -160, -92, 320, 178, tr("Mis mascotas"))
        for i, n in enumerate(("Gato", "Zorro", "Panda")):
            st.panel(cr, -146 + i * 99, -56, 92, 126, 12, "CARD2", shadow=False)
            pet(cr, n, "walk", t * 4 + i, -100 + i * 99, 26, 1.15)
            st.switch(cr, -100 + i * 99, 50, 1 if i < 2 else 0)
        cr.pop_group_to_source()
        cr.paint_with_alpha(1 - gone)
        cr.restore()
    for i, (n, lo, hi, sp) in enumerate((("Gato", 60, 250, 0.42), ("Zorro", 290, 470, 0.36))):
        u = (t * sp + i * 0.4) % 2
        x = lo + (hi - lo) * (u if u < 1 else 2 - u)
        st.shadow(cr, x, FLOOR, 22)
        pet(cr, n, "walk", t * 10, x, FLOOR, 1.45, left=u > 1)
    # y el icono de al lado del reloj, para cerrarlo todo
    k = st.go(t, 3.6, 4.2, st.back)
    if t > 3.6:
        st.ring(cr, 482, FLOOR + 13, 13 + 3 * math.sin(t * 6), "ACCENT2", 2.4, min(1, k))
        st.tag(cr, tr("⏻  Salir de AnimaLinux").strip("⏻ "), 470, 206, size=12.5, alpha=min(1, max(0, k)), align=0.62)
        st.arrow(cr, 482, 222, 482, FLOOR - 6, k=st.go(t, 4, 4.5))
    pet(cr, "Gato", "idle", 0, 482, FLOOR + 21, 0.32)
    if t < 2.4:
        _pointer(cr, t, (1.5,), (0.2, (250, 250)), (1.3, (346, 41)), (2.4, (346, 41)))


TUTORIAL = Tutorial(
    "first", N_("Tu primera mascota"), N_("Tendrás una mascota paseando por tu pantalla."), 1, turn_on, (
        step(N_("Elige la que más te guste"),
             N_("En «{descubrir}» están las mascotas que comparte la gente. Son gratis. Pulsa «{anadir}» en la que quieras."),
             pick, do=((N_("Abrir Descubrir"), "compass", go_to("discover")),), descubrir="Descubrir", anadir="Añadir"),
        step(N_("Enciéndela"),
             N_("Las que añades se guardan en «{mis}». Pulsa el interruptor de una y saldrá a tu escritorio."),
             turn_on, do=((N_("Ir a Mis mascotas"), "paw", go_to("pets")),), mis="Mis mascotas"),
        step(N_("Tócala, a ver qué hace"),
             N_("Pásale el cursor por encima y te saluda. Un clic la molesta y con dos se marcha. Con cuatro seguidos… ¡te atrapa el cursor!"),
             touch, tip=N_("Hacen esto las mascotas «{vida}». Las demás se quedan en su sitio."), vida="Con vida"),
        step(N_("Llévala donde quieras"),
             N_("Mantén pulsado el botón del mouse sobre ella y arrástrala. Si la sueltas en pleno movimiento, sale volando y cae al suelo."),
             throw),
        step(N_("Hazla más grande o más pequeña"),
             N_("En «{mis}» pulsa «{ajustar}». Ahí cambias su tamaño y su velocidad, y lo ves al momento."),
             size, mis="Mis mascotas", ajustar="Ajustar"),
        step(N_("Cierra la ventana: ella se queda"),
             N_("Tus mascotas siguen en el escritorio aunque cierres esta ventana. Para guardar una, apaga su interruptor. Para cerrarlo todo, usa el icono que está junto al reloj."),
             stay),
        done(N_("¡Ya tienes compañía!"),
             N_("Sabes elegir una mascota, encenderla, jugar con ella y guardarla. ¿Traemos una tuya?"), "Gato"),
    ))
