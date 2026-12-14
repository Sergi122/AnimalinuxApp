"""Tu ritmo: teclado y clics → lo que hacen las mascotas.

- core/rhythm.py: niveles por velocidad, hitos de ánimo, pausa, regreso,
  miradas y frenesí de clics;
- core/inputfeel.py: lee eventos reales de /dev/input (por una tubería con el
  mismo formato), detecta teclados/ratones y NUNCA entrega qué tecla fue;
- overlay/companion.py: la mascota deja lo que hacía, asiente y vuelve.
"""
import os
import struct
import time
import types

import pytest
from gi.repository import GLib

from animalinux.core import companion as comp
from animalinux.core import inputfeel, rhythm
from animalinux.overlay.live_animation import LiveAnimationMixin


# ═════════════════════════════ ritmo ════════════════════════════════════════
def _type(r, t0, secs, kps):
    acts, t = [], t0
    while t < t0 + secs:
        acts += r.on_keys(t, 1)
        t += 1.0 / kps
    return acts, t


def test_levels_follow_typing_speed():
    for kps, lvl in ((1.5, rhythm.CALM), (4, rhythm.LIVELY), (9, rhythm.STREAK)):
        r = rhythm.Rhythm()
        acts, _ = _type(r, 10, 3, kps)
        beats = [a for a in acts if a[0] == "beat"]
        assert beats[-1][1] == lvl, kps
        assert {b[2] for b in beats} == {1, -1}           # asiente a un lado y al otro


def test_cheer_after_a_minute_of_typing_and_not_every_key():
    r = rhythm.Rhythm()
    acts, t = _type(r, 0, 59, 5)
    assert not [a for a in acts if a[0] == "cheer"]
    acts, t = _type(r, t, 70, 5)
    cheers = [a for a in acts if a[0] == "cheer"]
    assert len(cheers) == 1 and cheers[0][1] is rhythm.CHEERS


def test_a_pause_resets_the_streak():
    r = rhythm.Rhythm()
    _a, t = _type(r, 0, 50, 5)
    t += rhythm.GAP_S + 1                                 # paró a pensar
    acts, _ = _type(r, t, 40, 5)
    assert not [a for a in acts if a[0] == "cheer"]       # la racha empezó de nuevo


def test_pause_is_reported_once():
    r = rhythm.Rhythm()
    r.on_keys(1.0)
    assert r.tick(1.5) == [] and r.typing(1.5)
    assert r.tick(1.0 + rhythm.PAUSE_S + 0.1) == [("pause",)]
    assert r.tick(5.0) == [] and not r.typing(5.0)


def test_welcome_back_after_being_away():
    r = rhythm.Rhythm(now=0)
    assert not [a for a in r.on_keys(10) if a[0] == "welcome"]
    acts = r.on_keys(10 + rhythm.AWAY_S + 1)
    assert acts[0][0] == "welcome"
    acts = r.on_click(10 + 2 * rhythm.AWAY_S + 3, 1)       # también al volver con un clic
    assert acts[0][0] == "welcome"


def test_clicks_glance_throttled_and_frenzy():
    r = rhythm.Rhythm()
    assert r.on_click(100.0, 1) == [("glance", 1)]
    assert r.on_click(100.1, 3) == []                     # demasiado seguido
    assert r.on_click(100.5, 3) == [("glance", 3)]
    r2 = rhythm.Rhythm()
    acts = []
    for i in range(rhythm.FRENZY_CLICKS):
        acts += r2.on_click(200 + i * 0.2, 1)
    assert ("frenzy",) in acts
    assert ("frenzy",) not in r2.on_click(200 + rhythm.FRENZY_CLICKS * 0.2, 1)  # enfriamiento


# ═════════════════════════════ lector de dispositivos ═══════════════════════
DEVICES = """I: Bus=0011 Vendor=0001 Product=0001 Version=ab83
N: Name="AT Translated Set 2 keyboard"
H: Handlers=sysrq kbd leds event3
B: EV=120013
B: KEY=402000000 3803078f800d001 feffffdfffefffff fffffffffffffffe

I: Bus=0019 Vendor=0000 Product=0001 Version=0000
N: Name="Power Button"
H: Handlers=kbd event1
B: EV=3
B: KEY=10000000000000 0

I: Bus=0003 Vendor=046d Product=c52b Version=0111
N: Name="Logitech USB Receiver Mouse"
H: Handlers=mouse0 event7
B: EV=17
B: KEY=1f0000 0 0 0 0
"""


def test_list_devices_finds_keyboard_and_mouse_but_not_power_button():
    assert inputfeel.list_devices(DEVICES) == [("/dev/input/event3", "kbd"),
                                                ("/dev/input/event7", "mouse")]


def _ev(typ, code, value):
    return struct.pack("llHHi", 0, 0, typ, code, value)


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="evdev y tuberías con nombre solo existen en Linux")
def test_evdev_reader_counts_presses_only_and_maps_mouse_buttons(tmp_path, monkeypatch):
    """El hilo real lee eventos con el formato del kernel desde una tubería."""
    fifo = tmp_path / "event99"
    os.mkfifo(fifo)
    monkeypatch.setattr(inputfeel, "list_devices", lambda text=None: [(str(fifo), "kbd")])
    monkeypatch.setattr(inputfeel, "evdev_access", lambda: "ok")
    monkeypatch.setattr(inputfeel.sys, "platform", "linux")
    got = {"keys": 0, "clicks": []}
    f = inputfeel.InputFeel(lambda n: got.__setitem__("keys", got["keys"] + n),
                            lambda b: got["clicks"].append(b))
    assert f.start() and f.status() == ("ok", "evdev")
    w = os.open(fifo, os.O_WRONLY)
    data = b"".join([
        _ev(1, 30, 1), _ev(0, 0, 0), _ev(1, 30, 2), _ev(1, 30, 0),   # A: baja, repite, sube
        _ev(1, 57, 1), _ev(1, 57, 0),                                 # espacio
        _ev(1, 0x110, 1), _ev(1, 0x110, 0),                           # clic izquierdo
        _ev(1, 0x111, 1),                                             # clic derecho
        _ev(1, 0x14a, 1),                                             # BTN_TOUCH: no es clic
        _ev(2, 0, 5),                                                 # movimiento: nada
    ])
    os.write(w, data[:37])                 # llega partido: no se pierde nada
    time.sleep(0.05)
    os.write(w, data[37:])
    ctx = GLib.MainContext.default()
    end = time.monotonic() + 2
    while time.monotonic() < end and (got["keys"] < 2 or len(got["clicks"]) < 2):
        ctx.iteration(False)
        time.sleep(0.01)
    f.stop()
    os.close(w)
    assert got == {"keys": 2, "clicks": [1, 3]}
    assert not f.running


def test_reader_never_hands_out_key_codes():
    """La única salida del teclado es on_keys(n): un número."""
    import inspect
    src = inspect.getsource(inputfeel.InputFeel)
    assert "self._key()" in src and "self._key(code" not in src
    assert inspect.signature(inputfeel.InputFeel._key).parameters.keys() == {"self"}


def test_win32_step_tells_keys_from_mouse():
    st = (1000, 10, 10, (False, False, False))
    assert inputfeel.win32_step(None, st) == (0, [])
    assert inputfeel.win32_step(st, (1016, 10, 10, (False, False, False))) == (1, [])   # tecla
    assert inputfeel.win32_step(st, (1016, 30, 12, (False, False, False))) == (0, [])   # movió el ratón
    assert inputfeel.win32_step(st, (1016, 10, 10, (True, False, False))) == (0, [1])   # clic
    assert inputfeel.win32_step(st, (1016, 10, 10, (False, False, True))) == (0, [3])
    assert inputfeel.win32_step(st, st) == (0, [])                                       # nada


def test_grant_command_uses_pkexec_and_passes_user_as_argument():
    cmd = inputfeel.grant_command("ana; rm -rf /")
    assert cmd[0] == "pkexec" and cmd[-1] == "ana; rm -rf /"
    assert "ana" not in cmd[3]                              # el nombre no entra en el script


# ═════════════════════════════ la mascota ═══════════════════════════════════
class _Paint:
    def __getattr__(self, name):
        return lambda *a, **k: None


def _pet(state="walk", **kw):
    attrs = dict(
        mode="life", _state=state, _pose="walk", _has_pose=lambda n: n in ("idle", "dance"),
        _paused=False, _dragging=False, _grabbing=False, _speed=4, _chase_x=None,
        _idle_accum=50, _body_t=100, _beat_n=0, _phys_k=1.0, _state_ttl=0,
        _walk_phase=0.0, _greet_ttl=0, _react_ttl=0, _jump_vy=0.0, _toss_vy=0.0,
        _mood=None, _dir=1, _stretch_t=0, _beat_t0=-1000, _beat_k=0.0, _beat_side=1,
        _beat_level=0, _hop_beat=0, _x=100, _cat_w=60, _facing_left=False, _lean_target=0,
        _sq_sx=1.0, _sq_sy=1.0, _y=0, _floor_y=0, _paintable=_Paint())
    attrs.update(kw)
    o = types.SimpleNamespace(**attrs)
    for name in ("work_beat", "glance", "is_busy", "_pose_or", "_companion_tick", "_end_work",
                 "_companion_body", "_body_raw", "_squash", "_lean_to", "face_toward"):
        setattr(o, name, types.MethodType(getattr(LiveAnimationMixin, name), o))
    o._set_pose = lambda n: setattr(o, "_pose", n)
    o.center_x = lambda: o._x + o._cat_w / 2
    o._pick_behavior = lambda: setattr(o, "_state", "idle")
    return o


def test_pet_stops_walking_and_nods_with_each_key():
    p = _pet("walk")
    p.work_beat(rhythm.CALM, 1)
    assert p._state == "work" and p._speed == 0 and p._pose == "idle" and p._idle_accum == 0
    sx, sy, lean, _bob = p._companion_body(p._body_t)
    assert sy < 0.97 and lean > 2                           # cabeceo hacia un lado
    p.work_beat(rhythm.CALM, -1)
    assert p._companion_body(p._body_t)[2] < -2              # y al siguiente, al otro
    later = p._companion_body(p._body_t + 12)
    assert later[1] > 0.995                                  # el cabeceo se apaga


def test_streak_dances_and_pause_ends_with_a_look():
    p = _pet("idle")
    p.work_beat(rhythm.STREAK, 1)
    assert p._pose == "dance"
    for _ in range(40):                                      # ~1,4 s sin teclas
        p._companion_tick()
        if p._state != "work":
            break
    assert p._state == "look_up"                             # paraste: te mira
    for _ in range(40):                                      # la mirada dura 14-28
        p._companion_tick()
    assert p._state == "idle"                                # y vuelve a lo suyo


def test_busy_or_sleeping_pets_are_left_alone():
    for st in ("sleep", "jump", "chase", "hidden", "falling"):
        p = _pet(st)
        p.work_beat(rhythm.LIVELY, 1)
        assert p._state == st, st
    p = _pet("idle", _paused=True)
    p.work_beat(rhythm.LIVELY, 1)
    assert p._state == "idle"


def test_glance_turns_toward_the_click():
    p = _pet("idle")
    p.glance(10, 1)
    assert p._facing_left and p._lean_target < 0
    p.glance(900, 3)
    assert not p._facing_left and p._lean_target == 9      # clic derecho: ladea más
    walking = _pet("walk", _facing_left=False)
    walking.glance(10, 1)
    assert not walking._facing_left                         # caminando no se da la vuelta


# ═════════════════════════════ director ═════════════════════════════════════
class _DirPet:
    def __init__(self, i, mode="life"):
        self.anim = {"id": ""}           # sin desfase: se llama al instante
        self.mode, self._state, self.beats, self.said = mode, "work", [], []
        self._mon_x = self._mon_y = 0
        self._screen_w, self._screen_h, self._cat_w = 1920, 1080, 60
        self.glances = []

    def work_beat(self, lvl, side):
        self.beats.append(lvl)

    def cheer(self, t):
        self.said.append(t)

    def welcome(self, t):
        self.said.append(t)

    def glance(self, lx, b):
        self.glances.append((lx, b))

    def _cursor_global(self):
        return (700, 900)


def _director(monkeypatch, pets, settings=None):
    vals = dict(comp.DEFAULTS, **(settings or {}))
    monkeypatch.setattr(comp, "cfg", lambda k: vals.get(k))
    c = comp.Companion.__new__(comp.Companion)
    c.dnd, c._match = False, None
    c.rhythm = rhythm.Rhythm(time.monotonic())
    c.pets = lambda life=True: pets
    return c


def test_director_sends_beats_to_every_pet(monkeypatch):
    pets = [_DirPet(0), _DirPet(1, "gif")]
    c = _director(monkeypatch, pets)
    c._on_keys(3)
    assert pets[0].beats == [rhythm.CALM] and pets[1].beats == [rhythm.CALM]
    c._on_click(1)
    assert pets[0].glances == [(700, 1)]


def test_director_respects_switches_and_do_not_disturb(monkeypatch):
    pets = [_DirPet(0)]
    c = _director(monkeypatch, pets, {"react_keys": False, "react_clicks": False})
    c._on_keys(5)
    c._on_click(1)
    assert pets[0].beats == [] and pets[0].glances == []
    c = _director(monkeypatch, pets)
    c.dnd = True
    c._on_keys(5)
    assert pets[0].beats == []


@pytest.mark.parametrize("phrases", [rhythm.CHEERS, rhythm.LONG_CHEERS, rhythm.WELCOME])
def test_phrases_are_translated(phrases):
    from animalinux import i18n_data
    assert all(p in i18n_data.TR for p in phrases)
