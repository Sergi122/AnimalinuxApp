"""Cinnamon en Wayland: ventanas y cursor preguntados por D-Bus."""
import json
from types import SimpleNamespace

import pytest
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib  # noqa: E402

from animalinux.backends import linux  # noqa: E402
from animalinux.backends.linux import cinnamon  # noqa: E402


class Bus:
    """Contesta como org.Cinnamon.Eval: (salió bien, JSON)."""

    def __init__(self, value, good=True):
        self.answer, self.asked = (good, json.dumps(value)), []

    def call_sync(self, *args):
        self.asked.append(args[4].unpack()[0])
        return SimpleNamespace(unpack=lambda: self.answer)

    def call(self, *args):
        self.asked.append(args[4].unpack()[0])
        self.reply = lambda told=args[-2], width=args[-1]: told(self, None, width)

    def call_finish(self, _res):
        return SimpleNamespace(unpack=lambda: self.answer)


@pytest.mark.parametrize("env, expected", [
    ({"XDG_CURRENT_DESKTOP": "X-Cinnamon", "WAYLAND_DISPLAY": "wayland-0"}, True),
    ({"XDG_CURRENT_DESKTOP": "X-Cinnamon"}, False),                       # X11: lo hace x11win
    ({"XDG_CURRENT_DESKTOP": "Hyprland", "WAYLAND_DISPLAY": "wayland-1"}, False),
    ({"XDG_CURRENT_DESKTOP": "X-Cinnamon", "WAYLAND_DISPLAY": "wayland-0", "ANIMALINUX_X11_FORCED": "1"}, False)])
def test_only_cinnamon_on_wayland(monkeypatch, env, expected):
    for k in ("XDG_CURRENT_DESKTOP", "WAYLAND_DISPLAY", "ANIMALINUX_X11_FORCED"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    assert cinnamon.is_cinnamon_wayland() is expected


def test_windows_come_in_gtk_units():
    rects = [[320, 278, 960, 518], [0, 0, 1280, 760]]
    assert cinnamon.windows(1280, Bus([1280, rects])) == [tuple(r) for r in rects]
    assert cinnamon.windows(1280, Bus([2560, rects]))[0] == (160, 139, 480, 259)      # pantalla al doble


def test_no_windows_is_not_the_same_as_no_answer():
    assert cinnamon.windows(1280, Bus([1280, []])) == []
    assert cinnamon.windows(1280, Bus("algo falló", good=False)) is None

    class Closed:
        def call_sync(self, *a):
            raise GLib.Error("no hay nadie")
    assert cinnamon.windows(1280, Closed()) is None


def test_a_hidden_pet_comes_back_with_another_surface():
    from gi.repository import Gdk, Gtk
    if Gdk.Display.get_default() is None:
        pytest.skip("sin pantalla")
    w = Gtk.Window()
    cinnamon.new_surface_each_time(w)
    w.set_visible(True)
    first = w.get_surface()
    w.set_visible(False)
    assert first is not None and not w.get_realized() and w.get_surface() is None
    w.set_visible(True)
    assert w.get_surface() is not None and w.get_surface() is not first
    w.destroy()


def test_small_windows_are_not_ground(monkeypatch):
    monkeypatch.setattr(cinnamon, "windows", lambda width: [(10, 20, 60, 90), (100, 200, 700, 600)])
    assert linux._platforms_cinnamon(1280) == [(100, 700, 200)]
    assert (100, 200, 700, 600) in linux.window_rects()


def test_the_pointer_is_asked_without_waiting(monkeypatch):
    bus = Bus([1280, [640, 400]])
    monkeypatch.setattr(cinnamon.Gio, "bus_get_sync", lambda *_: bus)
    p = cinnamon._Pointer()
    assert p.get(1280) is None and p.get(1280) is None and len(bus.asked) == 1      # una pregunta a la vez
    bus.reply()
    assert p.get(1280) == (640, 400)
    p._asked -= 1
    bus.answer = (False, "")
    p.get(1280)
    bus.reply()
    assert p.last is None
    p.get(1280)
    assert len(bus.asked) == 2                                      # no contestó: se deja en paz un rato
