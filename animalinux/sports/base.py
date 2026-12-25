"""
Piezas comunes de los deportes: el balón, las mascotas jugadoras, el reloj
del partido, el marcador, los avisos grandes y los anillos «estilo osu».

Unidades: píxeles del monitor y «ticks» de TICK_MS. Toda la física se escala
con la altura de la pantalla (S = alto/1080) para que se juegue igual en una
pantalla chica y en una grande.
"""
import math
import random
import time  # noqa: F401  (las pruebas le cambian la hora por aquí)
from pathlib import Path

import cairo
from gi.repository import GLib

from ..i18n import tr, N_
from ..overlay.clock import Clock
from .help import END_S, THEY, YOU, Help, gs, words

TICK_MS = 33
ASSETS = Path(__file__).resolve().parent.parent / "ui" / "assets" / "toys"

DIFFICULTY = {
    # velocidad, fuerza, acierto (prob. de que la IA haga la jugada buena)
    "easy":   {"speed": 0.72, "power": 0.8, "skill": 0.3},
    "medium": {"speed": 0.9,  "power": 0.95, "skill": 0.6},
    "hard":   {"speed": 1.12, "power": 1.1, "skill": 0.9},
}


def ballistic(x0, y0, x1, y1, apex_y, g):
    """Velocidad inicial (vx, vy) para ir de (x0,y0) a (x1,y1) pasando por
    una altura máxima apex_y (y crece hacia abajo) con gravedad g."""
    apex_y = min(apex_y, y0 - 1, y1 - 1)
    up = max(1.0, y0 - apex_y)
    vy = -math.sqrt(2 * g * up)
    t_up = -vy / g
    down = max(1.0, y1 - apex_y)
    t_down = math.sqrt(2 * down / g)
    t = t_up + t_down
    return (x1 - x0) / t, vy, t


def rebound(vx, vy, w, nx, ny, e, mu, a=0.6):
    """Bote de una pelota contra una superficie quieta, contando su giro.

    (nx, ny) apunta de la superficie hacia la pelota. De lo que llega contra
    ella vuelve una fracción `e`; a lo largo, el roce (como mucho `mu` veces
    el golpe) frena el resbalón y lo convierte en giro: por eso tras botar la
    pelota va algo más lenta y girando. `w` es lo rápido que gira medido en su
    piel (px/tick, positivo como las agujas del reloj) y `a` lo hueca que es
    (2/3 una de ping-pong). Un bote NUNCA da velocidad."""
    vn = -(vx * nx + vy * ny)
    if vn <= 0:
        return vx, vy, w
    tx, ty = -ny, nx
    vt = vx * tx + vy * ty
    grip = mu * (1 + e) * vn
    j = max(-grip, min(grip, (vt - w) * a / (1 + a)))
    out, slide = vn * e, vt - j
    if out * out + slide * slide > vn * vn + vt * vt:      # con mucho efecto: como mucho, la que traía
        slide = math.copysign(math.sqrt(vn * vn + vt * vt - out * out), slide)
    return nx * out + tx * slide, ny * out + ty * slide, w + j / a


class Ball:
    def __init__(self, kind, r):
        self.kind = kind
        self.r = r
        self.x = self.y = 0.0
        self.vx = self.vy = 0.0
        self.spin = 0.0                 # ángulo dibujado (grados)
        self.w = 0.0                    # giro (ver rebound)
        self.held = False
        try:
            self.img = cairo.ImageSurface.create_from_png(str(ASSETS / kind / "frame_0000.png"))
        except Exception:  # noqa: BLE001
            self.img = None

    def turn(self):
        self.spin = (self.spin + math.degrees(self.w / max(1.0, self.r))) % 360

    def draw(self, cr):
        if self.img is None:
            cr.set_source_rgb(1, 1, 1)
            cr.arc(self.x, self.y, self.r, 0, 2 * math.pi)
            cr.fill()
            return
        iw = self.img.get_width()
        img, filt = self.img, cairo.FILTER_NEAREST          # pixel art nítido
        if iw > 64:
            # los dibujados en alta resolución: se reducen UNA vez (suave) al
            # tamaño en pantalla; reducirlos en cada cuadro cuesta caro
            img, iw = self._scaled(), self._scaled().get_width()
            filt = cairo.FILTER_BILINEAR
        k = 2 * self.r / iw
        cr.save()
        cr.translate(self.x, self.y)
        cr.rotate(math.radians(self.spin))
        cr.scale(k, k)
        cr.translate(-iw / 2, -iw / 2)
        cr.set_source_surface(img, 0, 0)
        cr.get_source().set_filter(filt)
        cr.paint()
        cr.restore()

    def _scaled(self):
        n = max(4, int(math.ceil(2 * self.r)) + 2)
        if getattr(self, "_sc", None) is None or self._sc.get_width() != n:
            iw = self.img.get_width()
            sc = cairo.ImageSurface(cairo.FORMAT_ARGB32, n, n)
            c = cairo.Context(sc)
            c.scale(n / iw, n / iw)
            c.set_source_surface(self.img, 0, 0)
            c.get_source().set_filter(cairo.FILTER_BEST)
            c.paint()
            self._sc = sc
        return self._sc


class Player:
    """Una mascota en el partido. x, y = esquina superior izquierda (como las
    ventanas de mascota); la física del salto la lleva el partido."""

    def __init__(self, win, team, role, floor):
        self.win = win
        self.team = team          # "pets" | "you"
        self.role = role          # "keeper" | "field" | "helper"…
        self.w = win._cat_w
        self.h = win._cat_h
        self.floor_top = floor - self.h
        self.x = float(win._x)
        self.y = float(self.floor_top)
        self.vy = 0.0
        self.k = max(0.6, min(1.8, self.h / 150.0))
        self.cool = 0             # ticks hasta poder volver a tocar
        self.mood_ttl = 0
        self.speed_now = 0.0
        self.dive_ttl = 0         # plancha: ticks lanzada + levantándose
        self.dive_vx = 0.0
        self.dive_bounds = (0, 1e9)

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def on_ground(self):
        return self.y >= self.floor_top - 0.5

    @property
    def diving(self):
        return self.dive_ttl > 0

    def dive(self, tx, ticks, bounds):
        """Plancha: se lanza estirada hacia tx para salvar un balón que no
        alcanza corriendo. Después tarda un poco en levantarse."""
        if not self.on_ground or self.diving:
            return False
        self.dive_bounds = bounds
        vx = (tx - self.cx) / max(4.0, ticks)
        cap = self.w * 0.45
        self.dive_vx = max(-cap, min(cap, vx))
        self.vy = -5.0 * self.k
        self.y -= 1
        self.dive_ttl = int(max(4.0, ticks)) + 18
        self.win._facing_left = self.dive_vx < 0
        return True

    def run_to(self, tx, speed, bounds):
        if self.diving:
            return False                  # en plena plancha no corre
        lo, hi = bounds
        tx = max(lo, min(hi - self.w, tx - self.w / 2))
        d = tx - self.x
        step = max(-speed, min(speed, d))
        self.x += step
        self.speed_now = abs(step)
        if abs(step) > 0.3:
            self.win._facing_left = step < 0
        return abs(d) <= speed

    def jump(self, vy):
        if self.on_ground and not self.diving:
            self.vy = vy

    def face(self, x):
        self.win._facing_left = x < self.cx

    hang = False      # suspendida en el aire (preparando un remate)

    def physics(self, g):
        if self.hang:
            return
        if self.diving:
            lo, hi = self.dive_bounds
            self.x = max(lo, min(hi - self.w, self.x + self.dive_vx))
            if self.on_ground:
                self.dive_vx *= 0.7           # se desliza por el piso
            self.dive_ttl -= 1
        if not self.on_ground or self.vy < 0:
            self.vy += g
            self.y += self.vy
            if self.y >= self.floor_top:
                self.y = self.floor_top
                self.vy = 0.0
                self.win._squash(1.15, 0.86)
        if self.cool > 0:
            self.cool -= 1
        if self.mood_ttl > 0:
            self.mood_ttl -= 1

    def touches(self, ball, pad=0.0):
        """¿El balón toca el cuerpo (caja algo encogida + radio)?"""
        x0, x1 = self.x + self.w * 0.12, self.x + self.w * 0.88
        y0, y1 = self.y + self.h * 0.05, self.y + self.h
        nx = min(max(ball.x, x0), x1)
        ny = min(max(ball.y, y0), y1)
        return (ball.x - nx) ** 2 + (ball.y - ny) ** 2 <= (ball.r + pad) ** 2

    def apply(self):
        """Pasa posición y pose a la ventana de la mascota."""
        w = self.win
        if self.diving:
            # estirada en el aire / tumbada en el piso
            w._set_pose(w._pose_or("fall", "jump"))
            w._lean_to(-70 if w._facing_left else 70)
        elif self.mood_ttl > 0:
            pass
        elif not self.on_ground:
            w._set_pose(w._pose_or("jump"))
        elif self.speed_now > 0.5:
            w._set_pose(w._pose_or("walk"))
        else:
            w._set_pose(w._pose_or("idle"))
        w._apply_juice()
        w._set_position(self.x, self.y)

    def celebrate(self, ticks=45):
        self.mood_ttl = ticks
        self.win._set_pose(self.win._pose_or("greet", "jump"))
        self.jump(-11 * self.k)

    def sulk(self, ticks=45):
        self.mood_ttl = ticks
        self.win._set_pose(self.win._pose_or("angry", "worried", "idle"))


class Ring:
    """Anillo que se cierra sobre el balón: hay que hacer clic justo cuando
    toca el borde del balón. precisión 1.0 = perfecto."""
    WINDOW = 0.28        # s de tolerancia a cada lado

    def __init__(self, t_hit, lead, kind="hit"):
        self.t_hit = t_hit
        self.lead = lead
        self.kind = kind          # "hit" | "block" | "serve"
        self.done = False

    def progress(self, now):
        return max(0.0, (self.t_hit - now) / self.lead)

    def grade(self, now):
        return max(0.0, 1.0 - abs(now - self.t_hit) / self.WINDOW)

    def expired(self, now):
        return now > self.t_hit + self.WINDOW


class Match(Help):
    """Base de los deportes (lo que explica cómo se juega está en `Help`)."""
    SPORT = ""
    BALL = "soccer"
    FOOT = 14            # radio de tu «pie» (el cursor), en px a 1080p
    # ¿se puede tocar el balón cuando está por encima del límite de altura de
    # tu cursor? (en básquet y fútbol no: el cursor no llega y lo «bajaría»)
    REACH_ABOVE_LIMIT = False

    def __init__(self, app, opts, pets, helper_win):
        self.app = app
        self.opts = opts
        self.diff = DIFFICULTY.get(opts.get("difficulty", "medium"), DIFFICULTY["medium"])
        self.mode = opts.get("mode", "points")       # "points" | "time"
        self.target = int(opts.get("points", 10))
        self.minutes = float(opts.get("minutes", 5))
        w0 = pets[0]
        self.W, self.H = w0._screen_w, w0._screen_h
        self.mon = (w0._mon_x, w0._mon_y)
        self.F = self.H - w0._floor_offset_y            # línea del suelo
        self.S = self.H / 1080.0
        self.score = {"you": 0, "pets": 0}
        self.rivals = [Player(w, "pets", "field", self.F) for w in pets]
        self.helper = Player(helper_win, "you", "helper", self.F) if helper_win else None
        self.players = self.rivals + ([self.helper] if self.helper else [])
        self.max_h = max(p.h for p in self.players)
        # para la red y el aro: la altura media (con la más alta, las
        # pequeñas tendrían que saltar media pantalla)
        self.avg_h = sum(p.h for p in self.players) / len(self.players)
        self.ball = Ball(self.BALL, max(14, round(22 * self.S)))
        self.mouse = None              # (x, y)
        self.mouse_prev = None
        self.mvx = self.mvy = 0.0      # velocidad del mouse (px/tick)
        self.pressed = False
        self.msgs = []                 # (texto, hasta, color, x, y, tamaño)
        self.t0 = self.clock()
        self.over = False
        self.stopped = False
        self.result = None
        self.pause_until = 0.0
        self.tick_id = None
        self.pitch = None
        self.on_end = None

    # ── ciclo de vida ─────────────────────────────────────────────────────
    def start(self, monitor):
        from .pitch import PitchWindow
        # las mascotas que no juegan esperan escondidas hasta el final
        playing = {id(p.win) for p in self.players}
        self.benched = [w for w in self.app.manager.mascots.values()
                        if id(w) not in playing and w.get_visible()]
        for w in self.benched:
            w.set_paused(True)
            w.set_visible(False)
        for p in self.players:
            w = p.win
            w._stop_behavior_clock()
            w._state = "sport"
            w._hidden_layer and w._set_behind_windows(False)
            w._squash(1.0, 1.0)
        self.setup()
        self.pitch = PitchWindow(self.app, monitor,
                                 (self.mon[0], self.mon[1], self.W, self.H), {
                                     "draw": self.draw, "motion": self._motion,
                                     "press": self._press, "release": self._release,
                                     "key": self._key, "scroll": self.on_scroll})
        self.pitch.present()
        for p in self.players:               # en su sitio mientras se lee la tarjeta
            p.apply()
        self._intro()
        self.tick_id = Clock.get().every(TICK_MS, self._tick)

    def _confine(self, on=True):
        """Donde el sistema lo permite (Windows), el cursor queda ENCERRADO en
        tu zona de la cancha; si no, _motion lo devuelve con warp_cursor."""
        from ..backends import current as backend
        fn = getattr(backend, "confine_cursor", None)
        if fn is None:
            return
        try:
            if not on:
                fn(None)
                return
            lim = self.cursor_limit()
            x1 = lim - 2 if lim is not None else self.W
            fn((self.mon[0], self.mon[1] + self.limit_y + 2,
                self.mon[0] + x1, self.mon[1] + self.H))
        except Exception:  # noqa: BLE001
            pass

    def stop(self):
        """Cierra la cancha (una sola vez)."""
        if self.stopped:
            return
        self.stopped, self.card = True, None
        if self.tick_id:
            Clock.get().cancel(self.tick_id)
            self.tick_id = None
        self._confine(False)
        if self.pitch is not None:
            self.pitch.destroy()
            self.pitch = None
        for p in self.players:
            w = p.win
            w._state = "rest"
            w._rest_ttl = 10
            w._y = w._floor_y
            w._set_position(p.x, w._floor_y)
            if w.mode == "life" and not w._paused:
                w._start_behavior_clock()
        for w in getattr(self, "benched", []):
            w.set_visible(True)
            w.set_paused(False)
        self.benched = []
        if self.on_end:
            self.on_end(self)

    # ── entrada ───────────────────────────────────────────────────────────
    # zona donde puede andar tu cursor (None = toda la pantalla)
    CURSOR_MAX_X = None

    def _motion(self, x, y):
        if self.card:                       # leyendo una tarjeta, el cursor va suelto
            self.mouse = (x, y)
            return self._card_hover(x, y)
        lim = self.cursor_limit()
        top = self.limit_y                  # tu cursor juega en la mitad de abajo
        out = side = False
        if lim is not None and x > lim:
            x, out, side = lim - 4, True, True      # no pasa al campo rival
        if y < top:
            y, out = top + 4, True          # ni sube de la mitad de la pantalla
        if out and not getattr(self, "_warping", False):
            self._warping = True
            from ..backends import current as backend
            try:
                backend.warp_cursor(self.mon[0] + x, self.mon[1] + y)
            except Exception:  # noqa: BLE001
                pass
            GLib.timeout_add(30, self._unwarp)
            self._bump(x, y, side)
        self.mouse = (x, y)

    @property
    def limit_y(self):
        """Límite de altura de tu cursor (no sube de aquí)."""
        return self.H * 0.5

    def ball_reachable(self, b):
        """Por encima del límite de altura no se interactúa con el balón."""
        return self.REACH_ABOVE_LIMIT or b.y >= self.limit_y

    def _unwarp(self):
        self._warping = False
        return False

    def cursor_limit(self):
        return None

    def _press(self, x, y, button):
        self.mouse = (x, y)
        if self.card:
            return self._card_press(x, y)
        hit = self._button_at(x, y)
        if hit:
            return hit.fn()
        self.pressed = True
        self.on_press(x, y)

    def _release(self, x, y, button):
        self.mouse = (x, y)
        self.pressed = False
        self.on_release(x, y)

    def _key(self, name):
        if self.card:
            return self._card_key(name)
        if name == "Escape":
            self._leave()
            return True
        if name in ("question", "F1"):
            self._show_rules()
            return True
        return False

    def _top(self):
        """Alto tapado arriba por la barra del escritorio (GNOME baja la
        ventana de la cancha bajo su barra superior; ver PitchWindow.dy)."""
        return self.pitch.dy if self.pitch is not None else 0

    # ── tick ──────────────────────────────────────────────────────────────
    def _tick(self):
        if self.card:
            return self._card_tick()
        if self.over:
            return False
        now = self.clock()
        if self.mouse is not None:
            if self.mouse_prev is not None:
                self.mvx = self.mouse[0] - self.mouse_prev[0]
                self.mvy = self.mouse[1] - self.mouse_prev[1]
            self.mouse_prev = self.mouse
        try:
            if now >= self.pause_until:
                self.update(now)
            else:
                self.loose(self.ball)
            for p in self.players:
                p.physics(1.3 * self.S)
                p.apply()
        except Exception:  # noqa: BLE001
            import traceback
            traceback.print_exc()
        self.msgs = [m for m in self.msgs if m[1] > now]
        self._think(now)
        self._ticks = getattr(self, "_ticks", 0) + 1
        if self._ticks % 30 == 0:
            self._confine()          # Windows suelta el cursor si cambia la ventana activa
        if self.mode == "time" and self.remaining() <= 0:
            self.finish()
        if self.pitch is not None:
            self.pitch.redraw()
        return True

    def _diff_name(self):
        for k, v in (("easy", 0.3), ("medium", 0.6), ("hard", 0.9)):
            if abs(self.diff["skill"] - v) < 1e-6:
                return k
        return "medium"

    def remaining(self):
        return self.minutes * 60 - (self.clock() - self.t0)

    def point(self, who, label, pause=1.6):
        before = self._lead()
        won = self.award(who)
        self._react(who, before, self._lead())
        self.say(label, pause, (1, .85, .3) if who == "you" else (1, .45, .5))
        whose = self.point_line(who)
        if whose:                            # el cartel dice por qué; esta línea, para quién
            self.say(whose, pause, YOU if who == "you" else THEY, size=0.62)
        for p in self.rivals:
            (p.celebrate if who == "pets" else p.sulk)()
        if self.helper:
            (self.helper.celebrate if who == "you" else self.helper.sulk)()
        self.pause_until = self.clock() + pause
        if won:
            GLib.timeout_add(int(pause * 1000), lambda: (self.finish(), False)[1])

    def points_for(self, who):
        return 1

    def point_line(self, who):
        return tr("Punto para ti") if who == "you" else tr("Punto para las rivales")

    # ── lo que dicen las mascotas cuando hay punto ────────────────────────
    CHEER = (N_("¡Así se hace!"), N_("¡Genial!"), N_("¡Toma!"), N_("¡Bien hecho, equipo!"),
             N_("¡Qué jugada!"), N_("¡Eso es!"), N_("¡De lujo!"), N_("¡Chócala!"),
             N_("¡Ni lo viste venir!"), N_("¡Otra más!"), N_("¡Pan comido!"),
             N_("¡Somos un equipazo!"))
    ROUT = (N_("¡Paliza!"), N_("¡Esto ya es nuestro!"), N_("¡Se nota quién manda!"),
            N_("¡Ríndete ya!"), N_("¡Qué fácil!"), N_("¡Nadie nos para!"))
    COMEBACK = (N_("¡Sí, sí, sí!"), N_("¡Remontada!"), N_("¡Vamos, que se puede!"),
                N_("¡Aún estamos vivos!"), N_("¡Seguimos en pie!"), N_("¡No nos rendimos!"),
                N_("¡Uno menos!"), N_("¡Ya casi los alcanzamos!"), N_("¡Arriba, arriba!"),
                N_("¡Esto no se acaba!"))
    TIED = (N_("¡Empatamos!"), N_("¡Sí, sí! ¡Empate!"), N_("¡Todo igual otra vez!"),
            N_("¡Empezamos de nuevo!"), N_("¡Ahora sí, a ganar!"))
    TURNED = (N_("¡Le dimos la vuelta!"), N_("¡Sí, sí, sí! ¡Remontamos!"),
              N_("¡Ahora vamos ganando!"), N_("¡Qué remontada!"), N_("¡Nunca dudé!"))
    BOO = (N_("¡Qué malo!"), N_("¡Abusivo!"), N_("¡Eso no vale!"), N_("¡Nooo!"),
           N_("¡Tramposo!"), N_("¡Qué suerte tienes!"), N_("¡Fue sin querer!"),
           N_("¡No estaba lista!"), N_("¡Árbitro, eso es falta!"), N_("¡Ay, qué rabia!"),
           N_("¡Pura suerte!"), N_("¡Me distraje!"), N_("¡Injusto!"), N_("¡Grrr!"))
    CAUGHT = (N_("¡Nos están remontando!"), N_("¡Ay, no, nos alcanzan!"),
              N_("¡Despierten, equipo!"), N_("¡Concentración!"), N_("¡Se nos escapa!"),
              N_("¡Cuidado, que vienen!"), N_("¡No se confíen!"), N_("¡Que no nos alcancen!"))
    CRUSHED = (N_("¡Ya basta!"), N_("¡Ten piedad!"), N_("¡Esto es una paliza!"),
               N_("¡Me rindo… no, mentira!"), N_("¡Déjanos meter una!"))
    SPORT_CHEER = ()          # frases propias de cada deporte (gol, canasta…)

    # frases que solo tienen sentido con compañeros («equipo», «nos»…)
    TEAM_ONLY = frozenset((
        N_("¡Bien hecho, equipo!"), N_("¡Chócala!"), N_("¡Somos un equipazo!"),
        N_("¡Esto ya es nuestro!"), N_("¡Nadie nos para!"),
        N_("¡Aún estamos vivos!"), N_("¡Seguimos en pie!"), N_("¡No nos rendimos!"),
        N_("¡Ya casi los alcanzamos!"), N_("¡Empatamos!"),
        N_("¡Le dimos la vuelta!"), N_("¡Sí, sí, sí! ¡Remontamos!"), N_("¡Ahora vamos ganando!"),
        N_("¡Nos están remontando!"), N_("¡Ay, no, nos alcanzan!"), N_("¡Despierten, equipo!"),
        N_("¡Se nos escapa!"), N_("¡No se confíen!"), N_("¡Que no nos alcancen!"),
        N_("¡Déjanos meter una!")))
    # la mascota juega SOLA: habla de sí misma
    SOLO = {
        "CHEER": (N_("¡Esa fue mía!"), N_("¡Mírame, mírame!"), N_("¡Ni me despeiné!"),
                  N_("¡Soy imparable!")),
        "ROUT": (N_("¡Nadie me para!"), N_("¡Esto ya es mío!")),
        "COMEBACK": (N_("¡Todavía puedo!"), N_("¡No me rindo!"), N_("¡Aún sigo aquí!")),
        "TIED": (N_("¡Te alcancé!"), N_("¡Empaté!")),
        "TURNED": (N_("¡Ahora voy ganando!"), N_("¡Le di la vuelta!")),
        "CAUGHT": (N_("¡Me estás alcanzando!"), N_("¡Se me escapa!"), N_("¡No me alcances!")),
        "CRUSHED": (N_("¡Déjame meter una!"), N_("¡Déjame respirar!")),
    }
    # con compañeros: ánimo a UNO de ellos, por su nombre (o «compa» si eres tú)
    PRAISE = (N_("¡Buena, {name}!"), N_("¡Bien, {name}!"), N_("¡Qué crack, {name}!"),
              N_("¡Gran jugada, {name}!"), N_("¡Eso, {name}, así!"))
    CHEER_UP = (N_("¡Ánimo, {name}!"), N_("¡Tranqui, {name}, la próxima es nuestra!"),
                N_("¡Vamos, {name}, tú puedes!"), N_("¡No pasa nada, {name}!"),
                N_("¡Arriba, {name}!"))
    # ganando por MUCHO: ya se burlan
    EASY = (N_("Ya, jajaja, muy fácil"), N_("¡Jaja, que venga otro rival!"),
            N_("¿Eso es todo?"), N_("¡Tráiganme a alguien más fuerte!"),
            N_("Jaja, ¿quién sigue?"), N_("¡Ni sudé!"), N_("Bostezo… qué fácil"),
            N_("¿Seguro que estás jugando?"), N_("¡Juego con los ojos cerrados!"),
            N_("¿Quieres que te dé ventaja?"), N_("¡Esto es un paseo!"),
            N_("¡Vuelve cuando practiques!"), N_("Jaja, ¿y el ratón para qué?"),
            N_("¡Qué aburrido, ya gané!"), N_("¡Ni calentando estaba!"),
            N_("¡Toma nota de cómo se juega!"), N_("¿Pido una pizza mientras?"))
    # al TERMINAR el partido: el que gana se burla, el que pierde se queja
    WIN_TAUNT = (N_("¡Ganamos! ¡Que venga otro!"), N_("¡Campeones, jaja!"),
                 N_("¡Fácil, fácil!"), N_("¡A casa, a casa!"), N_("¡Otra vez será!"),
                 N_("¡Gracias por participar!"), N_("¡Revancha cuando quieras… perderás igual!"),
                 N_("¡Y eso que no me esforcé!"), N_("¡Inclínate ante los campeones!"),
                 N_("¡Pídeme clases!"))
    WIN_TAUNT_SOLO = (N_("¡Gané! ¡Que venga otro!"), N_("¡Nadie me gana, jaja!"),
                      N_("¡Fácil, fácil!"), N_("¡A casa, a casa!"), N_("¡Otra vez será!"),
                      N_("¡Gracias por participar!"), N_("¡Y eso que no me esforcé!"),
                      N_("¡Pídeme clases!"), N_("¡Imbatible!"))
    LOSE_SULK = (N_("¡Exijo revancha!"), N_("¡Hubo trampa!"), N_("¡La próxima no tienes tanta suerte!"),
                 N_("Bah, no tenía ganas de jugar"), N_("¡El balón estaba raro!"),
                 N_("¡Me dejé ganar!"), N_("¡Otra, otra!"), N_("Snif…"))
    EASY_LEAD = 4             # ventaja desde la que ya se burlan
    RECENT = 5                # no repetir ninguna de las últimas N

    def _lead(self):
        """Ventaja tuya (+) o de las mascotas (−). En tenis cuentan los sets
        y, dentro del set, los juegos."""
        d = self.score["you"] - self.score["pets"]
        games = getattr(self, "games", None)
        if isinstance(games, dict):
            d = d * 100 + games.get("you", 0) - games.get("pets", 0)
        return d

    @classmethod
    def reaction_pool(cls, team, scorer, before, after, solo=False):
        """Frases posibles para una mascota del equipo `team` ("you" = tu
        ayudante) cuando `scorer` hace punto. before/after = tu ventaja.
        solo=True: la mascota no tiene compañeros (habla en singular); con
        compañeros entran también los ánimos con nombre ({name})."""
        sign = 1 if team == "you" else -1
        b, a = before * sign, after * sign          # ventaja de SU equipo

        def mix(*kinds, team_extra=()):
            out = []
            for k in kinds:
                out += getattr(cls, k)
                if solo:
                    out += cls.SOLO.get(k, ())
            if solo:
                out = [x for x in out if x not in cls.TEAM_ONLY]
            else:
                out += team_extra
            return tuple(dict.fromkeys(out))

        if scorer == team:
            if b < 0 < a:
                return mix("TURNED", team_extra=cls.PRAISE)
            if b < 0 and a == 0:
                return mix("TIED", team_extra=cls.PRAISE)
            if b < 0:
                return mix("COMEBACK", team_extra=cls.PRAISE)
            if a >= cls.EASY_LEAD:
                return tuple(dict.fromkeys(cls.EASY + mix("ROUT")))
            if a >= 3:
                return mix("ROUT", "CHEER", "SPORT_CHEER", team_extra=cls.PRAISE)
            return mix("CHEER", "SPORT_CHEER", team_extra=cls.PRAISE)
        if b > 0 and a >= 0:
            return mix("CAUGHT", team_extra=cls.CHEER_UP)
        if a <= -3:
            return mix("CRUSHED", "BOO", team_extra=cls.CHEER_UP)
        return mix("BOO", team_extra=cls.CHEER_UP)

    def _mates(self, p):
        """Compañeros de equipo de la mascota p (otras mascotas)."""
        if p.team == "you":
            return []
        return [q for q in self.rivals if q is not p]

    @staticmethod
    def _pet_name(p):
        anim = getattr(p.win, "anim", None)
        name = anim.get("name") if isinstance(anim, dict) else None
        return (name or "").strip()

    def reaction(self, team, scorer, before, after, rnd=random, solo=False, name=""):
        """Una frase de la lista que toca, sin repetir las últimas que se
        dijeron. `name` = el compañero a quien animar."""
        pool = self.reaction_pool(team, scorer, before, after, solo=solo)
        recent = self.__dict__.setdefault("_recent_lines", [])
        fresh = [x for x in pool if x not in recent] or list(pool)
        line = rnd.choice(fresh)
        recent.append(line)
        del recent[:-self.RECENT]
        if "{name}" in line:
            return tr(line, name=name or tr("compa"))
        return tr(line)

    def _react(self, who, before, after):
        if self.over:
            return
        talkers = []
        if self.rivals:
            talkers.append(random.choice(self.rivals))
        if self.helper:
            talkers.append(self.helper)
        now = self.clock()
        self.bubbles = [bb for bb in getattr(self, "bubbles", []) if bb[0] not in talkers]
        for i, p in enumerate(talkers):
            mates = self._mates(p)
            # el ayudante juega contigo: nunca está solo; su compañero eres tú
            solo = p.team == "pets" and not mates
            names = [n for n in map(self._pet_name, mates) if n]
            text = self.reaction(p.team, who, before, after, solo=solo,
                                 name=random.choice(names) if names else "")
            self.bubbles.append((p, text, now + 2.2 + 0.15 * i))

    def final_line(self, team, result, rnd=random, solo=False):
        """Lo que dice al acabar una mascota del equipo `team` ("you" = tu
        ayudante). result = "win"/"lose"/"draw" desde TU lado."""
        if result == "draw":
            return None
        won = (result == "win") == (team == "you")
        if won:
            pool = self.WIN_TAUNT_SOLO if solo else self.WIN_TAUNT
        else:
            pool = self.LOSE_SULK
        return tr(rnd.choice(pool))

    def _final_bubbles(self):
        now = self.clock()
        talkers = list(self.rivals[:2]) + ([self.helper] if self.helper else [])
        self.bubbles = []
        for i, p in enumerate(talkers):
            solo = p.team == "pets" and len(self.rivals) == 1
            text = self.final_line(p.team, self.result, solo=solo)
            if text:
                self.bubbles.append((p, text, now + 3.0 + 0.2 * i))

    def _draw_bubbles(self, cr):
        now = self.clock()
        self.bubbles = [bb for bb in getattr(self, "bubbles", []) if bb[2] > now]
        s = self.S
        for p, text, until in self.bubbles:
            alpha = min(1.0, (until - now) / 0.35)
            px = 22 * s
            pad = 12 * s
            bw, bh = gs.st.measure(text, px, True)[0] + 2 * pad, px + 2 * pad
            tail = 12 * s
            cx = min(max(p.cx, bw / 2 + 6), self.W - bw / 2 - 6)
            by = max(self._top() + 90 * s, p.y - bh - tail - 4 * s)
            bx = cx - bw / 2
            self._round_rect(cr, bx, by, bw, bh, bh / 2.4)
            tx = min(max(p.cx, bx + bh / 2), bx + bw - bh / 2)
            cr.move_to(tx - tail * 0.7, by + bh - 1)
            cr.line_to(tx, by + bh + tail)
            cr.line_to(tx + tail * 0.7, by + bh - 1)
            cr.close_path()
            light = p.team == "pets"
            cr.set_source_rgba(1, 1, 1, 0.95 * alpha) if light else \
                cr.set_source_rgba(0.85, 0.93, 1, 0.95 * alpha)
            cr.fill_preserve()
            cr.set_source_rgba(0.1, 0.08, 0.16, 0.55 * alpha)
            cr.set_line_width(max(1.5, 2 * s))
            cr.stroke()
            words(cr, text, cx, by + bh / 2, px, (0.1, 0.08, 0.16), alpha, outline=False)

    def award(self, who):
        """Suma el punto; True si con él se gana el partido (los deportes con
        su propio tanteo, como el tenis, lo cambian)."""
        self.score[who] += self.points_for(who)
        return self.mode == "points" and self.score[who] >= self.target

    def finish(self, abandon=False):
        if self.over:
            return
        self.over = True
        self._confine(False)             # el cursor vuelve a ser libre ya
        y, p = self.score["you"], self.score["pets"]
        self.result = "abandon" if abandon else ("win" if y > p else "lose" if p > y else "draw")
        if abandon:
            return self.stop()
        self.msgs = []
        self._final_bubbles()
        for pl in self.rivals:
            (pl.celebrate if self.result == "lose" else pl.sulk)(90)
        if self.pitch is not None:
            self._open_card("end", END_S)

    def say(self, text, secs=1.5, color=(1, 1, 1), x=None, y=None, size=1.0):
        self.msgs.append((text, self.clock() + secs, color, x, y, size))

    def mouse_push(self, b, cap, k=1.15):
        """El cursor es un «pie» redondo (invisible): empuja el balón, nunca
        lo agarra. Cuanto más rápido lo empujas, más rápido sale.

        El choque es de un círculo que BARRE el camino del cursor en este tick
        (de la posición anterior a la actual): un movimiento rápido no
        atraviesa el balón sin tocarlo."""
        if self.mouse is None or b.held or self.clock() < getattr(self, "no_push_until", 0):
            return False
        if not self.ball_reachable(b):
            return False
        foot = self.FOOT * self.S
        reach = b.r + foot
        ex, ey = self.mouse
        sx, sy = ex - self.mvx, ey - self.mvy
        # primer punto del recorrido del pie que entra en contacto con el balón
        segx, segy = ex - sx, ey - sy
        seg2 = segx * segx + segy * segy
        mx, my = ex, ey
        hit = math.hypot(b.x - ex, b.y - ey) < reach
        if seg2 > 1e-6:
            fx, fy = sx - b.x, sy - b.y
            bq = fx * segx + fy * segy
            c = fx * fx + fy * fy - reach * reach
            disc = bq * bq - seg2 * c
            if c < 0:
                mx, my, hit = sx, sy, True          # ya lo tocaba al empezar el tick
            elif disc >= 0:
                t = (-bq - math.sqrt(disc)) / seg2
                if 0.0 <= t <= 1.0:
                    mx, my, hit = sx + segx * t, sy + segy * t, True
        dx, dy = b.x - mx, b.y - my
        d = math.hypot(dx, dy)
        if not hit:
            return False
        if d < 1e-6:
            dx, dy, d = 0.0, -1.0, 1.0            # justo en el centro: sale hacia arriba
        nx, ny = dx / d, dy / d
        b.x, b.y = mx + nx * reach, my + ny * reach
        rel = (self.mvx * nx + self.mvy * ny) - (b.vx * nx + b.vy * ny)
        if rel > 0:
            b.vx += nx * rel * k
            b.vy += ny * rel * k
        else:
            vn = b.vx * nx + b.vy * ny          # cursor quieto: rebota
            if vn < 0:
                b.vx -= (0.45 + k) * vn * nx
                b.vy -= (0.45 + k) * vn * ny
        sp = math.hypot(b.vx, b.vy)
        if sp > cap:
            b.vx, b.vy = b.vx * cap / sp, b.vy * cap / sp
        # el pie nunca saca el balón de la cancha
        b.x = min(max(b.x, b.r), self.W - b.r)
        b.y = min(max(b.y, b.r), self.F - b.r)
        return True

    # ── botes: suelo, paredes y techo de la pantalla ──────────────────────
    FLOOR_E = 0.6            # lo que rebota en el suelo
    WALL_E = 0.6             # y en las paredes y el techo
    MU = 0.4                 # roce
    HOLLOW = 0.6
    ROLL = 0.985             # rodando por el suelo se va parando

    def box_bounce(self, b, floor=True):
        """Botes de la pelota en los bordes de la pantalla."""
        r = b.r
        for nx, ny, deep, e in ((1, 0, r - b.x, self.WALL_E), (-1, 0, b.x + r - self.W, self.WALL_E),
                                (0, 1, r - b.y, self.WALL_E), (0, -1, b.y + r - self.F if floor else -1, self.FLOOR_E)):
            if deep < 0 or (deep == 0 and ny >= 0):
                continue
            b.x += nx * deep
            b.y += ny * deep
            if ny < 0 and 0 <= b.vy < 4 * self.g:           # ya no bota: rueda
                b.vy = 0.0
                b.vx *= self.ROLL
                b.w = b.vx
            else:
                b.vx, b.vy, b.w = rebound(b.vx, b.vy, b.w, nx, ny, e, self.MU, self.HOLLOW)

    def loose(self, b):
        """Mientras se celebra un punto la pelota sigue su camino: bota y rueda
        (antes se quedaba congelada en el aire o pegada a la pared)."""
        if b.held:
            return
        b.vy += self.g
        b.x += b.vx
        b.y += b.vy
        self.box_bounce(b)
        b.turn()

    # ── a implementar por cada deporte ────────────────────────────────────
    def setup(self):
        pass

    def update(self, now):
        pass

    def on_press(self, x, y):
        pass

    def on_scroll(self, dy):
        """Rueda del mouse (dy < 0 = hacia arriba)."""

    def on_release(self, x, y):
        pass

    def draw_field(self, cr):
        pass

    # ── dibujo común ──────────────────────────────────────────────────────
    def draw(self, cr, w, h):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        # una sombra muy suave sobre el suelo marca la cancha
        cr.set_source_rgba(1, 1, 1, 0.10)
        cr.rectangle(0, self.F - 3, self.W, 3)
        cr.fill()
        self.draw_field(cr)
        if not self.REACH_ABOVE_LIMIT:
            self._draw_limit(cr)
        self._draw_board(cr)
        self._draw_help(cr)
        self.ball.draw(cr)                   # nada de lo escrito va por delante del balón
        self.draw_extra(cr)
        if self.card:
            self._dim(cr)
        self._draw_bubbles(cr)
        if self.card:
            return self._draw_card(cr)
        now, row = self.clock(), 0
        for text, until, color, x, y, size in self.msgs:
            px = 34 * self.S * size
            if y is None:                    # los carteles sin sitio van uno debajo de otro
                y, row = self.H * 0.32 + row * 46 * self.S, row + 1
            half = gs.st.measure(text, px, True)[0] / 2 + 8
            x = self.W / 2 if x is None or half > self.W / 2 else min(max(x, half), self.W - half)
            self._text(cr, text, x, y, px, color, min(1.0, (until - now) / 0.4))

    def draw_extra(self, cr):
        pass

    def _draw_limit(self, cr):
        """Línea punteada suave: el límite de altura de tu cursor."""
        cr.set_dash([10 * self.S, 10 * self.S])
        x1 = self.cursor_limit() or self.W          # solo donde anda tu cursor
        # borde oscuro + línea clara: se ve sobre fondos claros y oscuros
        for rgba, w in (((0, 0, 0, 0.14), 4), ((1, 1, 1, 0.22), 2)):
            cr.set_source_rgba(*rgba)
            cr.set_line_width(max(w * 0.75, w * self.S))
            cr.move_to(0, self.limit_y)
            cr.line_to(x1, self.limit_y)
            cr.stroke()
        cr.set_dash([])

    def _text(self, cr, text, x, y, px, color=(1, 1, 1), alpha=1.0, outline=True):
        """Texto centrado en `x`, con la línea de base en `y`."""
        return words(cr, text, x, y - 0.36 * px, px, color, alpha, outline)

    def _round_rect(self, cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
        cr.close_path()

    def _draw_board(self, cr):
        """Marcador: tú a la izquierda, las rivales a la derecha y, junto al
        nombre, el balón de quien saca (o lo tiene)."""
        s = self.S
        bw, bh = 470 * s, 64 * s
        x, y = self.W / 2 - bw / 2, self._top() + 14 * s
        self._round_rect(cr, x, y, bw, bh, 12 * s)
        cr.set_source_rgba(0.09, 0.08, 0.15, 0.86)
        cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, 0.25)
        cr.set_line_width(2)
        cr.stroke()
        for name, team, d in ((tr("TÚ"), "you", -1), (tr("RIVALES"), "pets", 1)):
            cx = self.W / 2 + d * 154 * s
            w, _h = self._text(cr, name, cx, y + 41 * s, 21 * s, YOU if team == "you" else THEY, outline=False)
            if self.ball_team() == team:
                gs.ball(cr, self.BALL, cx + d * (w / 2 + 17 * s), y + bh / 2, round(10 * s))
        score, px = self.board_score(), 30 * s
        px *= min(1, 200 * s / gs.st.measure(score, px, True)[0])
        self._text(cr, score, self.W / 2, y + bh / 2 + 0.36 * px, px, (1, 1, 1), outline=False)
        self._text(cr, self.board_sub(), self.W / 2, y + bh + 24 * s, 17 * s, (1, 1, 1))

    def board_score(self):
        return f"{self.score['you']}  –  {self.score['pets']}"

    def board_sub(self):
        """Línea bajo el marcador: lo que falta y, si se saca, a quién le toca."""
        if self.mode == "time":
            r = max(0, int(self.remaining()))
            text = tr("Quedan {t}", t=f"{r // 60:02d}:{r % 60:02d}")
        else:
            text = self.goal_line()
        if self.SERVES:
            text += "   ·   " + (tr("saque: tú") if self.ball_team() == "you" else tr("saque: rivales"))
        return text

    SERVES = False               # ¿se juega con saque?

    def goal_line(self):
        return tr("Gana quien llegue a {n}", n=self.target)

    def ball_team(self):
        """De quién es el saque o el balón, si se sabe."""

    def draw_ring(self, cr, ring, now, x, y):
        """Anillo osu: se cierra hasta el borde del balón en el instante justo."""
        p = ring.progress(now)
        r = self.ball.r * (1.0 + 3.2 * p) + 2
        col = {"spike": (1, 0.85, 0.3), "block": (1, 0.55, 0.35),
               "dig": (0.45, 0.85, 1)}.get(ring.kind, (1, 1, 1))
        cr.set_source_rgba(col[0], col[1], col[2], 0.95)
        cr.set_line_width(max(3, 5 * self.S))
        cr.arc(x, y, r, 0, 2 * math.pi)
        cr.stroke()
        cr.set_source_rgba(1, 1, 1, 0.55)
        cr.set_line_width(2)
        cr.arc(x, y, self.ball.r + 2, 0, 2 * math.pi)
        cr.stroke()


def grade_label(q):
    if q >= 0.85:
        return tr("¡Perfecto!"), (1, 0.9, 0.3)
    if q >= 0.55:
        return tr("¡Bien!"), (0.6, 1, 0.6)
    if q > 0.0:
        return tr("Regular"), (0.8, 0.85, 1)
    return tr("Fallaste"), (1, 0.5, 0.5)


def chance(p):
    return random.random() < p
