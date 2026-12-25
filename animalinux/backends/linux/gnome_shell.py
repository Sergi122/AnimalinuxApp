"""Modo GNOME: las mascotas Con vida se dibujan DENTRO de GNOME Shell.

En GNOME, Mutter no tiene wlr-layer-shell y la ventana transparente a pantalla completa
del backend X11 pelea con él (la baja bajo la barra superior, gasta ~3 veces más CPU).
La extensión `animalinux@sergi122.github.io` (animalinux/data/gnome-shell) dibuja las
mascotas como parte del propio shell. La app sigue decidiendo QUÉ mascotas hay: las
escribe en ~/.config/animalinux/gnome-shell.json y la extensión vigila ese archivo.

Estados de `ensure()`:
  "active"  → la extensión corre: las mascotas Con vida van por ella.
  "relogin" → recién instalada/activada para el próximo inicio de sesión (GNOME no
              carga extensiones nuevas sin volver a entrar); mientras, ventanas X11.
  "off"     → no es GNOME, el usuario lo apagó en Ajustes o no se pudo.
"""
import json
import os
import shutil
from pathlib import Path

from gi.repository import Gio, GLib

from . import dirs

UUID = "animalinux@sergi122.github.io"
SRC = Path(__file__).resolve().parents[2] / "data" / "gnome-shell" / UUID

# estados de GNOME Shell (js/misc/extensionUtils.js ExtensionState)
_ACTIVE = 1


def is_gnome() -> bool:
    desk = os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
    return "GNOME" in desk.split(":") or desk == "GNOME"


def enabled_in_settings() -> bool:
    from ... import settings
    return bool(settings.get("gnome_shell_pets", True))


def sync_path() -> Path:
    return dirs()[1] / "gnome-shell.json"


def user_ext_dir() -> Path:
    data = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share")))
    return data / "gnome-shell" / "extensions" / UUID


def _version(meta: Path) -> int:
    try:
        return int(json.loads(meta.read_text(encoding="utf-8")).get("version", 0))
    except (OSError, ValueError, TypeError):
        return 0


def install() -> bool:
    """Copia la extensión a ~/.local/share/gnome-shell/extensions si falta o es vieja.
    Devuelve True si copió algo (GNOME la carga recién en el próximo inicio de sesión)."""
    if not SRC.is_dir():
        return False
    dst = user_ext_dir()
    if dst.is_symlink() or _version(dst / "metadata.json") >= _version(SRC / "metadata.json"):
        return False
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(SRC, tmp)
    if dst.exists():
        shutil.rmtree(dst)
    tmp.rename(dst)
    return True


def _shell_call(method, params=None, timeout_ms=1500):
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        return bus.call_sync(
            "org.gnome.Shell", "/org/gnome/Shell", "org.gnome.Shell.Extensions",
            method, params, None, Gio.DBusCallFlags.NONE, timeout_ms, None).unpack()
    except GLib.Error:
        return None


def info() -> dict:
    """Datos de la extensión según el shell en marcha ({} si no la conoce)."""
    r = _shell_call("GetExtensionInfo", GLib.Variant("(s)", (UUID,)))
    return dict(r[0]) if r else {}


def is_active() -> bool:
    return int(info().get("state", 0)) == _ACTIVE


def _add_to_enabled_list() -> bool:
    """Para el próximo inicio de sesión (la extensión aún no está cargada)."""
    src = Gio.SettingsSchemaSource.get_default()
    if src is None or src.lookup("org.gnome.shell", True) is None:
        return False
    s = Gio.Settings.new("org.gnome.shell")
    cur = list(s.get_strv("enabled-extensions"))
    if UUID not in cur:
        s.set_strv("enabled-extensions", cur + [UUID])
    dis = list(s.get_strv("disabled-extensions"))
    if UUID in dis:
        s.set_strv("disabled-extensions", [u for u in dis if u != UUID])
    Gio.Settings.sync()
    return True


def ensure() -> str:
    if not (is_gnome() and enabled_in_settings() and SRC.is_dir()):
        return "off"
    try:
        copied = install()
    except OSError:
        return "off"
    data = info()
    if data and int(data.get("state", 0)) == _ACTIVE:
        return "active"
    if data:                                    # cargada pero apagada: encenderla ya
        _shell_call("EnableExtension", GLib.Variant("(s)", (UUID,)))
        if is_active():
            return "active"
    if copied or not data:
        return "relogin" if _add_to_enabled_list() else "off"
    return "off"


def disable():
    """El usuario apagó el modo GNOME: lista vacía y extensión apagada."""
    write_sync([], False)
    _shell_call("DisableExtension", GLib.Variant("(s)", (UUID,)))


def write_sync(pets, hidden=False, mood=None):
    """pets: [{"id", "scale", "fps", "rev"}]. Escritura atómica (la extensión la vigila)."""
    path = sync_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conf = {"pets": pets, "hidden": bool(hidden)}
    if mood:
        conf["mood"] = mood
    data = json.dumps(conf, ensure_ascii=False)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(data, encoding="utf-8")
    os.replace(tmp, path)
