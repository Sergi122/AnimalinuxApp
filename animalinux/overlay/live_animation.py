"""
Modo Vida del overlay: comportamiento autónomo de la mascota.

Contiene LiveAnimationMixin, que se mezcla en MascotWindow (ver
normal_animation.py).

Mejoras (modo Vida):
  1. Squash & stretch dinámico al saltar/aterrizar (vía ScaledPaintable).
  2. Caminado sincronizado a la distancia (no patina).
  3. Física escalada al tamaño de la mascota.
  4. Se duerme tras un rato quieta (con inclinación visible); despierta al
     interactuar.
  5. Anda por los bordes de las ventanas / se sienta encima (usa hyprctl) y
     ADEMÁS trepa proactivamente a una ventana cercana.
  7. Las mascotas se saludan al cruzarse y luego se ALEJAN (no se quedan pegadas).
  9. Transiciones de pose limpias (_set_pose).
 10. Inclinación (lean) al lanzarse/caer.
 11. Berrinche por aburrimiento: tras mucho rato SIN interacción del usuario, se
     hace grande y "agarra" el ratón unos segundos; si la siguen ignorando, se
     desactiva sola del panel.
"""
import math
import random

from gi.repository import GLib  # noqa: E402

from .clock import Clock  # noqa: E402
from .companion import CompanionMixin  # noqa: E402


# Poses obligatorias: el usuario puede desactivar poses "de más" (greet,
# kiss, angry, sleep, grab...) desde la UI, pero no estas — sin "walk"/"jump"
# la mascota no podría moverse de forma creíble en modo Vida.
MANDATORY_POSES = frozenset({"default", "walk", "jump"})

BEHAVIOR_INTERVAL = 60      # ms entre pasos (modo Vida)
GRAVITY = 2                 # px/tick^2 base (se escala por tamaño)
GREET_TICKS = 25            # cuánto dura el saludo
GREET_COOLDOWN = 80         # ticks (~5 s) entre saludos por proximidad
REF_HEIGHT = 150            # altura de referencia para escalar la física
SLEEP_AFTER = 320           # ticks de quietud acumulada antes de dormirse (~19s)

# Aburrimiento: tras estos segundos REALES sin que la toques, se enfurruña un
# ratito (cara de enfado, quieta) y sigue con lo suyo. NO te quita el mouse ni
# el teclado ni se va sola (antes sí: era molesto con varias mascotas). Se
# puede anular desde library.json (bored_sulk_s), útil para probar.
BORED_SULK_S = 15 * 60
BORED_SULK_TICKS = 70       # ~4 s enfurruñada


class LiveAnimationMixin(CompanionMixin):
    """Comportamiento 'con vida'. Se mezcla en MascotWindow."""

    _body_t = 0   # contador de ticks para el movimiento procedural del cuerpo

    # ───────────────────────── utilidades ──────────────────────────────────
    def _set_pose(self, name):
        """Idea 9: cambiar de pose reseteando el frame (sin saltos a mitad).

        Empuja la textura del frame 0 AL INSTANTE (no basta con resetear
        _index y esperar a _anim_tick): behavior_tick (cada 60ms) y
        _anim_tick (cada 1000/fps ms) son timers INDEPENDIENTES, así que tras
        aterrizar (pose -> "idle") puede haber hasta un intervalo entero de
        _anim_tick en el que la posición/squash YA cambiaron pero la textura
        sigue siendo el último frame de la pose anterior ("jump") — un frame
        inconsistente que en compositing por software (VMs) se nota como un
        parpadeo justo al caer."""
        if name != self._pose:
            self._pose = name
            self._index = 0
            frames = self._frames_for(name)
            if frames:
                self._paintable.set_texture(frames[0])

    def face_toward(self, target_cx):
        """Idea 7: girarse hacia un punto X."""
        my = self._x + self._cat_w / 2
        self._facing_left = target_cx < my
        self._dir = -1 if self._facing_left else 1

    # ── squash & stretch + lean (idea 1 y 10) ──────────────────────────────
    def _walk_on(self, px):
        """Avanza la fase de caminar con la distancia: 1 = un paso. `walk_px`:
        lo que avanza el dibujo en un ciclo (dos pasos), si quien lo dibujó lo
        dejó dicho; si no, un paso natural para su ancho."""
        wp = self.anim.get("walk_px")
        step = wp * float(self.anim.get("scale", 1.0)) / 2 if wp else self._cat_w * 0.45
        self._walk_phase += abs(px) / max(4.0, step)

    def _walk_frame(self, n):
        """Los cuadros de «walk» son un ciclo entero: DOS pasos. Antes cada
        cuadro duraba un paso y, con más de dos, los pies patinaban."""
        return int(self._walk_phase * n / 2) % n if n > 1 else 0

    def _squash(self, sx, sy):
        self._sq_sx, self._sq_sy = sx, sy

    def _lean_to(self, deg):
        self._lean_target = deg

    def _apply_juice(self):
        self._sq_sx += (1.0 - self._sq_sx) * 0.35
        self._sq_sy += (1.0 - self._sq_sy) * 0.35
        self._lean += (self._lean_target - self._lean) * 0.4
        self._lean_target *= 0.7
        bsx, bsy, blean, bob = self._body_motion()
        calm = (self._state in ("idle", "rest") and self._greet_ttl <= 0 and self._react_ttl <= 0
                and abs(self._sq_sy - 1.0) < 0.01 and abs(self._lean) < 0.3)
        self._pose_body(self._sq_sx * bsx, self._sq_sy * bsy, self._lean + blean, bob, calm)

    def _pose_body(self, sx, sy, lean, bob=0.0, calm=False):
        """Deforma el sprite en pasos que se vean: medio píxel de pantalla, o uno
        entero en los movimientos lentos (respirar). Sin redondear, una mascota
        quieta se redibujaba 16 veces por segundo, igual que caminando."""
        if self.anim.get("drawn"):       # el movimiento ya va en sus cuadros
            sx = sy = 1.0
            lean = bob = 0.0
        px = (1.0 if calm else 0.5) / self.get_scale_factor()
        qw, qh = px / max(1, self._cat_w), px / max(1, self._cat_h)
        qa = math.degrees(qh)                     # medio píxel en lo alto de la cabeza
        self._paintable.set_squash(round((sx - 1.0) / qw) * qw + 1.0,
                                   round((sy - 1.0) / qh) * qh + 1.0)
        self._paintable.set_lean(round(lean / qa) * qa)
        self._paintable.set_bob(round(bob / qh) * qh)

    # ── movimiento procedural de TODO el cuerpo ────────────────────────────
    def _body_motion(self):
        """(sx, sy, lean°, bob) que se SUMAN al squash/lean puntual. Da vida a
        cada estado moviendo el sprite entero (caminar con rebote y
        balanceo, respirar en reposo, botar al saludar, estirarse al saltar)
        sin necesitar cuadros extra. Si la pose actual trae sus propios
        cuadros (dibujados por el usuario) se aplica a media intensidad."""
        self._body_t += 1
        # con cuadros propios (dibujados por el usuario) el movimiento del
        # cuerpo se suma a media intensidad: las poses casi estáticas cobran
        # vida sin pisar lo dibujado.
        k = 0.5 if (self._pose != "default" and self._has_pose(self._pose)) else 1.0
        sx, sy, lean, bob = self._body_raw()
        return 1.0 + (sx - 1.0) * k, 1.0 + (sy - 1.0) * k, lean * k, bob * k

    def _body_raw(self):
        t = self._body_t
        st = self._state
        c = self._companion_body(t)
        if c is not None:
            return c
        if st in ("walk", "to_climb"):
            p = self._walk_phase * math.pi        # un paso por unidad de fase
            air = abs(math.sin(p))                # 0 = pie apoyado, 1 = en el aire
            sy = 0.955 + 0.06 * air               # se aplasta al apoyar
            return 1.0 + (1.0 - sy) * 0.8, sy, 5.0 * math.sin(p), 0.05 * air
        if st in ("jump", "toss", "falling"):
            vy = self._jump_vy if st == "jump" else self._toss_vy
            k = min(0.14, abs(vy) * 0.007)        # se estira con la velocidad
            return 1.0 - 0.7 * k, 1.0 + k, 0.0, 0.0
        if self._greet_ttl > 0:
            h = math.sin(t * 0.5)                 # bota y se balancea saludando
            return 1.0, 1.0 - 0.03 * abs(h), 9.0 * h, 0.04 * abs(h)
        if self._react_ttl > 0:
            return 1.0 + 0.05 * math.sin(t * 1.7), 1.0, 3.0 * math.sin(t * 2.1), 0.0
        if st in ("idle", "rest"):
            b = math.sin(t * 0.13)                # respiración
            return 1.0 - 0.010 * b, 1.0 + 0.018 * b, 1.2 * math.sin(t * 0.05), 0.0
        return 1.0, 1.0, 0.0, 0.0

    def _platforms(self):
        try:
            return self._app.manager.platforms
        except Exception:  # noqa: BLE001
            return []

    def _ground_for_x(self, cx, cur_top):
        best = self._floor_y
        cx += self._mon_x                # las ventanas vienen en coordenadas globales
        for (x0, x1, top) in self._platforms():
            if x0 - 4 <= cx <= x1 + 4:
                gt = (top - self._mon_y) - self._cat_h
                if cur_top - 6 <= gt < best:
                    best = gt
        return best

    def _support_at(self, cx, level, tol=12):
        best = None

        def consider(gt):
            nonlocal best
            if abs(gt - level) <= tol and (best is None or
                                           abs(gt - level) < abs(best - level)):
                best = gt

        cx += self._mon_x                # las ventanas vienen en coordenadas globales
        for (x0, x1, top) in self._platforms():
            if x0 <= cx <= x1:
                consider((top - self._mon_y) - self._cat_h)
        consider(self._floor_y)
        return best

    def _pick_climb_target(self):
        """Idea 5 (proactiva): elige una ventana cercana y alcanzable a la que
        trepar. Devuelve (x_donde_pararse, y_tope_sprite, altura_a_subir)."""
        max_h = 60 + 110 * self._phys_k     # cuánto puede subir de un salto
        best = None
        for (x0, x1, top) in self._platforms():
            lx0, lx1 = x0 - self._mon_x, x1 - self._mon_x
            gt = (top - self._mon_y) - self._cat_h
            climb_h = self._floor_y - gt
            if 40 <= climb_h <= max_h and (lx1 - lx0) >= self._cat_w + 10:
                sx = min(max(self._x, lx0 + 5), lx1 - self._cat_w - 5)
                if self._x_lo() <= sx <= self._x_hi():
                    d = abs(sx - self._x)
                    if best is None or d < best[0]:
                        best = (d, sx, gt, climb_h)
        if best:
            return (best[1], best[2], best[3])
        return None

    # ───────────────────────── interacción usuario ─────────────────────────
    def _interaction_now(self):
        """Marca atención del USUARIO (resetea el reloj de aburrimiento)."""
        self._last_interaction = GLib.get_monotonic_time()

    def _wake(self):
        """El usuario la toca/arrastra/pasa por encima: cuenta como atención y
        la despierta si dormía."""
        self._interaction_now()
        self._idle_accum = 0
        if self._state == "sleep":
            self._state = "rest"
            self._rest_ttl = random.randint(6, 14)

    def _react_to_touch(self):
        """Tocarla la sobresalta; si insistes (4 clicks), agarra el ratón."""
        self._wake()
        if self._grab_ttl > 0:
            return
        self._anger = min(4, self._anger + 1)
        self._react_ttl = 14
        self._jitter_base = self._x
        if self._has_pose("angry"):
            self._set_pose("angry")
        elif self._has_pose("greet"):
            self._set_pose("greet")

        if self._anger >= 4:
            self._start_grab()
        elif self._anger >= 2:
            self._facing_left = not self._facing_left
            self._state = "walk"
            self._dir = 1 if not self._facing_left else -1
            self._speed = max(1, round(5 * self._phys_k))
            self._state_ttl = 50
            self._set_pose("walk" if self._has_pose("walk") else "default")
        GLib.timeout_add_seconds(3, self._cool_down)

    def _start_grab(self):
        """La mascota agarra el cursor: el sprite sigue al puntero por todo el
        escritorio (backend X11: sondeando su posición global, ver
        _poll_grab_cursor; sin expandir la región de input, para no bloquear
        los clics del resto del escritorio) hasta soltarlo. Si el usuario
        desactivó la pose "grab" desde la UI, este comportamiento entero
        queda desactivado (no solo el sprite) — solo reacciona con "angry"
        si la tiene, sin perseguir el cursor."""
        if not self._has_pose("grab"):
            if self._has_pose("angry"):
                self._set_pose("angry")
            return
        self._grab_ttl = 80
        self._state = "grab"
        self._grabbing = True
        self._grab_anchor = None
        self._toss_vx = 0.0
        self._toss_vy = 0.0
        self._set_pose("grab")
        self._update_input_region()

    def _poll_grab_cursor(self):
        """Sondeo activo del cursor durante el agarre por enojo (ver
        _behavior_tick). Sin-op por defecto: el backend layer-shell
        (Hyprland/Sway) sigue el cursor por eventos de motion sobre su
        región de input fullscreen existente, como antes. El backend X11
        (MascotWindow en x11_animation.py) lo sobreescribe para sondear la
        posición global vía Xlib sin necesitar esa expansión."""
        pass

    def _on_grab_motion(self, ctrl, mx, my):
        self._last_cursor_x = self._x + mx     # idea 6 (versión segura)
        if not self._grabbing or self._dragging:
            return
        if self._grab_anchor is None:
            self._grab_anchor = (mx, my, self._x, self._y)
            self._grab_last_mx = mx
            return
        mx0, my0, x0, y0 = self._grab_anchor
        # se da vuelta según hacia dónde la estás arrastrando (con umbral
        # para no aletear con el temblor/ruido del mouse) — así se ve como
        # que se aferra de verdad al cursor en vez de deslizar de espaldas.
        dx = mx - self._grab_last_mx
        if abs(dx) >= 2:
            self._facing_left = dx < 0
            self._grab_last_mx = mx
        self._set_position(x0 + (mx - mx0), y0 + (my - my0))

    def _end_grab_restore(self):
        self._grabbing = False
        self._update_input_region()

    def _cool_down(self):
        self._anger = max(0, self._anger - 1)
        return False

    # ───────────────────── aburrimiento: se enfurruña un rato ───────────────
    def _bored_sulk_s(self):
        try:
            return self._app.library.config.get("bored_sulk_s", BORED_SULK_S)
        except Exception:  # noqa: BLE001
            return BORED_SULK_S

    def _check_boredom(self):
        if self._dragging or self._grabbing:
            return
        idle = (GLib.get_monotonic_time() - self._last_interaction) / 1_000_000.0
        if idle < self._bored_sulk_s() or self._state not in ("idle", "walk", "rest"):
            return
        # vuelve a contar desde ahora: un rato enfurruñada y a seguir
        self._last_interaction = GLib.get_monotonic_time()
        self._state = "idle"
        self._state_ttl = BORED_SULK_TICKS
        self._speed = 0
        if self._has_pose("angry"):
            self._set_pose("angry")

    # ───────────────────────── ciclo de vida ───────────────────────────────
    def _enter_life(self):
        scale = self.anim.get("scale", 1.0)
        h = int(self.anim.get("height", 100) * scale)
        self._phys_k = max(0.6, min(1.8, h / float(REF_HEIGHT)))
        self._gravity = GRAVITY * self._phys_k
        self._floor_y = max(self._inset_t, self._screen_h - self._floor_offset_y - h)
        self._ground_y = self._floor_y
        self._x = min(max(self._x, self._x_lo()), self._x_hi())
        self._last_interaction = GLib.get_monotonic_time()
        self._set_position(self._x, self._floor_y)
        self._pick_behavior()
        self._start_behavior_clock()

    def _start_behavior_clock(self):
        if self._behavior_id is None and not self._paused:
            self._behavior_id = Clock.get().every(
                BEHAVIOR_INTERVAL, self._behavior_tick)

    def _stop_behavior_clock(self):
        if self._behavior_id:
            Clock.get().cancel(self._behavior_id)
            self._behavior_id = None

    def _exit_life(self):
        self._stop_behavior_clock()
        if self._hidden_layer:
            self._set_behind_windows(False)
            self._hidden_layer = False
        self._state = "idle"
        self._facing_left = False
        self._set_pose("default")
        self._squash(1.0, 1.0)
        self._lean = self._lean_target = 0.0
        self._paintable.set_squash(1.0, 1.0)
        self._paintable.set_lean(0.0)
        self._paintable.set_bob(0.0)

    def _pick_behavior(self):
        # retirarse tras saludar a otra mascota (idea 7: no quedarse pegadas)
        if self._retreat_from is not None:
            away = self._retreat_from
            self._retreat_from = None
            self._idle_accum = 0
            self._state = "walk"
            self._state_ttl = random.randint(40, 80)
            self._dir = -1 if away > (self._x + self._cat_w / 2) else 1
            self._facing_left = self._dir < 0
            self._speed = max(1, round(random.randint(3, 4) * self._phys_k))
            self._set_pose("walk" if self._has_pose("walk") else "default")
            return

        # música, CPU, batería, noche (ver overlay/companion.py)
        if self._companion_pick():
            return

        # dormirse tras mucha quietud (idea 4)
        if self._idle_accum >= SLEEP_AFTER:
            self._state = "sleep"
            self._speed = 0
            self._sleep_phase = 0
            self._set_pose("sleep" if self._has_pose("sleep")
                           else ("idle" if self._has_pose("idle") else "default"))
            return

        r = random.random()
        if r < 0.18:
            self._state = "idle"
            self._state_ttl = random.randint(15, 45)
            self._idle_accum += self._state_ttl
            self._speed = 0
            if random.random() < 0.35:
                self._facing_left = not self._facing_left
                self._dir = -1 if self._facing_left else 1
            elif getattr(self, "_last_cursor_x", None) is not None \
                    and random.random() < 0.4:
                self.face_toward(self._last_cursor_x)
            self._set_pose("idle" if self._has_pose("idle") else "default")
        elif r < 0.30 and self._try_climb():
            self._idle_accum = 0          # idea 5: trepar a una ventana
        elif r < 0.74:
            self._idle_accum = 0
            self._state = "walk"
            self._state_ttl = random.randint(45, 120)
            if random.random() < 0.25 or self._dir == 0:
                self._dir = random.choice([-1, 1])
            self._speed = max(1, round(random.randint(2, 4) * self._phys_k
                                       * self._speed_k()))
            self._facing_left = self._dir < 0
            self._set_pose("walk" if self._has_pose("walk") else "default")
        elif self._mood == "tired":
            # con la CPU al rojo no tiene ganas de saltar
            self._state = "idle"
            self._state_ttl = random.randint(20, 40)
            self._idle_accum += self._state_ttl
            self._speed = 0
            self._set_pose(self._pose_or("tired", "idle"))
        elif r < 0.88:
            self._idle_accum = 0
            self._start_hop()
        else:
            self._idle_accum = 0
            self._start_jump()

    def _try_climb(self):
        target = self._pick_climb_target()
        if not target:
            return False
        self._climb_target = target
        self._state = "to_climb"
        self._speed = max(2, round(3 * self._phys_k))
        self._set_pose("walk" if self._has_pose("walk") else "default")
        return True

    def _start_jump(self):
        self._state = "jump"
        self._jump_vy = -random.randint(14, 22) * self._phys_k
        self._squash(0.86, 1.16)
        self._set_pose("jump" if self._has_pose("jump") else "default")

    def _start_hop(self):
        if self._dir == 0:
            self._dir = random.choice([-1, 1])
        self._state = "toss"
        self._toss_vx = self._dir * random.uniform(2.5, 4.5) * self._phys_k
        self._toss_vy = -float(random.randint(9, 14)) * self._phys_k
        self._facing_left = self._toss_vx < 0
        self._squash(0.88, 1.14)
        self._lean_to(-self._dir * 8)
        self._set_pose("jump" if self._has_pose("jump") else "default")

    def trigger_greet(self, pose=None, fallback_jump=True):
        """Saludar — o mandarle un beso al USUARIO (nunca a otra mascota, ver
        meet()) si el pack trae la pose "kiss": sale al azar cuando el
        cursor pasa por encima (atención real del usuario), como gesto de
        cariño típico de mascota estilo anime. NO cuenta como atención del
        usuario (puede venir de otra mascota vía meet(), que fuerza
        "greet"), pero sí saca del sueño. fallback_jump=False (usado por
        meet()) evita el salto de reserva cuando no hay pose de saludo."""
        if self._state == "sleep":
            self._state = "rest"
            self._rest_ttl = random.randint(6, 14)
        if self._greet_ttl > 0 or self._greet_cd > 0:
            return
        if pose is None:
            pose = ("kiss" if self._has_pose("kiss") and random.random() < 0.35
                     else "greet")
        elif pose != "greet" and not self._has_pose(pose):
            pose = "greet"
        if self._has_pose(pose):
            self._greet_ttl = GREET_TICKS
            self._set_pose(pose)
        elif fallback_jump and self._state != "jump":
            self._start_jump()
        elif self._retreat_from is not None:
            # sin pose de saludo y sin salto de reserva (mascotas
            # encontrándose, ver meet()): nada dramático, un tick y a
            # retirarse — así no queda "pegada" esperando un saludo que
            # nunca llega ni salta rarísimo al cruzarse con otra.
            self._greet_ttl = 1

    def meet(self, other_cx):
        """Idea 7: encuentro con otra mascota → mirarse, saludar y retirarse
        (para no quedarse pegadas / 'trabadas'). Siempre "greet": el beso
        ("kiss") es un gesto para el usuario, no entre mascotas. Sin salto de
        reserva si "greet" está desactivada — dos mascotas saltando al
        cruzarse se ve como si se hubiesen bugueado."""
        if (self._greet_cd > 0 or self._greet_ttl > 0 or
                self._state in ("grab", "toss", "jump", "falling", "to_climb",
                                "chase", "flee", "to_hide", "hidden", "count",
                                "seek_sleep", "sleep", "wait")):
            return
        self.face_toward(other_cx)
        self._retreat_from = other_cx
        self.trigger_greet("greet", fallback_jump=False)

    def _land(self, ny):
        self._squash(1.22, 0.82)
        self._lean_to(0)
        self._rest_ttl = random.randint(12, 28)
        self._state = "rest"
        self._set_pose("idle" if self._has_pose("idle") else "default")
        return ny

    # ───────────────────────── tick principal ──────────────────────────────
    def _behavior_tick(self):
        if self._paused or self._dragging:
            return True

        if self._pose == "walk" and self._state == "walk":
            # con el paso, no por su lado: un redibujo en vez de dos y los pies
            # no van con retraso
            frames = self._frames_for("walk")
            if frames:
                self._index = self._walk_frame(len(frames))
                self._paintable.set_texture(frames[self._index])
        self._apply_juice()
        self._check_boredom()

        if self._greet_cd > 0:
            self._greet_cd -= 1

        # ── dormida (idea 4): respiración lenta + cabeza ladeada (visible) ──
        if self._state == "sleep":
            self._sleep_phase = getattr(self, "_sleep_phase", 0) + 1
            s = math.sin(self._sleep_phase * 0.10)
            self._pose_body(1.05 - 0.03 * s, 0.90 + 0.05 * s, 7.0, calm=True)   # dormita inclinada
            return True

        # ── agarre del ratón (solo si la tocas 4 veces seguidas) ───────────
        if self._state == "grab":
            self._poll_grab_cursor()
            self._grab_ttl -= 1
            if self._grab_ttl <= 0:
                self._grab_ttl = 0
                self._anger = 0
                self._end_grab_restore()
                self._toss_vx = 0.0
                self._toss_vy = 0.0
                self._state = "falling"
                self._set_pose("fall" if self._has_pose("fall")
                               else ("jump" if self._has_pose("jump") else "default"))
            return True

        # ── estados de compañía (baile, perseguir, escondidas...) ──────────
        if self._companion_tick():
            return True

        # ── ir a trepar a una ventana (idea 5 proactiva) ───────────────────
        if self._state == "to_climb":
            tx, gt, climb_h = self._climb_target
            if abs(self._x - tx) <= self._speed + 1:
                self._x = tx
                vy = math.sqrt(2 * self._gravity * (climb_h + 24))
                self._state = "jump"
                self._jump_vy = -vy
                self._squash(0.85, 1.18)
                self._set_pose("jump" if self._has_pose("jump") else "default")
            else:
                self._dir = 1 if tx > self._x else -1
                self._facing_left = self._dir < 0
                nx = self._x + self._dir * self._speed
                self._walk_on(self._speed)
                self._set_position(max(0, nx), self._floor_y)
            return True

        # ── caída libre ────────────────────────────────────────────────────
        if self._state == "falling":
            center = self._x + self._cat_w / 2
            ground = self._ground_for_x(center, self._y)
            if self._y < ground:
                self._toss_vy += self._gravity
                ny = min(ground, self._y + int(self._toss_vy))
                self._set_position(self._x, ny)
            if self._y >= ground:
                self._toss_vy = 0.0
                self._ground_y = ground
                self._land(ground)
            return True

        # ── tiro parabólico / brinco ───────────────────────────────────────
        if self._state == "toss":
            scale = self.anim.get("scale", 1.0)
            w = int(self.anim.get("width", 100) * scale)
            left, right = self._x_lo(), self._x_hi(w)
            nx = self._x + self._toss_vx
            if nx <= left:
                nx = left
                self._toss_vx = abs(self._toss_vx) * 0.55
            elif nx >= right:
                nx = min(nx, self._x)
                if self._x <= right:
                    nx = right
                self._toss_vx = -abs(self._toss_vx) * 0.55
            self._facing_left = self._toss_vx < 0
            self._lean_to(-self._toss_vx * 1.8)
            self._toss_vx *= 0.88
            self._toss_vy += self._gravity
            ny = self._y + int(self._toss_vy)
            if ny < self._y_lo():               # tocó la barra de arriba: rebota
                ny = self._y_lo()
                self._toss_vy = abs(self._toss_vy) * 0.3
            center = nx + self._cat_w / 2
            ground = self._ground_for_x(center, self._y)
            if ny >= ground:
                ny = ground
                self._toss_vx = 0.0
                self._toss_vy = 0.0
                self._ground_y = ground
                self._set_position(int(nx), int(ny))
                self._land(ny)
                return True
            self._set_position(int(nx), int(ny))
            return True

        # ── reposo tras aterrizar ──────────────────────────────────────────
        if self._state == "rest":
            if self._rest_ttl > 0:
                self._rest_ttl -= 1
                self._set_pose("idle" if self._has_pose("idle") else "default")
            else:
                self._pick_behavior()
            return True

        # ── reacción al tocarla ────────────────────────────────────────────
        if self._react_ttl > 0:
            self._react_ttl -= 1
            self._set_position(self._x + random.randint(-2, 2), self._y)
            if self._react_ttl == 0 and self._pose in ("angry", "greet"):
                self._pick_behavior()
            return True

        if self._greet_ttl > 0:
            self._greet_ttl -= 1
            if self._greet_ttl == 0:
                self._greet_cd = GREET_COOLDOWN
                self._pick_behavior()
            return True

        # ── salto vertical ─────────────────────────────────────────────────
        if self._state == "jump":
            self._y += int(self._jump_vy)
            self._jump_vy += self._gravity
            center = self._x + self._cat_w / 2
            ground = self._ground_for_x(center, self._y)
            if self._y >= ground:
                self._y = ground
                self._ground_y = ground
                self._set_position(self._x, self._y)
                self._land(ground)
            else:
                self._set_position(self._x, self._y)
            return True

        # ── idle / walk ────────────────────────────────────────────────────
        self._state_ttl -= 1
        if self._state_ttl <= 0:
            self._pick_behavior()
        if self._state == "walk":
            scale = self.anim.get("scale", 1.0)
            w = int(self.anim.get("width", 100) * scale)
            left, right = self._x_lo(), self._x_hi(w)
            if self._x > right:
                self._dir, self._facing_left = -1, True
                nx = self._x - self._speed
            elif self._x < left:
                self._dir, self._facing_left = 1, False
                nx = self._x + self._speed
            else:
                nx = self._x + self._dir * self._speed
                if nx <= left:
                    nx, self._dir, self._facing_left = left, 1, False
                elif nx >= right:
                    nx, self._dir, self._facing_left = right, -1, True
            self._walk_on(self._speed)
            center = nx + self._cat_w / 2
            support = self._support_at(center, self._y)
            if support is not None:
                self._ground_y = support
                self._set_position(nx, support)
            else:
                # se acabó la plataforma → caer por el borde
                self._x = nx
                self._toss_vx = 0.0
                self._toss_vy = 0.0
                self._state = "falling"
                self._set_pose("jump" if self._has_pose("jump") else "default")
        return True
