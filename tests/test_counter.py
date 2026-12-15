"""Mascotas «Contador» y el recurso teclado/mouse.

- core/counter.py: qué recurso usa cada mascota, aviso de pose faltante,
  conteo del día (cambia de día, se guarda), lado y nombre de las teclas;
- core/inputfeel.py: lee eventos reales de /dev/input (por una tubería con el
  mismo formato) y detecta teclados/ratones;
- core/companion.py: la escucha SOLO se enciende con una Contador en el
  escritorio, y solo ellas reciben las teclas (las demás, nada);
- overlay/counter.py: cada pulsación avanza un cuadro; overlay/annoy.py:
  muchísimos clics y se va.
"""
import json
import os
import struct
import time
import types

import pytest
from gi.repository import GLib

from animalinux.core import companion as comp
from animalinux.core import counter, inputfeel
from animalinux.overlay import annoy
from animalinux.overlay.counter import CounterMixin
from animalinux.overlay.live_animation import LiveAnimationMixin


# ═════════════════════════════ recurso y poses ══════════════════════════════
def test_resources_follow_the_drawn_poses_or_the_choice():
    assert counter.resources({"poses": ["default", "key"]}) == {"keys"}
    assert counter.resources({"poses": ["default", "click"]}) == {"clicks"}
    assert counter.resources({"poses": ["default", "key_left", "click"]}) == {"keys", "clicks"}
    assert counter.resources({"poses": ["default"]}) == {"keys", "clicks"}
    assert counter.resources({"poses": ["default", "click"], "counter": "keys"}) == {"keys"}
    assert counter.resources({"poses": ["default", "key", "click"],
                              "disabled_poses": ["click"]}) == {"keys"}


def test_missing_pose_warning():
    assert counter.missing({"poses": ["default", "click"]}) is None
    assert "click" in counter.missing({"poses": ["default", "key"], "counter": "both"})
    assert "key" in counter.missing({"poses": ["default"]})


def test_sign_text_shows_only_what_it_counts():
    assert counter.sign_text({"keys"}, 1234, 5) == "⌨ 1 234"
    assert counter.sign_text({"keys", "clicks"}, 7, 56) == "⌨ 7  ·  🖱 56"


def test_day_count_rolls_over_and_saves(tmp_path):
    day = ["2026-12-14"]
    p = tmp_path / "counter.json"
    c = counter.DayCount(p, today=lambda: day[0])
    c.add(keys=10)
    c.add(clicks=2)
    c.save()
    c2 = counter.DayCount(p, today=lambda: day[0])
    assert (c2.keys, c2.clicks) == (10, 2)
    day[0] = "2026-12-15"
    c2.add(keys=1)                                     # pasó la medianoche
    assert (c2.keys, c2.clicks) == (1, 0) and c2.history["2026-12-14"] == [10, 2]
    c2.save()
    data = json.loads(p.read_text())
    assert data["date"] == "2026-12-15" and "keys" in data
    assert set(data) == {"date", "keys", "clicks", "history"}    # solo números


def test_key_side_and_labels():
    assert counter.key_side(17) == -1                 # W: pata izquierda
    assert counter.key_side(24) == 1                  # O: derecha
    assert counter.key_side(57) == 0                  # espacio: alterna
    assert counter.key_label(17) == "W"
    assert counter.key_label(17, lambda c: "w") == "W"
    assert counter.key_label(39, lambda c: "ntilde") == "Ñ"     # distribución española
    assert counter.key_label(57, lambda c: "space") == "Espacio"
    assert counter.key_label(28) == "⏎"
    assert counter.key_label(None) is None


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
    got = {"keys": 0, "codes": [], "clicks": []}

    def on_keys(n, codes):
        got["keys"] += n
        got["codes"] += codes
    f = inputfeel.InputFeel(on_keys, lambda b: got["clicks"].append(b))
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
    assert got == {"keys": 2, "codes": [30, 57], "clicks": [1, 3]}
    assert not f.running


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


# ═════════════════════════════ director ═════════════════════════════════════
class _Feel:
    def __init__(self):
        self.running = False
        self.want = frozenset()

    def start(self, want=None):
        self.running = True
        self.want = frozenset(want or ())

    def stop(self):
        self.running = False


class _DirPet:
    def __init__(self, mode="life", poses=("default",)):
        self.anim = {"id": mode, "poses": list(poses)}
        self.mode = mode
        self.hits, self.shown = [], []

    def counter_hit(self, kind, side, label):
        self.hits.append((kind, side, label))

    def counter_show(self, k, c):
        self.shown.append((k, c))


def _director(monkeypatch, pets, tmp_path):
    vals = dict(comp.DEFAULTS)
    monkeypatch.setattr(comp, "cfg", lambda k: vals.get(k))
    c = comp.Companion.__new__(comp.Companion)
    c.dnd, c._match = False, None
    c.manager = types.SimpleNamespace(mascots={i: p for i, p in enumerate(pets)})
    c.feel = _Feel()
    c.counts = counter.DayCount(tmp_path / "c.json")
    c._keymap = False
    return c


def test_listening_is_a_resource_only_for_counter_pets(monkeypatch, tmp_path):
    life, gif = _DirPet("life"), _DirPet("gif")
    c = _director(monkeypatch, [life, gif], tmp_path)
    c.apply_input()
    assert not c.feel.running                       # sin Contador: no se escucha nada
    cnt = _DirPet("counter", ("default", "click"))
    c.manager.mascots[9] = cnt
    c.apply_input()
    assert c.feel.running and c.counter_needs() == {"clicks"}
    c.dnd = True
    c.apply_input()
    assert not c.feel.running                       # no molestar: apagada
    c.dnd = False
    del c.manager.mascots[9]
    c.apply_input()
    assert not c.feel.running


def test_only_counter_pets_get_keys_and_clicks(monkeypatch, tmp_path):
    life, gif = _DirPet("life"), _DirPet("gif")
    keys = _DirPet("counter", ("default", "key"))
    clicks = _DirPet("counter", ("default", "click"))
    c = _director(monkeypatch, [life, gif, keys, clicks], tmp_path)
    c._on_keys(1, [17])
    c._on_click(1)
    assert keys.hits == [("key", -1, "W")] and clicks.hits == [("click", 0, None)]
    assert life.hits == [] and gif.hits == []       # las demás no reaccionan al teclado
    assert (c.counts.keys, c.counts.clicks) == (1, 1)
    assert keys.shown[-1] == (1, 1)


# ═════════════════════════════ la mascota ═══════════════════════════════════
class _Paint:
    def __init__(self):
        self.tex = None

    def set_texture(self, t):
        self.tex = t

    def __getattr__(self, name):
        return lambda *a, **k: None


def _counter_pet(poses):
    o = types.SimpleNamespace(
        mode="counter", anim={"poses": list(poses)}, _pose="default", _index=0,
        _paused=False, _dragging=False, _paintable=_Paint(), _hit_next=None, _hit_at=None,
        _space_alt=1, _counter_key=None, _counter_key_id=0, _counter_text=None,
        bops=[])
    frames = {p: [f"{p}{i}" for i in range(3 if p == "click" else 2)] for p in poses}
    o._frames_for = lambda p: frames.get(p) or frames["default"]
    o._has_pose = lambda p: p in frames
    o._schedule_anim = lambda: None
    o._gif_bop = lambda k, s: o.bops.append(s)
    o._counter_render = lambda: None
    for name in ("counter_hit", "_counter_pose", "_counter_tick"):
        setattr(o, name, types.MethodType(getattr(CounterMixin, name), o))
    return o


def test_each_press_steps_one_frame_and_then_goes_back_to_default():
    p = _counter_pet(["default", "click"])
    p.counter_hit("click")
    assert p._pose == "click" and p._paintable.tex == "click0"
    p.counter_hit("click")
    assert p._paintable.tex == "click1"                 # otro clic: un cuadro más
    assert p._counter_tick(p._frames_for("click"))      # sin más clics termina sola
    assert p._paintable.tex == "click2"
    p._counter_tick(p._frames_for("click"))
    assert p._pose == "default" and p._paintable.tex == "default0"
    assert not p._counter_tick(p._frames_for("default"))   # quieta: bucle normal


def test_key_left_right_paws_and_missing_pose_hops():
    p = _counter_pet(["default", "key_left", "key_right"])
    p.counter_hit("key", -1)
    assert p._pose == "key_left"
    p.counter_hit("key", 1)
    assert p._pose == "key_right"
    q = _counter_pet(["default", "key"])
    q.counter_hit("click")                              # no tiene «click»: solo un saltito
    assert q._pose == "default" and q.bops


def test_too_many_clicks_and_it_leaves(monkeypatch):
    t = [100.0]
    monkeypatch.setattr(annoy.time, "monotonic", lambda: t[0])
    o = types.SimpleNamespace(mode="life", _annoy=None, _leaving=False, left=0)
    o._annoy_enabled = lambda: True
    o.leave_angry = lambda: (setattr(o, "_leaving", True), setattr(o, "left", o.left + 1))
    click = types.MethodType(annoy.AnnoyMixin.annoy_click, o)
    for _ in range(annoy.ANNOY_CLICKS - 1):
        assert not click()
        t[0] += 2.0                                     # despacio: no se enoja
    o._annoy.clear()
    for _ in range(annoy.ANNOY_CLICKS - 1):
        assert not click()
        t[0] += 0.2
    assert click() and o.left == 1                      # el décimo seguido: se va
    assert click() and o.left == 1                      # ya se va: no se repite


def test_gif_hop_goes_up_and_lands():
    from animalinux.overlay.companion import CompanionMixin
    shape = CompanionMixin._hop_shape
    crouch = shape(1.0, 1, 0.05)
    from animalinux.overlay import companion as oc
    air = shape(1.0, 1, 0.06 + oc.GIF_HOP_S / 2)
    land = shape(1.0, 1, 0.06 + oc.GIF_HOP_S + 0.01)
    assert crouch[1] < 0.95 and crouch[3] == 0              # se agacha
    assert air[3] > 0.05 and air[1] > 1.0                   # sube estirada
    assert land[1] < 0.95 and land[3] == 0                  # cae y se aplasta


def test_music_dance_is_only_now_and_then(monkeypatch):
    monkeypatch.setattr(comp.time, "monotonic", lambda: 1000.0)
    p = types.SimpleNamespace(_state="idle", _mood="dance", _dance_rest_until=0.0)
    p._start_dance = lambda: setattr(p, "_state", "dance")
    pick = types.MethodType(LiveAnimationMixin._companion_pick, p)
    danced = 0
    for _ in range(400):
        p._state = "idle"
        danced += bool(pick())
    assert 60 < danced < 180                                # ~30 %, no siempre
    p._dance_rest_until = 2000.0                            # acaba de bailar
    assert not any(pick() for _ in range(50))


def test_only_the_needed_resource_is_listened(monkeypatch, tmp_path):
    clicks = _DirPet("counter", ("default", "click"))
    c = _director(monkeypatch, [clicks], tmp_path)
    c.apply_input()
    assert c.feel.want == {"clicks"}                # solo mouse: el teclado ni se abre
    c.manager.mascots[5] = _DirPet("counter", ("default", "key"))
    c.apply_input()
    assert c.feel.want == {"keys", "clicks"}


def test_reader_opens_only_wanted_devices():
    f = inputfeel.InputFeel(lambda n, c: None, lambda b: None)
    f.want = frozenset({"clicks"})
    assert f._wants_kind("mouse") and not f._wants_kind("kbd")
    f.want = frozenset({"keys"})
    assert f._wants_kind("kbd") and not f._wants_kind("mouse")
