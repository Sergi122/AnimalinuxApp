"""Los juegos, explicados: la página «Jugar» con ninguna, una y varias mascotas,
las frases y escenas de cada juego, y la ayuda en la cancha (tarjetas, reloj
parado, consejos y el porqué de cada punto), que no cambia cómo se juega."""
import random
from types import SimpleNamespace as NS

import pytest

cairo = pytest.importorskip("cairo")
from animalinux import i18n, settings, sports  # noqa: E402
from animalinux.backends import current as backend  # noqa: E402
from animalinux.sports import base, pitch  # noqa: E402
from animalinux.sports.football import Football  # noqa: E402
from animalinux.sports.volley import Volley  # noqa: E402
from animalinux.ui import game_scenes as gs  # noqa: E402
from test_sports_sim import FakeWin  # noqa: E402

SPORTS = list(sports.SPORTS)


def canvas(w=1920, h=1080):
    return cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h))


@pytest.fixture
def saved(monkeypatch):
    data = {}
    monkeypatch.setattr(settings, "get", lambda k, d=None: data.get(k, d))
    monkeypatch.setattr(settings, "set_val", data.__setitem__)
    return data


@pytest.fixture
def court(monkeypatch, saved):
    """Partidos de verdad en una cancha sin ventana, con el reloj a mano."""
    class Pitch:
        dy = 0

        def __init__(self, _app, _monitor, _geo, handlers):
            self.h = handlers

        def present(self):
            pass
        redraw = destroy = present
    now, menu = [100.0], []
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(base, "Clock", NS(get=lambda: NS(every=lambda _ms, _fn: 1, cancel=lambda _i: None)))
    monkeypatch.setattr(base.GLib, "timeout_add", lambda _ms, _fn: 0)
    monkeypatch.setattr(pitch, "PitchWindow", Pitch)
    monkeypatch.setattr(sports, "supported", lambda: True)
    for name in ("warp_cursor", "confine_cursor"):              # que la prueba no mueva el cursor de nadie
        monkeypatch.setattr(backend, name, lambda *_a: None, raising=False)
    pets = {f"p{i}": FakeWin(900 + 200 * i) for i in range(3)}
    app = NS(manager=NS(mascots=pets, borrow=lambda _w: None, give_back=lambda _w: None),
             companion=None, show_match_menu=menu.append)

    def start(sport, **opts):
        random.seed(3)
        m, why = sports.start(app, sport, {"mode": "points", "points": 10, "difficulty": "easy",
                                           "rival_ids": ["p1", "p2"], "helper_id": "p0", **opts})
        assert m is not None, why
        return m

    def wait(m, secs, mouse=None):
        for _ in range(int(secs / 0.033)):
            now[0] += 0.033
            if mouse:
                mouse(m)
            if not m._tick():
                break
    yield NS(start=start, wait=wait, menu=menu, now=now)
    if sports.current() is not None:
        sports.current().stop()


# ── frases y escenas ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("sport", SPORTS)
def test_rules_exist_in_every_language_and_fit_the_mode(sport):
    try:
        i18n.set_language("es")
        spanish = gs.rules(sport)
        assert len(spanish) == 3 and all(spanish)
        assert "5 minutos" in gs.rules(sport, "time", 10, 5)[2]
        for lang in ("en", "pt", "fr", "de", "ja", "zh"):
            i18n.set_language(lang)
            assert all(a and a != b for a, b in zip(gs.rules(sport), spanish)), lang
    finally:
        i18n.set_language("es")


@pytest.mark.parametrize("scene", [*gs.SCENES.values(), *gs.QUICK.values()])
def test_scenes_draw_at_any_moment(scene):
    shots = set()
    for t in (0, 0.7, 2.3, 4.1, 6.9, 30.5):
        cr = canvas(gs.W, gs.H)
        scene(cr, t)
        shots.add(bytes(cr.get_target().get_data()))
    assert len(shots) > 1, "la escena no se mueve"


# ── la cancha ────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("sport", SPORTS)
def test_a_match_from_the_first_card_to_the_last(court, saved, sport):
    m = court.start(sport)
    ball = (m.ball.x, m.ball.y)
    assert m.card == "intro" and saved["sports_seen"] == [sport]
    m._key("Return")
    assert m.card == "intro", "la tecla que abrió el partido no se la salta"
    court.wait(m, 5)
    assert m.card == "intro" and (m.ball.x, m.ball.y) == ball, "mientras se lee no pasa nada"
    m.draw(canvas(), 1920, 1080)
    m._key("Return")
    assert m.card is None and m.clock() - m.t0 < 0.1
    court.wait(m, 3)
    m._key("question")                          # «?» lo para todo
    t, ball = m.clock(), (m.ball.x, m.ball.y)
    court.wait(m, 60)
    m.draw(canvas(), 1920, 1080)
    assert m.card == "rules" and m.clock() == t and (m.ball.x, m.ball.y) == ball
    m._key("Escape")
    assert m.card is None and not m.over
    m.point("you", "¡Prueba!")
    m.draw(canvas(), 1920, 1080)
    m.finish()
    assert m.card == "end" and [b.text for b in m._plan().buttons] == ["Otra vez", "Cambiar", "Salir"]
    m.draw(canvas(), 1920, 1080)
    court.wait(m, 1)
    m._key("Return")                            # otra vez: otro partido, con la entrada corta
    again = sports.current()
    assert m.stopped and again is not m and again._card_end - again._card_t0 == 3
    court.wait(again, 4)
    assert again.card is None, "la cuenta atrás empieza el partido sola"
    again.finish()
    court.wait(again, 1)
    again._key("Right")
    again._key("Return")
    assert court.menu == [sport] and sports.current() is None


def test_the_end_card_closes_by_itself_and_escape_leaves(court):
    m = court.start("football")
    m._key("Escape")
    assert m.stopped and sports.current() is None
    m = court.start("football")
    court.wait(m, 4)
    m.finish()
    court.wait(m, 40)
    assert m.stopped and sports.current() is None


@pytest.mark.parametrize("sport", SPORTS)
def test_help_and_leave_are_where_the_cursor_can_reach(court, sport):
    m = court.start(sport)
    court.wait(m, 13)
    for b in m._court_buttons():
        assert b.y >= m.limit_y and b.x >= 0 and b.x + b.w <= (m.cursor_limit() or m.W)
    m.ball.x, m.ball.y = m.W * 0.45, m.F - 100
    help_, leave = m._court_buttons()
    m._press(help_.x + 5, help_.y + 5, 1)
    assert m.card == "rules"
    m._key("Escape")
    m.ball.x, m.ball.y = leave.x + 5, leave.y + 5
    m._press(leave.x + 5, leave.y + 5, 1)
    assert not m.over, "junto al balón el clic es para el balón"
    m.ball.x = m.W * 0.45
    m._release(0, 0, 1)
    m._press(leave.x + 5, leave.y + 5, 1)
    assert m.stopped


@pytest.mark.parametrize("sport", SPORTS)
def test_an_idle_player_gets_a_hint_and_it_does_not_nag(court, sport):
    m = court.start(sport, mode="time", minutes=99)
    seen = []

    def look(m):
        if m.hint and (not seen or seen[-1] is not m.hint):
            seen.append(m.hint)
    court.wait(m, 13)
    court.wait(m, 150, look)
    assert seen and all(k in m.HINTS for k, _t in seen)
    one = [t for k, t in seen if k == seen[0][0]]
    assert len(one) < 12 and all(b - a > 3.5 for a, b in zip(one, one[1:])), one


def test_the_hint_goes_away_when_you_do_it(court):
    m = court.start("football", mode="time", minutes=99)
    court.wait(m, 13)
    court.wait(m, 30, lambda m: m.hint and setattr(m, "seen", True))
    assert m.seen
    m.hint = ("push", m.clock() + 8)
    m.ball.x, m.ball.y, m.ball.vx, m.pause_until = m.W * 0.4, m.F - m.ball.r, 0, 0
    m.mouse = (m.ball.x - 90, m.ball.y)
    court.wait(m, 0.04)
    m.mouse = (m.ball.x - 20, m.ball.y)
    court.wait(m, 0.04)
    assert m.hint is None and m.ball.vx > 0


@pytest.mark.parametrize("cls", [Football, Volley])
def test_the_help_does_not_change_the_game(monkeypatch, cls):
    """Mismo azar y mismo mouse, con ayuda y sin ella: el mismo partido."""
    def play():
        clock = [0.0]
        monkeypatch.setattr(base.time, "monotonic", lambda: clock[0])
        random.seed(8)
        m = cls(NS(), {"mode": "time", "minutes": 99}, [FakeWin(1200), FakeWin(1400)], FakeWin(300))
        m.setup()
        out = []
        for t in range(1500):
            clock[0] += 0.033
            m.mouse = (max(5, m.ball.x - 60 + 9 * (t % 8)), m.ball.y + 10)
            m._tick()
            out.append((m.ball.x, m.ball.y, *(p.x for p in m.players), m.score["you"], m.score["pets"]))
        return out
    helped = play()
    monkeypatch.setattr(cls, "_think", lambda *_a: None)
    assert play() == helped


def test_volley_says_why(court):
    for x, why in ((0.2, "¡Cayó en tu lado!"), (0.8, "¡Cayó en su lado!")):
        m = court.start("volley")
        court.wait(m, 13)
        m.state, m.serving, m.serve_air, m.touches = "rally", None, None, 0
        m.ball.x, m.ball.y, m.ball.vx, m.ball.vy = m.W * x, m.F - m.ball.r - 1, 0, 9
        m.mouse, m.msgs = None, []
        court.wait(m, 0.04)
        assert [t[0] for t in m.msgs] == [why, "Punto para las rivales" if x < 0.5 else "Punto para ti"]


# ── la página ────────────────────────────────────────────────────────────────
@pytest.fixture
def page(monkeypatch, saved):
    from gi.repository import Gtk
    if not Gtk.init_check():
        pytest.skip("sin pantalla")
    from animalinux.ui import play_page as pp
    monkeypatch.setattr(pp, "Previews", lambda _win: NS(clear=lambda: None))
    monkeypatch.setattr(pp.pet_bits, "picture", lambda *_a: Gtk.Box())
    monkeypatch.setattr(sports, "supported", lambda: True)
    log = NS(back=[], went=[], toasts=[], started=[], shown=[])

    def build(n, off=False, comp=None):
        pets = {f"m{i}": {"id": f"m{i}", "name": f"Mascota {i}", "mode": "life", "on_desktop": not off} for i in range(n)}
        win = NS(set_default_widget=lambda _w: None, set_visible=log.shown.append, present=lambda: log.shown.append(True))
        shell = NS(win=win, place="play", set_back=lambda text, cb=None: log.back.append(text),
                   go=lambda place, **_k: log.went.append(place), toast=lambda text, *_a, **_k: log.toasts.append(text))
        app = NS(library=NS(animations=pets), companion=comp,
                 start_sport=lambda s: (log.started.append(s) or object(), None))
        return pp.PlayPage(app, shell)
    return NS(build=build, log=log, pp=pp)


@pytest.mark.parametrize("n,off", [(0, False), (2, True)])
def test_with_nobody_to_play_with_it_says_so(page, n, off):
    p = page.build(n, off)
    p.opened()
    p.opened(sport="tennis")
    assert p._go is None and p._missing() is not None
    p.closed()


@pytest.mark.parametrize("n", [1, 3, 6])
@pytest.mark.parametrize("sport", SPORTS)
def test_every_sport_starts_at_once_with_defaults(page, saved, n, sport):
    p = page.build(n)
    p.opened()
    p.set_narrow(True)
    p.set_narrow(False)
    p.opened(sport=sport)
    assert page.log.back[-1] and p._go.get_sensitive() and all(lbl.get_text() for lbl in p._lines)
    p._play()
    assert page.log.started == [sport] and page.log.shown[-1] is False, "la ventana se aparta"
    assert saved["sport_rival_ids"] == ["m0", "m1"][:n] and saved["sport_points"] == 10
    p._after()
    assert page.log.shown[-1] is True, "y vuelve al terminar"
    p.closed()


def test_it_remembers_your_teams_and_explains_why_it_cannot_start(page, saved):
    p = page.build(6)
    p.opened(sport="volley")
    p._set_team("m0", "out")
    p._set_team("m1", "out")
    assert not p._go.get_sensitive() and p._info.get_text() == "Elige al menos una mascota rival."
    for i in range(5):
        p._set_team(f"m{i}", "rival")
    assert not p._go.get_sensitive() and "4" in p._info.get_text()
    p._teams["m0"]["mine"].set_active(True)
    p._time, p._level = "time:5", "hard"
    p._update()
    assert p._go.get_sensitive()
    p._play()
    p._after()
    p.closed()
    q = page.build(6)
    q.opened(sport="volley")
    assert q._side("mine") == ["m0"] and len(q._side("rival")) == 4 and (q._time, q._level) == ("time:5", "hard")
    q.closed()


def test_quick_games_say_what_happened(page):
    comp = NS(dnd=False, dnd_manual=False, clear_toys=lambda: None, throw_toy=lambda kind: kind == "ball" or None,
              start_game=lambda kind: False, pets=lambda: [])
    p = page.build(1, comp=comp)
    p.opened()
    for key in ("ball", "yarn", "tidy", "tag", "hide"):
        p._quick(key)
    said = page.log.toasts
    assert len(said) == 5 and said[0] != said[1] and "dos mascotas" in said[3] and said[3] == said[4]
    page.build(1)._quick("ball")                # sin acompañantes en marcha tampoco revienta
    assert len(said) == 6
    p.closed()
