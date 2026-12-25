"""
«Jugar»: los cinco deportes y los juegos rápidos.

Cada deporte enseña con una escena cómo se juega y empieza con un solo botón.
Los equipos, el tiempo y la dificultad están un clic más adentro y se recuerdan.
"""
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Graphene, Gsk, Gtk  # noqa: E402

from .. import settings, sports  # noqa: E402
from ..core.companion import cfg  # noqa: E402
from ..i18n import N_, tr  # noqa: E402
from ..mainloop import when_free  # noqa: E402
from . import game_scenes as gs  # noqa: E402
from . import kit, pet_bits  # noqa: E402
from .previews import TICK_MS, Previews  # noqa: E402

SLOW = 1000 / TICK_MS            # cuadros por segundo de los dibujos pequeños

TEAMS = (("rival", N_("Rival")), ("mine", N_("Contigo")), ("out", N_("No juega")))
HELPS = {"football": N_("Elige de 1 a 4 rivales. Otra puede jugar contigo y defender tu arco."),
         "pingpong": N_("Elige de 1 a 4 rivales. Otra puede jugar contigo, en pareja."),
         "tennis": N_("Elige de 1 a 4 rivales. Otra puede jugar contigo, en pareja.")}
GOALS = {"football": N_("A 10 goles"), "pingpong": N_("Un juego a 11"), "tennis": N_("Un set")}
LEVELS = {"easy": (N_("Fácil"), N_("Juegan despacio y fallan bastante.")),
          "medium": (N_("Medio"), N_("Juegan bien, pero se les puede ganar.")),
          "hard": (N_("Difícil"), N_("Son rápidas y casi no fallan."))}
QUICK = (
    ("ball", N_("Lanzar una pelota"), N_("Cae una pelota y tus mascotas corren detrás. Arrástrala y suéltala "
                                         "con impulso para lanzarla. Con un clic le das un golpecito."), N_("Lanzar")),
    ("yarn", N_("Lanzar un ovillo"), N_("Bota poco y se para enseguida. Se juega igual que con la pelota."), N_("Lanzar")),
    ("tidy", N_("Guardar los juguetes"), N_("Se van todos. Si quieres guardar solo uno, hazle doble clic."), N_("Guardarlos")),
    ("tag", N_("Que se persigan"), N_("Una corre detrás de la otra. Cuando la pilla, cambian. Tú solo miras."), N_("Empezar")),
    ("hide", N_("Jugar a las escondidas"), N_("Una cuenta hasta tres y la otra se mete detrás de una ventana. Tú solo miras."),
     N_("Empezar")),
)


class _SceneLayout(Gtk.LayoutManager):
    """Una escena, siempre 16:9, a todo lo ancho; si hay un segundo hijo (el
    texto) va a su derecha o, con `narrow`, debajo."""
    __gtype_name__ = "AnimaGameSceneLayout"
    low, side, gap, narrow = 130, 0, 0, False

    def _pic(self, width):
        w = min(width, 480) if self.narrow else width - self.side - self.gap
        return w, round(w * gs.H / gs.W)

    def do_get_request_mode(self, _w):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, w, orientation, for_size):
        if orientation == kit.H:
            n = max(self.low, self.side) if self.narrow else self.low + self.side + self.gap
            return n, n, -1, -1
        width = max(for_size, self.low + self.side + self.gap)
        n = self._pic(width)[1]
        if self.side:
            text = w.get_last_child().measure(kit.V, width if self.narrow else self.side)[1]
            n = n + self.gap + text if self.narrow else max(n, text)
        return n, n, -1, -1

    def do_allocate(self, w, width, height, _baseline):
        pw, ph = self._pic(width)
        spots = [((width - pw) // 2, 0, pw, ph) if self.narrow else (0, (height - ph) // 2, pw, ph)]
        if self.side:
            spots.append((0, ph + self.gap, width, height - ph - self.gap) if self.narrow
                         else (pw + self.gap, 0, self.side, height))
        for c, (x, y, cw, ch) in zip(kit.children(w), spots):
            c.measure(kit.H, -1)
            c.allocate(cw, ch, -1, Gsk.Transform().translate(Graphene.Point().init(x, y)))


def _scene(draw, still, fps, low=130, text=None):
    area = kit.Scene(draw, gs.W, gs.H, still=still, fps=fps)
    area.set_content_width(0)
    area.set_content_height(0)
    box = Gtk.Box()
    lay = _SceneLayout()
    lay.low = low
    box.set_layout_manager(lay)
    box.append(area)
    if text is not None:
        lay.side, lay.gap = 320, 26
        box.append(text)
    return box


def _seg(options, current, cb):
    """Botones pegados, uno elegido. Devuelve la tira y sus botones."""
    box, all_ = Gtk.Box(spacing=2), {}
    box.add_css_class("seg")
    for key, name in options:
        b = Gtk.ToggleButton(label=name, group=next(iter(all_.values()), None), active=key == current)
        b.connect("toggled", lambda b, k=key: b.get_active() and cb(k))
        all_[key] = b
        box.append(b)
    return box, all_


class PlayPage(kit.Page):
    def __init__(self, app, shell):
        super().__init__(app, shell, tr("Jugar"), tr("Elige un juego. Antes de empezar verás cómo se juega."), width=1240)
        self._previews = Previews(shell.win)
        self._sport, self._more, self._watch = None, False, 0
        self._body = Gtk.Box(orientation=kit.V, spacing=22)
        self.box.append(self._body)

    # ── página ──────────────────────────────────────────────────────────
    def opened(self, sport=None):
        self._open(sport if sport in gs.RULES else None)

    def closed(self):
        self._previews.clear()
        self.shell.win.set_default_widget(None)
        if self._watch:
            GLib.source_remove(self._watch)
            self._watch = 0

    def refresh(self):
        if self.shell.place == "play":
            self._fill()

    def set_narrow(self, narrow):
        if self._sport:
            self._split.get_layout_manager().narrow = bool(narrow)
            self._split.queue_resize()

    def _open(self, sport):
        self._sport, self._more = sport, False
        self._fill()
        self.scroller.get_vadjustment().set_value(0)

    def _show_list(self):
        self._open(None)

    def _fill(self):
        self._previews.clear()
        while (c := self._body.get_first_child()) is not None:
            self._body.remove(c)
        self.shell.win.set_default_widget(None)
        self.head.set_visible(self._sport is None)
        if self._sport:
            self.shell.set_back(tr("Todos los juegos"), self._show_list)
            self._build_sport()
        else:
            self.shell.set_back(None)
            self._build_list()

    def _missing(self):
        """Si no hay con quién jugar, el aviso con el botón que lo arregla."""
        life = [a for a in self.app.library.animations.values() if pet_bits.kind(a) == "life"]
        comp = self.app.companion
        if not life:
            return kit.notice(tr("Para jugar necesitas una mascota con vida, y todavía no tienes ninguna."),
                              tr("Buscar una"), lambda: self.shell.go("discover"))
        if not self._pets():
            return kit.notice(tr("Para jugar hace falta una mascota con vida en el escritorio, y están todas apagadas."),
                              tr("Encender una"), lambda: self.shell.go("pets"))
        if comp is not None and comp.dnd:
            return kit.notice(tr("Tus mascotas están escondidas por «No molestar»."),
                              tr("Mostrarlas") if comp.dnd_manual else None,
                              lambda: (comp.set_dnd_manual(False), self._fill()))
        return None

    def _pets(self):
        return [a for a in self.app.library.animations.values() if pet_bits.kind(a) == "life" and a.get("on_desktop")]

    # ── todos los juegos ────────────────────────────────────────────────
    def _build_list(self):
        note = self._missing()
        if note is not None:
            self._body.append(note)
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, valign=Gtk.Align.START,
                           min_children_per_line=2, max_children_per_line=5, column_spacing=14, row_spacing=14)
        for key in gs.RULES:
            flow.append(Gtk.FlowBoxChild(focusable=False, child=self._card(key)))
        self._body.append(flow)
        self._body.append(kit.group(tr("Juegos rápidos"), *(self._quick_row(*q) for q in QUICK)))

    def _card(self, key):
        def small(cr, t, w, h):
            gs.SCENES[key](cr, t, w, h, labels=False)
        v = Gtk.Box(orientation=kit.V, spacing=5)
        v.append(_scene(small, gs.STILL[key], SLOW))
        v.append(kit.label(tr(sports.SPORTS[key][1]), "opt-title", center=True, chars=14))
        v.append(kit.label(tr(gs.RULES[key][0]), "dim-label", center=True, chars=14))
        b = Gtk.Button(child=v)
        b.add_css_class("opt-card")
        b.add_css_class("game-card")
        b.connect("clicked", lambda _b: self._open(key))
        return b

    def _quick_row(self, key, title, text, action):
        pic = _scene(gs.QUICK[key], gs.QUICK_STILL[key], SLOW, 144)
        return kit.row(tr(title), tr(text), kit.button(tr(action), lambda: self._quick(key)), start=pic)

    def _quick(self, key):
        comp, done = self.app.companion, None
        if sports.current() is not None:
            return self.shell.toast(tr("Primero termina el partido."))
        if comp is None:
            return self.shell.toast(tr("Ahora no se puede lanzar. Prueba en un momento."))
        if key == "tidy":
            comp.clear_toys()
            done = tr("Juguetes guardados.")
        elif key in ("ball", "yarn"):
            done = comp.throw_toy(key) and tr("¡Ahí va! Agárrala tú también.")
        elif comp.start_game(key):
            done = tr("¡Ya están jugando! Míralas en tu escritorio.")
        self.shell.toast(done or self._why_not(key))

    def _why_not(self, key):
        """Por qué no pudo empezar un juego rápido."""
        comp = self.app.companion
        pets = comp.pets()
        free = [w for w in pets if w.is_awake() and not w.is_busy()]
        if key in ("ball", "yarn"):
            return tr("Ahora no se puede lanzar. Prueba en un momento.")
        if len(pets) < 2:
            return tr("Para esto hacen falta dos mascotas con vida en el escritorio.")
        if len(free) < 2:
            return tr("Ahora están dormidas u ocupadas. Prueba en un momento.")
        if comp._pick_pair(free) is None:
            return tr("Tienen que estar las dos en la misma pantalla.")
        return tr("Para esconderse necesitan una ventana que llegue hasta abajo de la pantalla. "
                  "Abre una y prueba otra vez.")

    # ── un deporte ──────────────────────────────────────────────────────
    def _build_sport(self):
        key = self._sport
        self._body.append(kit.label(tr(sports.SPORTS[key][1]), "page-title"))
        side = Gtk.Box(orientation=kit.V, spacing=16, valign=Gtk.Align.CENTER)
        self._lines = []
        for i in range(3):
            pic = Gtk.DrawingArea(content_width=44, content_height=44, valign=Gtk.Align.CENTER)
            pic.set_draw_func(lambda _a, cr, w, _h, i=i: gs.icon(cr, i, key, w))
            r = Gtk.Box(spacing=14)
            r.append(pic)
            lbl = kit.label("", "game-rule", chars=20)
            lbl.set_hexpand(True)
            r.append(lbl)
            self._lines.append(lbl)
            side.append(r)
        self._split = _scene(gs.SCENES[key], gs.STILL[key], 13, 190, side)
        self._body.append(self._split)
        self.set_narrow(self._narrow)
        self._recall()
        note = self._missing()
        if note is None and not sports.supported():
            note = kit.notice(tr("Los deportes aún no están disponibles en este sistema."))
        if note is not None:                       # sin con quién jugar no hay botón que valga
            self._go = None
            self._body.append(note)
            self._update()
            return
        self._go = kit.button(tr("¡Jugar!"), self._play, icon="play", css=("pill", "suggested-action", "game-go"))
        side.append(self._go)
        self._info = kit.label("", "game-info", center=True, chars=20)
        side.append(self._info)
        title = kit.label(tr("Equipos, tiempo y dificultad"), "section-head", wrap=False)
        title.set_margin_start(6)
        more = Gtk.Expander(expanded=self._more, child=self._options(), label_widget=title)
        more.connect("notify::expanded", lambda e, _p: setattr(self, "_more", e.get_expanded()))
        self._body.append(more)
        self._update()
        self.shell.win.set_default_widget(self._go)              # Enter = ¡Jugar!
        when_free(lambda go=self._go: go.get_mapped() and go.grab_focus())

    def _recall(self):
        """Lo elegido la última vez, con las que están ahora en el escritorio
        (y, si no queda ninguna rival, las dos primeras)."""
        ids = [a["id"] for a in self._pets()]
        mine = cfg("sport_helper_id") if len(ids) > 1 and cfg("sport_helper_id") in ids else ""
        rivals = [i for i in cfg("sport_rival_ids") or [] if i in ids and i != mine] or [i for i in ids if i != mine][:2]
        self._team = {i: "mine" if i == mine else "rival" if i in rivals else "out" for i in ids}
        time = f"time:{cfg('sport_minutes')}" if cfg("sport_mode") == "time" else ""
        self._time = time if time in ("time:5", "time:10") else "points:10"
        self._level = cfg("sport_difficulty") if cfg("sport_difficulty") in LEVELS else "medium"

    def _options(self):
        key, pets, rows, self._teams = self._sport, self._pets(), [], {}
        for a in pets:
            seg = None
            if len(pets) > 1:
                seg, self._teams[a["id"]] = _seg([(k, tr(n)) for k, n in TEAMS], self._team[a["id"]],
                                                 lambda k, aid=a["id"]: self._set_team(aid, k))
            rows.append(kit.row(a.get("name", ""), None, seg,
                                start=pet_bits.picture(self._previews, self.app.library, a, 52)))
        text = (tr("Solo hay una con vida en el escritorio: será tu rival. Enciende más para hacer equipos.")
                if len(pets) == 1 else tr(HELPS.get(key, N_("Elige de 1 a 4 rivales. Otra puede jugar contigo y ayudarte."))))

        def pick(name):
            return lambda k: (setattr(self, name, k), self._update())
        times = (("points:10", tr(GOALS.get(key, N_("A 10 puntos")))), ("time:5", tr("5 minutos")), ("time:10", tr("10 minutos")))
        levels = [(k, tr(n)) for k, (n, _t) in LEVELS.items()]
        level = kit.row(tr("Dificultad"), " ", _seg(levels, self._level, pick("_level"))[0])
        self._level_text = level.get_first_child().get_last_child()
        box = Gtk.Box(orientation=kit.V, spacing=18, margin_top=14)
        box.append(kit.group(None, *rows, text=text))
        box.append(kit.group(None, kit.row(tr("Duración"), None, _seg(times, self._time, pick("_time"))[0]), level))
        return box

    def _set_team(self, aid, team):
        self._team[aid] = team
        if team == "mine":                         # contigo juega solo una
            for other, t in list(self._team.items()):
                if t == "mine" and other != aid:
                    self._teams[other]["out"].set_active(True)
        self._update()

    def _side(self, team):
        return [i for i, t in self._team.items() if t == team]

    def _update(self):
        """Pone al día las frases, el resumen y si se puede empezar."""
        mode, n = self._time.split(":")
        for lbl, text in zip(self._lines, gs.rules(self._sport, mode, n, n)):
            lbl.set_text(text)
        if self._go is None:
            return
        self._level_text.set_text(tr(LEVELS[self._level][1]))
        rivals, mine = self._side("rival"), self._side("mine")
        ok = 1 <= len(rivals) <= sports.MAX_RIVALS
        self._go.set_sensitive(ok)
        if not ok:
            return self._say(tr("Como máximo 4 rivales.") if rivals else tr("Elige al menos una mascota rival."), True)
        name = {a["id"]: a.get("name", "") for a in self._pets()}
        parts = [tr("Contra {names}", names=", ".join(name[i] for i in rivals))]
        parts += [tr("Contigo: {names}", names=name[i]) for i in mine]
        self._say(" · ".join(parts + [tr(LEVELS[self._level][0])]))

    def _say(self, text, bad=False):
        self._info.set_text(text)
        (self._info.add_css_class if bad else self._info.remove_css_class)("bad")

    def _play(self):
        mode, n = self._time.split(":")
        for key, value in (("sport_mode", mode), ("sport_points" if mode == "points" else "sport_minutes", int(n)),
                           ("sport_difficulty", self._level), ("sport_rival_ids", self._side("rival")),
                           ("sport_helper_id", "".join(self._side("mine"))), ("sport_last", self._sport)):
            settings.set_val(key, value)
        match, why = self.app.start_sport(self._sport)
        if match is None:
            return self._say(why or "", True)
        self.shell.win.set_visible(False)          # la cancha es el escritorio entero
        if not self._watch:
            self._watch = GLib.timeout_add(400, self._after)

    def _after(self):
        """La ventana vuelve cuando se deja de jugar."""
        if sports.current() is not None:
            return True
        self._watch = 0
        self.shell.win.present()
        return False
