"""Tutorial «Trucos para que se vea viva»: cada truco, sin él y con él."""
import math

from ...core import examples as ex
from ...i18n import N_
from . import stage as st
from .actors import posed
from .base import Tutorial, done, step

S = 1.3                   # tamaño de Brote en estas escenas
TAU = st.TAU


def _drawn(t, fps, n):
    """Qué dibujo toca y en qué momento del movimiento cae (0…1)."""
    i = int(t * fps) % n
    return i, i / n


@st.scene(6, 0.45)
def breathe(cr, t):
    def still(cr, x, y):
        posed(cr, "still", x, y, S, dict)

    def alive(cr, x, y):
        i, p = _drawn(t, 8, 16)
        w = math.sin(TAU * p)
        posed(cr, ("alive", i), x, y, S, lambda: dict(sy=1 + 0.04 * w, sx=1 - 0.025 * w, leaf=9 * math.sin(TAU * (p - 0.16)),
                                                   eyes="closed" if i == 13 else "open"))
        for k in (-1, 1):                             # arriba y abajo, un poquito
            st.arrow(cr, x + 96, 140, x + 96, 140 + k * 24, k=1 if k * w < 0 else 0.55, name="ACCENT2" if k * w < 0 else "MUTED")
    st.versus(cr, still, alive)


@st.scene(6, 0.4)
def rhythm(cr, t):
    def slow(cr, x, y):
        walker(cr, x, y, 3)

    def right(cr, x, y):
        walker(cr, x, y, 12)

    def walker(cr, x, y, fps):
        i, p = _drawn(t, fps, 8)
        posed(cr, ("walk", i), x, y, 1.08, lambda: ex.walk(p))
        for j in range(12):                           # un segundo, y los dibujos que caben en él
            st.dot(cr, x - 77 + j * 14, 58, 4.6, "ACCENT2" if j < fps and j <= int((t % 1) * 12) else "MUTED", 1 if j < fps else 0.3)
        st.text(cr, str(fps), x, 82, 18, "TEXT", True)
    st.versus(cr, slow, right)


def _hop(t, squash=True, windup=True, T=1.6):
    """Un salto: (altura 0…1, postura)."""
    u = (t % T) / T
    a, b = 0.30, 0.74                                 # despega y aterriza
    if u < a:
        k = math.sin(math.pi * min(1, max(0, (u - 0.06) / (a - 0.06)))) if windup else 0
        return 0, dict(sx=1 + 0.18 * k, sy=1 - 0.24 * k, arms=(18 + 24 * k,) * 2, leaf=16 * k)
    if u < b:
        q = (u - a) / (b - a)
        fast = abs(2 * q - 1) if squash else 0
        return 4 * q * (1 - q), dict(sx=1 - 0.10 * fast, sy=1 + 0.15 * fast, arms=(130, 130), mouth="open", eyes="happy", leaf=-14 * (1 - 2 * q))
    k = max(0, 1 - (u - b) / 0.16) if squash else 0
    return 0, dict(sx=1 + 0.24 * k, sy=1 - 0.28 * k, arms=(18 + 40 * k,) * 2, leaf=26 * k)


def _hopper(cr, t, x, y, tag, s=0.95, **kw):
    i = int(t * 20) % 32
    high, how = _hop(i / 20, **kw)
    st.shadow(cr, x, y, 34 * (1 - 0.45 * high))
    posed(cr, (tag, i), x, y - 66 * high, s, lambda: how)


@st.scene(6.4, 0.155)
def squash(cr, t):
    st.versus(cr, lambda cr, x, y: _hopper(cr, t, x, y, "stiff", squash=False, windup=False),
              lambda cr, x, y: _hopper(cr, t, x, y, "soft"))


@st.scene(6.4, 0.05)
def windup(cr, t):
    def with_(cr, x, y):
        _hopper(cr, t, x, y, "soft")
        u = (t % 1.6) / 1.6
        if 0.06 < u < 0.3:                            # el impulso: antes de subir, baja
            st.arrow(cr, x + 74, y - 74, x + 74, y - 30, k=min(1, (u - 0.06) / 0.1))
    st.versus(cr, lambda cr, x, y: _hopper(cr, t, x, y, "sudden", windup=False), with_)


@st.scene(6, 0.32)
def late(cr, t):
    i = int(t * 12) % 24
    p = i / 24

    def side(lag, tag, limp):
        def fn(cr, x, y):
            tilt = 13 * math.sin(TAU * p)
            leaf = limp * math.sin(TAU * (p - lag))
            posed(cr, (tag, i), x, y, S, lambda: dict(tilt=tilt, leaf=leaf, eyes="happy", arms=(40, 40)))
        return fn
    st.versus(cr, side(0, "rigid", 0), side(0.2, "late", -34))


@st.scene(6, 0.3)
def loop(cr, t):
    n, i = 8, int(t * 8) % 8

    def side(back):
        def value(q):                                 # 0…1 y vuelta, o 0…1 y salto
            return 0.5 - 0.5 * math.cos(TAU * q) if back else q

        def fn(cr, x, y):
            v = value(i / n)
            posed(cr, ("wave", back, i), x, y, 1.0, lambda: dict(arms=(18, 30 + 125 * v), tilt=-5 + 10 * v, eyes="happy"))
            x0, wide = x - 84, 168
            for a in range(2):                        # dos vueltas seguidas, para ver la unión
                st.color(cr, "TEXT2")
                cr.set_line_width(2)
                for k in range(17):
                    q = min(0.999, k / 16)
                    (cr.move_to if k == 0 else cr.line_to)(x0 + (a + q) * wide / 2, 86 - 30 * value(q))
                cr.stroke()
            if not back:
                for a in (0.5, 1):
                    st.line(cr, x0 + wide * a, 56, x0 + wide * a, 86, "RED", 2.4, dash=(3, 4))
            lap = (int(t * 8) // n) % 2
            st.dot(cr, x0 + (lap + i / n) * wide / 2, 86 - 30 * v, 5.5, "ACCENT2")
        return fn
    st.versus(cr, side(False), side(True))


@st.scene(6.4, 0.3)
def feet(cr, t):
    i = int(t * 10) % 8
    gone = int(t * 10) / 8 * 4 * ex.STRIDE * S        # lo que ha avanzado: igual en los dos

    def side(stride, tag, good):
        def fn(cr, x, y):
            for j in range(8):                        # el suelo que pasa
                gx = x - 150 + (j * 46 - gone) % 368
                if abs(gx - x) < 112:
                    st.line(cr, gx, y + 7, gx - 8, y + 16, "TEXT2", 2, 0.65)
            how = ex.walk(i / 8, stride=stride)
            for ahead, up, _turn in how["feet"]:
                if up < 0.5:
                    if good:
                        st.dot(cr, x + ahead * S, y + 5, 5, "GREEN")
                    else:                             # patina: deja un rastro
                        for q in range(3):
                            st.line(cr, x + ahead * S - 14 - q * 5, y - 2 - q * 5, x + ahead * S - 30 - q * 5, y - 2 - q * 5, "RED", 2.4)
            posed(cr, (tag, i), x, y, S, lambda: how)
        return fn
    st.versus(cr, side(7, "slip", False), side(ex.STRIDE, "grip", True))


TUTORIAL = Tutorial(
    "animate", N_("Trucos para que se vea viva"), N_("Tus dibujos dejarán de parecer tiesos."), 4, squash, (
        step(N_("Que respire"),
             N_("Aunque esté quieta, baja y sube el cuerpo 1 o 2 píxeles. Es el truco más fácil y el que más se nota. Un parpadeo de vez en cuando lo remata."),
             breathe),
        step(N_("Encuentra el ritmo"),
             N_("Con pocos dibujos por segundo va a saltos; con demasiados parece nerviosa. Entre 8 y 12 queda bien casi siempre."),
             rhythm, tip=N_("En el editor de píxeles, Alt+↑ hace que un dibujo dure más. Úsalo en el más importante.")),
        step(N_("Aplasta y estira"),
             N_("Al volar se estira y al caer se aplasta. Eso sí: si la haces más ancha, hazla también más baja, para que parezca la misma."),
             squash),
        step(N_("Que tome impulso"),
             N_("Antes de un movimiento grande, uno pequeño al revés: antes de saltar se agacha, antes de golpear echa el brazo atrás. Así se entiende lo que va a hacer."),
             windup),
        step(N_("Lo blando llega tarde"),
             N_("El pelo, las orejas y la cola siguen al cuerpo un dibujo después. Cuando el cuerpo ya paró, ellos todavía se mueven."),
             late),
        step(N_("Que no se note el corte"),
             N_("Después del último dibujo viene otra vez el primero. Haz que el último se le parezca, como si fuera el paso anterior."),
             loop, tip=N_("No repitas el primer dibujo al final: se quedaría parada un momento.")),
        step(N_("Pies que no patinan"),
             N_("La app la mueve casi la mitad del ancho del lienzo en cada paso. Por eso, cuando apoya el pie, las piernas tienen que estar bien abiertas."),
             feet, tip=N_("No dejes mucho espacio vacío a los lados del dibujo: también cuenta para el ancho.")),
        done(N_("¡Ya sabes los siete trucos!"),
             N_("Prueba uno en tu mascota y mira la diferencia. No hace falta usarlos todos a la vez."), "Brote"),
    ))
