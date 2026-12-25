"""Lo que gasta AnimaLinux ahora mismo: CPU y memoria de la app entera
(el proceso principal con todas las mascotas y, en Linux, también el icono de
la bandeja, que es un proceso aparte). Se muestra en la ventana principal.

CPU en % de UN núcleo, como `top` (100 % = un núcleo entero ocupado).
"""
import os
import sys
import time


def _children(pid):
    out = []
    try:
        for tid in os.listdir(f"/proc/{pid}/task"):
            with open(f"/proc/{pid}/task/{tid}/children") as f:
                out += [int(c) for c in f.read().split()]
    except OSError:
        pass
    return out


def _linux_pids():
    me = os.getpid()
    pids, todo = [me], [me]
    while todo:                      # hijos y nietos (bandeja, ffmpeg…)
        for c in _children(todo.pop()):
            if c not in pids:
                pids.append(c)
                todo.append(c)
    return pids


def _linux_sample():
    """(segundos de CPU acumulados, bytes de RAM) de la app y sus hijos."""
    tck = os.sysconf("SC_CLK_TCK")
    page = os.sysconf("SC_PAGE_SIZE")
    cpu = rss = 0
    for pid in _linux_pids():
        try:
            with open(f"/proc/{pid}/stat") as f:
                fields = f.read().rsplit(")", 1)[1].split()
            cpu += (int(fields[11]) + int(fields[12])) / tck     # utime + stime
            with open(f"/proc/{pid}/statm") as f:
                rss += int(f.read().split()[1]) * page
        except (OSError, IndexError, ValueError):
            continue
    return cpu, rss


def _win_sample():
    import ctypes
    from ctypes import wintypes as wt

    class PMC(ctypes.Structure):
        _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
    # copia propia de la biblioteca y con sus tipos: el «proceso actual» es un
    # puntero de 64 bits y, pasado como un número corriente, no vale (todo salía a 0)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wt.HANDLE
    k32.GetProcessTimes.argtypes = [wt.HANDLE] + [ctypes.POINTER(wt.FILETIME)] * 4
    k32.K32GetProcessMemoryInfo.argtypes = [wt.HANDLE, ctypes.POINTER(PMC), wt.DWORD]
    h = k32.GetCurrentProcess()
    c, e, kt, ut = (wt.FILETIME() for _ in range(4))
    ok = k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt), ctypes.byref(ut))
    ft = lambda f: ((f.dwHighDateTime << 32) | f.dwLowDateTime) / 1e7  # noqa: E731
    pmc = PMC()
    pmc.cb = ctypes.sizeof(PMC)
    if not ok or not k32.K32GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return ft(kt) + ft(ut), pmc.WorkingSetSize


class Usage:
    def __init__(self):
        self._last = None

    def sample(self):
        """(cpu_% o None la primera vez, MB de RAM)."""
        try:
            cpu, rss = _win_sample() if sys.platform == "win32" else _linux_sample()
        except Exception:  # noqa: BLE001
            return None, None
        now = time.monotonic()
        pct = None
        if self._last is not None:
            dt = now - self._last[0]
            if dt > 0:
                pct = max(0.0, (cpu - self._last[1]) / dt * 100)
        self._last = (now, cpu)
        return pct, rss / (1024 * 1024)
