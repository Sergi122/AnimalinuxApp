"""
🏐 Vóley (estilo wallyball): la red en el medio, las paredes y el techo
rebotan y SOLO hay punto cuando el balón toca el piso. Tú (y tu mascota
ayudante) a la izquierda, hasta 4 mascotas a la derecha.

Juegas EMPUJANDO el balón con el mouse (rebota con fuerza al tocarlo). Tu
ayudante recibe, arma y remata sola. Máximo 3 toques por lado.

Saque: tiene que pasar la red y, hasta que el rival lo toque, no puede
tocar ninguna pared ni el techo; si no, punto para el rival. Las mascotas
sacan de dos formas: saque normal (bombeado) y MEDIO SAQUE MATE (lanzan el
balón, saltan y le pegan fuerte y plano). En tu equipo el saque va por
turnos: uno tú, el siguiente tu ayudante.

Tu cursor es un «pie» redondo e invisible. Un empujón es UN toque y luego no
puedes volver a tocar el balón hasta que lo toque otra (no hay dobles toques).
Tu ayudante juega a 3 toques: recibe y te la pasa, o te arma, y solo remata
como tercer toque.

Tu cursor llega hasta un poco por encima de la red (la red + el alto de una
mascota, línea punteada): más arriba no tocas el balón. Las mascotas saltan
lo que haga falta para rematar.

Dificultad de las mascotas (LEVELS): cuántas veces arman la jugada completa
(recepción → armado → remate), velocidad, fuerza, bloqueo y planchas. Además
apuntan lejos de tu cursor y de tu ayudante y, si tu ayudante sube a
bloquear, a veces la engañan con una finta.
"""
import math
import random

from ..i18n import N_, tr
from .base import TICK_MS, Match, ballistic, chance

DT = TICK_MS / 1000.0
WINDUP_S = 1.5          # lo que tarda el armado hasta el punto de remate
MAX_BALL = 36.0
SERVE_BALL = 24.0       # tope de velocidad de tu saque

# por dificultad: prob. de armar la jugada completa, velocidad, fuerza del
# remate, prob. de bloqueo completo, de que salga la plancha y de sacar a la red
LEVELS = {
    "easy":   {"skill": 0.45, "speed": 0.85, "power": 0.9,  "block": 0.35, "dive": 0.5,
               "fault": 0.15},
    "medium": {"skill": 0.8,  "speed": 1.05, "power": 1.12, "block": 0.55, "dive": 0.8,
               "fault": 0.06},
    "hard":   {"skill": 0.97, "speed": 1.25, "power": 1.3,  "block": 0.7,  "dive": 0.95,
               "fault": 0.02},
}
PUSH_BOUNCE = 1.5       # cuánto rebota el balón al tocarlo con el mouse


class Volley(Match):
    SPORT_CHEER = (N_("¡Punto nuestro!"), N_("¡Al suelo!"), N_("¡Imposible de sacar!"))
    SPORT = "volley"
    BALL = "volley"
    SERVES = True
    HINTS = {
        "serve": (N_("Te toca sacar: empuja el balón por encima de la red, sin que toque la pared ni el techo"), 0.3, 4),
        "hit": (N_("Pon el cursor debajo del balón y empújalo hacia arriba, por encima de la red"), 1.6, 5),
    }
    FOOT = 32
    REACH_ABOVE_LIMIT = False    # sobre tu límite (red + una mascota) no tocas el balón
    STROKE_S = 0.25              # lo que dura como mucho un empujón (un toque)

    def setup(self):
        s = self.S
        self.g = 0.42 * s
        self.lv = LEVELS[self._diff_name()]
        self.net_x = self.W / 2
        self.net_w = max(5, 7 * s)         # red fina (también su choque)
        self.net_top = self.F - min(self.H * 0.5, max(2.3 * self.avg_h, self.H * 0.3))
        self.y_hit = self.F - max(1.1 * self.avg_h, self.H * 0.18)
        self.st = 0.0                   # reloj de la simulación (s)
        self.state = "serve_you"
        self.serving = None             # "you"/"pets" mientras el saque no cruza la red
        self.server_you = True
        self.next_server = "you"        # en tu equipo: uno tú, el siguiente tu ayudante
        self.server = None              # mascota que saca (rival o tu ayudante)
        self.serve_kind = "normal"      # "normal" | "jump" (medio saque mate)
        self.serve_phase = "hold"
        self.serve_air = None           # equipo cuyo saque sigue sin tocar el rival
        self.you_locked = False         # ya tocaste: esperas a que toque otra
        self._stroke_t0 = 0.0
        self.plan = []                  # pasos pendientes de las mascotas
        self.last_spike = False         # el último toque de ellas fue un remate
        self.last_feint = False         # nunca dos fintas seguidas
        self.helper_feint = False
        self.rot = 0                    # rotación de las rivales (como en el vóley real)
        self.last_serve_team = None
        self.second_diver = None        # la que se tira junto a la que recibe
        self.free_ball = False
        self.windup = None              # remate en preparación (1,5 s para decidir)
        self.touches = 0                # toques de tu equipo en esta posesión
        self.last_toucher = None        # "you" / "helper": nadie toca dos veces seguidas
        self._pushing = False
        self._last_contact = -1.0
        self.hard_hit = False
        self.spike_live = False
        self.actor = None
        self.serve_at = 0.0
        self.serve_after = 0.0
        n = len(self.rivals)
        for i, p in enumerate(self.rivals):
            p.x = self.net_x + (i + 0.6) * (self.W / 2) / (n + 0.6) - p.w / 2
        if self.helper:
            self.helper.x = self.W * 0.28
        self._serve()

    def cursor_limit(self):
        return self.net_x - self.net_w / 2 - 2

    @property
    def limit_y(self):
        """Tu altura máxima: la red más el alto de una mascota."""
        return max(self.H * 0.15, self.net_top - self.avg_h)

    # ── utilidades ────────────────────────────────────────────────────────
    def _t_to_y(self, y):
        """Segundos hasta que el balón (bajando) llegue a la altura y."""
        b = self.ball
        a, v, d = 0.5 * self.g, b.vy, y - b.y
        disc = v * v + 4 * a * d
        if disc < 0:
            return None
        t = (-v + math.sqrt(disc)) / (2 * a)
        return t * DT if t >= 0 else None

    def _predict(self):
        """Dónde y en cuántos ticks caerá el balón, simulando el vuelo con
        los rebotes en paredes, techo y red (igual que la física del juego).
        Se calcula una vez por tick."""
        b = self.ball
        key = (self.st, b.x, b.y, b.vx, b.vy)
        if getattr(self, "_pred_key", None) == key:
            return self._pred
        x, y, vx, vy, r = b.x, b.y, b.vx, b.vy, b.r
        half = self.net_w / 2
        ticks = 0
        for ticks in range(1, 400):
            px = x
            vy += self.g
            x += vx
            y += vy
            if (px - self.net_x) * (x - self.net_x) < 0 and y + r > self.net_top:
                side = -1 if px < self.net_x else 1
                x, vx = self.net_x + side * (half + r), -vx * 0.3
            if x - r < 0:
                x, vx = r, abs(vx) * 0.6
            if x + r > self.W:
                x, vx = self.W - r, -abs(vx) * 0.6
            if y - r < 0:
                y, vy = r, abs(vy) * 0.5
            if y + r >= self.F:
                break
        self._pred_key, self._pred = key, (x, ticks)
        return self._pred

    def _land_x(self):
        """Dónde caerá el balón (contando rebotes en paredes, techo y red)."""
        return self._predict()[0]

    def _send(self, x1, apex_y, y1=None):
        """Parábola a (x1, y1) con altura máxima apex_y. Si cruza la red, se
        sube el vértice hasta que pase por encima de la cinta."""
        b = self.ball
        y1 = y1 if y1 is not None else self.F - b.r
        crosses = (b.x - self.net_x) * (x1 - self.net_x) < 0
        for _ in range(10):
            vx, vy, _t = ballistic(b.x, b.y, x1, y1, apex_y, self.g)
            if not crosses or self._clears(b.x, b.y, vx, vy):
                break
            apex_y -= self.H * 0.05
        b.vx, b.vy = vx, vy

    def _clears(self, x, y, vx, vy):
        if abs(vx) < 1e-6:
            return False
        t = (self.net_x - x) / vx
        if t <= 0:
            return True
        return y + vy * t + 0.5 * self.g * t * t < self.net_top - self.ball.r * 1.3

    def _drive(self, tx, ticks):
        """Tiro fuerte y directo (remate) que cae en tx: si choca la red, se
        alarga el vuelo hasta que pase."""
        b = self.ball
        for _ in range(30):
            vx = (tx - b.x) / ticks
            vy = ((self.F - b.r) - b.y - 0.5 * self.g * ticks * ticks) / ticks
            if self._clears(b.x, b.y, vx, vy):
                b.vx, b.vy = vx, vy
                return
            ticks += 1.5
        # desde tan abajo no pasa directo: bolea por encima de la red
        self._send(tx, min(b.y, self.net_top) - self.H * 0.1)

    def _smash(self, tx, d, ticks):
        """Remate: rápido y hacia abajo. Si la línea directa choca la red,
        primero apunta más al fondo (d = -1 tu campo, +1 el de ellas) y solo
        si no hay manera lo alarga como _drive."""
        b = self.ball
        lo, hi = b.r * 2, self.W - b.r * 2
        for k in range(10):
            x = min(hi, max(lo, tx + d * k * self.W * 0.04))
            vx = (x - b.x) / ticks
            vy = ((self.F - b.r) - b.y - 0.5 * self.g * ticks * ticks) / ticks
            if self._clears(b.x, b.y, vx, vy):
                b.vx, b.vy = vx, vy
                return
        self._drive(tx, ticks)

    # ── saques ────────────────────────────────────────────────────────────
    def _serve(self):
        b = self.ball
        self.touches = 0
        self.last_toucher = None
        self.serving = None
        self.serve_air = None
        self.you_locked = False
        self._pushing = False
        self.plan = []
        self.second_diver = None
        b.vx = b.vy = 0.0
        self.serve_at = self.st + 1.0
        prev, self.last_serve_team = self.last_serve_team, "you" if self.server_you else "pets"
        if self.server_you:
            turn = self.next_server if self.helper else "you"
            if self.helper:
                self.next_server = "helper" if turn == "you" else "you"
            if turn == "you":
                # tu saque: el balón flota al fondo de tu campo hasta que lo empujas
                self.state = "serve_you"
                b.x = self.W * 0.12
                b.y = max(self.F - self.H * 0.42, self.limit_y + b.r + 40 * self.S)
                self.say(tr("Sacas tú"), 1.6, (0.7, 1, 0.55), y=self.H * 0.22, size=0.6)
                return
            p = self.helper
            p.x = p.w * 0.3
            self.say(tr("Saca tu ayudante"), 1.6, (0.6, 0.9, 1), y=self.H * 0.22, size=0.6)
        else:
            # recuperan el saque → rotan un puesto: saca la que pasa al fondo y
            # cambia quién queda en la red para armar y rematar
            if prev == "you":
                self.rot += 1
            p = self._order()[-1]
            p.x = self.W - p.w * 1.3
            self.say(tr("Sacan las rivales"), 1.6, (1, 0.7, 0.8), y=self.H * 0.22, size=0.6)
        self.state = "serve_pet"
        self.server = p
        self.actor = p if p.team == "pets" else None
        jump = {"easy": 0.25, "medium": 0.4, "hard": 0.55}[self._diff_name()] \
            if p.team == "pets" else 0.45
        self.serve_kind = "jump" if chance(jump) else "normal"
        self.serve_phase = "hold"
        b.x, b.y = p.cx, p.y - b.r * 1.2

    def _order(self):
        """Rivales en su puesto actual: la 1.ª junto a la red, la última al
        fondo (la que saca)."""
        r = self.rivals
        k = self.rot % len(r) if r else 0
        return r[k:] + r[:k]

    def _serve_dir(self, p):
        return -1 if p.team == "pets" else 1         # hacia dónde saca

    def _serve_target(self, p):
        if p.team == "pets":
            return self._weak_spot(self.W * 0.08, self.net_x - self.W * 0.1)
        return random.uniform(self.net_x + self.W * 0.1, self.W - self.W * 0.08)

    def _serve_fault_p(self, p):
        base = self.lv["fault"] if p.team == "pets" else 0.08
        return base * (1.6 if self.serve_kind == "jump" else 1.0)

    def _serve_hit(self, p):
        """El golpe del saque (normal o medio saque mate)."""
        b, s = self.ball, self.S
        d = self._serve_dir(p)
        if chance(self._serve_fault_p(p)):
            # a la red
            self._send(self.net_x - d * 4, self.net_top + 20 * s, self.net_top + 40 * s)
        elif self.serve_kind == "jump":
            self._drive(self._serve_target(p), random.uniform(20, 26) / self.lv["power"])
            p.win._squash(1.15, 0.85)
            self.say(tr("¡Medio saque mate!"), 0.9, (1, 0.6, 0.45) if p.team == "pets"
                     else (0.6, 0.9, 1), x=p.cx, y=p.y - 40 * s, size=0.6)
        else:
            # bombeado, sin acercarse al techo
            apex = max(b.r * 4, self.net_top - self.H * random.uniform(0.18, 0.3))
            self._send(self._serve_target(p), apex)
        self.state = "rally"
        self.plan = []
        self.last_spike = False
        self.serving = p.team
        self.serve_air = p.team
        self.server = None
        if p.team == "pets":
            self.actor = p          # quien sacó no recibe su propio saque
            self._last_actor = p

    def _serve_pet(self, b):
        """Saca una mascota: la rival (hacia tu campo) o tu ayudante."""
        p = self.server
        self._move_pets_idle(skip=p)
        if p is not self.helper and self.helper:
            self.helper.run_to(self.W * 0.25, 4 * self.S * self.helper.k,
                               (0, self.net_x - self.net_w))
            self.helper.face(b.x)
        p.face(self.net_x)
        if self.serve_phase == "hold":
            b.x, b.y = p.cx, p.y - b.r * 1.2
            if self.st < self.serve_at:
                return
            if self.serve_kind == "normal":
                p.jump(-9 * p.k)
                self._serve_hit(p)
                return
            # medio saque mate: lanza el balón hacia arriba y un poco adelante
            gp = 1.3 * self.S
            self.serve_rise = min(p.h * 1.2, self.H * 0.25)
            self.serve_hit_y = p.floor_top - self.serve_rise - b.r * 0.4
            apex = max(b.r * 3, self.serve_hit_y - self.H * 0.12)
            vy = -math.sqrt(2 * self.g * max(4.0, b.y - apex))
            t = -vy / self.g + math.sqrt(2 * max(1.0, self.serve_hit_y - apex) / self.g)
            b.vx, b.vy = self._serve_dir(p) * p.w * 0.6 / t, vy
            self.serve_jump_vy = -math.sqrt(2 * gp * self.serve_rise)
            self.serve_phase = "toss"
            return
        # el balón lanzado sube y baja; la mascota corre debajo y salta
        b.vy += self.g
        b.x += b.vx
        b.y += b.vy
        b.spin = (b.spin + 6) % 360
        p.run_to(b.x + b.vx * 4, 4 * self.S * p.k,
                 (self.net_x + self.net_w, self.W) if p.team == "pets" else (0, self.net_x - self.net_w))
        gp = 1.3 * self.S
        t_rise = -self.serve_jump_vy / gp                     # ticks hasta su punto alto
        if b.vy > 0 and p.on_ground:
            t = self._t_to_y(self.serve_hit_y)
            if t is None or t / DT <= t_rise:
                p.jump(self.serve_jump_vy)
        if (not p.on_ground and p.touches(b, b.r * 1.2)) or b.y > self.serve_hit_y + p.h * 0.6:
            self._serve_hit(p)

    # ── tick ──────────────────────────────────────────────────────────────
    def update(self, now):
        self.st += DT
        self._now = now
        b, s = self.ball, self.S
        if self.state == "dead":
            if now >= self.serve_after:
                self._serve()
            else:
                self.loose(b)
            return
        if self.windup is not None and b.x < self.net_x:
            self.windup = None              # el armado se fue a tu campo: no hubo remate
        if self.state == "serve_you":
            self._move_pets_idle()
            b.y += math.sin(self.st * 4) * 0.6         # flota esperando
            # saque más suave que un remate: con un tirón normal no llega al
            # techo (solo si lo empujas hacia arriba con mucha fuerza)
            if self.st >= self.serve_at and self.mouse_push(b, SERVE_BALL * s, k=PUSH_BOUNCE):
                self.last_spike = False
                self.state = "rally"
                self.serving = self.serve_air = "you"
                self._pushing = False           # este empujón ES el saque
                self.did()
            elif self.st >= self.serve_at + 8:
                # 8 s sin sacar: saque flojo automático para no trabar el partido
                self._send(self.net_x + self.W * 0.2, self.net_top - self.H * 0.2)
                self.last_spike = False
                self.state = "rally"
                self.serving = self.serve_air = "you"
            return
        if self.state == "serve_pet":
            self._serve_pet(b)
            return

        # rally: física
        px, py = b.x, b.y
        b.vy += self.g
        b.x += b.vx
        b.y += b.vy
        if (px - self.net_x) * (b.x - self.net_x) < 0:
            # cruzó la línea de la red en este paso: ¿por debajo de la cinta?
            t = (self.net_x - px) / (b.x - px)
            yc = py + (b.y - py) * t
            if yc + b.r > self.net_top:
                side = -1 if px < self.net_x else 1
                b.x = self.net_x + side * (self.net_w / 2 + b.r)
                b.vx = -b.vx * 0.3
        b.turn()
        if self.serving and (px - self.net_x) * (b.x - self.net_x) < 0 \
                and b.y + b.r <= self.net_top + b.r:
            self.serving = None                     # el saque pasó la red: válido
        srv = self.serve_air or self.serving
        if srv:
            # hasta que el rival lo toque, el saque no puede tocar paredes ni techo
            if b.x - b.r < 0 or b.x + b.r > self.W:
                back = "you" if b.x - b.r < 0 else "pets"
                self._fault(tr("¡Saque al fondo!") if back == srv
                            else tr("¡El saque tocó la pared!"), now, loser=srv)
                return
            if b.y - b.r < 0:
                self._fault(tr("¡El saque tocó el techo!"), now, loser=srv)
                return
        self.box_bounce(b, floor=False)
        self._net(b)
        if b.y + b.r >= self.F:
            b.y = self.F - b.r
            mine = b.x < self.net_x
            if self.serving:
                why = tr("¡El saque no pasó la red!")
            elif mine:
                why = tr("¡Cuatro toques!") if self.touches > 3 else tr("¡Cayó en tu lado!")
            else:
                why = tr("¡Cayó en su lado!")
            self.point("pets" if mine else "you", why)
            self.server_you = not mine
            self.state = "dead"
            self.serving = self.serve_air = None
            self.serve_after = now + 1.7
            return

        if b.x < self.net_x:
            self.spike_live = False
            self._your_side(b)
            self._move_pets_idle()
            self._rival_block(b)
        else:
            self.touches = 0
            self.last_toucher = None
            self._pushing = False
            self.you_locked = False
            self.block_tried = False
            self._pets_side(b)
        if self.helper:
            self._helper(b)

    FLOOR_E = 0.68
    WALL_E = 0.6

    def loose(self, b):
        px = b.x
        super().loose(b)
        if (px - self.net_x) * (b.x - self.net_x) < 0 and b.y + b.r > self.net_top:
            b.x = self.net_x + (-1 if px < self.net_x else 1) * (self.net_w / 2 + b.r)
            b.vx *= -0.3
        self._net(b)

    def _net(self, b):
        x0, x1 = self.net_x - self.net_w / 2, self.net_x + self.net_w / 2
        if b.y + b.r > self.net_top and x0 - b.r < b.x < x1 + b.r:
            if b.y < self.net_top + b.r * 0.6 and b.vy > 0:
                b.y, b.vy = self.net_top - b.r, -abs(b.vy) * 0.35     # cinta
                b.vx *= 0.6
                if abs(b.vy) < 3 * self.S and abs(b.vx) < 2 * self.S:
                    # se quedó encima de la cinta: cae hacia un lado
                    side = (1 if b.x >= self.net_x else -1) if abs(b.x - self.net_x) > 1 \
                        else random.choice((-1, 1))
                    b.vx = side * random.uniform(2.5, 4) * self.S
                    b.x = self.net_x + side * (self.net_w / 2 + b.r + 1)
            else:
                if b.x < self.net_x:
                    b.x, b.vx = x0 - b.r, -abs(b.vx) * 0.3
                else:
                    b.x, b.vx = x1 + b.r, abs(b.vx) * 0.3

    # ── tu lado: empujas el balón ─────────────────────────────────────────
    def _fault(self, label, now, loser=None):
        """Falta de quien sacaba / tocaba: punto para el otro equipo."""
        if loser is None:
            loser = "you" if (self.serving == "you" or self.ball.x < self.net_x) else "pets"
        who = "pets" if loser == "you" else "you"
        self.point(who, label)
        self.server_you = who == "you"
        self.state = "dead"
        self.serving = self.serve_air = None
        self.serve_after = now + 1.7

    def _touch(self, who="you"):
        """Un toque de tu equipo (tú o tu ayudante). El cuarto es falta."""
        self.touches += 1
        self.last_toucher = who
        self.serve_air = None                # el saque ya lo tocó el rival
        if who != "you":
            self.you_locked = False          # tocó otra: ya puedes volver a tocar
        if self.touches > 3:
            self.ball.vx = self.ball.vy = 0.0
            self.ball.y = self.F - self.ball.r
            return False
        return True

    def _your_side(self, b):
        if self.serving == "you" or self.you_locked:
            # tu saque en el aire, o ya tocaste y falta que toque otra: tu cursor
            # atraviesa el balón (así no hay dobles toques, ni sin querer)
            self._pushing = False
            return
        if self.mouse_push(b, MAX_BALL * self.S, k=PUSH_BOUNCE):
            self.did()
            if not self._pushing:
                self._stroke_t0 = self.st              # empieza UN toque
                self._touch("you")
            self._pushing = True
            self._last_contact = self.st
            if self.st - self._stroke_t0 > self.STROKE_S:
                self._end_stroke()                     # no se lleva el balón pegado
        elif self._pushing and self.st - self._last_contact > 2.5 * DT:
            self._end_stroke()                         # se separó del balón: fin del toque

    def _end_stroke(self):
        self._pushing = False
        self.you_locked = True

    def _open_spot(self):
        """Un hueco en el campo de las mascotas, lejos de ellas."""
        best, bx = -1, self.W * 0.75
        for _ in range(12):
            x = random.uniform(self.net_x + self.W * 0.06, self.W - self.W * 0.04)
            d = min(abs(x - p.cx) for p in self.rivals)
            if d > best:
                best, bx = d, x
        return bx

    def _weak_spot(self, lo, hi):
        """Hueco en TU campo, lejos de tu cursor y de tu ayudante (las
        mascotas listas apuntan ahí; las torpes, al azar)."""
        if not chance(self.lv["skill"]):
            return random.uniform(lo, hi)
        xs = []
        if self.mouse is not None:
            xs.append(self.mouse[0])
        if self.helper is not None:
            xs.append(self.helper.cx)
        if not xs:
            return random.uniform(lo, hi)
        best, bx = -1, (lo + hi) / 2
        for _ in range(14):
            x = random.uniform(lo, hi)
            d = min(abs(x - o) for o in xs)
            if d > best:
                best, bx = d, x
        return bx

    # ── lado de las mascotas ──────────────────────────────────────────────
    def _pets_side(self, b):
        if self.serving == "pets":
            self._move_pets_idle(skip=self.actor)
            return
        if not self.plan:
            if b.vy <= 0 and self.actor is None:
                return          # aún subiendo (rebote en pared): esperar a que baje
            skill = self.lv["skill"]
            if getattr(self, "free_ball", False):
                skill = min(1.0, skill + 0.2)
            elif getattr(self, "hard_hit", False):
                # un remate fuerte (de tu ayudante o un buen empujón) cuesta levantarlo
                self.hard_hit = False
                if not chance(skill * 0.6 + 0.15):
                    self.plan = ["error"]
                    self.actor = None
                    return
            r = random.random()
            if len(self.rivals) == 1:
                # una sola: no puede tocar dos veces seguidas → la pasa de una
                self.plan = ["return"] if r < 0.6 + 0.35 * skill else ["error"]
            elif r < skill:
                self.plan = ["receive", "set", "spike"]
            elif r < skill + (1 - skill) * 0.55:
                self.plan = ["return"]
            else:
                self.plan = ["error"]
            self.actor = None
        step = self.plan[0]
        if step == "error":
            # se queda mirando: el balón cae
            self._move_pets_idle()
            return
        used = getattr(self, "_last_actor", None)
        cands = [p for p in self.rivals if p is not used] or self.rivals
        if self.actor is None or self.actor.cool > 0 and step != "spike":
            land = self._land_x()
            self.actor = min(cands, key=lambda p: abs(p.cx - land))
        p = self.actor
        sp = 7.0 * self.S * self.lv["speed"] * p.k
        bounds = (self.net_x + self.net_w, self.W)
        self.free_ball = False
        self.last_spike = False
        if step in ("receive", "return", "set"):
            if self._try_dive(p, bounds, self.lv["dive"]):
                self._dive_too(p, cands, bounds)
            elif not p.diving:
                p.run_to(self._land_x(), sp, bounds)
            p.face(b.x)
            d2 = self.second_diver
            for o in self.rivals:
                if o is not p and o is not d2:
                    o.speed_now = 0.0
            # cualquiera de las dos que se tiraron puede salvarlo
            for q in (p, d2):
                if q is None:
                    continue
                if b.vy > 0 and q.touches(b, b.r * (1.3 if q.diving else 0.8)):
                    if q.diving:
                        self.say(tr("¡Plancha!"), 0.8, (1, 0.8, 0.5), x=q.cx, y=q.y - 30 * self.S, size=0.6)
                    self.second_diver = None
                    self._pet_touch(q, step)
                    break
        elif step == "spike":
            if self.windup is not None:
                p = self.windup["p"]
                self.actor = p
            tx, ty = self._spike_point()
            gp = 1.3 * self.S
            hand = ty + b.r * 0.5                        # dónde debe quedar su cabeza
            rise = max(4.0, p.floor_top - hand)
            t_rise = math.sqrt(2 * rise / gp) * DT       # s que tarda en subir
            if self.windup is not None:
                t_left = max(0.05, self.windup["until"] - self.st)
            else:
                t_left = self._t_to_y(ty) if b.vy > 0 else 0.3
                t_left = 0.3 if t_left is None else t_left
            # carrera de aproximación: llega al punto antes de saltar (esprinta
            # si hace falta, como una rematadora de verdad)
            run_t = max(0.05, t_left - t_rise)
            need = abs(tx - p.cx) / (run_t / DT)
            speed = max(sp, need * 1.15)
            p.run_to(tx, speed, bounds)
            p.face(self.net_x)
            close = abs(p.cx - tx) < p.w * 0.8
            if p.on_ground and t_left <= t_rise + 0.04 and (close or t_left < t_rise * 0.6):
                p.jump(-math.sqrt(2 * gp * rise))
            if p.touches(b, b.r * 1.2):
                self._pet_touch(p, "spike")

    def _pet_touch(self, p, step):
        b = self.ball
        self.plan.pop(0)
        self.serve_air = None
        self._last_actor = p
        self.actor = None              # el próximo toque lo hace OTRA mascota
        p.cool = 6
        p.win._squash(1.1, 0.9)
        b.y = min(b.y, p.y - b.r * 0.4)
        if step == "receive":
            self._send(self.net_x + self.W * 0.12, self.net_top - self.H * 0.22)
        elif step == "set":
            self._set_for_spike(p)
        elif step == "return":
            self._send(self._weak_spot(self.W * 0.08, self.net_x - self.W * 0.1),
                       self.net_top - self.H * random.uniform(0.15, 0.28))
        elif step == "spike":
            self._do_spike(p)
        if not self.plan:
            self.actor = None

    def _spike_point(self):
        return self.net_x + self.W * 0.06, self.net_top - self.H * 0.13

    def _set_for_spike(self, setter):
        """El armado sube y cae en el punto de remate en ~1,5 s: ese es tu
        tiempo para decidir bloquear o recibir mientras la rematadora corre y
        salta."""
        b = self.ball
        tx, ty = self._spike_point()
        want = WINDUP_S / DT
        apex = min(ty, b.y) - self.H * 0.05
        for _ in range(40):
            vx, vy, t = ballistic(b.x, b.y, tx, ty, apex, self.g)
            if t >= want:
                break
            apex -= self.H * 0.02
        b.vx, b.vy = vx, vy
        others = [r for r in self.rivals if r is not setter] or self.rivals
        spiker = min(others, key=lambda r: abs(r.cx - tx))
        # casi siempre remate fuerte; la finta se decide al pegar (_do_spike)
        self.windup = {"until": self.st + t * DT, "p": spiker, "block_q": None, "kind": "power"}
        self.actor = spiker

    def _do_spike(self, p):
        self.windup = None
        b, s = self.ball, self.S
        # finta lista: si tu ayudante subió a bloquear, o tu cursor espera al
        # fondo, a veces la deja caer suave justo detrás de la red
        h = self.helper
        blocking = h is not None and not h.on_ground and abs(h.cx - self.net_x) < self.W * 0.15
        deep = self.mouse is not None and self.mouse[0] < self.net_x - self.W * 0.3
        # la finta es la excepción (sorprende porque casi siempre rematan
        # fuerte) y nunca dos seguidas
        feint = 0.04 + (0.16 * self.lv["skill"] if blocking else 0) + (0.08 * self.lv["skill"] if deep else 0)
        kind = "feint" if not self.last_feint and chance(feint) else "power"
        self.last_feint = kind == "feint"
        self.last_spike = True
        self.spike_live = True          # remate en el aire (hasta que cruce o lo bloqueen)
        p.win._lean_to(12 if p.win._facing_left else -12)
        p.win._squash(1.15, 0.85)
        if kind == "power":
            tx = self._weak_spot(self.W * 0.06, self.net_x - self.W * 0.1)
            self._smash(tx, -1, random.uniform(12, 16) / self.lv["power"])
            self.say(tr("¡Remate!"), 0.8, (1, 0.5, 0.5), x=b.x, y=b.y - 50 * s, size=0.7)
        else:
            self._feint(-1)
            self.say(tr("¡Finta!"), 0.9, (1, 0.8, 0.4), x=b.x, y=b.y - 50 * s, size=0.7)

    def _feint(self, d):
        """Finta: un globito suave por encima del bloqueo que cae en un hueco
        del campo rival (d = -1 hacia tu campo, +1 hacia el de ellas)."""
        b = self.ball
        if d < 0:
            tx = self._weak_spot(self.net_x - self.W * 0.3, self.net_x - self.W * 0.07)
        else:
            far = self.net_x + self.W * 0.3
            tx = max((self.net_x + self.W * random.uniform(0.07, 0.3) for _ in range(8)),
                     key=lambda x: min(abs(x - p.cx) for p in self.rivals)) if self.rivals else far
        # sube claramente por encima de la cinta (y de las manos del bloqueo)
        apex = min(b.y, self.net_top) - self.H * random.uniform(0.1, 0.16)
        self._send(tx, max(b.r * 3, apex))

    # ── bloqueos en la red ────────────────────────────────────────────────
    BLOCK_TOP = 1.0     # en el bloqueo, la cabeza sube a la cinta − 1 alto de mascota
    HANDS = 0.4         # y los brazos estirados tapan otro 40 % por encima

    def _block_rise(self, p):
        return max(6.0, p.floor_top - (self.net_top - p.h * self.BLOCK_TOP))

    def _block_jump(self, p):
        """Salto alto de bloqueo: las manos bien por encima de la cinta."""
        gp = 1.3 * self.S
        p.jump(-math.sqrt(2 * gp * self._block_rise(p)))

    def _block_hands(self, p, b):
        """¿El balón choca con quien bloquea (cuerpo + brazos estirados)?"""
        if p.on_ground or abs(p.cx - self.net_x) > p.w * 1.2:
            return False
        return p.x - b.r <= b.x <= p.x + p.w + b.r \
            and p.y - p.h * self.HANDS - b.r <= b.y <= p.y + p.h * 0.7

    def _soft_touch(self, b, direction):
        """El bloqueo roza el balón: sigue hacia el campo de quien bloquea,
        frenado y subiendo un poco (fácil de levantar). No cuenta como toque."""
        b.vx = direction * max(1.5 * self.S, abs(b.vx) * 0.3)
        b.vy = -random.uniform(4, 7) * self.S
        b.x = self.net_x + direction * (self.net_w / 2 + b.r + 1)
        self.say(tr("¡Toque de bloqueo!"), 0.8, (0.9, 0.9, 0.6), x=self.net_x,
                 y=self.net_top - 60 * self.S, size=0.6)

    def _rival_block(self, b):
        """La rival más cerca de la red va al bloqueo: se planta en la red
        cuando el balón está alto cerca de ella en tu campo, o cuando tu
        ayudante va a rematar (3er toque de tu equipo), y salta calculando
        cuándo llegará el remate a la red (o contra un empujón fuerte)."""
        if not self.rivals or getattr(self, "block_tried", False) or self.serving:
            return
        h = self.helper
        near_net = b.x > self.net_x - self.W * 0.2 and b.y < self.net_top
        fast = b.vx > 2 * self.S and b.x > self.net_x - self.W * 0.14 and b.y < self.net_top + b.r
        coming = h is not None and self.touches == 2 and self.last_toucher == "you"
        if not (near_net or fast or coming):
            return
        p = min(self.rivals, key=lambda r: abs(r.cx - self.net_x))
        p.run_to(self.net_x + self.net_w + p.w * 0.5, 9 * self.S * self.lv["speed"] * p.k,
                 (self.net_x + self.net_w, self.W))
        p.face(self.net_x)
        gp = 1.3 * self.S
        rise = self._block_rise(p)
        t_p = math.sqrt(2 * rise / gp)                         # ticks hasta su punto alto
        if p.on_ground:
            if h is not None and not h.on_ground and (coming or abs(h.cx - self.net_x) < self.W * 0.15):
                # lee el remate: ticks hasta que tu ayudante pegue + vuelo hasta la red
                t_hit = max(0.0, -h.vy / gp)
                gap = max(0.0, self.net_x - h.cx)
                travel = 15.0 * gap / max(1.0, gap + self.W * 0.25)
                if t_hit + travel <= t_p:
                    self._block_jump(p)
            elif fast and (self.net_x - b.x) / max(1.0, b.vx) <= t_p:
                self._block_jump(p)
        if b.vx > 0 and self._block_hands(p, b):
            self.block_tried = True
            self.you_locked = False
            r = random.random()
            full = self.lv["block"]
            if r < full:
                # el bloqueo rival te devuelve el balón: tu equipo empieza de
                # nuevo con 3 toques (el siguiente es el PRIMERO)
                self.touches = 0
                self.last_toucher = None
                self._pushing = False
                b.x = self.net_x - self.net_w - b.r
                b.vx = -abs(b.vx) * 0.55 - 2 * self.S
                b.vy = abs(b.vy) * 0.3 + 3 * self.S
                p.win._squash(1.1, 0.9)
                self.say(tr("¡Bloqueo!"), 0.9, (1, 0.6, 0.5), x=self.net_x + 40 * self.S,
                         y=self.net_top - 60 * self.S, size=0.7)
            elif r < full + 0.35:
                self._soft_touch(b, +1)          # lo toca y pasa suave a su campo

    def _try_dive(self, p, bounds, success):
        """Si el balón va a caer donde p no llega corriendo, se lanza en
        plancha (con probabilidad `success` de que le salga bien)."""
        b = self.ball
        if b.vy <= 0 or p.diving or not p.on_ground:
            return False
        land, ticks = self._predict()
        dist = abs(land - p.cx)
        run_ticks = dist / max(1.0, 7.0 * self.S * p.k)
        if run_ticks <= ticks or dist > self.W * 0.3 or ticks > 26:
            return False
        if not chance(success):
            return False
        return p.dive(land, ticks - 2, bounds)

    def _dive_too(self, p, cands, bounds):
        """Balón difícil: otra rival también se lanza en plancha (las dos van
        a por él; la que llegue lo salva)."""
        self.second_diver = None
        others = [o for o in cands if o is not p and o.on_ground and not o.diving]
        if not others or not chance(self.lv["dive"] * 0.75):
            return
        land, ticks = self._predict()
        q = min(others, key=lambda o: abs(o.cx - land))
        if abs(q.cx - land) > self.W * 0.3:
            return
        if q.dive(land, ticks - 2, bounds):
            self.second_diver = q

    def _move_pets_idle(self, skip=None):
        """Sin balón en su campo: vuelven a su posición."""
        n = len(self.rivals)
        for i, p in enumerate(self._order()):
            if p is skip:
                continue
            home = self.net_x + (i + 0.6) * (self.W / 2) / (n + 0.6)
            p.run_to(home, 4 * self.S * p.k, (self.net_x + self.net_w, self.W))
            p.face(self.ball.x)

    # ── tu ayudante: recibe, arma y remata ────────────────────────────────
    def _helper(self, b):
        h = self.helper
        sp = 7.0 * self.S * self.lv["speed"] * h.k        # juega al nivel de las rivales
        bounds = (0, self.net_x - self.net_w)
        if self.serving:
            # durante un saque: ni se toca el propio ni se bloquea el rival
            h.run_to(self.W * 0.25, sp * 0.6, bounds)
            h.face(b.x)
            return
        mine = b.x < self.net_x and self.state == "rally"
        tx, ty = self.net_x - self.W * 0.06, self.net_top - self.H * 0.06
        # ellas arman o rematan: tu ayudante salta a bloquear en la red
        attack = self.windup is not None or (self.spike_live and b.vx < 0 and not mine)
        if attack and self.state == "rally":
            spot = self.net_x - self.net_w - h.w * 0.5
            left = max(0.1, (self.windup["until"] - self.st) if self.windup else 0.1)
            need = abs(spot - h.cx) / (left / DT)
            h.run_to(spot, max(sp * 1.4, need * 1.3), bounds)
            h.face(self.net_x)
            # salta anticipando el golpe (como un bloqueador de verdad)
            w = self.windup
            # salta para llegar arriba a la vez que la rematadora
            gp = 1.3 * self.S
            rise = self._block_rise(h)
            t_h = math.sqrt(2 * rise / gp)                     # ticks hasta su punto más alto
            timing = False
            if w is not None and not w["p"].on_ground:
                t_sp = max(0.0, -w["p"].vy / gp)                # ticks hasta el de la rematadora
                timing = t_sp <= t_h
            near = abs(b.x - self.net_x) < self.W * 0.1 and b.y < self.net_top + b.r and b.vx < 0
            if h.on_ground and (timing or near) and abs(h.cx - spot) < h.w * 1.5:
                self._block_jump(h)
            if h.cool == 0 and b.vx < 0 and self._block_hands(h, b):
                h.cool = 20
                self.you_locked = False
                r = random.random()
                full = self.lv["block"]           # mismo bloqueo que las rivales
                if r < full:
                    b.x = self.net_x + self.net_w + b.r
                    b.vx = abs(b.vx) * 0.55 + 2 * self.S
                    b.vy = abs(b.vy) * 0.3 + 3 * self.S
                    self.hard_hit = True
                    self.last_spike = False
                    self.spike_live = False
                    self.say(tr("¡Bloqueo de tu ayudante!"), 1.0, (0.6, 0.9, 1),
                             x=h.cx, y=h.y - 30 * self.S, size=0.6)
                elif r < full + 0.35:
                    self.spike_live = False
                    self._soft_touch(b, -1)      # lo toca y pasa suave a tu campo
            return
        if not mine:
            # balón en su campo: espera adelantada, lista para ir al bloqueo
            h.run_to(self.net_x - self.W * 0.16, sp * 0.8, bounds)
            h.face(b.x)
            return
        # 3er toque (tú le diste el 2º) con el balón por encima de su cabeza:
        # ¡remate! Nunca remata de primera ni de segunda.
        attackable = self.touches == 2 and self.last_toucher == "you" \
            and b.y < h.floor_top - h.h * 0.1 and b.x > self.W * 0.08
        if attackable:
            land = self._land_x()
            # carrera de aproximación hacia donde baja el balón, pegada a la red
            aim = min(land, self.net_x - self.net_w - h.w * 0.4)
            h.run_to(aim, sp * 1.4, bounds)
            h.face(self.net_x)
            gp = 1.3 * self.S
            rise = max(4.0, h.floor_top - (b.y + b.r * 0.5))
            t = self._t_to_y(b.y + 1) if b.vy > 0 else None
            if h.on_ground and abs(b.x - h.cx) < h.w * 1.2 and b.vy > -2 \
                    and (t is None or t < math.sqrt(2 * rise / gp) * DT + 0.1):
                h.jump(-math.sqrt(2 * gp * rise))     # salta lo que haga falta
            if h.cool == 0 and not h.on_ground and h.touches(b, b.r * 1.1):
                h.cool = 16
                if self._touch("helper"):
                    self._helper_attack(h)
            return
        # balón que baja en tu campo: juega a 3 toques contigo, sin tocar dos
        # veces seguidas (si el último toque fue suyo, te deja el balón a ti)
        if b.vy > 0 and self.last_toucher != "helper" and self.touches < 3 \
                and abs(self._land_x() - h.cx) < self.W * 0.36:
            if not self._try_dive(h, bounds, self.lv["dive"]):
                h.run_to(self._land_x(), sp, bounds)
            h.face(b.x)
            if h.cool == 0 and h.touches(b, b.r * (1.3 if h.diving else 0.9)):
                if h.diving:
                    self.say(tr("¡Plancha!"), 0.8, (0.6, 0.9, 1), x=h.cx, y=h.y - 30 * self.S, size=0.6)
                h.cool = 12
                h.win._squash(1.1, 0.9)
                if not self._touch("helper"):
                    return
                say = lambda t: self.say(t, 0.8, (0.6, 0.9, 1), x=h.cx, y=h.y - 30 * self.S, size=0.6)
                if self.touches == 1:
                    # recepción: te la pasa a ti, cerca de tu cursor, a media altura
                    mx = self.mouse[0] if self.mouse else self.W * 0.3
                    px = min(max(mx, self.W * 0.12), self.net_x - self.W * 0.18)
                    self._send(px, self.net_top - self.H * 0.12, self.F - self.H * 0.32)
                    say(tr("¡Tuya!"))
                elif self.touches == 2:
                    # armado: alto junto a la red para que remates tú
                    self._send(tx, self.net_top - self.H * 0.3, ty)
                    say(tr("¡Te la armo!"))
                else:
                    # 3er toque desde abajo: lo pasa fuerte a un hueco
                    self.hard_hit = True
                    self._drive(self._open_spot(), random.uniform(18, 24) / self.lv["power"])
                    say(tr("¡Al otro lado!"))
            return
        h.run_to(self.W * 0.25, sp * 0.6, bounds)
        h.face(b.x)

    def _helper_attack(self, h):
        """Remate de tu ayudante, tan fuerte como el de las rivales. Lista: si
        una rival sube a bloquear delante, a veces finta por encima."""
        s = self.S
        h.win._lean_to(-12 if h.win._facing_left else 12)
        h.win._squash(1.15, 0.85)
        blocker = any(not p.on_ground and abs(p.cx - self.net_x) < self.W * 0.12
                      for p in self.rivals)
        if blocker and not self.helper_feint and chance(0.12):
            self.helper_feint = True
            self._feint(+1)
            self.say(tr("¡Finta!"), 0.9, (0.6, 0.9, 1), x=h.cx, y=h.y - 40 * s, size=0.7)
            return
        self.helper_feint = False
        self.hard_hit = True
        self._smash(self._open_spot(), +1, random.uniform(12, 16) / self.lv["power"])
        self.say(tr("¡Remate de tu ayudante!"), 1.0, (0.6, 0.9, 1),
                 x=h.cx, y=h.y - 30 * s, size=0.6)

    # ── dibujo ────────────────────────────────────────────────────────────
    # ── ayuda ─────────────────────────────────────────────────────────────
    def todo(self):
        b = self.ball
        if self.state == "serve_you":
            return "serve"
        falling = self.state == "rally" and b.x < self.net_x and b.vy > 0 and not self.you_locked
        return "hit" if falling and self.serving != "you" else None

    def ball_team(self):
        return "you" if self.server_you else "pets"

    def signs(self):
        return self._sides(self.state == "rally")

    # ── dibujo ────────────────────────────────────────────────────────────
    def draw_field(self, cr):
        s = self.S
        x, top = self.net_x, self.net_top
        mh = max(60 * s, (self.F - top) * 0.35)        # alto de la malla
        # poste fino del piso hasta la cinta
        cr.set_source_rgba(0.75, 0.77, 0.82, 0.95)
        cr.rectangle(x - 1.5 * s, top, 3 * s, self.F - top)
        cr.fill()
        # malla: una franja fina y oscura colgada de la cinta (sin cuadritos)
        cr.set_source_rgba(0.1, 0.11, 0.16, 0.8)
        cr.rectangle(x - 2.5 * s, top, 5 * s, mh)
        cr.fill()
        # cinta blanca arriba
        cr.set_source_rgba(1, 1, 1, 0.98)
        cr.rectangle(x - 3 * s, top - 2 * s, 6 * s, 5 * s)
        cr.fill()
        # campo rival: zona prohibida para tu cursor
        cr.set_source_rgba(1, 0.4, 0.5, 0.05)
        cr.rectangle(x + self.net_w / 2, 0, self.W - x, self.F)
        cr.fill()
        # mitades
        cr.set_source_rgba(0.45, 0.8, 1, 0.8)
        cr.rectangle(0, self.F - 4, x, 4)
        cr.fill()
        cr.set_source_rgba(1, 0.55, 0.7, 0.8)
        cr.rectangle(x, self.F - 4, self.W - x, 4)
        cr.fill()

    def draw_extra(self, cr):
        if self.serve_air or self.serving or self.state in ("serve_you", "serve_pet"):
            # durante el saque: paredes y techo prohibidos
            t = 4 * self.S
            cr.set_source_rgba(1, 0.45, 0.5, 0.35)
            cr.rectangle(0, 0, t, self.F)
            cr.rectangle(self.W - t, 0, t, self.F)
            cr.rectangle(0, 0, self.W, t)
            cr.fill()
