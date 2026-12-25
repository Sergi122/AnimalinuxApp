"""Arranque automático y suelo en cada escritorio, y quién está grabando."""
from types import SimpleNamespace

import sys

import pytest

from animalinux.backends.linux import autostart
from animalinux.core import sysmon
from animalinux.overlay.live_animation import LiveAnimationMixin


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / ".config"))
    for k in ("SWAYSOCK", "HYPRLAND_INSTANCE_SIGNATURE", "XDG_CURRENT_DESKTOP"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(autostart, "_bin_path", lambda: "/usr/bin/animalinux")
    return tmp_path


def _hypr(home, **files):
    d = home / ".config" / "hypr"
    d.mkdir(parents=True)
    for name, text in files.items():
        (d / f"{name}.conf").write_text(text, encoding="utf-8")
    return d


def test_hyprland_line_goes_to_the_main_file_not_to_hypridle(home, monkeypatch):
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "Hyprland")
    d = _hypr(home, hypridle="general {}\n", hyprland="monitor=,preferred,auto,1\n")
    autostart.set_enabled(True)
    assert "animalinux" in (d / "hyprland.conf").read_text() and autostart.is_enabled()
    assert (d / "hypridle.conf").read_text() == "general {}\n"
    autostart.set_enabled(False)
    assert not autostart.is_enabled()
    autostart.set_enabled(True)
    assert (d / "hyprland.conf").read_text().count("animalinux --daemon") == 1


@pytest.mark.skipif(sys.platform == "win32", reason="solo Linux")
@pytest.mark.parametrize("desktop", ["KDE", "ubuntu:GNOME", "X-Cinnamon", "MATE", "XFCE"])
def test_other_desktops_use_xdg_even_with_an_old_hypr_folder(home, monkeypatch, desktop):
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", desktop)
    d = _hypr(home, hyprland="# mío\n")
    autostart.set_enabled(True)
    f = home / ".config" / "autostart" / "animalinux.desktop"
    assert autostart.is_enabled() and "Exec=/usr/bin/animalinux --daemon" in f.read_text()
    assert (d / "hyprland.conf").read_text() == "# mío\n"
    autostart.set_enabled(False)
    assert not f.exists() and not autostart.is_enabled()


@pytest.mark.skipif(sys.platform == "win32", reason="solo Linux")
def test_sway_uses_its_config(home, monkeypatch):
    monkeypatch.setenv("SWAYSOCK", "/run/x.sock")
    conf = home / ".config" / "sway" / "config"
    autostart.set_enabled(True)                  # sin archivo propio: el de /etc sigue valiendo
    text = conf.read_text()
    assert text.startswith("include /etc/sway/config\n") and "exec /usr/bin/animalinux --daemon" in text
    autostart.set_enabled(False)
    assert not autostart.is_enabled()
    conf.write_bytes(b"# a\xf1o\nset $mod Mod4\n")            # no es UTF-8: no se toca
    autostart.set_enabled(True)
    assert conf.read_bytes().startswith(b"# a\xf1o\nset $mod Mod4\n") and autostart.is_enabled()


def test_long_recorder_names_are_recognised(tmp_path):
    def proc(pid, comm, cmd):
        d = tmp_path / str(pid)
        d.mkdir()
        (d / "comm").write_text(comm + "\n")
        (d / "cmdline").write_bytes(cmd.encode() + b"\0-w\0screen\0")
    names = {"gpu-screen-recorder", "wf-recorder"}
    proc(10, "gpu-screen-reco", "/usr/bin/gpu-screen-recorder-gtk")     # la ventana, no graba
    assert not sysmon._running(names, str(tmp_path))
    proc(11, "gpu-screen-reco", "/usr/bin/gpu-screen-recorder")
    assert sysmon._running(names, str(tmp_path))


def test_windows_of_the_second_monitor_are_ground():
    pet = SimpleNamespace(_floor_y=980, _mon_x=1920, _mon_y=0, _cat_h=100,
                          _platforms=lambda: [(2100, 2900, 700)])
    assert LiveAnimationMixin._ground_for_x(pet, 500, 0) == 600
    assert LiveAnimationMixin._support_at(pet, 500, 600) == 600
    assert LiveAnimationMixin._ground_for_x(pet, 100, 0) == 980      # ahí no hay ventana


@pytest.mark.skipif(sys.platform == "win32", reason="solo Linux")
def test_virtual_screens_are_not_a_real_gpu(tmp_path):
    from animalinux.backends import linux
    drm = tmp_path / "drm"

    def card(n, driver):
        (tmp_path / "drivers" / driver).mkdir(parents=True, exist_ok=True)
        d = drm / f"card{n}" / "device"
        d.mkdir(parents=True)
        (d / "driver").symlink_to(tmp_path / "drivers" / driver)
    nv = str(tmp_path / "no-nvidia")
    assert not linux._has_gpu(str(drm), nv)              # ni siquiera hay carpeta
    card(0, "vmwgfx")
    (drm / "card0-Virtual-1").mkdir()
    assert not linux._has_gpu(str(drm), nv)
    card(1, "amdgpu")
    assert linux._has_gpu(str(drm), nv)


@pytest.mark.parametrize("before, gpu, mint, after", [
    (None, False, False, "cairo"),       # sin tarjeta gráfica: dibujo directo
    ("ngl", False, True, "cairo"),       # Mint lo pone solo, porque OpenGL va emulado
    ("ngl", True, True, "cairo"),        # …también con una tarjeta demasiado vieja
    ("ngl", True, False, "ngl"),         # con tarjeta, quien lo puso fue el usuario
    ("gl", False, True, "gl"),           # lo demás se respeta siempre
    (None, True, True, None),
])
def test_drawing_mode_without_a_real_graphics_card(before, gpu, mint, after):
    from animalinux.backends import linux
    env = {} if before is None else {"GSK_RENDERER": before}
    linux._pick_renderer(env, gpu, mint)
    assert env.get("GSK_RENDERER") == after


@pytest.mark.parametrize("renderer", ["cairo", "ngl"])
def test_theme_has_no_css_errors(renderer, monkeypatch):
    from gi.repository import Gtk
    from animalinux.ui import theme
    monkeypatch.setenv("GSK_RENDERER", renderer)
    theme._get_provider()
    bad, prov = [], Gtk.CssProvider()
    prov.connect("parsing-error", lambda _p, sec, err: bad.append((sec.get_start_location().lines, err.message)))
    prov.load_from_data((theme._css_main() + theme._css_modern() + theme._css_software()).encode())
    assert bad == []
    assert ("data:image/png" in theme._css_software()) == (renderer == "cairo")
