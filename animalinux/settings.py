"""
Configuración persistente del usuario — settings.json en el directorio de configuración
"""
import copy
import json
import os
import threading

from . import paths

_LOCK = threading.Lock()     # el chequeo de actualizaciones guarda desde otro hilo

_PATH = paths.CONFIG_DIR / "settings.json"

_DEFAULTS = {
    "tutorial_paint_shown":  False,
    "tutorial_pixel_shown":  False,
    "autosave_minutes":      5,
    "auto_update_check":     True,
    "last_update_check":     0,
    "update_available":      "",
    "gnome_shell_pets":      True,    # GNOME: mascotas Con vida dentro del shell
}


_cache = (None, {})          # (firma del archivo, contenido)


def _load() -> dict:
    """El contenido de settings.json. Se consulta muchas veces por segundo:
    solo se vuelve a leer si el archivo cambió. No modificar lo que devuelve."""
    global _cache
    try:
        st = os.stat(_PATH)
        sign = (str(_PATH), st.st_ino, st.st_mtime_ns, st.st_size)
        if _cache[0] == sign:
            return _cache[1]
        d = json.loads(paths.read_text(_PATH))
    except Exception:
        return {}
    d = d if isinstance(d, dict) else {}
    _cache = (sign, d)
    return d


def _save(data: dict):
    """Escritura atómica: un corte de luz a mitad no deja el archivo roto."""
    _PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = _PATH.with_name(f"{_PATH.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    paths.swap_in(tmp, _PATH)


def get(key: str, default=None):
    v = _load().get(key, _DEFAULTS.get(key, default))
    return copy.deepcopy(v) if isinstance(v, (dict, list)) else v


def set_val(key: str, value):
    with _LOCK:                       # leer-cambiar-guardar sin pisar a otro hilo
        d = dict(_load())
        d[key] = value
        _save(d)
