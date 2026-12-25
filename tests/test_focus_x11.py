"""Las mascotas nunca se quedan con el teclado (escritorios X11): mientras
escribes en otra ventana aparecen, se esconden y vuelven, y no se pierde ni
una tecla. Con gestores de ventanas de verdad, en una pantalla aparte."""
import os
import shutil
import subprocess
import sys
import time

import pytest

PETS = """
import gi, sys
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib
from animalinux.overlay import _x11_hints as H
KEYS = len(sys.argv) > 1
wins = []
def pet(x):
    w = Gtk.Window(title="mascota", decorated=False, resizable=False)
    w.set_size_request(300, 200)
    w.connect("realize", lambda *_: H.apply_ewmh_hints_early(w, keyboard=KEYS))
    w.connect("map", lambda *_: H.apply_ewmh_hints_late(w, keyboard=KEYS))
    w.present(); wins.append(w)
loop = GLib.MainLoop()
pet(0)
if not KEYS:
    GLib.timeout_add(250, lambda: pet(1))
    GLib.timeout_add(500, lambda: wins[0].set_visible(False))
    GLib.timeout_add(750, lambda: wins[0].set_visible(True))
GLib.timeout_add(1500, loop.quit)
loop.run()
"""


@pytest.fixture(params=["marco", "metacity", "openbox"])      # (xfwm4 solo va bien dentro de Xfce)
def desk(request):
    wm = request.param
    if not shutil.which("Xvfb") or not shutil.which(wm):
        pytest.skip(f"hacen falta Xvfb y {wm}")
    pytest.importorskip("Xlib")
    r, w = os.pipe()
    env = {k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY", "LD_PRELOAD")}
    quiet = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    x = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "1000x800x24"], pass_fds=[w], **quiet)
    os.close(w)
    env.update(DISPLAY=":" + os.read(r, 16).decode().strip(), GDK_BACKEND="x11", GSK_RENDERER="cairo",
               PYTHONPATH=os.pathsep.join(p for p in sys.path if p))
    os.close(r)
    m = subprocess.Popen(["dbus-run-session", "--", wm] if shutil.which("dbus-run-session") else [wm], env=env, **quiet)
    from Xlib import display
    d = display.Display(env["DISPLAY"])
    check = d.intern_atom("_NET_SUPPORTING_WM_CHECK")
    for _ in range(100):                                    # hasta que el gestor esté listo
        if d.screen().root.get_full_property(check, 0):
            break
        time.sleep(.05)
    else:
        pytest.skip(f"{wm} no arrancó")
    yield d, env
    d.close()
    for p in (m, x):
        p.terminate()
        p.wait(5)


def _typing(d, env, *args):
    """Escribe sin parar en una ventana ajena mientras corre PETS → (enviadas, recibidas, últimas 5)."""
    from Xlib import X, XK
    from Xlib.ext import xtest
    root = d.screen().root
    win = root.create_window(100, 100, 400, 300, 0, d.screen().root_depth, event_mask=X.KeyPressMask)
    win.set_wm_name("Notas")
    win.set_wm_hints(flags=1, input=1)
    win.map()
    d.sync()
    active = d.intern_atom("_NET_ACTIVE_WINDOW")
    for _ in range(40):                                     # el gestor la pone donde quiere y le da el teclado
        time.sleep(.15)
        now = root.get_full_property(active, 0)
        if now and now.value[0] == win.id:
            break
        at = root.translate_coords(win, 200, 150)
        for kind, detail, x, y in ((X.MotionNotify, 0, at.x, at.y), (X.ButtonPress, 1, 0, 0), (X.ButtonRelease, 1, 0, 0)):
            xtest.fake_input(d, kind, detail, x=x, y=y)
            d.sync()
    else:
        pytest.skip("este gestor no funciona fuera de su escritorio")
    code = d.keysym_to_keycode(XK.string_to_keysym("a"))
    sent, got, tail = 0, 0, 0
    p = subprocess.Popen([sys.executable, "-c", PETS, *args], env=env)
    end = None
    while end is None or time.monotonic() < end:
        if end is None and p.poll() is not None:            # ya se cerraron: unas teclas más y listo
            end, tail = time.monotonic() + .35, got
        xtest.fake_input(d, X.KeyPress, code)
        xtest.fake_input(d, X.KeyRelease, code)
        d.sync()
        sent += 1
        time.sleep(.03)
        while d.pending_events():
            got += d.next_event().type == X.KeyPress
    assert p.returncode == 0
    win.destroy()
    d.sync()
    return sent, got, got - tail


def test_typing_is_never_interrupted(desk):
    sent, got, _ = _typing(*desk)
    assert sent > 30 and sent - got <= 1, f"se perdieron {sent - got} de {sent} teclas"


def test_pitch_takes_keys_and_gives_them_back(desk):
    """La cancha sí usa teclas (Escape); al cerrarla, el teclado vuelve solo."""
    sent, got, after = _typing(*desk, "cancha")
    assert after >= 5, "al acabar el partido el teclado no volvió a la ventana"
