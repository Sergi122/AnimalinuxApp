"""Rutas donde AnimaLinux guarda todo (las decide el backend de la plataforma:
XDG en Linux, %APPDATA%/%LOCALAPPDATA% en Windows)."""
import os
import time
from pathlib import Path

from .backends import current as _backend

APP_NAME = "animalinux"

# librería de animaciones (frames ya procesados) / config + library.json /
# runtime (IPC)
DATA_DIR, CONFIG_DIR, RUNTIME_DIR = _backend.dirs()

ANIMATIONS_DIR = DATA_DIR / "animations"   # un subdir por animación con sus frames .png
LIBRARY_FILE = CONFIG_DIR / "library.json"  # metadatos + estado del escritorio
SOCKET_FILE = RUNTIME_DIR / "ipc.sock"      # IPC single-instance / tray


def swap_in(tmp, dest):
    """Pone `tmp` en el sitio de `dest` de una vez. En Windows no se puede
    mientras alguien lo tenga abierto (el antivirus, el indexador, otro hilo):
    dura un instante, así que se insiste en vez de perder lo guardado."""
    insist(lambda: os.replace(tmp, dest))


def read_text(path):
    """El texto de un archivo de datos; en Windows, esperando si lo están cambiando justo ahora."""
    return insist(lambda: path.read_text(encoding="utf-8"))


def insist(do):
    for wait in (.01, .02, .04, .08, .15, .3, .5):
        try:
            return do()
        except PermissionError:
            if os.name != "nt":
                raise
            time.sleep(wait)
    return do()


def find_dirs(root, test, depth=4, limit=3000):
    """Las carpetas más altas (la propia `root` o las de dentro) que cumplen
    `test`. Al descomprimir, lo que se busca suele quedar un par de carpetas más
    adentro. Con tope, por si alguien elige su carpeta personal."""
    found, level, seen = [], [Path(root)], 0
    for _ in range(depth + 1):
        deeper = []
        for d in level:
            seen += 1
            if seen > limit:
                return found
            try:
                if test(d):
                    found.append(d)
                else:
                    deeper += sorted(x for x in d.iterdir() if x.is_dir() and not x.name.startswith(".") and not x.is_symlink())
            except OSError:
                continue
        level = deeper
    return found


def ensure_dirs():
    for d in (DATA_DIR, CONFIG_DIR, ANIMATIONS_DIR):
        d.mkdir(parents=True, exist_ok=True)
    # el directorio de ejecución (IPC, logs) solo debe ser accesible por el usuario
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        RUNTIME_DIR.chmod(0o700)
    except OSError:
        pass
