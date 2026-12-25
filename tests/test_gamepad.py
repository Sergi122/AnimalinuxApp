"""El mando de juego: entender cada mando, no contar doble y mover la mascota."""
import json
import os
import struct
import time
import types
import zipfile

import pytest

from animalinux.core import counter as c
from animalinux.core import gamepad as g

XBOX = """I: Bus=0003 Vendor=045e Product=028e Version=0110
N: Name="Microsoft X-Box 360 pad"
H: Handlers=event22 js0
B: EV=20000b
B: KEY=7cdb000000000000 0 0 0 0
B: ABS=3003f"""
PS = """I: Bus=0003 Vendor=054c Product=0ce6 Version=8111
N: Name="DualSense Wireless Controller"
H: Handlers=event30 js1
B: EV=20000b
B: KEY=7fdb000000000000 0 0 0 0
B: ABS=3003f"""
PS_TOUCH = """N: Name="DualSense Wireless Controller Touchpad"
H: Handlers=event31 mouse4
B: EV=b
B: KEY=2420 10000 0 0 0 0
B: ABS=260800000000003"""
PS_MOTION = """N: Name="DualSense Wireless Controller Motion Sensors"
H: Handlers=event32 js2
B: EV=19
B: ABS=3f"""
YDOTOOL = """N: Name="ydotoold virtual device"
H: Handlers=sysrq kbd event21 rfkill mouse3
B: EV=7
B: KEY=ffffffffff 0 ffffff0003007f 1000f7fffffff 7fe001fffff000f 7ffffffffffffff ffffffff0003fdff 7fff8fff00ff03ff 1ffffffffffff07 ffffffffffffffff ffffffffffefffff fffffffffffffffe
B: REL=147"""
KEYBOARD = """N: Name="Teclado"
H: Handlers=sysrq kbd event3 leds
B: EV=120013
B: KEY=1000000000007 ff9f207ac14057ff febeffdfffefffff fffffffffffffffe"""


# ── reconocer los mandos ─────────────────────────────────────────────────────
def test_solo_los_mandos_de_verdad():
    text = "\n\n".join((XBOX, PS, PS_TOUCH, PS_MOTION, YDOTOOL, KEYBOARD))
    assert [p for p, _a in g.list_pads(text)] == ["/dev/input/event22", "/dev/input/event30"]
    assert g.list_pads("") == []


def test_gatillos_que_avisan_dos_veces():
    text = XBOX + "\n\n" + PS
    assert not g._has_trigger_keys("/dev/input/event22", text)      # Xbox: solo eje
    assert g._has_trigger_keys("/dev/input/event30", text)          # PlayStation: botón y eje
    assert not g._has_trigger_keys("/dev/input/event99", text)


def test_cada_botones_en_su_mano():
    assert set(c.PAD_NAMES) == set(g.BUTTONS) == set(c.PAD_KEYS) == set(c.PAD_LABELS)
    assert g.side("left") == g.side("lt") == -1 and g.side("a") == g.side("rt") == 1


# ── de eventos a botones ─────────────────────────────────────────────────────
R = {0: (-32768, 32767), 1: (-32768, 32767), 2: (0, 255), 3: (-32768, 32767), 4: (-32768, 32767),
     5: (0, 255), 16: (-1, 1), 17: (-1, 1)}


def test_botones_y_cruceta():
    d = g.Decoder(0x3003f, R)
    assert d.feed(1, 0x130, 1) == [("press", "a")]
    assert d.feed(1, 0x130, 2) == []                     # la repetición no cuenta
    assert d.feed(1, 0x130, 0) == [("release", "a")]
    assert d.feed(3, 16, -1) == [("press", "left")]
    assert d.feed(3, 16, 1) == [("release", "left"), ("press", "right")]
    assert d.feed(3, 16, 0) == [("release", "right")]
    assert d.feed(1, 0x2ff, 1) == [] and d.feed(0, 0, 0) == []


def test_gatillo_no_tiembla():
    d = g.Decoder(0x3003f, R)
    assert d.feed(3, 2, 60) == []
    assert d.feed(3, 2, 130) == [("press", "lt")]
    assert d.feed(3, 2, 100) == []                       # baja un poco: sigue apretado
    assert d.feed(3, 2, 20) == [("release", "lt")]


def test_gatillo_con_boton_no_cuenta_doble():
    d = g.Decoder(0x3003f, R, keys_have_triggers=True)
    assert d.feed(1, 0x138, 1) == [("press", "lt")]
    assert d.feed(3, 2, 255) == []


def test_palancas():
    d = g.Decoder(0x3003f, R)
    assert d.feed(3, 0, 1500) == []                      # suelta nunca está en cero exacto
    (kind, side, x, y), = d.feed(3, 0, 32767)
    assert (kind, side, y) == ("stick", 0, 0.0) and x == pytest.approx(1.0)
    assert d.feed(3, 0, 32500) == []                     # un pelín: no se avisa
    assert d.feed(3, 0, 0) == [("stick", 0, 0.0, 0.0)]
    (_k, side, x, y), = d.feed(3, 4, -32768)
    assert side == 1 and y == pytest.approx(-1.0)        # hacia arriba, negativo


def test_mandos_genericos():
    # palanca derecha en Z/RZ y gatillos en freno/gas
    m = g.axis_map(1 << 0 | 1 << 1 | 1 << 2 | 1 << 5 | 1 << 9 | 1 << 10)
    assert m[2] == ("s", 1, 0) and m[5] == ("s", 1, 1) and m[10] == ("t", "lt") and m[9] == ("t", "rt")


def test_desenchufarlo_con_algo_apretado():
    d = g.Decoder(0x3003f, R)
    d.feed(1, 0x130, 1)
    d.feed(3, 0, 32767)
    assert d.release_all() == [("release", "a"), ("stick", 0, 0.0, 0.0)]
    assert d.release_all() == []


def test_el_mando_repetido_por_steam_cuenta_una_vez():
    m = g.Merge()
    assert m.feed(1, [("press", "a")]) == [("press", "a")]
    assert m.feed(2, [("press", "a")]) == []
    assert m.feed(1, [("release", "a")]) == []
    assert m.feed(2, [("release", "a")]) == [("release", "a")]
    assert m.feed(2, [("release", "a")]) == []           # soltar sin haber apretado
    assert m.feed(1, [("stick", 0, 1.0, 0.0)]) == [("stick", 0, 1.0, 0.0)]


def test_windows():
    zero = (0,) * 7
    s1 = (0x1000 | 0x0001, 200, 0, 32767, 32767, 0, 0)
    assert g.xstate_changes(zero, s1) == [("press", "a"), ("press", "lt"), ("press", "up"), ("stick", 0, 1.0, -1.0)]
    assert g.xstate_changes(s1, zero) == [("release", "a"), ("release", "lt"), ("release", "up"), ("stick", 0, 0.0, 0.0)]
    assert g.xstate_changes(s1, s1) == []


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="evdev es solo de Linux")
def test_leer_de_un_mando(tmp_path, monkeypatch):
    """El hilo lee de verdad (de una tubería), avisa y se apaga al pedírselo."""
    from gi.repository import GLib
    fifo = tmp_path / "event77"
    os.mkfifo(fifo)
    keep = os.open(fifo, os.O_RDWR | os.O_NONBLOCK)
    monkeypatch.setattr(g, "list_pads", lambda text=None: [(str(fifo), 0x3003f)])
    monkeypatch.setattr(g, "_has_trigger_keys", lambda path, text=None: False)
    monkeypatch.setattr(g.sys, "platform", "linux")
    got = []
    f = g.GamepadFeel(lambda b: got.append(b), lambda b: got.append("-" + b), lambda i, x, y: got.append((i, round(x), round(y))))
    assert f.start() and f.running

    def ev(t, k, v):
        return struct.pack("llHHi", 0, 0, t, k, v)
    data = ev(1, 0x130, 1) + ev(3, 0, 32767) + ev(1, 0x130, 0)
    os.write(keep, data[:30])                            # un evento partido en dos
    time.sleep(0.05)
    os.write(keep, data[30:])
    loop = GLib.MainContext.default()
    end = time.monotonic() + 3
    while time.monotonic() < end and len(got) < 3:
        loop.iteration(False)
        time.sleep(0.005)
    assert got == ["a", (0, 1, 0), "-a"] or got == ["a", "-a", (0, 1, 0)]
    assert f.pads == 1
    t = time.monotonic()
    f.stop()
    assert time.monotonic() - t < 1 and not f.running and f.pads == 0
    os.close(keep)


# ── qué mascotas lo usan ─────────────────────────────────────────────────────
def test_quien_escucha_el_mando():
    cat = {"poses": ["default", "paw", "mouse"], "counter": "both"}
    assert c.resources(cat) == {"keys", "clicks", "move", "pad"}
    assert "pad" not in c.resources({**cat, "gamepad": False})
    assert c.resources({"poses": ["default", "click"]}) == {"clicks"}
    bongo = {"poses": ["default"], "counter": "keys", "key_images": ["South", "dpadup"]}
    assert c.only_pad(bongo) and c.resources(bongo) == {"pad"}
    assert not c.only_pad({"key_images": ["KeyA", "South"]}) and not c.only_pad({})


def test_el_cartel_solo_lo_nombra_si_juegas():
    assert "🎮" not in c.sign_text({"keys", "pad"}, 5, 0, 0)
    assert "🎮 7" in c.sign_text({"keys", "pad"}, 5, 0, 7)
    assert c.sign_text({"pad"}, 5, 5, 0) == "🎮 0"


def test_dibujo_de_cada_boton():
    names = {"South", "DPadUp", "LeftTrigger"}
    assert c.pad_image("a", names) == "South"
    assert c.pad_image("up", names) == "DPadUp"
    assert c.pad_image("lt", names) == "LeftTrigger"     # el vecino de la misma mano
    assert c.pad_image("b", names) == "South"
    assert c.pad_image("a", ()) is None
    assert c.key_target("keys/dpadup") == ("keys", "DpadUp")


def test_contar_y_guardar(tmp_path):
    f = tmp_path / "c.json"
    day = ["2026-12-24"]
    d = c.DayCount(f, today=lambda: day[0])
    d.add(keys=2)
    d.save()
    assert "pad" not in json.loads(f.read_text())
    d.add(pad=3)
    d.save()
    again = c.DayCount(f, today=lambda: day[0])
    assert (again.keys, again.pad) == (2, 3)
    day[0] = "2026-12-25"
    again.add(pad=1)
    assert again.pad == 1 and again.history["2026-12-24"] == [2, 0, 3]
    again.save()
    assert c.DayCount(f, today=lambda: day[0]).history["2026-12-24"] == [2, 0, 3]


def test_cuentas_rotas_no_tumban_la_app(tmp_path):
    f = tmp_path / "c.json"
    f.write_text(json.dumps({"date": "2026-12-24", "keys": "x", "clicks": None, "pad": [1], "history": {"a": [1, 2, 3, 4], "b": [1, 2]}}))
    d = c.DayCount(f, today=lambda: "2026-12-24")
    assert (d.keys, d.clicks, d.pad) == (0, 0, 0) and d.history == {"b": [1, 2]}


# ── empaquetar ───────────────────────────────────────────────────────────────
def test_el_rig_del_mando_se_revisa():
    from animalinux.pack import _clean_rig
    out = _clean_rig({"pad_range": [5, "3"], "pad_buttons": {"a": [1, 2, 3, 4], "zz": [1, 2, 3, 4], "b": [1, 2], "x": ["n"] * 4}})
    assert out == {"pad_range": [5.0, 3.0], "pad_buttons": {"a": [1.0, 2.0, 3.0, 4.0]}}
    assert _clean_rig({"pad_buttons": [1]}) == {}


# ── la mascota ───────────────────────────────────────────────────────────────
@pytest.fixture
def pet(tmp_path):
    from PIL import Image

    from animalinux.overlay.counter import CounterMixin

    class Pet(CounterMixin):
        mode = "counter"
        _paused = _dragging = False
        _crop_box = _orig_size = None
        _base_size = (100, 100)
        _pose, _index = "default", 0

        def __init__(self, poses, **anim):
            self.anim = {"poses": ["default", *poses], **anim}
            self._frames_dir = tmp_path
            self.layers, self.bops, self.hits = None, 0, []
            self._paintable = types.SimpleNamespace(set_layers=lambda la: setattr(self, "layers", la), set_texture=lambda t: None)

        def _has_pose(self, p):
            return p in self.anim["poses"]

        def _frames_for(self, p):
            return [f"{p}{i}" for i in range(2)]

        def _load_texture(self, f):
            return f.stem

        def _gif_bop(self, *a):
            self.bops += 1
    for d in ("paw", "keys"):
        (tmp_path / d).mkdir()
    Image.new("RGBA", (100, 100), (200, 100, 50, 255)).save(tmp_path / "paw" / "frame_0000.png")
    return Pet


PADS = ("paw", "gamepad", "stick", "pad_left", "pad_right")
RIG = {"pad_buttons": {"a": [10, 10, 20, 20], "up": [30, 30, 40, 40]}, "pad_range": [10, 5]}


def test_toma_el_mando_y_lo_suelta(pet, monkeypatch):
    p = pet(PADS, rig=RIG)
    p._rig_setup()
    assert [la[1] for la in p.layers] == ["paw0"]        # en reposo, el teclado de siempre
    p.counter_pad("a", 1)
    names = [la[1] for la in p.layers if la[0] == "tex"]
    assert names == ["gamepad0", "stick0", "stick1", "pad_left0", "pad_right1"] and p.bops == 1
    assert [la[2:] for la in p.layers if la[0] == "light"] == [(0.1, 0.1, 0.2, 0.2)]
    p.counter_pad_release("a")
    now = time.monotonic()
    monkeypatch.setattr(time, "monotonic", lambda: now + 1)
    p._rig_step()
    assert not [la for la in p.layers if la[0] == "light"]
    assert p._pad_check() is True                        # hace un momento que lo soltaste
    monkeypatch.setattr(time, "monotonic", lambda: now + 30)
    assert p._pad_check() is False
    assert [la[1] for la in p.layers] == ["paw0"]
    p._rig_drop()


def test_teclear_le_quita_el_mando(pet):
    p = pet(PADS, rig=RIG)
    p.counter_pad("up", -1)
    assert p._rig["pad"]["on"]
    p.counter_hit("key", 1, None, 30)
    assert not p._rig["pad"]["on"] and not p._rig["pad"]["down"]
    p._rig_drop()


def test_la_palanca_se_mueve_y_un_roce_no_cuenta(pet):
    p = pet(PADS, rig=RIG)
    p.counter_stick(0, 0.1, 0.1)
    assert not p._rig["pad"]["on"]
    p.counter_stick(0, 1.0, -1.0)
    stick = next(la for la in p.layers if la[1] == "stick0")
    assert stick[2:] == pytest.approx((0.1, -0.05))
    p.counter_stick(0, 0.0, 0.0)                         # al soltarla vuelve al centro
    assert next(la for la in p.layers if la[1] == "stick0")[2:] == (0.0, 0.0)
    p._rig_drop()


def test_un_boton_mantenido_no_gasta(pet):
    """Con un botón apretado mucho rato no hay ningún reloj de dibujo corriendo."""
    from PIL import Image
    p = pet((), key_images=["South", "DpadUp"], key_sides={"South": "right", "DpadUp": "left"})
    for n in ("South", "DpadUp"):
        Image.new("RGBA", (4, 4)).save(p._frames_dir / "keys" / f"{n}.png")
    p.counter_pad("a", 1)
    p.counter_pad("up", -1)
    assert {la[1] for la in p.layers} == {"South", "DpadUp"}      # las dos patas a la vez
    now = time.monotonic()
    assert p._rig_step() is False                        # quieto: el reloj se para
    p.counter_pad_release("a")
    assert p._rig["kshow"]["right"][1] < now + 1
    assert p._rig["kshow"]["left"][1] == float("inf")
    p._rig_drop()


def test_sin_mando_dibujado_pulsa_sus_teclas(pet, monkeypatch):
    p = pet(("key_left", "key_right"))
    seen = []
    monkeypatch.setattr(p, "counter_hit", lambda *a, **k: seen.append((a, k)))
    p.counter_pad("up", -1)
    assert seen == [(("key", -1, "↑", 17), {"kps": False})]
    p.counter_pad_release("up")                          # no hay nada que soltar


def test_el_gato_de_ejemplo_trae_el_mando(tmp_path):
    """El programa que dibuja el gato: sus capas y las cajas dentro del lienzo."""
    import importlib.util
    from pathlib import Path
    src = Path(__file__).resolve().parents[1] / "tools" / "pets" / "keycat.py"
    if not src.is_file() or not Path("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf").is_file():
        pytest.skip("sin la tipografía o las herramientas")
    spec = importlib.util.spec_from_file_location("keycat", src)
    k = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(k)
    boxes = k.rig()["pad_buttons"]
    assert set(boxes) == set(g.BUTTONS)
    for x0, y0, x1, y1 in boxes.values():
        assert 0 < x0 < x1 < k.W and 0 < y0 < y1 < k.H
