"""Pantalla X11 falsa para las pruebas.

No vale `Xvfb -displayfd`: va probando desde :0 y, si el escritorio no tiene el enchufe abstracto (Hyprland), se queda
con SU número y al salir le borra `/tmp/.X11-unix/X1`: hasta reiniciar sesión no abre ningún juego ni programa de X11.
"""
import os
import subprocess
import time
from pathlib import Path


def start_xvfb(size="1000x800x24"):
    """(proceso, ":N") con un número alto que nadie usa."""
    first = 100 + os.getpid() % 400
    for n in range(first, first + 60):
        sock = Path(f"/tmp/.X11-unix/X{n}")
        if sock.exists() or Path(f"/tmp/.X11-unix/X{n}_").exists() or Path(f"/tmp/.X{n}-lock").exists():
            continue
        p = subprocess.Popen(["Xvfb", f":{n}", "-screen", "0", size], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(200):
            if p.poll() is not None:            # otro se adelantó con ese número
                break
            if sock.exists():
                return p, f":{n}"
            time.sleep(.05)
        if p.poll() is None:
            p.terminate()
    raise RuntimeError("Xvfb no arrancó")
