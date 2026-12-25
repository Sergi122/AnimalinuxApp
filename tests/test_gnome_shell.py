"""Modo GNOME: la extensión de GNOME Shell dibuja las mascotas Con vida y la app solo
le pasa la lista (backends/linux/gnome_shell.py + MascotManager)."""
import json

import pytest

from animalinux.backends.linux import gnome_shell as gs
from animalinux.core import mascot_manager as mm


# ---------- sincronización con la extensión ----------
def test_write_sync_is_atomic_json(tmp_path, monkeypatch):
    f = tmp_path / "cfg" / "gnome-shell.json"
    monkeypatch.setattr(gs, "sync_path", lambda: f)
    gs.write_sync([{"id": "a1", "scale": 2.3, "fps": 8, "rev": 0}], hidden=True)
    assert json.loads(f.read_text()) == {
        "pets": [{"id": "a1", "scale": 2.3, "fps": 8, "rev": 0}], "hidden": True}
    assert [p.name for p in f.parent.iterdir()] == ["gnome-shell.json"]   # sin .tmp


def test_extension_files_are_packaged():
    meta = json.loads((gs.SRC / "metadata.json").read_text())
    assert meta["uuid"] == gs.UUID
    assert int(meta["version"]) >= 1
    assert "51" in meta["shell-version"]
    assert (gs.SRC / "extension.js").is_file()


def test_install_copies_only_when_missing_or_older(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    dst = gs.user_ext_dir()
    assert gs.install() is True
    assert (dst / "extension.js").read_text() == (gs.SRC / "extension.js").read_text()
    assert gs.install() is False                          # misma versión: no toca
    meta = json.loads((dst / "metadata.json").read_text())
    meta["version"] = 0
    (dst / "metadata.json").write_text(json.dumps(meta))
    assert gs.install() is True                           # vieja: se actualiza


def test_install_respects_a_developer_symlink(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    dst = gs.user_ext_dir()
    dst.parent.mkdir(parents=True)
    try:
        dst.symlink_to(gs.SRC)
    except OSError:                      # Windows sin permiso de enlaces (el modo es solo Linux)
        pytest.skip("este sistema no deja crear enlaces simbólicos")
    assert gs.install() is False
    assert dst.is_symlink()


@pytest.mark.parametrize("desk,expected", [
    ("GNOME", True), ("ubuntu:GNOME", True), ("GNOME-Classic:GNOME", True),
    ("Hyprland", False), ("KDE", False), ("", False)])
def test_is_gnome(monkeypatch, desk, expected):
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", desk)
    assert gs.is_gnome() is expected


def test_ensure_is_off_outside_gnome(monkeypatch):
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "Hyprland")
    assert gs.ensure() == "off"


def test_ensure_states(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "GNOME")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setattr(gs, "enabled_in_settings", lambda: True)
    monkeypatch.setattr(gs, "_add_to_enabled_list", lambda: True)
    calls = []
    monkeypatch.setattr(gs, "_shell_call", lambda m, p=None, timeout_ms=0: calls.append(m))
    monkeypatch.setattr(gs, "info", lambda: {"state": 1})
    assert gs.ensure() == "active"
    monkeypatch.setattr(gs, "info", lambda: {})          # el shell aún no la conoce
    assert gs.ensure() == "relogin"
    monkeypatch.setattr(gs, "enabled_in_settings", lambda: False)
    assert gs.ensure() == "off"


# ---------- gestor: quién dibuja cada mascota ----------
class _Win:
    def __init__(self, app, anim, frames_dir, on_moved=None):
        self.anim, self.mode, self.destroyed = anim, anim.get("mode", "life"), False

    def start(self):
        pass

    def destroy_window(self):
        self.destroyed = True

    def set_paused(self, p):
        pass

    def set_visible(self, v):
        pass

    def set_mood(self, m):
        pass


class _Lib:
    def __init__(self, anims, folder):
        self.animations, self.folder = anims, folder
        for aid in anims:
            (folder / aid).mkdir()
            (folder / aid / "frame_0000.png").touch()

    def frames_dir(self, aid):
        return self.folder / aid


class _App:
    def __init__(self, anims, folder):
        self.library = _Lib(anims, folder)
        self.companion = None


@pytest.fixture
def manager(monkeypatch, tmp_path):
    anims = {"life1": {"id": "life1", "mode": "life", "scale": 2.0, "fps": 8},
             "cnt1": {"id": "cnt1", "mode": "counter", "scale": 1.0, "fps": 8},
             "gif1": {"id": "gif1", "mode": "gif", "scale": 1.0, "fps": 10}}
    writes = []
    monkeypatch.setattr(gs, "write_sync", lambda pets, hidden=False, mood=None: writes.append(
        ([dict(p) for p in pets], hidden)))
    monkeypatch.setattr(mm, "MascotWindow", _Win)
    m = mm.MascotManager(_App(anims, tmp_path))
    m.shell_mode = True
    return m, anims, writes


def test_a_pet_whose_drawings_are_gone_is_not_opened(manager):
    m, anims, writes = manager
    anims["rota"] = {"id": "rota", "name": "Rota", "mode": "life"}      # borraron su carpeta a mano
    anims["gif2"] = dict(anims["gif1"], id="gif2"); (m.library.folder / "gif2").mkdir()
    for a in anims.values(): m.spawn(a)
    assert set(m.shell) == {"life1"} and set(m.mascots) == {"cnt1", "gif1"}


def test_living_pets_go_to_the_extension_others_keep_their_window(manager):
    m, anims, writes = manager
    for a in anims.values():
        m.spawn(a)
    assert set(m.shell) == {"life1"}
    assert set(m.mascots) == {"cnt1", "gif1"}
    assert writes[-1] == ([{"id": "life1", "scale": 2.0, "fps": 8, "rev": 0, "loop_from": {}, "walk_px": 0}], False)


def test_turn_off_reload_hide_and_quit(manager):
    m, anims, writes = manager
    m.spawn(anims["life1"])
    m.reload("life1")
    assert writes[-1][0][0]["rev"] == 1                  # la extensión recarga poses
    anims["life1"]["scale"] = 3.0
    m.set_scale("life1", 3.0)
    assert writes[-1][0][0]["scale"] == 3.0
    m.set_hidden_all(True)
    assert writes[-1][1] is True                         # no molestar
    m.set_hidden_all(False)
    m.set_visible("life1", False)
    assert writes[-1] == ([], False)
    m.spawn(anims["life1"])
    m.destroy_all()                                      # cerrar la app: se van
    assert writes[-1] == ([], False) and not m.shell


def test_changing_mode_moves_between_extension_and_window(manager):
    m, anims, writes = manager
    m.spawn(anims["life1"])
    anims["life1"]["mode"] = "counter"
    m.set_mode("life1", "counter")
    assert "life1" not in m.shell and "life1" in m.mascots
    anims["life1"]["mode"] = "life"
    win = m.mascots["life1"]
    m.set_mode("life1", "life")
    assert win.destroyed and "life1" in m.shell and "life1" not in m.mascots


def test_leave_shell_falls_back_to_windows(manager):
    m, anims, writes = manager
    m.spawn(anims["life1"])
    m.leave_shell()
    assert not m.shell_mode and "life1" in m.mascots
    assert writes[-1] == ([], False)


def test_without_shell_mode_nothing_changes(manager):
    m, anims, writes = manager
    m.shell_mode = False
    m.spawn(anims["life1"])
    assert "life1" in m.mascots and not m.shell and not writes


def test_sports_games_and_toys_borrow_the_pets_and_give_them_back(manager):
    """En modo GNOME nadie encontraba a las mascotas: «Hace falta al menos una…»."""
    m, anims, writes = manager
    for a in anims.values():
        m.spawn(a)
    assert set(m.shell) == {"life1"}
    m.borrow("sport")
    assert not m.shell and "life1" in m.mascots and writes[-1][0] == []
    m.borrow("toys")
    m.give_back("sport")
    assert "life1" in m.mascots                          # todavía hay un juguete
    m.give_back("toys")
    assert set(m.shell) == {"life1"} and set(m.mascots) == {"cnt1", "gif1"}
    m.give_back("toys")                                  # de más: no pasa nada
    m.shell_mode = False
    m.borrow("sport")                                    # fuera de GNOME no hace nada
    assert set(m.shell) == {"life1"}
