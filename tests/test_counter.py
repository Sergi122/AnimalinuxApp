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
from pathlib import Path

import pytest
from gi.repository import GLib

from animalinux.core import companion as comp
from animalinux.core import counter, inputfeel
from animalinux.overlay import annoy
from animalinux.overlay.counter import CounterMixin
from animalinux.overlay.live_animation import LiveAnimationMixin


# ═════════════════════════════ recurso y poses ══════════════════════════════
def test_resources_follow_the_drawn_poses_or_the_choice():
    # (el mando va siempre, menos en las que solo cuentan clics: ver test_gamepad)
    assert counter.resources({"poses": ["default", "key"]}) == {"keys", "pad"}
    assert counter.resources({"poses": ["default", "click"]}) == {"clicks"}
    assert counter.resources({"poses": ["default", "key_left", "click"]}) == {"keys", "clicks", "pad"}
    assert counter.resources({"poses": ["default"]}) == {"keys", "clicks", "pad"}
    assert counter.resources({"poses": ["default", "click"], "counter": "keys"}) == {"keys", "pad"}
    assert counter.resources({"poses": ["default", "key", "click"],
                              "disabled_poses": ["click"]}) == {"keys", "pad"}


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

    def counter_hit(self, kind, side, label, code=None):
        self.hits.append((kind, side, label))

    def counter_move(self, dx, dy):
        self.hits.append(("move", dx, dy))

    def counter_release(self, b):
        self.hits.append(("release", b))

    def counter_show(self, k, c, p=0):
        self.shown.append((k, c, p))

    def counter_pad(self, button, side):
        self.hits.append(("pad", button, side))

    def counter_pad_release(self, button):
        self.hits.append(("unpad", button))

    def counter_stick(self, side, x, y):
        self.hits.append(("stick", side, x, y))


def _director(monkeypatch, pets, tmp_path):
    vals = dict(comp.DEFAULTS)
    monkeypatch.setattr(comp, "cfg", lambda k: vals.get(k))
    c = comp.Companion.__new__(comp.Companion)
    c.dnd, c._match = False, None
    c.manager = types.SimpleNamespace(mascots={i: p for i, p in enumerate(pets)})
    c.feel, c.pad = _Feel(), _Feel()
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
    assert keys.shown[-1] == (1, 1, 0)


def test_the_gamepad_is_listened_only_when_wanted(monkeypatch, tmp_path):
    clicks = _DirPet("counter", ("default", "click"))
    c = _director(monkeypatch, [_DirPet("life"), clicks], tmp_path)
    c.apply_input()
    assert not c.pad.running                        # nadie lo usa
    keys = c.manager.mascots[7] = _DirPet("counter", ("default", "key"))
    c.apply_input()
    assert c.pad.running and "pad" not in c.feel.want
    c._on_pad("left")
    c._on_stick(1, 0.5, 0.0)
    c._on_pad_release("left")
    assert keys.hits == [("pad", "left", -1), ("stick", 1, 0.5, 0.0), ("unpad", "left")]
    assert ("pad", "left", -1) not in clicks.hits
    assert c.counts.pad == 1 and c.counts.keys == 0 and keys.shown[-1] == (0, 0, 1)
    keys.anim["gamepad"] = False                    # se apaga en su ficha
    c.apply_input()
    assert not c.pad.running and c.feel.running
    keys.anim["gamepad"] = True
    c.dnd = True
    c.apply_input()
    assert not c.pad.running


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
    o._rig = False                           # sin capas: el comportamiento de siempre
    o._kps_note = lambda: None
    for name in ("counter_hit", "_counter_pose", "_counter_tick", "_rig_key", "_rig_click",
                 "_rig_setup"):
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


# ═════════════════════ teclado dibujado + capas ══════════════════════
def test_key_cells_follow_the_marked_keyboard():
    quad = [(10, 20), (160, 20), (160, 70), (10, 70)]       # 150×50 px, 5 filas
    cells = counter.key_cells(quad, "60")
    assert len(cells) >= 60                                  # casi todas las teclas
    q, p, space, a = cells[16], cells[25], cells[57], cells[30]
    assert q[0] < p[0] and abs(q[1] - p[1]) < 1e-6           # Q y P en la misma fila
    assert a[1] > q[1] and space[1] > a[1]                   # A debajo, espacio abajo del todo
    assert space[2] - space[0] > 5 * (q[2] - q[0])           # el espacio es ancho
    assert all(10 <= b[0] and b[2] <= 160.01 and 20 <= b[1] and b[3] <= 70.01 for b in cells.values())
    # F5 / flechas no están dibujadas: caen en la más parecida
    assert counter.key_cell(cells, 63) == cells[6] and counter.key_cell(cells, 103) is not None
    # dibujado del revés (de cara a la mascota): Q queda abajo a la derecha
    rev = counter.key_cells([(160, 70), (10, 70), (10, 20), (160, 20)], "60")
    assert rev[16][0] > rev[25][0] and rev[16][1] > rev[57][1]
    small = counter.key_cells(quad, "letters")
    assert 16 in small and 57 in small and 2 not in small
    assert counter.key_cell(small, 2, "letters") == small[30]


def test_paw_and_mouse_layers_ask_for_the_right_resources():
    a = {"poses": ["default", "paw", "mouse"], "rig": {"keyboard": [[0, 0], [9, 0], [9, 4], [0, 4]]}}
    assert counter.resources(a) == {"keys", "clicks", "move", "pad"}
    assert counter.missing(a) is None
    a2 = {"poses": ["default", "paw"]}
    assert counter.resources(a2) == {"keys", "pad"}
    assert "teclado" in counter.missing(a2)                  # falta marcar su teclado
    assert counter.detect_mode(["default", "paw", "mouse"]) == "counter"


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="evdev es solo de Linux")
def test_evdev_reader_moves_and_releases(tmp_path, monkeypatch):
    fifo = tmp_path / "event98"
    os.mkfifo(fifo)
    monkeypatch.setattr(inputfeel, "list_devices", lambda text=None: [(str(fifo), "mouse")])
    monkeypatch.setattr(inputfeel, "evdev_access", lambda: "ok")
    monkeypatch.setattr(inputfeel.sys, "platform", "linux")
    got = {"move": [0, 0], "clicks": [], "rel": []}

    def mv(dx, dy):
        got["move"][0] += dx
        got["move"][1] += dy
    f = inputfeel.InputFeel(lambda n, c: None, got["clicks"].append, mv, got["rel"].append)
    assert f.start({"clicks", "move"})
    w = os.open(fifo, os.O_WRONLY)
    os.write(w, b"".join([_ev(2, 0, 7), _ev(2, 1, -3), _ev(2, 0, 5),
                          _ev(1, 0x110, 1), _ev(1, 0x110, 0)]))
    ctx = GLib.MainContext.default()
    end = time.monotonic() + 2
    while time.monotonic() < end and not got["rel"]:
        ctx.iteration(False)
        time.sleep(0.01)
    f.stop()
    os.close(w)
    assert got == {"move": [12, -3], "clicks": [1], "rel": [1]}


def test_xinput_raw_motion_is_decoded():
    import struct as st
    head = st.pack("=HIIHHI4x", 2, 0, 0, 2, 1, 0)           # deviceid … valuators_len=1
    data = head + st.pack("=I", 0b11) + st.pack("=iI", 3, 2 ** 31) + st.pack("=iI", -2, 0)
    assert inputfeel._raw_motion(data) == (3.5, -2.0)
    assert inputfeel._raw_motion(b"") == (0.0, 0.0)


class _LPaint:
    def __init__(self):
        self.layers = None
        self.tex = None

    def set_layers(self, layers):
        self.layers = layers

    def set_texture(self, t):
        self.tex = t


def _rig_pet(tmp_path, poses=("default", "paw", "mouse")):
    from PIL import Image
    for p in poses:
        d = tmp_path / p
        d.mkdir()
        for i in range(2):
            im = Image.new("RGBA", (100, 50))
            if p == "paw":                                   # pata en reposo: punta en (50, 30+i)
                for y in range(20, 31 + i):
                    im.putpixel((50, y), (200, 100, 50, 255))
            im.save(d / f"frame_{i:04d}.png")
    o = types.SimpleNamespace(
        mode="counter", _pose="default", _index=0, _paused=False, _dragging=False,
        _paintable=_LPaint(), _rig=None, _crop_box=None, _orig_size=None, _base_size=(100, 50),
        _frames_dir=str(tmp_path), _hit_next=None, _hit_at=None, _space_alt=1,
        _counter_key=None, _counter_key_id=0, bops=[], _kps=None, _kps_id=-1,
        anim={"poses": list(poses), "rig": {"keyboard": [[0, 30], [100, 30], [100, 50], [0, 50]]}})
    frames = {p: [f"{p}{i}" for i in range(2)] for p in poses}
    o._frames_for = lambda p: frames.get(p) or frames["default"]
    o._has_pose = lambda p: p in frames
    o._schedule_anim = lambda: None
    o._gif_bop = lambda k, s: o.bops.append(s)
    o._counter_render = lambda: None
    for name in dir(CounterMixin):
        if name.startswith(("_rig", "_frac", "_paw", "_orig", "_arm", "counter_", "_counter",
                            "_kps", "_pen", "_pad", "_key_picture")):
            attr = getattr(CounterMixin, name)
            if callable(attr):
                setattr(o, name, types.MethodType(attr, o))
    o._rig_wake = lambda: None
    return o


def test_key_lights_up_on_the_drawing_and_the_paw_goes_there(tmp_path):
    o = _rig_pet(tmp_path)
    o._counter_tick(["default0"])                           # al aparecer: capas en reposo
    kinds = [l[0] for l in o._paintable.layers]
    assert kinds == ["tex", "tex"] and o._paintable.layers[1][2:] == (0.0, 0.0)
    o.counter_hit("key", -1, "W", 17)                        # W
    glow = [l for l in o._paintable.layers if l[0] == "glow"]
    assert len(glow) == 1 and not o.bops                     # se ilumina, sin saltito
    gx = (glow[0][2] + glow[0][4]) / 2
    assert 0.1 < gx < 0.25                                   # W está a la izquierda
    paw = [l for l in o._paintable.layers if l[0] == "tex"][-1]
    assert paw[1] == "paw1"                                  # pulsando
    tip = o._rig["tip"]
    assert abs(o._rig["paw_to"][0] + tip[0] - gx) < 1e-6     # la punta va a la W
    assert [l[0] for l in o._paintable.layers][-1] == "ring"   # el contorno, encima de la pata
    o._rig["paw_at"] = list(o._rig["paw_to"])
    o.counter_hit("key", 1, "P", 25)
    assert o._rig["paw_to"][0] + tip[0] > 0.6                # P, a la derecha


def test_mouse_hand_follows_moves_and_presses(tmp_path):
    o = _rig_pet(tmp_path)
    o._rig_setup()
    o.counter_move(250, 0)
    ms = [l for l in o._paintable.layers if l[1] in ("mouse0", "mouse1")][0]
    assert ms[1] == "mouse0" and ms[2] > 0 and ms[3] == 0
    o.counter_move(99999, -99999)                            # no se sale de su recorrido
    assert o._rig["ms"] == [1.0, -1.0]
    o.counter_hit("click", 0, None, 1)
    assert [l for l in o._paintable.layers if l[1] == "mouse1"]
    o.counter_release(1)
    assert [l for l in o._paintable.layers if l[1] == "mouse0"]


def test_mouse_layer_moves_with_any_count_mode():
    for mode in ("auto", "both", "clicks"):
        a = {"poses": ["default", "paw", "mouse"], "counter": mode}
        assert "move" in counter.resources(a), mode
    assert "move" not in counter.resources({"poses": ["default", "mouse"], "counter": "keys"})


def test_mouse_hand_types_the_left_half_and_goes_back(tmp_path):
    o = _rig_pet(tmp_path, ("default", "paw", "paw_left", "mouse"))
    o._rig_setup()
    o.counter_hit("key", -1, "Q", 16)                        # Q: izquierda → la mano del mouse
    r = o._rig
    assert r["pl_on"] and r["paw_to"] == [0.0, 0.0]
    texs = [l[1] for l in o._paintable.layers if l[0] == "tex"]
    assert "paw_left1" in texs and "mouse0" not in texs      # soltó el mouse
    o.counter_hit("key", 1, "P", 25)                         # P: la otra pata
    assert r["paw_to"] != [0.0, 0.0]
    o.counter_move(30, 0)                                    # mueves el mouse: vuelve a él
    assert not r["pl_on"]
    assert "mouse0" in [l[1] for l in o._paintable.layers if l[0] == "tex"]


def test_key_images_use_bongocat_names_and_fall_back():
    names = {"KeyQ", "KeyA", "Num1", "Space", "Enter"}
    assert counter.key_image(16, names) == "KeyQ"
    assert counter.key_image(57, names) == "Space"
    assert counter.key_image(59, names) == "Num1"            # F1 → la tecla 1
    assert counter.key_image(25, names) is None or counter.key_image(25, names) in names
    assert counter.resources({"poses": ["default"], "key_images": ["KeyQ"]}) == {"keys", "pad"}
    assert counter.missing({"poses": ["default", "paw"], "key_images": ["KeyQ"]}) is None


def test_pack_keeps_one_drawing_per_key(tmp_path, monkeypatch):
    import zipfile, io as _io, json as _json
    from PIL import Image
    from animalinux import pack, paths
    from animalinux.core.library import Library
    monkeypatch.setattr(paths, "ANIMATIONS_DIR", tmp_path / "anims")
    monkeypatch.setattr(paths, "LIBRARY_FILE", tmp_path / "lib.json")
    def png():
        b = _io.BytesIO(); Image.new("RGBA", (20, 10), (1, 2, 3, 255)).save(b, "PNG"); return b.getvalue()
    p = tmp_path / "k.alpack"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("mascot.json", _json.dumps({"format": "animalinux-pack", "version": 1, "name": "K",
                                                "poses": ["default", "paw"], "type": "counter"}))
        z.writestr("poses/default/frame_0000.png", png())
        z.writestr("poses/paw/frame_0000.png", png())
        z.writestr("keys/KeyQ.png", png())
        z.writestr("keys/Space.png", png())
        z.writestr("keys/../evil.png", png())
    lib = Library()
    try:
        aid = pack.import_pack(lib, p)
    except RuntimeError:
        aid = None                                         # «../» rechaza el pack entero: bien
    if aid is not None:
        assert sorted(lib.animations[aid]["key_images"]) == ["KeyQ", "Space"]
    with zipfile.ZipFile(p, "a") as z:
        pass
    p2 = tmp_path / "k2.alpack"
    with zipfile.ZipFile(p) as zi, zipfile.ZipFile(p2, "w") as zo:
        for n in zi.namelist():
            if "evil" not in n:
                zo.writestr(n, zi.read(n))
    aid = pack.import_pack(lib, p2)
    a = lib.animations[aid]
    assert sorted(a["key_images"]) == ["KeyQ", "Space"] and a["mode"] == "counter"
    out = pack.export_pack(lib, aid, tmp_path / "out.alpack")
    with zipfile.ZipFile(out) as z:
        assert {"keys/KeyQ.png", "keys/Space.png"} <= set(z.namelist())



def test_tablet_draws_where_the_mouse_goes_and_buttons_light(tmp_path):
    o = _rig_pet(tmp_path, ("default", "paw", "mouse", "pen", "tablet"))
    o.anim["device"] = "tablet"
    o.anim["rig"].update({"tablet": [[10, 10], [40, 10], [40, 30], [10, 30]], "pen_tip": [20, 20],
                          "buttons": {"1": [42, 10, 46, 14], "3": [42, 16, 46, 20]}})
    o._rig = None
    o._rig_setup()
    o.counter_move(0, 0)
    o.counter_move(700, 0)                       # media pantalla a la derecha
    o.counter_move(0, 400)
    r = o._rig
    assert len(r["trail"]) >= 2
    x, y = r["trail"][-1][1:3]
    assert abs(x - 0.325) < 0.01 and abs(y - 0.5) < 0.02      # (32.5, 25) de 100×50
    kinds = [l[0] for l in o._paintable.layers]
    assert "trail" in kinds
    o.counter_hit("click", 0, None, 3)
    assert any(l[0] == "glow" and abs(l[2] - 0.42) < 1e-6 and abs(l[3] - 0.32) < 1e-6
               for l in o._paintable.layers)
    o.counter_release(3)
    assert not any(l[0] == "glow" for l in o._paintable.layers)



def test_devices_offered_only_when_the_pet_has_them():
    rig = {"tablet": [[0, 0], [10, 0], [10, 10], [0, 10]]}
    assert counter.devices({"poses": ["default", "mouse"]}) == ["mouse"]
    assert counter.devices({"poses": ["default", "pen"], "rig": rig}) == ["tablet"]
    both = {"poses": ["default", "mouse", "pen"], "rig": rig}
    assert counter.devices(both) == ["mouse", "tablet"]
    assert counter.device(both) == "mouse"
    assert counter.device(dict(both, device="tablet")) == "tablet"
    assert counter.device({"poses": ["default", "pen"]}) is None      # pluma sin tableta marcada


def test_import_bongocat_models_folder(tmp_path, monkeypatch):
    from PIL import Image
    from animalinux import paths, folderimport
    from animalinux.core.library import Library
    monkeypatch.setattr(paths, "ANIMATIONS_DIR", tmp_path / "anims")
    monkeypatch.setattr(paths, "LIBRARY_FILE", tmp_path / "lib.json")
    root = tmp_path / "models"
    for m, keys in (("standard", {"left-keys": ["KeyQ", "Space"]}),
                    ("keyboard", {"left-keys": ["KeyA"], "right-keys": ["UpArrow"]})):
        res = root / m / "resources"
        for kd, names in keys.items():
            (res / kd).mkdir(parents=True)
            for n in names:
                Image.new("RGBA", (61, 35), (0, 200, 255, 255)).save(res / kd / f"{n}.png")
        Image.new("RGBA", (61, 35), (255, 255, 255, 255)).save(res / "cover.png")
        (root / m / "cat.model3.json").write_text("{}")
    lib = Library()
    aid, probs = folderimport.import_folder(lib, root)
    assert len(lib.animations) == 2 and "_general" in probs
    kb = next(a for a in lib.animations.values() if a["name"].endswith("keyboard"))
    assert kb["mode"] == "counter" and sorted(kb["key_images"]) == ["KeyA", "UpArrow"]
    assert counter.resources(kb) == {"keys", "pad"} and counter.missing(kb) is None
    assert (paths.ANIMATIONS_DIR / kb["id"] / "keys" / "UpArrow.png").is_file()
    assert counter.key_image(103, set(kb["key_images"])) == "UpArrow"


def test_fast_typing_keeps_every_pressed_key_lit(tmp_path):
    from PIL import Image
    o = _rig_pet(tmp_path)
    for sub in ("keys", "keylit"):
        (tmp_path / sub).mkdir()
        for n in ("KeyQ", "KeyW", "KeyE"):
            Image.new("RGBA", (100, 50), (0, 200, 255, 255)).save(tmp_path / sub / f"{n}.png")
    o._load_texture = lambda f: "tex:" + Path(f).parent.name + "/" + Path(f).stem
    o._rig = None
    for code in (16, 17, 18):                     # Q W E seguidas
        o.counter_hit("key", 0, None, code)
    texs = [l[1] for l in o._paintable.layers if l[0] == "tex"]
    assert {"tex:keylit/KeyQ", "tex:keylit/KeyW", "tex:keylit/KeyE"} <= set(texs)
    assert "tex:keys/KeyE" in texs and "tex:keys/KeyQ" not in texs   # la pata, solo en la última
    assert counter.key_image(86, {"ShiftLeft"}) == "ShiftLeft"          # la tecla «<»



def test_pack_keeps_the_tablet_rig():
    from animalinux import pack
    rig = pack._clean_rig({"tablet": [[0, 0], [9, 0], [9, 9], [0, 9]], "pen_tip": [4, 4],
                           "key_buttons": [[1, 1, 3, 3], "malo"],
                           "tablet_arm": {"shoulder": [1, 2], "width": 9, "wrist": [5, 6], "bend": 4}})
    assert rig["key_buttons"] == [[1.0, 1.0, 3.0, 3.0]]
    assert rig["tablet_arm"]["shoulder"] == [1.0, 2.0] and rig["tablet_arm"]["bend"] == 4.0


def test_user_key_drawings_from_editor_names_and_folders(tmp_path):
    from PIL import Image
    from animalinux.core import counter as c
    assert c.key_target("keys/q") == ("keys", "KeyQ")
    assert c.key_target("keys/7") == ("keys", "Num7")
    assert c.key_target("keylit/space") == ("keylit", "Space")
    assert c.key_target("keys/../x") is None and c.key_target("walk") is None
    src = tmp_path / "src"
    (src / "keys").mkdir(parents=True)
    (src / "keylit").mkdir()
    Image.new("RGBA", (10, 8), (255, 0, 0, 255)).save(src / "keys" / "KeyQ.png")
    Image.new("RGBA", (20, 16)).save(src / "keys" / "space.png")
    Image.new("RGBA", (20, 16)).save(src / "keys" / "no vale.png")
    Image.new("RGBA", (20, 16)).save(src / "keylit" / "KeyQ.png")
    fd = tmp_path / "fd"
    assert c.import_key_folder(fd, src, (20, 16)) == 3
    assert sorted(p.name for p in (fd / "keys").iterdir()) == ["KeyQ.png", "Space.png"]
    assert Image.open(fd / "keys" / "KeyQ.png").size == (20, 16)
    assert (fd / "keylit" / "KeyQ.png").exists()


def test_import_folder_with_keys_subfolder(tmp_path, library):
    from PIL import Image
    from animalinux import folderimport
    from animalinux.core.library import Library
    src = tmp_path / "gato"
    for sub in ("default", "paw", "keys"):
        (src / sub).mkdir(parents=True)
    Image.new("RGBA", (30, 20), (1, 2, 3, 255)).save(src / "default" / "a.png")
    Image.new("RGBA", (30, 20)).save(src / "paw" / "a.png")
    Image.new("RGBA", (30, 20)).save(src / "keys" / "KeyW.png")
    lib = library
    aid, _p = folderimport.import_folder(lib, src)
    a = lib.animations[aid]
    assert a["mode"] == "counter" and "keys" not in a["poses"]
    assert (lib.frames_dir(aid) / "keys" / "KeyW.png").exists()


def test_bongocat_edges_fade_instead_of_hard_cut():
    from PIL import Image
    from animalinux.bongocat import edge_fade, apply_fade
    im = Image.new("RGBA", (200, 100), (0, 0, 0, 0))
    im.paste((255, 255, 255, 255), (0, 40, 200, 100))     # mesa que llega a 3 bordes
    m = edge_fade(im)
    out = apply_fade(im, m)
    assert out.getpixel((0, 70))[3] < 30 and out.getpixel((199, 70))[3] < 30
    assert out.getpixel((100, 99))[3] < 30
    assert out.getpixel((100, 60))[3] == 255                 # el centro intacto
    assert edge_fade(Image.new("RGBA", (50, 50))) is None    # nada en el borde: no toca


def test_counter_rest_layers_follow_the_chosen_animation():
    from animalinux.core import counter as c
    anim = {"poses": ["default", "keyboard", "paw", "mouse", "mousepad", "tablet", "pen",
                      "paw_tablet"], "rig": {"tablet": [[0, 0], [9, 0], [9, 9], [0, 9]]}}
    assert c.rest_layers(anim, "mouse") == ["mousepad", "keyboard", "mouse", "paw"]
    assert c.rest_layers(anim, "tablet") == ["tablet", "pen", "paw_tablet"]


def test_bongocat_gamepad_model_is_imported(tmp_path, monkeypatch):
    from PIL import Image
    import pytest
    from animalinux import paths, folderimport, bongocat
    from animalinux.core.library import Library
    monkeypatch.setattr(paths, "ANIMATIONS_DIR", tmp_path / "anims")
    monkeypatch.setattr(paths, "LIBRARY_FILE", tmp_path / "lib.json")
    root = tmp_path / "models"
    for m, keys in (("keyboard", {"left-keys": ["KeyA"]}),
                    ("gamepad", {"left-keys": ["DpadUp"], "right-keys": ["South"]}),
                    ("otro", {"left-keys": ["Volante"]})):
        res = root / m / "resources"
        for kd, names in keys.items():
            (res / kd).mkdir(parents=True)
            for n in names:
                Image.new("RGBA", (40, 30), (0, 200, 255, 255)).save(res / kd / f"{n}.png")
        Image.new("RGBA", (40, 30), (255, 255, 255, 255)).save(res / "cover.png")
    lib = Library()
    aid, probs = folderimport.import_folder(lib, root)
    byname = {a["name"]: a for a in lib.animations.values()}
    assert set(byname) == {"BongoCat · keyboard", "BongoCat · gamepad"}
    pad = byname["BongoCat · gamepad"]
    assert pad["key_sides"] == {"DpadUp": "right", "South": "left"}
    from animalinux.core import counter
    assert counter.resources(pad) == {"pad"}
    assert any("otro" in p for p in probs["_general"])
    with pytest.raises(RuntimeError):
        bongocat.import_bongocat(lib, root / "otro")
