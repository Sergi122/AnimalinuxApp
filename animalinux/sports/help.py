"""
La ayuda dentro de la cancha. Solo pinta y espera: no toca el balón, las
mascotas, el tanteo ni el azar, y con una tarjeta delante el partido se para.

  - Tarjetas: cómo se juega (al empezar, con cuenta atrás, y con «?») y el final.
  - Letreros: de quién es cada lado, y por qué tu cursor no pasa de su línea.
  - Consejos: si te toca y no haces nada, una frase dice qué hacer. Se va en
    cuanto lo haces y cada vez tarda más en volver.
"""
import math
import time
from types import SimpleNamespace

from .. import settings
from ..i18n import N_, tr
from ..ui import game_scenes as gs
from ..ui.tutorials import stage as st

DARK, WHITE, GOLD = (0.08, 0.06, 0.12), (1, 1, 1), (1, 0.85, 0.3)
YOU, THEY = (0.6, 0.85, 1), (1, 0.7, 0.8)
NAMES = {"football": N_("Fútbol"), "volley": N_("Vóley"), "basket": N_("Básquet"),
         "pingpong": N_("Ping-pong"), "tennis": N_("Tenis")}
FIRST_S, SHORT_S, END_S = 12, 3, 30      # la tarjeta del principio (primera vez y demás) y la del final
HINT_S = 8                               # lo que dura un consejo a la vista


def words(cr, s, x, y, px, color=WHITE, alpha=1.0, outline=True, align=0.5, width=0, bold=True):
    """Texto centrado en vertical en `y`, con borde oscuro para leerse sobre
    cualquier fondo. Se dibuja una vez y luego se copia. Devuelve (ancho, alto)."""
    px = max(8, round(px, 1))
    w, h = st.measure(s, px, bold, width=width)
    e = max(1.5, px / 13) if outline else 0
    m = math.ceil(e) + 2

    def draw(c):
        cx, cy = m + w * align, m + h / 2
        for i in range(14 if outline else 0):
            a = i * st.TAU / 14
            st.text(c, s, cx + e * math.cos(a), cy + e * math.sin(a), px, DARK, bold, align=align, width=width)
        st.text(c, s, cx, cy, px, color, bold, align=align, width=width)
    st.cached(cr, ("words", s, px, color, outline, align, width, bold),
              x - w * align - m, y - h / 2 - m, w + 2 * m, h + 2 * m, draw, alpha)
    return w, h


def inside(x, y, b):
    return b.x <= x <= b.x + b.w and b.y <= y <= b.y + b.h


class Help:
    """Lo que `Match` hereda para explicarse solo."""
    HINTS = {}                # clave → (consejo, segundos sin hacerlo la 1.ª vez, y las demás)
    card = None               # None | "intro" | "rules" | "end"
    hint = None               # (clave, hasta cuándo)
    _frozen, _lost = None, 0.0
    _focus = 0
    _bumps, _bump_at = 0, -9.0

    # ── el reloj del partido ──────────────────────────────────────────────
    def clock(self):
        """Segundos, parados mientras hay una tarjeta delante."""
        return (time.monotonic() if self._frozen is None else self._frozen) - self._lost

    # ── consejos ──────────────────────────────────────────────────────────
    def todo(self):
        """La clave de HINTS de lo que te toca hacer ahora, o None."""

    def did(self):
        """Hiciste algo útil: el consejo sobra."""
        self.hint = None
        self._waited = {}

    def _think(self, now):
        dt, self._thought = min(0.1, now - getattr(self, "_thought", now)), now
        key = self.todo() if now >= self.pause_until else None
        if self.hint and (now > self.hint[1] or key != self.hint[0] and (key or self.hint[0] == "serve")):
            self.hint = None                 # ya se leyó, o ahora toca otra cosa
        if key is None:
            return
        idle = self.__dict__.setdefault("_waited", {})
        told = self.__dict__.setdefault("_told", {})
        idle[key] = idle.get(key, 0) + dt
        _text, first, later = self.HINTS[key]
        n = told.get(key, 0)
        if self.hint is None and idle[key] > (later * 2 ** (n - 1) if n else first):
            self.hint = (key, now + HINT_S)
            told[key], idle[key] = n + 1, 0

    def _bump(self, x, y, side):
        """Tu cursor topó con su límite: se dice por qué, pocas veces."""
        now = self.clock()
        if self._bumps < 3 and now > self._bump_at + 6:
            self._bumps, self._bump_at = self._bumps + 1, now
            self.say(tr("Tu cursor no pasa al lado de las rivales") if side else tr("Tu cursor no sube de esta línea"),
                     2.2, (0.8, 0.88, 1), x=x, y=y + 34 * self.S, size=0.55)

    # ── botones de la cancha ──────────────────────────────────────────────
    def corner_x(self):
        return 14 * self.S

    def _court_buttons(self):
        """«?» y «Salir», donde tu cursor llega siempre: a la izquierda, bajo tu línea."""
        s, x, out = max(self.S, 0.8), self.corner_x(), []
        for text, fn in (("?", self._show_rules), (tr("Salir (Esc)"), self._leave)):
            w = max(34 * s, st.measure(text, 16 * s, True)[0] + 24 * s)
            out.append(SimpleNamespace(text=text, x=x, y=self.limit_y + 12 * s, w=w, h=34 * s, fn=fn))
            x += w + 8 * s
        return out

    def _button_at(self, x, y):
        """El botón que hay ahí; junto al balón gana el balón."""
        if math.hypot(x - self.ball.x, y - self.ball.y) <= self.ball.r + 50 * self.S:
            return None
        return next((b for b in self._court_buttons() if inside(x, y, b)), None)

    def _leave(self):
        self.finish(abandon=True)

    def _show_rules(self):
        if not self.over and self.card is None:
            self._open_card("rules")

    # ── tarjetas ──────────────────────────────────────────────────────────
    def _open_card(self, kind, secs=0):
        now = time.monotonic()
        self.card, self._focus, self._card_t0 = kind, 0, now
        self._card_end = now + secs if secs else None
        if self._frozen is None:
            self._frozen = now
        self._confine(False)                 # con la tarjeta delante, el cursor va suelto
        if self.pitch is not None:
            self.pitch.redraw()

    def _close_card(self):
        """Sigue el partido donde estaba, sin que el salto del cursor cuente como golpe."""
        self._lost += time.monotonic() - self._frozen
        self.card = self._frozen = None
        if self.mouse is not None:
            self._motion(*self.mouse)
        self.mouse_prev, self.mvx, self.mvy = None, 0.0, 0.0
        self._confine()

    def _intro(self):
        """Antes de empezar: larga la primera vez que juegas a esto, corta después."""
        seen = settings.get("sports_seen", [])
        self._open_card("intro", SHORT_S if self.SPORT in seen else FIRST_S)
        if self.SPORT not in seen:
            settings.set_val("sports_seen", [*seen, self.SPORT])

    def _again(self):
        from . import start
        self.stop()
        if start(self.app, self.SPORT, self.opts)[0] is None:
            self.app.show_match_menu(self.SPORT)

    def _change(self):
        self.stop()
        self.app.show_match_menu(self.SPORT)

    def _card_tick(self):
        now, self._frames = time.monotonic(), getattr(self, "_frames", 0) + 1
        if self._card_end and now >= self._card_end:
            if self.card == "end":
                self.stop()
                return False
            self._close_card()
        # la escena se mueve a la mitad de cuadros y, si la pausa es larga, descansa
        moving = self.card != "end" and now - self._card_t0 < 30
        if self._frames % (2 if moving else 15) == 0:
            self.pitch.redraw()
        return True

    def _card_press(self, x, y):
        if time.monotonic() - self._card_t0 < 0.5:
            return                           # el clic que venía de jugar, o un doble clic
        hit = next((b for b in self._plan().buttons if inside(x, y, b)), None)
        if hit:
            hit.fn()
        elif self.card == "intro":
            self._close_card()

    def _card_hover(self, x, y):
        for i, b in enumerate(self._plan().buttons):
            if inside(x, y, b) and i != self._focus:
                self._focus = i
                self.pitch.redraw()

    def _card_key(self, name):
        buttons = self._plan().buttons
        if name == "Escape":
            (self._close_card if self.card == "rules" else self.stop if self.card == "end" else self._leave)()
        elif time.monotonic() - self._card_t0 < 0.5:
            return True                      # la tecla que venía de antes
        elif name in ("Return", "KP_Enter", "space"):
            buttons[self._focus].fn()
        elif name in ("Right", "Down", "Tab", "Left", "Up", "ISO_Left_Tab"):
            step = -1 if name in ("Left", "Up", "ISO_Left_Tab") else 1
            self._focus = (self._focus + step) % len(buttons)
            self.pitch.redraw()
        return True

    def _plan(self):
        """Medidas y contenido de la tarjeta, según lo que ocupan sus textos."""
        k = min(max(self.S, 0.85), self.W / 980, self.H / 660)

        def u(v):
            return round(v * k)
        p = SimpleNamespace(u=u, pad=u(30), lines=[], w=u(920))
        if self.card == "end":
            does = ((tr("Otra vez"), self._again), (tr("Cambiar"), self._change), (tr("Salir"), self.stop))
            p.w, body = u(600), u(214)
        else:
            does = ((tr("¡Empezar ya!"), self._close_card),) if self.card == "intro" else \
                ((tr("Seguir jugando"), self._close_card), (tr("Terminar partido"), self._leave))
            p.scene_w = u(430)
            p.text_x = p.pad + p.scene_w + u(28) + u(54)
            width = p.w - p.text_x - p.pad
            y = 0
            for s in gs.rules(self.SPORT, self.mode, self.target, self.minutes):
                h = max(u(42), st.measure(s, u(19), width=width)[1])
                p.lines.append((s, y, h, width))
                y += h + u(20)
            p.scene_h = round(p.scene_w * gs.H / gs.W)
            p.body = max(p.scene_h, y - u(20))
            body = u(62) + p.body
        wide = [max(u(150), st.measure(t, u(19), True)[0] + u(48)) for t, _fn in does]
        row = sum(wide) + u(14) * (len(wide) - 1)
        p.w = max(p.w, row + 2 * p.pad)
        p.h = p.pad + body + u(26) + u(48) + p.pad
        p.x, p.y = round((self.W - p.w) / 2), round((self.H - p.h) / 2)
        x, p.buttons = p.x + (p.w - row) / 2, []
        for (text, fn), w in zip(does, wide):
            p.buttons.append(SimpleNamespace(text=text, x=x, y=p.y + p.h - p.pad - u(48), w=w, h=u(48), fn=fn))
            x += w + u(14)
        return p

    # ── dibujo ────────────────────────────────────────────────────────────
    def signs(self):
        """[(texto, x, y, de quién)]: lo que dice de quién es cada lado."""
        return ()

    def _sides(self, playing):
        """«Tu lado» y «Su lado» sobre cada mitad, mientras se saca."""
        if playing:
            return ()
        return ((tr("Tu lado"), self.W * 0.25, self.H * 0.47, "you"),
                (tr("Su lado"), self.W * 0.75, self.H * 0.47, "pets"))

    def _draw_help(self, cr):
        """Va debajo del balón, para no taparlo nunca."""
        s = self.S
        for text, x, y, team in self.signs():
            half = st.measure(text, 18 * s, True)[0] / 2 + 15
            st.tag(cr, text, min(max(x, half), self.W - half), y, fill=gs.YOU if team == "you" else gs.THEY,
                   ink=gs.INK, size=18 * s, alpha=0.92)
        mx, my = self.mouse or (-1, -1)
        for b in self._court_buttons():
            hot = inside(mx, my, b)
            st.color(cr, DARK, 0.92 if hot else 0.72)
            st.rrect(cr, b.x, b.y, b.w, b.h, b.h / 2)
            cr.fill_preserve()
            st.color(cr, WHITE, 0.95 if hot else 0.45)
            cr.set_line_width(1.6)
            cr.stroke()
            words(cr, b.text, b.x + b.w / 2, b.y + b.h / 2, b.h * 0.47, outline=False)
        if self.hint is None:
            return
        px, pad = 20 * s, 16 * s
        text = tr(self.HINTS[self.hint[0]][0])
        w, h = st.measure(text, px, True, width=int(self.W * 0.6))
        w, h = w + 3 * pad + 20 * s, h + 1.3 * pad
        x, y = (self.W - w) / 2, self._top() + 118 * s

        def draw(c):
            c.translate(2, 2)
            st.color(c, DARK, 0.9)
            st.rrect(c, 0, 0, w, h, 20 * s)
            c.fill_preserve()
            st.color(c, gs.GOLD)
            c.set_line_width(max(1.5, 2 * s))
            c.stroke()
            st.cursor(c, pad, h / 2 - 11 * s, s=1.05 * s)
            st.text(c, text, pad * 2 + 20 * s, h / 2, px, gs.GOLD, True, align=0, width=int(self.W * 0.6))
        st.cached(cr, ("hint", text, px), x - 2, y - 2, w + 4, h + 4, draw)
        if self.ball_reachable(self.ball):
            st.ring(cr, self.ball.x, self.ball.y, self.ball.r + (9 + 4 * math.sin(self.clock() * 7)) * s,
                    gs.GOLD, max(2, 4 * s), 0.9)

    def _dim(self, cr):
        cr.set_source_rgba(0.02, 0.02, 0.06, 0.6)
        cr.paint()

    def _draw_card(self, cr):
        p, now = self._plan(), time.monotonic()
        u, age = p.u, now - self._card_t0
        end = self.card == "end"

        def still(c):
            """Lo que no se mueve: el papel, los textos y los dibujos."""
            c.translate(8, 8)
            st.panel(c, 0, 0, p.w, p.h, u(24), fill="CARD", line="BORDER2")
            if end:
                return self._still_end(c, p)
            words(c, tr(NAMES[self.SPORT]), p.pad, p.pad + u(18), u(32), outline=False, align=0)
            top = p.pad + u(62) + (p.body - p.lines[-1][1] - p.lines[-1][2]) / 2
            for i, (s, y, h, width) in enumerate(p.lines):
                c.save()
                c.translate(p.text_x - u(54), top + y + (h - u(42)) / 2)
                gs.icon(c, i, self.SPORT, u(42))
                c.restore()
                st.text(c, s, p.text_x, top + y + h / 2, u(19), "TEXT", align=0, width=width)
        st.cached(cr, ("card", self.card, self.SPORT, self.result, tuple(self.score.values()), p.w, p.h,
                       tr(NAMES[self.SPORT]), *(ln[0] for ln in p.lines)),
                  p.x - 8, p.y - 8, p.w + 16, p.h + 16, still)
        if not end:
            cr.save()
            cr.translate(p.x + p.pad, p.y + p.pad + u(62) + (p.body - p.scene_h) / 2)
            st.rrect(cr, 0, 0, p.scene_w, p.scene_h, u(16))
            cr.clip()
            cr.scale(p.scene_w / gs.W, p.scene_h / gs.H)
            gs.SCENES[self.SPORT](cr, min(age, 30))
            cr.restore()
        for i, b in enumerate(p.buttons):
            st.button(cr, b.text, b.x + b.w / 2, b.y + b.h / 2, b.w, b.h, primary=i == 0, size=u(19))
            if i == self._focus and len(p.buttons) > 1:
                st.color(cr, WHITE, 0.95)
                cr.set_line_width(2.5)
                st.rrect(cr, b.x - 4, b.y - 4, b.w + 8, b.h + 8, b.h / 2 + 4)
                cr.stroke()
        if self._card_end is None:
            return
        left = max(0.0, self._card_end - now)
        if end:
            if left < 10:
                words(cr, tr("Se cierra sola en {n} s", n=math.ceil(left)), self.W / 2, p.y + p.h + u(24), u(17))
            return
        # la cuenta atrás, junto al botón
        b, r = p.buttons[-1], u(26)
        cx, cy = b.x + b.w + u(22) + r, b.y + b.h / 2
        st.ring(cr, cx, cy, r, "BORDER2", u(5))
        st.color(cr, gs.GOLD)
        cr.set_line_width(u(5))
        whole = self._card_end - self._card_t0
        cr.new_sub_path()
        cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + st.TAU * left / whole)
        cr.stroke()
        words(cr, str(math.ceil(left)), cx, cy, u(28 if left <= 3 else 22), GOLD if left <= 3 else WHITE, outline=False)

    def _still_end(self, c, p):
        """Quién ganó y con qué marcador."""
        u, cx = p.u, p.w / 2
        text, col = {"win": (tr("¡Ganaste!"), gs.GOLD), "lose": (tr("Ganaron las rivales"), gs.THEY),
                     "draw": (tr("Empate"), "TEXT")}[self.result]
        gs.cup(c, cx, p.pad + u(34), u(36))
        st.text(c, text, cx, p.pad + u(98), u(36), col, True, width=p.w - 2 * p.pad)
        score = f"{self.score['you']} – {self.score['pets']}"
        w = st.measure(score, u(46), True)[0]
        st.text(c, score, cx, p.pad + u(166), u(46), "TEXT", True)
        st.text(c, tr("TÚ"), cx - w / 2 - u(22), p.pad + u(168), u(22), gs.YOU, True, align=1)
        st.text(c, tr("RIVALES"), cx + w / 2 + u(22), p.pad + u(168), u(22), gs.THEY, True, align=0)
