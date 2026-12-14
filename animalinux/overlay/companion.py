"""
Compañía: lo que la mascota hace por lo que pasa en el equipo y con los demás.

Se mezcla en MascotWindow junto a LiveAnimationMixin. El cerebro (quién juega
con quién, qué suena, qué hora es) vive en core/companion.py; aquí solo están
las órdenes que cada mascota sabe cumplir y el tick de esos estados nuevos:

  set_mood(m)        "dance" (suena música) | "tired" (CPU alta) |
                     "worried" (batería baja) | "night" (de noche) | None
  startle()          llegó una notificación: «!», brinquito y mira arriba
  say(t) / set_sign  globo de texto temporal / cartel fijo (Pomodoro)
  stretch()          se estira (descanso del Pomodoro)
  work_beat(n, lado) tocaste una tecla: te mira y asiente (en racha, baila)
  glance(x, botón)   hiciste clic: mira hacia allí
  cheer(t) / welcome(t)  te anima tras un rato escribiendo / te saluda al volver
  chase(x, modo)     ir hacia un punto: cursor, juguete u otra mascota
  flee(x)            huir de otra mascota (jugando a pillarse)
  hide_at(x)         esconderse detrás de una ventana (escondidas)
  sleep_near(x)      ir a dormir al lado de otra mascota

Todo usa SOLO las poses que el usuario dibujó. Si el pack trae poses con
nombre propio (dance, tired, worried, surprised, stretch) se usan; si no, se
cae a idle/default y el movimiento del cuerpo hace el resto. La app no
inventa cuadros.
"""
import math
import random
import time

from gi.repository import GLib

from . import bubble as _bubble
from .clock import Clock

# poses opcionales nuevas (ver folderimport.KNOWN_POSES y la guía del panel)
EXTRA_POSES = ("dance", "tired", "worried", "surprised", "stretch")

# estados que maneja este módulo (no los toca el tick de LiveAnimationMixin)
STATES = frozenset({"dance", "chase", "flee", "look_up", "stretch",
                    "to_hide", "hidden", "seek_sleep", "count", "work"})
# desde qué estados deja lo que hace para acompañarte mientras escribes
WORK_FROM = frozenset({"idle", "rest", "walk", "look_up", "work"})
WORK_TICKS = 24         # ~1,4 s sin teclas y deja de «trabajar» contigo

CHASE_TTL = 90          # ticks (~5 s) sin nuevas órdenes → abandona
SPEED_RUN = 6           # px/tick base al correr (se escala por tamaño)


_GAP_CACHE = {}


def _top_gap(tex):
    """Fracción de la altura de la textura que está vacía ARRIBA (la caja del
    sprite es la unión de todas las poses: en reposo suele sobrar espacio
    sobre la cabeza). Se calcula una vez por textura."""
    if tex is None:
        return 0.0
    key = id(tex)
    if key in _GAP_CACHE:
        return _GAP_CACHE[key]
    frac = 0.0
    try:
        import numpy as np
        from gi.repository import Gdk
        dl = Gdk.TextureDownloader.new(tex)
        dl.set_format(Gdk.MemoryFormat.R8G8B8A8)
        data, stride = dl.download_bytes()
        h, w = tex.get_height(), tex.get_width()
        a = np.frombuffer(data.get_data(), dtype=np.uint8)[: h * stride]
        alpha = a.reshape(h, stride)[:, 3:w * 4:4]
        rows = np.flatnonzero((alpha > 24).any(axis=1))
        if rows.size:
            frac = float(rows[0]) / h
    except Exception:  # noqa: BLE001
        frac = 0.0
    if len(_GAP_CACHE) > 256:
        _GAP_CACHE.clear()
    _GAP_CACHE[key] = frac
    return frac


class CompanionMixin:
    # Área usable (ver backends/linux/workarea.py): lo que ocupan las barras
    # a la izquierda, arriba y a la derecha. Abajo es _floor_offset_y.
    _inset_l = 0
    _inset_t = 0
    _inset_r = 0

    def _x_lo(self):
        """x mínima: pegada a la barra o borde izquierdo."""
        return self._inset_l

    def _x_hi(self, w=None):
        """x máxima para que el sprite (de ancho w) no pase la barra derecha."""
        w = self._cat_w if w is None else w
        return max(self._inset_l, self._screen_w - self._inset_r - w)

    def _y_lo(self):
        return self._inset_t

    def _apply_insets(self, ins):
        """Nuevas medidas del área usable: mueve suelo y paredes, y si la
        mascota quedó fuera (bajo una barra nueva) la trae adentro."""
        if ins is None:
            return False
        l, t, r, b = (int(v) for v in ins)
        if (l, t, r, b) == (self._inset_l, self._inset_t, self._inset_r,
                            self._floor_offset_y):
            return False
        self._inset_l, self._inset_t, self._inset_r = l, t, r
        self._floor_offset_y = b
        if getattr(self, "mode", None) in ("life", "toy") and not getattr(self, "_dragging", False):
            old = self._floor_y
            self._floor_y = max(t, self._screen_h - b - self._cat_h)
            if self._ground_y == old:
                self._ground_y = self._floor_y
            nx = min(max(self._x, self._x_lo()), self._x_hi())
            ny = self._floor_y if self._y >= old - 1 else max(self._y, t)
            if (nx, ny) != (self._x, self._y):
                self._set_position(nx, ny)
        return True

    _mood = None
    _say_id = 0
    _say_bubble = None
    _sign_bubble = None
    _sign_text = None
    _deco_pad = 0
    _chase_x = None
    _chase_mode = None
    _chase_ttl = 0
    _hidden_layer = False
    _sleep_x = None
    _stretch_t = 0
    _beat_t0 = -1000        # tick del último compás (tecla)
    _beat_k = 0.0
    _beat_side = 1
    _beat_level = 0
    _beat_n = 0
    _hop_beat = 0
    _bop = None             # (fuerza, lado, instante) del rebote de las GIF
    _bop_id = None

    # ───────────────────────── utilidades ──────────────────────────────────
    def _pose_or(self, *names):
        for n in names:
            if n == "default" or self._has_pose(n):
                return n
        return "default"

    def _speed_k(self):
        return {"tired": 0.5, "worried": 0.7}.get(self._mood, 1.0)

    def is_busy(self):
        """Ocupada con algo que no conviene interrumpir (arrastre, agarre,
        en el aire, escondida...)."""
        return (self._dragging or self._grabbing or
                self._state in ("grab", "jump", "toss", "falling", "to_climb",
                                "to_hide", "hidden", "count"))

    def is_awake(self):
        return self._state != "sleep" and self._state != "seek_sleep"

    def _on_ground(self):
        return self._state not in ("jump", "toss", "falling", "grab")

    # ───────────────────────── globos / cartel ─────────────────────────────
    def _show_bubble(self, b):
        self._paintable.set_bubble(b)
        need = 0
        if b is not None:
            bw, bh, anchor = _bubble.bubble_size(b)
            need = int(max(bw / 2 - self._cat_w / 2, bh - anchor)) + 8
        if need != self._deco_pad:
            self._deco_pad = need
            self._deco_changed()

    def _deco_changed(self):
        """El backend agranda su superficie compacta para que quepa el globo."""
        self._set_position(self._x, self._y)

    def say(self, text, secs=8, kind="speech"):
        if self._say_id:
            GLib.source_remove(self._say_id)
            self._say_id = 0
        self._say_bubble = _bubble.render(text, kind)
        self._show_bubble(self._say_bubble)
        self._say_id = GLib.timeout_add(int(secs * 1000), self._end_say)

    def _end_say(self):
        self._say_id = 0
        self._say_bubble = None
        self._show_bubble(self._sign_bubble)
        return False

    def set_sign(self, text):
        """Cartel fijo (Pomodoro). None lo quita."""
        if text == self._sign_text:
            return
        self._sign_text = text
        self._sign_bubble = _bubble.render(text, "sign") if text else None
        if self._say_bubble is None:
            self._show_bubble(self._sign_bubble)

    # ───────────────────────── reacciones al sistema ───────────────────────
    def set_mood(self, mood):
        if mood == self._mood:
            return
        self._mood = mood
        if self.mode != "life":
            return
        if mood is None and self._state == "dance":
            self._state_ttl = 0          # termina el baile en el próximo paso
        elif mood == "dance" and self._state in ("idle", "walk", "rest") \
                and not self.is_busy():
            self._start_dance()

    def startle(self):
        """Notificación: se sobresalta y mira hacia arriba."""
        if self.mode != "life" or self.is_busy():
            return
        if self._state == "sleep":
            self._wake_soft()
        self.say("!", 1.6, "alert")
        self.face_toward(self._x + self._cat_w / 2 + (1 if random.random() < .5 else -1))
        self._state = "jump"
        self._jump_vy = -7 * self._phys_k
        self._squash(0.9, 1.12)
        self._lean_to(-10 if not self._facing_left else 10)
        self._set_pose(self._pose_or("surprised", "jump"))

    def _wake_soft(self):
        self._idle_accum = 0
        self._state = "rest"
        self._rest_ttl = random.randint(6, 14)

    def stretch(self):
        """Descanso del Pomodoro: se estira despacio (~2 s)."""
        if self.mode != "life" or self.is_busy():
            return
        if self._state == "sleep":
            self._wake_soft()
        self._state = "stretch"
        self._stretch_t = 0
        self._speed = 0
        self._set_pose(self._pose_or("stretch", "idle"))

    def _start_dance(self):
        self._state = "dance"
        self._state_ttl = random.randint(50, 110)
        self._speed = 0
        self._idle_accum = 0
        self._set_pose(self._pose_or("dance", "idle"))

    # ───────────────────────── tu ritmo: teclado y clics ───────────────────
    def work_beat(self, level, side):
        """Tocaste una tecla (cuál, no se sabe). Modo Vida: deja lo que hacía
        si no era importante, te mira y asiente; con más ritmo asiente más
        fuerte y en racha (level 2) baila con su pose «dance» si la tiene.
        GIF: un rebote."""
        if self._paused or self._dragging:
            return
        if self.mode != "life":
            if self.mode != "toy":
                self._gif_bop((0.55, 0.85, 1.2)[level], side)
            return
        st = self._state
        if st == "dance":                  # ya baila con tu música: marca el compás
            self._squash(1.03, 0.95)
            return
        if st not in WORK_FROM or self.is_busy():
            return
        if st != "work":
            self._state = "work"
            self._speed = 0
            self._chase_x = None
        self._idle_accum = 0
        self._beat_level = level
        self._beat_side = side
        self._beat_t0 = self._body_t
        self._beat_k = (0.6, 1.0, 1.4)[level]
        self._beat_n += 1
        self._state_ttl = WORK_TICKS
        self._set_pose(self._pose_or("dance", "idle") if level >= 2 else self._pose_or("idle"))
        if level >= 2 and self._beat_n - self._hop_beat >= 18 and random.random() < 0.08:
            # en racha: de vez en cuando (y cada una a su aire) un brinquito
            # de alegría en el sitio
            self._hop_beat = self._beat_n
            self._state = "jump"
            self._jump_vy = -6 * self._phys_k
            self._squash(0.9, 1.1)

    def glance(self, lx, button=1):
        """Clic en el escritorio (lx = X local del monitor): mira hacia allí.
        Clic derecho: ladea más la cabeza, como «¿y eso?»."""
        if self._paused or self._dragging:
            return
        right = lx > self.center_x()
        if self.mode != "life":
            if self.mode != "toy":
                self._gif_bop(0.4, 1 if right else -1)
            return
        if self.is_busy() or self._state in ("sleep", "seek_sleep", "stretch"):
            return
        if self._state in ("idle", "rest", "work", "look_up", "dance"):
            self.face_toward(lx)
        tilt = 9 if button == 3 else 5
        self._lean_to(tilt if right else -tilt)
        self._squash(0.97, 1.05)

    def cheer(self, text):
        """Te anima tras un buen rato escribiendo: brinquito + globo."""
        if self.mode == "life" and not self.is_busy() and self._state != "sleep":
            self._state = "jump"
            self._jump_vy = -9 * self._phys_k
            self._squash(0.86, 1.16)
            self._set_pose(self._pose_or("greet", "jump"))
        elif self.mode != "life":
            self._gif_bop(1.6, 1)
        self.say(text, 4.5)

    def welcome(self, text):
        """Volviste tras un rato lejos: se despereza y te saluda."""
        if self.mode == "life" and not self.is_busy():
            if self._state == "sleep":
                self._wake_soft()
            self.stretch()
        elif self.mode != "life":
            self._gif_bop(1.4, 1)
        self.say(text, 4)

    def poke(self):
        """Clic sobre una mascota GIF: da un saltito y un corazón."""
        self._gif_bop(1.8, random.choice((-1, 1)))
        self.say("♥", 1.3)

    def _gif_bop(self, k, side):
        self._bop = (k, side, time.monotonic())
        if self._bop_id is None:
            self._bop_id = Clock.get().every(33, self._bop_tick)

    def _bop_tick(self):
        b = self._bop
        if b is None or self.mode == "life":
            self._bop_id = None
            return False
        k, side, t0 = b
        e = math.exp(-(time.monotonic() - t0) / 0.12)
        if e < 0.03:
            self._paintable.set_squash(1.0, 1.0)
            self._paintable.set_lean(0.0)
            self._bop = None
            self._bop_id = None
            return False
        ke = k * e
        self._paintable.set_squash(round(1.0 + 0.04 * ke, 3), round(1.0 - 0.08 * ke, 3))
        self._paintable.set_lean(round(4.0 * side * ke, 2))
        return True

    def _end_work(self):
        """Dejaste de escribir: se queda mirándote un momento."""
        self._state = "look_up"
        self._state_ttl = random.randint(14, 28)
        self._set_pose(self._pose_or("idle"))

    # ───────────────────────── perseguir / huir ────────────────────────────
    def chase(self, tx, mode="cursor", run=True):
        """Ir hacia la X local `tx`. mode: "cursor" (se acerca y mira arriba),
        "laser" (lo persigue corriendo y salta), "toy", "pet"."""
        if self.mode != "life" or self.is_busy():
            return False
        if self._state == "sleep" and mode != "toy":
            return False
        self._chase_x = float(tx)
        self._chase_mode = mode
        self._chase_ttl = CHASE_TTL
        if self._state not in ("chase", "flee"):
            self._state = "chase"
            self._idle_accum = 0
        self._state = "chase"
        k = (SPEED_RUN if run else 3) * self._phys_k * self._speed_k()
        if mode == "laser":
            k *= 1.25
        self._speed = max(2, round(k))
        self._set_pose(self._pose_or("walk"))
        return True

    def flee(self, from_x):
        if self.mode != "life" or self.is_busy() or self._state == "sleep":
            return False
        away = -1 if from_x > self._x + self._cat_w / 2 else 1
        self._chase_x = self._x + away * 400
        self._chase_mode = "flee"
        self._chase_ttl = CHASE_TTL
        self._state = "flee"
        self._speed = max(2, round(SPEED_RUN * 0.9 * self._phys_k))
        self._set_pose(self._pose_or("walk"))
        return True

    def stop_chase(self):
        if self._state in ("chase", "flee"):
            self._state = "rest"
            self._rest_ttl = random.randint(6, 12)
            self._set_pose(self._pose_or("idle"))

    def _move_toward(self, tx):
        """Un paso hacia tx por el suelo/plataforma. True al llegar."""
        left, right = self._x_lo(), self._x_hi()
        tx = min(max(left, tx), right)
        dx = tx - self._x
        if abs(dx) <= self._speed:
            nx = tx
        else:
            self._dir = 1 if dx > 0 else -1
            self._facing_left = self._dir < 0
            nx = self._x + self._dir * self._speed
        stride = max(8.0, self._cat_w * 0.45)
        self._walk_phase += abs(nx - self._x) / stride
        support = self._support_at(nx + self._cat_w / 2, self._y)
        if support is None:
            self._x = int(nx)
            self._toss_vx = self._toss_vy = 0.0
            self._state = "falling"
            self._set_pose(self._pose_or("fall", "jump"))
            return False
        self._ground_y = support
        self._set_position(nx, support)
        return abs(tx - self._x) < 1

    def _pounce(self, toward):
        self._dir = 1 if toward > self._x else -1
        self._state = "toss"
        self._toss_vx = self._dir * 4.5 * self._phys_k
        self._toss_vy = -10.0 * self._phys_k
        self._facing_left = self._dir < 0
        self._squash(0.86, 1.16)
        self._lean_to(-self._dir * 8)
        self._set_pose(self._pose_or("jump"))

    # ───────────────────────── escondidas / dormir juntas ──────────────────
    def can_hide(self):
        return hasattr(self, "_set_behind_windows")

    def hide_at(self, tx):
        if self.mode != "life" or self.is_busy() or not self.can_hide():
            return False
        if self._state == "sleep":
            return False
        self._chase_x = float(tx)
        self._state = "to_hide"
        self._chase_ttl = CHASE_TTL * 2
        self._speed = max(2, round(SPEED_RUN * self._phys_k))
        self._set_pose(self._pose_or("walk"))
        return True

    def unhide(self):
        if self._hidden_layer:
            self._set_behind_windows(False)
            self._hidden_layer = False
        if self._state in ("hidden", "to_hide"):
            self._state = "jump"                 # ¡aquí estoy!
            self._jump_vy = -13 * self._phys_k
            self._squash(0.85, 1.18)
            self._set_pose(self._pose_or("jump"))

    def is_hidden(self):
        return self._state == "hidden"

    def count(self, secs=3):
        """La que busca: se queda quieta de espaldas «contando»."""
        if self.mode != "life" or self.is_busy():
            return False
        self._state = "count"
        self._state_ttl = int(secs * 1000 / 60)
        self._speed = 0
        self._set_pose(self._pose_or("idle"))
        return True

    def sleep_near(self, tx):
        if self.mode != "life" or self.is_busy() or self._state == "sleep":
            return False
        self._sleep_x = float(tx)
        self._state = "seek_sleep"
        self._chase_ttl = CHASE_TTL * 2
        self._speed = max(1, round(3 * self._phys_k * self._speed_k()))
        self._set_pose(self._pose_or("walk"))
        return True

    def _fall_asleep(self):
        self._state = "sleep"
        self._speed = 0
        self._sleep_phase = 0
        self._set_pose(self._pose_or("sleep", "idle"))

    # ───────────────────────── tick ────────────────────────────────────────
    def _companion_pick(self):
        """Gancho de LiveAnimationMixin._pick_behavior. True si eligió algo."""
        mood = self._mood
        if mood == "dance" and random.random() < 0.75:
            self._start_dance()
            return True
        if mood in ("tired", "worried") and random.random() < 0.6:
            self._state = "idle"
            self._state_ttl = random.randint(30, 70)
            self._idle_accum += self._state_ttl
            self._speed = 0
            self._set_pose(self._pose_or(mood, "idle"))
            return True
        if mood == "night" and self._idle_accum >= 60 and random.random() < 0.5:
            self._fall_asleep()
            return True
        return False

    def _companion_tick(self):
        """Gancho de LiveAnimationMixin._behavior_tick. True si manejó el tick."""
        st = self._state
        if st not in STATES:
            # en reposo/quieta sin nada debajo (cambió la ventana o el
            # escritorio): a caer
            if st in ("idle", "rest") and self._y < self._floor_y:
                cx = self._x + self._cat_w / 2
                if self._support_at(cx, self._y) is None:
                    self._toss_vx = self._toss_vy = 0.0
                    self._state = "falling"
                    self._set_pose(self._pose_or("fall", "jump"))
                    return True
            return False

        if st == "dance":
            self._state_ttl -= 1
            if self._state_ttl <= 0 or self._mood != "dance":
                self._pick_behavior()
            return True

        if st == "stretch":
            self._stretch_t += 1
            if self._stretch_t > 36:
                self._state = "rest"
                self._rest_ttl = 10
                self._set_pose(self._pose_or("idle"))
            return True

        if st == "look_up":
            self._state_ttl -= 1
            self._lean_to(-7 if not self._facing_left else 7)
            if self._state_ttl <= 0:
                self._pick_behavior()
            return True

        if st == "count":
            self._state_ttl -= 1
            if self._state_ttl <= 0:
                self._state = "rest"
                self._rest_ttl = 4
            return True

        if st == "hidden":
            return True

        if st == "work":
            self._state_ttl -= 1
            if self._state_ttl <= 0:
                self._end_work()
            return True

        self._chase_ttl -= 1
        if self._chase_ttl <= 0:
            if st == "to_hide":
                self._state = "rest"
                self._rest_ttl = 6
            else:
                self.stop_chase()
            if st == "seek_sleep":
                self._state = "rest"
                self._rest_ttl = 6
            return True

        if st == "to_hide":
            if self._move_toward(self._chase_x):
                self._state = "hidden"
                self._set_pose(self._pose_or("idle"))
                self._set_behind_windows(True)
                self._hidden_layer = True
            return True

        if st == "seek_sleep":
            if self._move_toward(self._sleep_x):
                self._fall_asleep()
            return True

        # chase / flee
        tx = self._chase_x
        if st == "flee":
            left, right = self._x_lo(), self._x_hi()
            if self._x <= left or self._x >= right:
                # acorralada contra el borde: se escabulle hacia el otro lado
                self._chase_x = tx = (right if self._x <= left else left)
                if random.random() < 0.3:
                    self._pounce(tx)
                    return True
        arrived = self._move_toward(tx)
        if self._state != st:
            return True                     # se cayó por un borde
        if arrived and st == "chase":
            mode = self._chase_mode
            if mode == "cursor":
                self._state = "look_up"
                self._state_ttl = random.randint(30, 60)
                self._speed = 0
                self._set_pose(self._pose_or("greet", "idle")
                               if random.random() < 0.4 else self._pose_or("idle"))
            elif mode == "laser":
                if random.random() < 0.35:
                    self._pounce(tx + random.choice((-1, 1)) * self._cat_w)
                else:
                    self._set_pose(self._pose_or("idle"))
            else:
                self._set_pose(self._pose_or("idle"))
        return True

    # ───────────────────────── cuerpo ──────────────────────────────────────
    def _companion_body(self, t):
        """Movimiento del cuerpo de los estados nuevos, o None."""
        st = self._state
        if st == "dance":
            beat = abs(math.sin(t * math.pi / 8))      # ~125 bpm a 60 ms/tick
            return (1.0 + 0.04 * beat, 1.0 - 0.07 * beat,
                    10.0 * math.sin(t * math.pi / 16), 0.06 * beat)
        if st == "stretch":
            p = math.sin(min(1.0, self._stretch_t / 36.0) * math.pi)
            return 1.0 - 0.06 * p, 1.0 + 0.14 * p, 2.0 * p, 0.0
        if st in ("chase", "flee", "to_hide", "seek_sleep"):
            p = self._walk_phase * math.pi
            air = abs(math.sin(p))
            sy = 0.95 + 0.07 * air
            return 1.0 + (1.0 - sy) * 0.8, sy, 7.0 * math.sin(p) + 4 * self._dir, 0.07 * air
        if st == "count":
            return 1.0, 1.0, 0.0, 0.0
        if st == "work":
            # asiente con cada tecla (cabeceo que se apaga en ~0,2 s) hacia un
            # lado y al siguiente hacia el otro; entre teclas, se mece
            dt = t - self._beat_t0
            k = self._beat_k * (math.exp(-dt / 1.7) if dt >= 0 else 0.0)
            sway = (1.2, 2.0, 3.5)[self._beat_level] * math.sin(t * 0.16)
            lift = 0.025 * k if self._beat_level >= 2 else 0.0
            return 1.0 + 0.035 * k, 1.0 - 0.075 * k, 6.0 * k * self._beat_side + sway, lift
        if st in ("idle", "rest"):
            if self._mood == "tired":                 # jadea, cabizbaja
                b = math.sin(t * 0.9)
                return 1.0 + 0.012 * b, 1.0 - 0.025 * b, 6.0, 0.0
            if self._mood == "worried":               # tiembla un poco
                return 1.0 + 0.01 * math.sin(t * 3.1), 1.0, 2.0 * math.sin(t * 2.7), 0.0
        return None
