"""Las ventanas del escritorio en X11 y en Sway: bordes para caminar y pausa
a pantalla completa. (Con libwnck esto fallaba en silencio: es de GTK3.)"""
import os
import shutil
import subprocess
import sys

import pytest

from animalinux.backends import linux as be
from animalinux.backends.linux import workarea, x11win


@pytest.fixture()
def xserver(monkeypatch):
    if not shutil.which("Xvfb"):
        pytest.skip("hace falta Xvfb")
    pytest.importorskip("Xlib")
    r, w = os.pipe()
    p = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "1000x800x24"],
                         pass_fds=[w], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.close(w)
    num = os.read(r, 16).decode().strip()
    os.close(r)
    monkeypatch.setenv("DISPLAY", f":{num}")
    monkeypatch.setattr(x11win, "_desk", None)
    yield f":{num}"
    x11win._desk = None
    p.terminate()
    p.wait(5)


def _window(dpy, x, y, w, h, **props):
    from Xlib import Xatom
    win = dpy.screen().root.create_window(x, y, w, h, 0, 24)
    for name, (kind, vals) in props.items():
        if kind == "atom":
            vals = [dpy.intern_atom(v) for v in vals]
        win.change_property(dpy.intern_atom(name), Xatom.ATOM if kind == "atom" else Xatom.CARDINAL, 32, vals)
    win.map()
    return win


def test_reads_windows_and_fullscreen(xserver):
    from Xlib import Xatom, display
    d = display.Display(xserver)
    root = d.screen().root
    normal = ("atom", ["_NET_WM_WINDOW_TYPE_NORMAL"])
    wins = [
        _window(d, 100, 120, 400, 300, _NET_WM_WINDOW_TYPE=normal, _NET_FRAME_EXTENTS=("n", [2, 2, 30, 2])),
        _window(d, 80, 60, 540, 440, _NET_WM_WINDOW_TYPE=normal, _GTK_FRAME_EXTENTS=("n", [20, 20, 10, 30])),
        _window(d, 0, 0, 300, 200, _NET_WM_WINDOW_TYPE=normal, _NET_WM_STATE=("atom", ["_NET_WM_STATE_HIDDEN"])),
        _window(d, 0, 0, 300, 200, _NET_WM_WINDOW_TYPE=("atom", ["_NET_WM_WINDOW_TYPE_UTILITY"])),
        _window(d, 0, 0, 300, 200, _NET_WM_WINDOW_TYPE=normal, _NET_WM_DESKTOP=("n", [1])),
        _window(d, 0, 0, 1000, 800, _NET_WM_WINDOW_TYPE=normal, _NET_WM_PID=("n", [999999]),
                _NET_WM_STATE=("atom", ["_NET_WM_STATE_FULLSCREEN"])),
        _window(d, 0, 0, 1000, 800, _NET_WM_WINDOW_TYPE=normal, _NET_WM_PID=("n", [os.getpid()]),
                _NET_WM_STATE=("atom", ["_NET_WM_STATE_FULLSCREEN"])),
    ]
    gone = _window(d, 0, 0, 200, 200)
    ids = [w.id for w in wins] + [gone.id]
    gone.destroy()                      # una ventana que se cierra a media consulta
    root.change_property(d.intern_atom("_NET_CLIENT_LIST_STACKING"), Xatom.WINDOW, 32, ids)
    root.change_property(d.intern_atom("_NET_CURRENT_DESKTOP"), Xatom.CARDINAL, 32, [0])
    d.sync()
    rects, full = x11win.snapshot()
    assert (98, 90, 502, 422) in rects                   # con su marco
    assert (100, 70, 600, 470) in rects                  # sin la sombra de GTK
    assert len(rects) == 4 and full is None              # + las dos a pantalla completa

    active = d.intern_atom("_NET_ACTIVE_WINDOW")
    root.change_property(active, Xatom.WINDOW, 32, [wins[5].id]); d.sync()
    assert x11win.snapshot(windows=False) == ([], (0, 0, 1000, 800))
    assert x11win.snapshot(2, windows=False)[1] == (0, 0, 500, 400)     # pantalla al 200 %
    root.change_property(active, Xatom.WINDOW, 32, [wins[6].id]); d.sync()
    assert x11win.snapshot(windows=False)[1] is None     # la cancha es nuestra
    d.close()


def test_no_x11_is_not_an_error(monkeypatch):
    monkeypatch.setattr(x11win, "_desk", None)
    monkeypatch.delenv("DISPLAY", raising=False)
    assert x11win.snapshot() is None


def test_loads_next_to_gtk4():
    """Lo que rompía libwnck: tiene que convivir con GTK4 en el mismo proceso."""
    code = ("import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk;"
            "from animalinux.backends.linux import x11win; import sys;"
            "assert 'gi.repository.Wnck' not in sys.modules")
    subprocess.run([sys.executable, "-c", code], check=True, timeout=30)


def test_sway_windows(monkeypatch):
    view = {"pid": 7, "visible": True, "rect": {"x": 10, "y": 50, "width": 600, "height": 400},
            "deco_rect": {"height": 24}}
    tree = {"nodes": [{"nodes": [{"rect": {"x": 0, "y": 0, "width": 1920, "height": 1080},
                                  "nodes": [view, dict(view, visible=False)],
                                  "floating_nodes": [dict(view, deco_rect={"height": 0},
                                                          rect={"x": 700, "y": 90, "width": 300, "height": 200})]}]}]}
    monkeypatch.setenv("SWAYSOCK", "/x")
    monkeypatch.setattr(workarea, "_i3_query", lambda p, k: tree if k == 4 else None)
    assert sorted(be._platforms_sway()) == [(10, 610, 26), (700, 1000, 90)]
    monkeypatch.delenv("SWAYSOCK")
    assert be._platforms_sway() is None


def test_fullscreen_only_rests_the_covered_monitor():
    from animalinux.core.mascot_manager import MascotManager as M
    left, right = type("W", (), {"_mon_x": 0, "_mon_y": 0}), type("W", (), {"_mon_x": 1920, "_mon_y": 0})
    screen = (1920, 0, 3840, 1080)
    assert not M._covered(left, screen) and M._covered(right, screen)
    assert M._covered(left, True) and not M._covered(right, False)
