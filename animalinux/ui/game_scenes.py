"""
Los juegos, explicados: por cada deporte, tres frases cortas y una escena en
movimiento que enseña cómo se juega; por cada juego rápido, una viñeta. Los usan
la página «Jugar» y la tarjeta que sale en la cancha antes de empezar.

Las escenas son `escena(cr, t, w, h, labels=True)` en un lienzo de W×H; sin
`labels` no llevan texto (para las tarjetas pequeñas).
"""
import math
from pathlib import Path

import cairo

from ..i18n import N_, tr
from .tutorials import stage as st
from .tutorials.actors import pet

W, H = 480, 270
FLOOR = H - 26                                      # la barra del escritorio
YOU, THEY, INK, GOLD = "#73ccff", "#ff8cb3", "#0b1020", "#ffd76a"
TOYS = Path(__file__).with_name("assets") / "toys"

# deporte → (en una frase, qué haces, cómo se marca)
RULES = {
    "football": (N_("Empuja el balón con el cursor"),
                 N_("Empuja el balón con el cursor. Cuanto más rápido lo muevas, más lejos irá."),
                 N_("Mételo en el arco de la derecha. El de la izquierda es el tuyo: defiéndelo.")),
    "volley": (N_("Golpea el balón por encima de la red"),
               N_("Golpea el balón desde abajo con el cursor. No puedes tocarlo dos veces seguidas."),
               N_("Haz que caiga al suelo en el lado de las rivales. Que no caiga en el tuyo.")),
    "basket": (N_("Agarra el balón y lánzalo al aro"),
               N_("Mantén pulsado el balón para agarrarlo y suelta con un tirón para lanzarlo. Tienes 3 segundos."),
               N_("Mételo en el aro de la derecha: 2 puntos, o 3 si tiras desde lejos.")),
    "pingpong": (N_("Tu cursor es la paleta"),
                 N_("Deja que la pelota bote en tu lado y empújala hacia la derecha. La rueda del mouse inclina la paleta."),
                 N_("El punto es tuyo si no la devuelven, la mandan fuera o dan en la red.")),
    "tennis": (N_("Tu cursor es la raqueta"),
               N_("Empuja la pelota hacia la derecha antes de que bote dos veces. La rueda del mouse inclina la raqueta."),
               N_("El punto es tuyo si no la devuelven, la mandan fuera o dan en la red.")),
}
# deporte → quién gana jugando a puntos y jugando por tiempo
WINS = {
    "football": (N_("Gana quien llegue antes a {n} goles."),
                 N_("Gana quien tenga más goles cuando pasen {n} minutos.")),
    "pingpong": (N_("Gana quien llegue antes a 11 puntos, con 2 de ventaja."), None),
    "tennis": (N_("Cada juego se cuenta 15, 30 y 40. Gana quien llegue antes a 6 juegos."),
               N_("Cada juego se cuenta 15, 30 y 40. Gana quien tenga más juegos cuando pasen {n} minutos.")),
}
_WIN = (N_("Gana quien llegue antes a {n} puntos."), N_("Gana quien tenga más puntos cuando pasen {n} minutos."))


def rules(sport, mode="points", points=10, minutes=5):
    """Las tres frases: qué haces, cómo se marca y quién gana."""
    _short, do, score = RULES[sport]
    timed = mode == "time"
    win = WINS.get(sport, _WIN)[timed] or _WIN[timed]
    return tr(do), tr(score), tr(win, n=int(minutes if timed else points))


# ── piezas ───────────────────────────────────────────────────────────────────
_IMG = {}


def ball(cr, kind, x, y, r, turn=0.0, alpha=1.0):
    """La pelota de verdad de cada juego, centrada en (x, y)."""
    def draw(c):
        if kind not in _IMG:
            _IMG[kind] = cairo.ImageSurface.create_from_png(str(TOYS / kind / "frame_0000.png"))
        k = 2 * r / _IMG[kind].get_width()
        c.scale(k, k)
        c.set_source_surface(_IMG[kind], 0, 0)
        c.get_source().set_filter(cairo.FILTER_GOOD)
        c.paint()
    cr.save()
    cr.translate(x, y)
    cr.rotate(turn)
    st.cached(cr, ("ball", kind, r), -r, -r, 2 * r, 2 * r, draw, alpha)
    cr.restore()


def cup(cr, x, y, r):
    """Una copa: quién gana."""
    st.color(cr, GOLD)
    cr.move_to(x - r * 0.55, y - r * 0.8)
    cr.line_to(x + r * 0.55, y - r * 0.8)
    cr.curve_to(x + r * 0.55, y + r * 0.1, x + r * 0.2, y + r * 0.25, x, y + r * 0.25)
    cr.curve_to(x - r * 0.2, y + r * 0.25, x - r * 0.55, y + r * 0.1, x - r * 0.55, y - r * 0.8)
    cr.fill()
    cr.rectangle(x - r * 0.1, y + r * 0.2, r * 0.2, r * 0.4)
    cr.rectangle(x - r * 0.42, y + r * 0.55, r * 0.84, r * 0.25)
    cr.fill()
    cr.set_line_width(r * 0.16)
    for d in (-1, 1):
        cr.new_sub_path()
        (cr.arc if d > 0 else cr.arc_negative)(x + d * r * 0.55, y - r * 0.42, r * 0.28,
                                               -math.pi / 2, math.pi / 2)
        cr.stroke()


BALLS = {"football": "soccer", "volley": "volley", "basket": "basket", "pingpong": "pingpong", "tennis": "tennis"}


def icon(cr, i, sport, size):
    """El dibujo de cada una de las tres frases: tu cursor, la pelota y la copa."""
    c = size / 2
    st.color(cr, "#ffffff", 0.10)
    st.rrect(cr, 0, 0, size, size, size * 0.3)
    cr.fill()
    if i == 0:
        st.cursor(cr, c - size * 0.17, c - size * 0.3, s=size / 34)
    elif i == 1:
        ball(cr, BALLS[sport], c, c, round(size * 0.3))
    else:
        cup(cr, c, c, size * 0.36)


def _flight(t, t0, at, *legs):
    """Dónde va la pelota: `legs` = (cuándo llega, a dónde, cuánto sube)."""
    for t1, to, up in legs:
        if t < t1:
            u = max(0.0, (t - t0) / (t1 - t0))
            return st.mix(at[0], to[0], u), st.mix(at[1], to[1], u) - 4 * up * u * (1 - u)
        t0, at = t1, to
    return at


def _hop(t, t0, high=46, secs=0.75):
    """Altura de un salto que empieza en t0."""
    u = (t - t0) / secs
    return 4 * high * u * (1 - u) if 0 < u < 1 else 0.0


def _pet(cr, who, t, x, y=0.0, left=True, s=1.45, moving=False, pose=None):
    """Una mascota de pie en el suelo (o a `y` de él)."""
    st.shadow(cr, x, FLOOR, 17 * s * (1 - y / 200), 0.28)
    if pose is None:
        pose = "walk"
    pet(cr, who, pose, t * 9 if moving or pose != "walk" else 0, x, FLOOR - y, s, left=left)


def _sign(cr, s, x, y, fill, k=1.0, align=0.5):
    if k > 0.02:
        st.tag(cr, s, x, y, fill=fill, ink=INK, size=14, alpha=min(1.0, k), align=align)


def _shout(cr, s, t, t0, t1, x=W / 2, y=62, name=GOLD):
    """Cartel grande que sale de golpe en t0 y se va en t1."""
    if not t0 <= t < t1:
        return
    k = st.go(t, t0, t0 + 0.3, st.back)
    a = 1 - st.go(t, t1 - 0.3, t1)
    w, h = st.measure(s, 30, True)
    cr.save()
    cr.translate(x, y)
    cr.scale(k, k)
    st.color(cr, INK, 0.78 * a)
    st.rrect(cr, -w / 2 - 18, -h / 2 - 5, w + 36, h + 10, 20)
    cr.fill()
    st.text(cr, s, 0, 0, 30, name, True, alpha=a)
    cr.restore()
    for i in range(9):
        q = st.go(t, t0, t0 + 0.7)
        an = i * st.TAU / 9 - 0.5
        st.star(cr, x + math.cos(an) * (64 + 60 * q), y + math.sin(an) * (22 + 44 * q), 7, alpha=(1 - q) * a)


def _halves(cr, mid=W / 2):
    """El suelo: azul tu lado, rosa el de las rivales."""
    for x, w, c in ((0, mid, YOU), (mid, W - mid, THEY)):
        st.color(cr, c, 0.9)
        cr.rectangle(x, FLOOR - 3, w, 3)
        cr.fill()


def _point_here(cr, x, y, t, name):
    """Flecha que baja una y otra vez: «aquí»."""
    d = 5 * math.sin(t * 6)
    st.arrow(cr, x, y - 24 + d, x, y + d, name, 4)


# ── fútbol ───────────────────────────────────────────────────────────────────
def football(cr, t, w=W, h=H, labels=True):
    """Metes un gol en el arco de la derecha y luego defiendes el tuyo."""
    t %= 7.6
    st.desktop(cr, w, h)
    top, deep = FLOOR - 108, 44
    for x0, post, c in ((0, deep, YOU), (W - deep, W - deep, THEY)):
        cr.set_source_rgba(1, 1, 1, 0.28)
        cr.set_line_width(1)
        for i in range(1, 10):
            cr.move_to(x0, top + i * 10.8)
            cr.rel_line_to(deep, 0)
        for i in range(1, 4):
            cr.move_to(x0 + i * 11, top)
            cr.line_to(x0 + i * 11, FLOOR)
        cr.stroke()
        st.line(cr, post, top, post, FLOOR, "#ffffff", 5)
        st.line(cr, x0, top, x0 + deep, top, "#ffffff", 5)
        st.color(cr, c)
        cr.rectangle(x0, FLOOR - 4, deep, 4)
        cr.fill()
    y = FLOOR - 16
    if t < 4.1:                                    # tu gol
        bx, by = _flight(t, 1.5, (180, y), (2.35, (456, FLOOR - 52), 104), (2.55, (456, y), 0), (2.85, (450, y), 9))
        a = 1 - st.go(t, 3.8, 4.1)
    else:                                          # y ahora paras el suyo
        bx, by = _flight(t, 4.9, (286, y), (5.6, (128, FLOOR - 62), 52), (6.2, (240, y), 34), (6.6, (290, y), 12))
        a = min(st.go(t, 4.1, 4.4), 1 - st.go(t, 7.3, 7.6))
    _pet(cr, "Gato", t, st.path(t, (0, 314), (2.4, 288), (4.2, 322), (4.9, 312), (5.6, 300), (7.6, 314)),
         moving=t < 2.4 or 4.1 < t < 5.6)
    _pet(cr, "Zorro", t, st.path(t, (0, 396), (2.0, 404), (4.4, 396)), _hop(t, 2.15, 30),
         pose="jump" if 2.15 < t < 2.9 else None)
    ball(cr, "soccer", bx, by, 16, bx / 16, a)
    cx, cy = st.path(t, (0, (96, 118)), (1.0, (130, FLOOR - 26)), (1.25, (130, FLOOR - 26)), (1.5, (164, FLOOR - 30)),
                     (1.9, (214, FLOOR - 66)), (4.3, (196, 128)), (5.2, (100, FLOOR - 78)), (5.6, (110, FLOOR - 74)),
                     (5.9, (142, FLOOR - 92)), (7.6, (96, 118)))
    st.cursor(cr, cx, cy, s=1.7)
    if labels:
        _sign(cr, tr("Tu arco"), 8, top - 20, YOU, align=0)
        _sign(cr, tr("Marca aquí"), W - 8, top - 20, THEY, align=1)
        if t < 2.3:
            _sign(cr, tr("Tú"), cx + 6, cy - 20, "#ffffff", st.go(t, 0.1, 0.4))
        _shout(cr, tr("¡Gol!"), t, 2.4, 4.0)
        _shout(cr, tr("¡Parada!"), t, 5.65, 7.2, name=YOU)
    elif t < 2.3:
        _point_here(cr, W - 20, top - 12, t, THEY)


# ── vóley ────────────────────────────────────────────────────────────────────
def volley(cr, t, w=W, h=H, labels=True):
    """Golpeas desde abajo, pasa la red y cae en su suelo."""
    t %= 6.0
    st.desktop(cr, w, h)
    _halves(cr)
    net = FLOOR - 112
    st.line(cr, 240, net, 240, FLOOR, "#c8ccd8", 3)
    st.line(cr, 240, net + 4, 240, net + 46, "#8f9ab8", 5, dash=(1, 7))
    st.line(cr, 236, net, 244, net, "#ffffff", 5)
    bx, by = _flight(t, 0.2, (392, FLOOR - 74), (1.7, (128, FLOOR - 66), 92), (3.1, (366, FLOOR - 17), 118),
                     (3.6, (392, FLOOR - 17), 22), (3.9, (406, FLOOR - 17), 7))
    a = min(st.go(t, 0, 0.2), 1 - st.go(t, 5.6, 6.0))
    _pet(cr, "Conejo", t, st.path(t, (0, 292), (2.2, 292), (3.2, 322), (5.5, 292)), moving=2.2 < t < 3.2 or t > 4.6)
    _pet(cr, "Panda", t, st.path(t, (0, 430), (2.4, 430), (3.2, 416), (5.5, 430)), _hop(t, 0.0, 18, 0.5),
         moving=2.4 < t < 3.2)
    cx, cy = st.path(t, (0, (88, 150)), (1.1, (116, FLOOR - 14)), (1.45, (118, FLOOR - 14)), (1.7, (126, FLOOR - 46)),
                     (2.1, (146, FLOOR - 104)), (3.4, (120, 150)), (6.0, (88, 150)))
    ball(cr, "volley", bx, by, 17, bx / 18, a)
    st.cursor(cr, cx, cy, s=1.7)
    if labels:
        _sign(cr, tr("Tu lado"), 120, FLOOR + 13, YOU)
        _sign(cr, tr("Su lado"), 360, FLOOR + 13, THEY)
        if 0.5 < t < 1.7:
            st.arrow(cr, cx - 26, cy + 4, cx - 26, cy - 40, YOU, 4, st.go(t, 0.5, 1.0))
        if 1.8 < t < 3.1:
            _sign(cr, tr("Que caiga aquí"), 366, FLOOR - 150, THEY, st.go(t, 1.8, 2.1))
        _shout(cr, tr("¡Punto!"), t, 3.1, 4.9)
    if 1.8 < t < 3.1:
        _point_here(cr, 366, FLOOR - 104, t, THEY)


# ── básquet ──────────────────────────────────────────────────────────────────
def _hoop(cr, side, c):
    rim, x0 = FLOOR - 126, W - 50 if side > 0 else 10
    board = W - 8 if side > 0 else 8
    cr.set_source_rgba(0.78, 0.78, 0.84, 0.9)
    cr.rectangle(board - 2 + side * 3, rim - 20, 5, FLOOR - rim + 20)
    cr.fill()
    st.line(cr, board, rim - 44, board, rim + 4, "#ffffff", 5)
    cr.set_source_rgba(1, 1, 1, 0.7)
    cr.set_line_width(1.3)
    for i in range(6):
        cr.move_to(x0 + i * 8, rim)
        cr.line_to(x0 + 8 + i * 4.8, rim + 32)
    cr.stroke()
    st.line(cr, x0, rim, x0 + 40, rim, "#f2592a", 5)
    st.color(cr, c, 0.9)
    cr.rectangle(0 if side < 0 else W - 150, FLOOR - 3, 150, 3)
    cr.fill()


def basket(cr, t, w=W, h=H, labels=True):
    """Pulsas el balón, lo llevas y sueltas con un tirón: canasta."""
    t %= 6.6
    st.desktop(cr, w, h)
    _hoop(cr, -1, YOU)
    _hoop(cr, 1, THEY)
    y, rim = FLOOR - 17, FLOOR - 126
    cx, cy = st.path(t, (0, (98, 120)), (0.9, (150, y - 4)), (1.2, (150, y - 4)), (2.0, (132, FLOOR - 62)),
                     (2.35, (126, FLOOR - 56)), (2.6, (168, FLOOR - 122)), (3.0, (186, FLOOR - 136)), (4.6, (120, 130)),
                     (6.6, (98, 120)))
    held = 1.2 <= t < 2.6
    if held:
        bx, by = cx, cy + 4
    elif t < 1.2:
        bx, by = 150, y
    else:
        bx, by = _flight(t, 2.6, (168, FLOOR - 118), (3.55, (450, rim), 74), (3.95, (450, y), 0),
                         (4.35, (430, y), 26), (4.65, (418, y), 9))
    _pet(cr, "Zorro", t, 280, _hop(t, 2.55, 56), pose="jump" if 2.55 < t < 3.3 else None)
    _pet(cr, "Panda", t, st.path(t, (0, 388), (3.6, 398), (5, 388)), moving=2.6 < t < 3.6)
    ball(cr, "basket", bx, by, 17, bx / 18, min(st.go(t, 0, 0.2), 1 - st.go(t, 6.2, 6.6)))
    if held:                                       # los 3 segundos que puedes llevarlo
        cr.set_line_width(3.5)
        st.color(cr, "#ffffff", 0.95)
        cr.new_sub_path()
        cr.arc(bx, by, 24, -math.pi / 2, -math.pi / 2 + st.TAU * (1 - (t - 1.2) / 3))
        cr.stroke()
    st.cursor(cr, cx, cy, st.press(t, 1.2), s=1.7)
    if labels:
        _sign(cr, tr("Tu aro"), 8, rim - 62, YOU, align=0)
        _sign(cr, tr("Encesta aquí"), W - 8, rim - 62, THEY, align=1)
        _sign(cr, tr("Mantén pulsado"), 168, FLOOR + 13, "#ffffff",
              st.go(t, 1.0, 1.25) - st.go(t, 2.3, 2.45))
        _sign(cr, tr("Suelta con un tirón"), 168, FLOOR + 13, GOLD, st.go(t, 2.45, 2.6) - st.go(t, 3.7, 3.9))
        _shout(cr, tr("¡Canasta!") + " +2", t, 3.6, 5.6)
    elif t < 3.4:
        _point_here(cr, 450, rim - 52, t, THEY)


# ── ping-pong y tenis ────────────────────────────────────────────────────────
def _racket(cr, x, y, r, tilt, mine):
    """Paleta o raqueta vista de canto, como en la cancha."""
    cr.save()
    cr.translate(x, y)
    cr.rotate(math.radians(tilt))
    st.line(cr, 0, r * 0.9, 0, r * 1.8, "#b98350", r * 0.26)
    st.line(cr, 0, -r, 0, r, "#f2f2f7", r * 0.46)
    st.line(cr, 0, -r, 0, r, YOU if mine else THEY, r * 0.32)
    cr.restore()


def _rally(cr, t, labels, tennis):
    """La devuelves dos veces, tras el bote; a la segunda no llegan."""
    t %= 6.4
    st.desktop(cr, W, H)
    _halves(cr)
    if tennis:
        ground, r, rr, me, net = FLOOR, 11, 23, 66, 48
        mine, his, far = (140, 158), (338, 372), 474
        st.line(cr, 240, ground - net, 240, ground, "#8f9ab8", 4)
        for x in (44, W - 44):
            st.line(cr, x, ground - 9, x, ground, "#ffffff", 4)
    else:
        ground, r, rr, me, net = FLOOR - 46, 9, 19, 84, 20
        mine, his, far = (152, 166), (324, 350), 474
        for x in (122, 358):
            st.line(cr, x, ground + 6, x, FLOOR - 2, "#232838", 6)
        st.color(cr, "#1f56a8")
        cr.rectangle(96, ground, 288, 9)
        cr.fill()
        st.line(cr, 98, ground, 382, ground, "#ffffff", 2.5)
        st.line(cr, 240, ground - net, 240, ground - 2, "#8f9ab8", 4)
    st.line(cr, 236, ground - net, 244, ground - net, "#ffffff", 4)
    y, rival = ground - r, W - me + 6
    legs = ((0.95, (mine[0], y), 40), (1.4, (me + 8, y - 30), 16), (2.15, (his[0], y), 46), (2.55, (rival - 8, y - 28), 14),
            (3.3, (mine[1], y), 42), (3.75, (me + 8, y - 26), 14), (4.3, (his[1], y), 30), (4.75, (far, y - 24), 16))
    bx, by = _flight(t, 0.2, (rival - 8, y - 30), *legs)
    a = min(st.go(t, 0, 0.2), 1 - st.go(t, 4.9, 5.2))
    for hit, x in ((0.95, mine[0]), (3.3, mine[1])):          # el bote en tu lado
        k = st.go(t, hit, hit + 0.45)
        if 0 < k < 1:
            st.ring(cr, x, ground, 6 + 20 * k, GOLD, 3, 1 - k)
    swing = max(st.go(t, 2.4, 2.55) - st.go(t, 2.55, 2.9), st.go(t, 4.5, 4.65) - st.go(t, 4.8, 5.2), 0)
    _pet(cr, "Zorro", t, rival + 32, _hop(t, 4.45, 24, 0.6), moving=1.6 < t < 2.5 or 3.9 < t < 4.4,
         pose="jump" if 4.45 < t < 5.05 else None)
    _racket(cr, rival + 2, y - 20 - _hop(t, 4.45, 24, 0.6), rr, -30 * swing, False)
    cx, cy = st.path(t, (0, (me - 14, y - 18)), (1.15, (me - 14, y - 30)), (1.4, (me, y - 30)), (1.7, (me + 34, y - 46)),
                     (2.6, (me - 14, y - 16)), (3.5, (me - 14, y - 26)), (3.75, (me, y - 26)), (4.05, (me + 38, y - 46)),
                     (6.4, (me - 14, y - 18)))
    ball(cr, "tennis" if tennis else "pingpong", bx, by, r, bx / 9, a)
    _racket(cr, cx, cy, rr, 8 + 0.3 * (cx - me), True)
    st.cursor(cr, cx, cy, s=1.5)
    if labels:
        _sign(cr, tr("Tu lado"), 120, FLOOR + 13, YOU)
        _sign(cr, tr("Su lado"), 360, FLOOR + 13, THEY)
        _sign(cr, tr("Bota una vez"), mine[0], ground - 92, GOLD, st.go(t, 0.6, 0.9) - st.go(t, 1.6, 1.8))
        _sign(cr, tr("Empújala"), me + 60, ground - 92, "#ffffff", st.go(t, 3.3, 3.5) - st.go(t, 4.2, 4.4))
        _shout(cr, tr("¡Punto!"), t, 4.75, 6.2)


def pingpong(cr, t, w=W, h=H, labels=True):
    _rally(cr, t, labels, False)


def tennis(cr, t, w=W, h=H, labels=True):
    _rally(cr, t, labels, True)


SCENES = {"football": football, "volley": volley, "basket": basket, "pingpong": pingpong, "tennis": tennis}
STILL = {"football": 1.45, "volley": 2.3, "basket": 3.1, "pingpong": 1.35, "tennis": 1.35}   # el instante que mejor lo cuenta


# ── juegos rápidos (viñetas sin texto) ───────────────────────────────────────
def throw_ball(cr, t, w=W, h=H, kind="ball", who="Gato"):
    """La coges, la lanzas y tu mascota sale corriendo detrás."""
    t %= 6.0
    st.desktop(cr, w, h)
    y, high = FLOOR - 20, 1.0 if kind == "ball" else 0.35
    held = 0.8 <= t < 1.6
    cx, cy = st.path(t, (0, (190, 90)), (0.7, (96, y)), (0.9, (96, y)), (1.35, (84, FLOOR - 96)), (1.6, (136, FLOOR - 120)),
                     (2.1, (180, 80)), (6.0, (190, 90)))
    if held:
        bx, by = cx, cy
    elif t < 0.8:
        bx, by = 96, y
    else:
        bx, by = _flight(t, 1.6, (136, FLOOR - 120), (2.3, (268, y), 30), (2.9, (340, y), 60 * high),
                         (3.35, (382, y), 28 * high), (4.2, (404, y), 0), (4.55, (404, y), 0), (5.3, (300, y), 50 * high))
    x = st.path(t, (0, 236), (1.7, 236), (3.9, 356), (4.5, 366), (6.0, 340))
    if kind == "yarn" and t > 1.6:
        st.line(cr, 136, FLOOR - 4, bx, by + 14, "#ff9db5", 2.5)
    _pet(cr, who, t, x, _hop(t, 4.3, 26, 0.5), left=False, s=1.7, moving=1.7 < t < 4.2)
    ball(cr, kind, bx, by, 20, bx / 20, min(st.go(t, 0, 0.2), 1 - st.go(t, 5.7, 6.0)))
    st.cursor(cr, cx, cy, st.press(t, 0.8), s=1.7)


def throw_yarn(cr, t, w=W, h=H):
    throw_ball(cr, t, w, h, "yarn", "Ratón")


def tidy(cr, t, w=W, h=H):
    """Doble clic en el juguete y desaparece."""
    t %= 4.6
    st.desktop(cr, w, h)
    y, gone = FLOOR - 20, st.go(t, 1.9, 2.2)
    _pet(cr, "Perro", t, 346, s=1.7, moving=False)
    ball(cr, "yarn", 120, y, 20, 0, min(st.go(t, 0, 0.3), 1 - st.go(t, 4.2, 4.6)))
    if gone < 1:
        ball(cr, "ball", 214, y - 26 * gone, 20 * (1 + 0.5 * gone), 0, st.go(t, 0, 0.3) * (1 - gone))
    for i in range(8):
        k = st.go(t, 1.9, 2.6)
        an = i * st.TAU / 8
        if 0 < k < 1:
            st.star(cr, 214 + math.cos(an) * 56 * k, y + math.sin(an) * 40 * k, 8, alpha=1 - k)
    cx, cy = st.path(t, (0, (90, 90)), (1.1, (214, y)), (2.4, (214, y)), (3.6, (120, 100)), (4.6, (90, 90)))
    st.cursor(cr, cx, cy, st.press(t, 1.4, 1.75), s=1.7)


def tag(cr, t, w=W, h=H):
    """Una persigue a la otra; al pillarla, cambian."""
    t %= 7.0
    st.desktop(cr, w, h)
    second = t > 3.5
    u = t - 3.5 if second else t
    cat = st.path(u, (0, 190), (2.4, 372 if not second else 210), (3.5, 372 if not second else 190))
    fox = st.path(u, (0, 60), (2.4, 316 if not second else 150), (3.5, 316 if not second else 60))
    if second:                                     # ahora corre el zorro y persigue el gato
        cat, fox = st.path(u, (0, 372), (2.4, 186), (3.5, 190)), st.path(u, (0, 316), (2.4, 122), (3.5, 60))
    run, left = u < 2.4, second
    _pet(cr, "Zorro", t, fox, _hop(u, 2.5, 16, 0.4) if not second else 0, left=left, s=1.7, moving=run)
    _pet(cr, "Gato", t, cat, _hop(u, 2.5, 16, 0.4) if second else 0, left=left, s=1.7, moving=run)
    _point_here(cr, cat if second else fox, FLOOR - 128, t, GOLD)      # la que la lleva
    if 2.4 < u < 3.2:
        for i in range(5):
            st.star(cr, (cat + fox) / 2 + (i - 2) * 18, FLOOR - 84 - 22 * st.go(u, 2.4, 3.2), 7, alpha=1 - st.go(u, 2.7, 3.2))


def hide(cr, t, w=W, h=H):
    """Una cuenta, la otra se mete detrás de una ventana y sale de un salto."""
    t %= 8.0
    st.desktop(cr, w, h)
    x = st.path(t, (0, 214), (1.5, 352), (8.0, 352))
    if t > 7.2:
        x = st.mix(352, 214, st.go(t, 7.2, 8.0))
    behind = t < 5.4
    if behind:
        _pet(cr, "Gato", t, x, left=False, s=1.7, moving=t < 1.5)
    st.window(cr, 286, FLOOR - 142, 170, 142)
    for i, n in enumerate((96, 120, 70)):
        st.line(cr, 306, FLOOR - 92 + i * 24, 306 + n, FLOOR - 92 + i * 24, "BORDER2", 7)
    if not behind:
        _pet(cr, "Gato", t, x, _hop(t, 5.4, 62, 0.8), left=False, s=1.7, pose="jump" if t < 6.2 else "greet")
    fox = st.path(t, (0, 84), (2.6, 84), (3.7, 226), (4.5, 130), (5.4, 200), (6.4, 232), (8.0, 84))
    _pet(cr, "Zorro", t, fox, _hop(t, 5.5, 18, 0.4), left=3.7 < t < 4.5 or t < 2.6 or t > 7.2, s=1.7,
         moving=2.6 < t < 6.4 or t > 6.9)
    if 0.3 < t < 2.4:                              # cuenta de espaldas: 1, 2, 3
        n = min(3, int((t - 0.3) / 0.7) + 1)
        st.tag(cr, str(n), fox, FLOOR - 126, fill="#ffffff", ink=INK, size=26)
    elif 3.0 < t < 5.3:
        st.tag(cr, "?", fox, FLOOR - 126, fill="#ffffff", ink=INK, size=26)
    elif 5.5 < t < 7.0:
        st.tag(cr, "!", fox, FLOOR - 126, fill=GOLD, ink=INK, size=26)


QUICK = {"ball": throw_ball, "yarn": throw_yarn, "tidy": tidy, "tag": tag, "hide": hide}
QUICK_STILL = {"ball": 2.4, "yarn": 2.4, "tidy": 2.1, "tag": 1.4, "hide": 5.8}
