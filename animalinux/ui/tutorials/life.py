"""Tutorial «Dibuja una mascota con vida»: los movimientos, cómo dibujarlos y guardarlos."""
import math

import cairo

from ...core import examples as ex
from ...core.examples import LIFE
from ...i18n import N_, tr
from ..pet_bits import POSES
from . import extras
from . import stage as st
from .actors import _cut, brote, doing, posed
from .base import Tutorial, done, draw_it, go_to, step

FLOOR = st.H - 26


def _strip(cr, pose, y, cur, seen=None, size=46, labels=None, mark=()):
    """Los dibujos de un movimiento de Brote, en fila."""
    n = LIFE[pose]
    st.strip(cr, 280, y, n, cur, lambda c, i, cx, low: doing(c, pose, i / n, cx, low, size / 150, n), size, 6, seen, labels, mark)


@st.scene(9, 0.5)
def what(cr, t):
    k, u = int(t // 3), t % 3
    poses = (("idle", 6), ("walk", 10), ("jump", 7))
    for i, (p, _) in enumerate(poses):
        st.tag(cr, tr(POSES[p][1]), 280 + (i - 1) * 142, 30, "ACCENT" if i == k else "CARD2", "ON_ACCENT" if i == k else "TEXT2", 14, width=112)
    pose, fps = poses[k]
    cur = int(u * fps) % LIFE[pose]
    st.shadow(cr, 280, 204, 40)
    doing(cr, pose, cur / LIFE[pose], 280, 202, 1.12, LIFE[pose])
    _strip(cr, pose, 228, cur, size=50)


# ── en píxeles o a mano alzada ────────────────────────────────────────────────
_PIXELS, _DRAFT = [], [None, 0]


def _pixels():
    """Los puntos del gato en el orden en que se pintan: el contorno y luego color por color."""
    if not _PIXELS:
        data = bytes(_cut("mascotas.png", 0, 0, 64, 64).get_data())
        by = {}
        for i in range(64 * 64):
            b, g, r, a = data[i * 4:i * 4 + 4]
            if a > 40:
                by.setdefault((r, g, b), []).append((i % 64, i // 64))
        line = min(by, key=lambda c: sum(c) - len(by[c]) * 0.2)
        by[line].sort(key=lambda p: math.atan2(p[1] - 42, p[0] - 32))
        for c in sorted(by, key=lambda c: (c != line, -len(by[c]))):
            _PIXELS.extend((x, y, c) for x, y in by[c])
    return _PIXELS


def _draft(n):
    """El gato a medio pintar, con sus primeros `n` puntos."""
    if _DRAFT[0] is None or n < _DRAFT[1]:
        _DRAFT[:] = [cairo.ImageSurface(cairo.FORMAT_ARGB32, 64, 64), 0]
    c = cairo.Context(_DRAFT[0])
    for x, y, col in _pixels()[_DRAFT[1]:n]:
        c.set_source_rgb(*(v / 255 for v in col))
        c.rectangle(x, y, 1, 1)
        c.fill()
    _DRAFT[1] = n
    return _DRAFT[0]


@st.scene(8, 0.55)
def tools(cr, t):
    k = st.go(t, 0.5, 5.6, lambda x: x)
    for x, name in ((30, N_("En píxeles")), (292, N_("A mano alzada"))):
        st.tag(cr, tr(name), x + 119, 28, "CARD2", "TEXT", 14, width=190)
        st.paper(cr, x, 50, 238, 216)
    todo, q = _pixels(), 3.6
    n = int(len(todo) * k)
    cr.save()
    cr.translate(34, 28)
    cr.scale(q, q)
    cr.set_source_surface(_draft(n), 0, 0)
    cr.get_source().set_filter(cairo.FILTER_NEAREST)
    cr.paint()
    cr.restore()
    if 0 < n < len(todo):
        px, py = 34 + todo[n][0] * q, 28 + todo[n][1] * q
        st.color(cr, "ACCENT")
        cr.set_line_width(2)
        cr.rectangle(px - 1.5, py - 1.5, q + 3, q + 3)
        cr.stroke()
        st.pencil(cr, px + 2, py + 2)
    tip = st.scribble(cr, "tools", 321, 58, 180, 200, lambda c: brote(c, 90, 190, 1.45), k, 11)
    if 0 < k < 1:
        st.pencil(cr, *tip, name="G2")


# ── el editor ─────────────────────────────────────────────────────────────────
CX, LOW = 280, 214


@st.scene(7.5, 0.6)
def draw_default(cr, t):
    k = st.go(t, 0.5, 3.6, lambda x: x)
    st.editor(cr, "default", glow=1 if t < 0.5 else 0, down=st.go(t, 4.7, 5.0), ok=t > 5.05)
    tip = st.scribble(cr, "first", CX - 60, LOW - 130, 120, 134, lambda c: brote(c, 60, 130, 1.0), k)
    st.strip(cr, 280, 230, 1, 0, lambda c, i, cx, low: k > 0.5 and doing(c, "default", 0, cx, low, 0.31, 1))
    if k < 1:
        st.pencil(cr, *tip)
    st.cursor(cr, *st.path(t, (3.6, (360, 250)), (4.6, (438, 58)), (5.8, (438, 58)), (6.8, (470, 150))),
              press=st.press(t, 4.7)) if t > 3.6 else None
    if t > 5.05:
        for i in range(7):
            a, u = i * st.TAU / 7, st.go(t, 5.05, 6.1)
            st.star(cr, CX + 125 * u * math.cos(a), 148 + 70 * u * math.sin(a), 7 * (1 - u))


def _breath(p):
    """La respiración, exagerada para que se note en una escena."""
    w = math.sin(st.TAU * p)
    return dict(sy=1 - 0.075 * (0.5 - 0.5 * math.cos(st.TAU * p)), sx=1 + 0.035 * (0.5 - 0.5 * math.cos(st.TAU * p)), leaf=10 * w)


def _breathing(cr, i, x, y, s, alpha=1.0):
    posed(cr, ("breath", i % 6), x, y, s, lambda: _breath((i % 6) / 6), alpha)


@st.scene(9.5, 0.4)
def add_frames(cr, t):
    st.editor(cr, "idle")
    first, every = 0.9, 0.95
    n = min(6, 1 + max(0, int((t - first) / every) + 1)) if t >= first else 1
    playing = t > 6.6
    cur = int((t - 6.6) * 8) % 6 if playing else n - 1
    if not playing and n > 1:
        _breathing(cr, cur - 1, CX, LOW, 1.0, 0.33)          # papel cebolla: el dibujo de antes
    _breathing(cr, cur, CX, LOW, 1.0)
    st.strip(cr, 280, 230, 6, cur, lambda c, i, cx, low: _breathing(c, i, cx, low, 0.31), seen=n)
    if playing:
        down = st.go(t, 6.5, 6.6) - st.go(t, 6.75, 6.95)
        st.keycap(cr, "Enter", 460, 150, 76, 34, max(0, down), max(0, down), 15)
        st.play(cr, 460, 112)
    else:
        u = (t - first) % every if t >= first and n < 6 or 0 <= t - first - 4 * every < every else 9
        down = max(0, 1 - abs(u - 0.06) / 0.16) if u < every else 0
        st.keycap(cr, "Alt", 436, 150, 46, 34, down, down, 15)
        st.text(cr, "+", 468, 150, 16, "TEXT2", True)
        st.keycap(cr, "N", 498, 150, 34, 34, down, down, 15)
        if n > 1 and u < 0.7:
            st.pencil(cr, CX - 26 + 50 * u / 0.7, LOW - 92 + 6 * math.sin(u * 30))


@st.scene(9, 0.3)
def save_next(cr, t):
    order = ("idle", "walk", "greet")
    k = 0 if t < 2.4 else 1 if t < 5.4 else 2
    since = t - (0, 2.4, 5.4)[k]
    pose = order[k]
    typed = pose[:max(0, int((since - 0.05) * 14))] if k else pose
    at = (1.3, 4.3)
    clicked = next((c for c in at if c <= t < c + 1.1), None)
    st.editor(cr, typed, caret=k > 0 and since < 1, glow=1 if k and since < 1.2 else 0,
              down=st.go(t, clicked, clicked + 0.3) if clicked else 0, ok=clicked is not None and t > clicked + 0.3)
    n = LIFE[pose]
    cur = int(t * (6, 10, 8)[k]) % n
    if since > 0.4 or not k:
        doing(cr, pose, cur / n, CX, LOW, 1.0, n)
    ready = ["default"] + list(order[:k]) + ([pose] if k < 2 and t > at[k] + 0.3 else [])
    for i, p in enumerate(("default", *order, "jump")):
        x, ok = 82 + i * 99, p in ready
        st.tag(cr, p, x, 262, "CARD2", "TEXT" if ok or p == pose else "TEXT2", 12.5, mono=True, width=66)
        st.tick(cr, x + 40, 250, 8, k=1 if ok else 0)
    st.cursor(cr, *st.path(t, (0.2, (470, 190)), (1.1, (440, 58)), (1.8, (440, 58)), (2.8, (470, 130)), (4.1, (440, 58)),
                           (4.8, (440, 58)), (6, (470, 190))), press=st.press(t, *at))


# ── caminar y saltar ──────────────────────────────────────────────────────────
STEPS = (N_("Apoya"), N_("Baja"), N_("Pasa"), N_("Sube"))


@st.scene(8, 0.12, fade=0.2)
def walk(cr, t):
    slow = t < 4.8
    i = int(t / 0.6) % 8 if slow else int((t - 4.8) * 10) % 8
    s, x, y = 1.15, 280, 178
    st.ground(cr, 90, 470, y + 1)
    gap = 2 * ex.STRIDE * s
    for j in range(9):                                # el suelo pasa por debajo, al ritmo del pie
        gx = 90 + (j - i / 4 % 1) * gap
        if 92 < gx < 468:
            st.line(cr, gx, y + 7, gx - 7, y + 14, "TEXT2", 2, 0.6)
    st.shadow(cr, x, y + 1, 38)
    for ahead, up, _turn in ex.walk(i / 8)["feet"]:   # el pie que está apoyado
        if up < 0.5:
            cr.save()
            cr.translate(x + (ahead + 4) * s, y + 1)
            cr.scale(1, 0.24)
            st.dot(cr, 0, 0, 24, "GREEN", 0.75)
            cr.restore()
    doing(cr, "walk", i / 8, x, y, s, 8)
    names = [tr(STEPS[j % 4]) for j in range(8)]
    _strip(cr, "walk", 206, i, size=50, labels=names)
    if slow:
        st.tag(cr, names[i], 280, 24, size=15)
    else:
        st.play(cr, 280, 24)


@st.scene(5.6, 0.42)
def jump(cr, t):
    y = 186
    st.ground(cr, 40, 520, y)
    st.window(cr, 344, 104, 150, 82)
    st.color(cr, "TEXT2", 0.25)
    for i, w in enumerate((104, 122, 80)):
        st.rrect(cr, 358, 140 + i * 13, w, 6, 3)
        cr.fill()
    ts = (1.0, 1.35, 1.6, 2.2, 2.55, 2.95)            # cuándo empieza cada dibujo
    cur = max((i for i, a in enumerate(ts) if t >= a), default=5)
    u = max(0, min(1, (t - 1.5) / 1.05))
    x, low = 150 + 269 * u, y - 82 * u - 156 * u * (1 - u)
    if 0 < u < 1:
        for i in range(1, 12):
            q = i / 12
            if q < u:
                st.dot(cr, 150 + 269 * q, y - 82 * q - 156 * q * (1 - q) - 40, 2.4, "TEXT", 0.45)
    st.shadow(cr, x, y if u < 0.72 else 105, 30)
    if t < 1 or t > 3.4:
        doing(cr, "idle", (t * 0.9) % 1, x, low, 0.72, 6)
    else:
        doing(cr, "jump", cur / 6, x, low, 0.72, 6)
    _strip(cr, "jump", 222, cur if 1 <= t <= 3.4 else -1, size=54)


@st.scene(9.5, 0.62)
def alive(cr, t):
    st.desktop(cr)
    on = st.go(t, 1.3, 1.55)
    st.window(cr, 26, 24, 200, 206, tr("Mis mascotas"))
    st.panel(cr, 42, 58, 168, 158, 14, "CARD2", glow=on, shadow=False)
    doing(cr, "idle", t * 0.9, 126, 172, 0.72, 6)
    st.switch(cr, 70, 196, on)
    st.text(cr, tr("Encendida") if on > 0.5 else tr("Apagada"), 96, 196, 12.5, "GREEN" if on > 0.5 else "TEXT2", True, align=0, width=112)
    if t > 1.55:
        u = min(1, (t - 1.55) / 0.6)
        y = -40 + (FLOOR + 40) * u * u if u < 1 else FLOOR
        x = st.path(t, (2.7, 320), (4.4, 490), (4.6, 490), (6.1, 350))
        left = 4.5 < t
        pose, p = ("fall", t * 2) if u < 1 else ("walk", t * 1.3) if 2.7 < t < 4.4 or 4.6 < t < 6.1 else ("greet", t * 1.2) if t > 6.7 else ("idle", t * 0.9)
        st.shadow(cr, x, FLOOR, 30 * u)
        cr.save()
        cr.translate(x, y)
        if left and pose == "walk":
            cr.scale(-1, 1)
        doing(cr, pose, p, 0, 0, 0.92, LIFE[pose])
        cr.restore()
        if t > 6.8:
            for i in range(3):
                q = ((t - 6.8) * 0.55 + i / 3) % 1
                st.heart(cr, x + (i - 1) * 32, 158 - 38 * q, 7, 1 - q)
    st.cursor(cr, *st.path(t, (0.2, (200, 262)), (1.15, (72, 198)), (2.0, (72, 198)), (3.4, (250, 250)), (5.6, (250, 250)), (6.7, (366, 206))),
              press=st.press(t, 1.25))


@st.scene(6, 0.2, fade=0)
def all_poses(cr, t):
    for i, (pose, (_, name, _)) in enumerate(POSES.items()):
        x, y = 60 + (i % 5) * 110, 80 + (i // 5) * 96
        n = LIFE[pose]
        st.shadow(cr, x, y, 17)
        doing(cr, pose, (t / (0.8 if pose == "walk" else 1.2 if pose == "jump" else 1.5)) % 1, x, y, 0.5, n)
        st.text(cr, tr(name), x, y + 13, 11, "TEXT", True, width=106)


TUTORIAL = Tutorial(
    "life", N_("Dibuja una mascota con vida"), N_("Dibujarás una mascota que respira, camina y salta."), 6, walk, (
        step(N_("Son varias tiras de dibujos"),
             N_("Cada cosa que hace tu mascota es un movimiento: estar quieta, caminar, saltar… Y cada movimiento son unos pocos dibujos que pasan deprisa."),
             what, tip=N_("En los editores, un movimiento se llama «{pose}»."), pose="Pose"),
        step(N_("Elige cómo dibujar"),
             N_("En píxeles pintas cuadrito a cuadrito: es lo más fácil para empezar. A mano alzada dibujas con trazos, mejor si tienes una tableta."),
             tools, tip=N_("El editor se abre en otra ventana. Déjala al lado de esta y sigue los pasos."), do=draw_it(True)),
        step(N_("Dibújala quieta"),
             N_("Empieza con un solo dibujo: tu mascota parada. Ponle un nombre y pulsa «{guardar}». En «{pose}» ya dice «default», que es como se llama este movimiento."),
             draw_default, tip=N_("Dibújala mirando a la derecha. Para ir a la izquierda, la app le da la vuelta."),
             guardar="Guardar pose", pose="Pose"),
        step(N_("Hazla respirar"),
             N_("Añade un dibujo: sale una copia del anterior. Bájale un poquito el cuerpo y repite hasta tener 6. Con el papel cebolla ves el dibujo de antes por debajo."),
             add_frames, tip=N_("Dibujo nuevo: Alt+N en píxeles, F7 a mano alzada. Para verlo moverse, Enter.")),
        step(N_("Guarda y sigue con el siguiente"),
             N_("Cada vez que guardas, el editor escribe el nombre del movimiento que toca. No hay que aprendérselos: la flecha ▾ que está junto a «{pose}» los enseña todos."),
             save_next, pose="Pose"),
        step(N_("Caminar: 8 dibujos"),
             N_("Un paso son cuatro: apoya el pie, baja el cuerpo, pasa la otra pierna y sube. Luego, los mismos cuatro con la otra pierna. Dibújala siempre en el mismo sitio: la app la lleva de paseo."),
             walk, tip=N_("¿Son muchos? Con 4 dibujos ya camina: los dos apoyos y los dos pasos.")),
        step(N_("Saltar: 6 dibujos"),
             N_("Se agacha, se estira, vuela, cae, se aplasta y se endereza. Dibújala siempre con los pies abajo: la app la levanta sola."),
             jump),
        step(N_("Enciéndela"),
             N_("Tu mascota ya está en «{mis}». Enciéndela y mírala pasear. Si quieres corregir algo, pulsa «{ajustar}» y luego «{cambiar}»."),
             alive, do=((N_("Ir a Mis mascotas"), "paw", go_to("pets")),),
             mis="Mis mascotas", ajustar="Ajustar", cambiar="Cambiar sus dibujos"),
        step(N_("Todo lo que puede hacer"),
             N_("Son 15 movimientos y solo «default» es obligatorio. Dibuja los demás cuando quieras: si falta uno, la app usa el más parecido."),
             all_poses, more=(N_("Los 15 movimientos y sus carpetas"), extras.poses)),
        done(N_("¡Tu mascota está viva!"),
             N_("Sabes dibujar sus movimientos, guardarlos y soltarla en tu pantalla. Ahora, unos trucos para que se mueva de maravilla."), "Brote"),
    ))
