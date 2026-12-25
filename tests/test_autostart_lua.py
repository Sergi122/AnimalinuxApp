"""Arranque automático en Hyprland con configuración Lua (hyprland.lua)."""
import shutil
import subprocess

import pytest

from animalinux.backends.linux import autostart


@pytest.fixture
def hypr(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("HYPRLAND_INSTANCE_SIGNATURE", "prueba")   # sesión de Hyprland
    d = tmp_path / "hypr"
    d.mkdir()
    (d / "hyprland.lua").write_text('require("config/autostart")\n', encoding="utf-8")
    monkeypatch.setattr(autostart, "_bin_path", lambda: '/home/ana "x"/.local/bin/animalinux')
    return d


def test_lua_enable_disable_and_no_duplicate_loader(hypr):
    assert not autostart.is_enabled()
    autostart.set_enabled(True)
    assert autostart.is_enabled()
    assert (hypr / "animalinux.lua").is_file()
    assert not list(hypr.rglob("*.conf"))                  # nada de exec-once en .conf
    autostart.set_enabled(False)
    assert not autostart.is_enabled() and not (hypr / "animalinux.lua").exists()
    autostart.set_enabled(True)
    main = (hypr / "hyprland.lua").read_text(encoding="utf-8")
    assert main.count(autostart.LUA_MARK) == 1
    assert main.startswith('require("config/autostart")')  # lo del usuario queda igual


@pytest.mark.skipif(not shutil.which("lua"), reason="sin intérprete lua")
def test_generated_lua_runs_the_daemon_on_start(hypr):
    autostart.set_enabled(True)
    stub = hypr / "stub.lua"
    stub.write_text(
        'local cbs = {}\n'
        'hl = {on = function(ev, cb) cbs[ev] = cb end, exec_cmd = function(c) print("EXEC:" .. c) end}\n'
        'local function require(_) end\n'
        f'dofile("{hypr / "hyprland.lua"}")\n'
        'cbs["hyprland.start"]()\n', encoding="utf-8")
    # hyprland.lua del usuario hace require(): en la prueba no existe ese módulo
    (hypr / "hyprland.lua").write_text(
        (hypr / "hyprland.lua").read_text(encoding="utf-8").replace('require("config/autostart")', ""),
        encoding="utf-8")
    out = subprocess.run(["lua", str(stub)], capture_output=True, text=True, timeout=10)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == 'EXEC:/home/ana "x"/.local/bin/animalinux --daemon'
    # desactivado: el cargador sigue pero no hace nada (ni error)
    autostart.set_enabled(False)
    out = subprocess.run(["lua", str(stub)], capture_output=True, text=True, timeout=10)
    assert "EXEC" not in out.stdout
