"""
Sentir el mando de juego (gamepad) para las mascotas «Contador».

Lo único que sale de este módulo es:
  on_button(nombre)   se apretó un botón: «a», «b», «x», «y», «lb», «rb»,
                      «lt», «rt», «ls», «rs», «select», «start», «guide»,
                      «up», «down», «left», «right»
  on_release(nombre)  se soltó
  on_stick(lado, x, y) un palanca se movió: lado 0 = izquierda, 1 = derecha;
                      x, y de -1 a 1

Los nombres son por POSICIÓN, como en un mando de Xbox: «a» es siempre el de
abajo, aunque en el tuyo ponga ✕ o B.

Solo se enciende mientras haya una mascota Contador en el escritorio (ver
core/companion.py). No se guarda qué botón fue ni se envía a ninguna parte:
solo se suma uno a la cuenta del día.

Fuentes:
  evdev   Linux: /dev/input/event* de los mandos. No hace falta ningún
          permiso: el sistema ya deja leer los mandos a quien está sentado
          delante (udev «uaccess»), aunque no deje leer el teclado.
  xinput  Windows: la biblioteca de mandos de Xbox (XInput), que viene con el
          sistema.
"""
import os
import select
import struct
import sys
import threading
import time

from gi.repository import GLib

EV_KEY = 1
EV_ABS = 3
_EVT = struct.Struct("llHHi")            # struct input_event (time, type, code, value)
FLUSH_MS = 25                            # como mucho 40 avisos por segundo
SCAN_S = 3.0                             # cada cuánto se buscan mandos nuevos
DEAD = 0.18                              # la palanca suelta nunca está en el cero exacto
STICK_STEP = 0.04                        # cambios más pequeños no se avisan
TRIGGER_ON = 0.45                        # un gatillo analógico cuenta como apretado

BUTTONS = ("a", "b", "x", "y", "lb", "rb", "lt", "rt", "ls", "rs", "select", "start",
           "guide", "up", "down", "left", "right")
LEFT = frozenset(("lb", "lt", "ls", "select", "up", "down", "left", "right"))

# Linux da los botones por su posición (linux/input-event-codes.h)
_KEYS = {0x130: "a", 0x131: "b", 0x133: "y", 0x134: "x", 0x136: "lb", 0x137: "rb",
         0x138: "lt", 0x139: "rt", 0x13a: "select", 0x13b: "start", 0x13c: "guide",
         0x13d: "ls", 0x13e: "rs",
         0x220: "up", 0x221: "down", 0x222: "left", 0x223: "right"}
# mandos genéricos viejos (BTN_TRIGGER…): solo se sabe el número del botón
_OLD = {0x120: "a", 0x121: "b", 0x122: "x", 0x123: "y", 0x124: "lb", 0x125: "rb",
        0x126: "lt", 0x127: "rt", 0x128: "select", 0x129: "start", 0x12a: "ls", 0x12b: "rs"}
ABS_X, ABS_Y, ABS_Z, ABS_RX, ABS_RY, ABS_RZ = range(6)
ABS_GAS, ABS_BRAKE = 0x09, 0x0a
ABS_HAT0X, ABS_HAT0Y = 0x10, 0x11


def side(button):
    """-1 si lo aprieta la mano izquierda, 1 si la derecha."""
    return -1 if button in LEFT else 1


# ═════════════════════════════ dispositivos (Linux) ═════════════════════════
def _bits(hexwords):
    n = 0
    for w in hexwords.split():
        n = (n << 64) | int(w, 16)
    return n


def list_pads(text=None):
    """[(ruta, ejes)] de los mandos conectados; `ejes` es el mapa de bits de
    los ejes que tiene (un DualSense y un Xbox no usan los mismos)."""
    if text is None:
        try:
            with open("/proc/bus/input/devices", encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            return []
    out = []
    for block in text.split("\n\n"):
        handlers, ev, key, axes = "", 0, 0, 0
        for line in block.splitlines():
            if line.startswith("H: Handlers="):
                handlers = line[len("H: Handlers="):]
            elif line.startswith("B: EV="):
                ev = _bits(line[6:])
            elif line.startswith("B: KEY="):
                key = _bits(line[7:])
            elif line.startswith("B: ABS="):
                axes = _bits(line[7:])
        node = next((h for h in handlers.split() if h.startswith("event")), None)
        if node is None or not (ev >> EV_KEY & 1 and ev >> EV_ABS & 1):
            continue
        # los teclados y ratones virtuales (ydotool…) dicen tener TODOS los
        # botones que existen: con letras o clic izquierdo, no es un mando
        if key >> 30 & 1 or key >> 0x110 & 1:
            continue
        # un mando de verdad: su botón de abajo (BTN_SOUTH), o el primero de un
        # mando genérico (BTN_TRIGGER) con dos ejes. El panel táctil y los
        # sensores de movimiento del mando son dispositivos aparte y no lo tienen
        if key >> 0x130 & 1 or (key >> 0x120 & 1 and axes & 3 == 3):
            out.append(("/dev/input/" + node, axes))
    return out


def access():
    """'ok' | 'none' (no hay ningún mando) | 'no_permission' | 'unsupported'."""
    if sys.platform == "win32":
        return "ok" if _xinput() is not None else "unsupported"
    if not sys.platform.startswith("linux"):
        return "unsupported"
    pads = list_pads()
    if not pads:
        return "none"
    return "ok" if any(os.access(p, os.R_OK) for p, _a in pads) else "no_permission"


def _axis_range(fd, code):
    """(mínimo, máximo) de un eje, o None si el mando no lo tiene."""
    try:
        import fcntl
        buf = bytearray(24)                          # struct input_absinfo: 6 × int32
        fcntl.ioctl(fd, (2 << 30) | (24 << 16) | (ord("E") << 8) | (0x40 + code), buf, True)
        _val, lo, hi, _fz, _fl, _res = struct.unpack("6i", bytes(buf))
        return (lo, hi) if hi > lo else None
    except (OSError, ImportError, struct.error):
        return None


def axis_map(axes, keys_have_triggers=False):
    """{eje: papel} para un mando con esos ejes. La palanca derecha y los
    gatillos cambian de sitio según el fabricante:
      · Xbox, PlayStation y casi todos: palanca derecha = RX/RY, gatillos = Z/RZ
      · genéricos (Android, imitaciones): palanca derecha = Z/RZ, gatillos = freno/gas."""
    def has(c):
        return bool(axes >> c & 1)
    out = {}
    if has(ABS_X) and has(ABS_Y):
        out[ABS_X], out[ABS_Y] = ("s", 0, 0), ("s", 0, 1)
    if has(ABS_RX) and has(ABS_RY):
        out[ABS_RX], out[ABS_RY] = ("s", 1, 0), ("s", 1, 1)
        if not keys_have_triggers:
            if has(ABS_Z):
                out[ABS_Z] = ("t", "lt")
            if has(ABS_RZ):
                out[ABS_RZ] = ("t", "rt")
    elif has(ABS_Z) and has(ABS_RZ):
        out[ABS_Z], out[ABS_RZ] = ("s", 1, 0), ("s", 1, 1)
    if not keys_have_triggers:
        if has(ABS_BRAKE):
            out[ABS_BRAKE] = ("t", "lt")
        if has(ABS_GAS):
            out[ABS_GAS] = ("t", "rt")
    if has(ABS_HAT0X):
        out[ABS_HAT0X] = ("h", "left", "right")
    if has(ABS_HAT0Y):
        out[ABS_HAT0Y] = ("h", "up", "down")
    return out


class Decoder:
    """Los eventos de UN mando → apretados, soltados y palancas (sin leer
    ningún dispositivo: así se prueba solo)."""

    def __init__(self, axes, ranges, keys_have_triggers=False):
        self.map = axis_map(axes, keys_have_triggers)
        self.ranges = ranges
        self.down = set()
        self.sticks = [[0.0, 0.0], [0.0, 0.0]]

    def _set(self, name, on, out):
        if on and name not in self.down:
            self.down.add(name)
            out.append(("press", name))
        elif not on and name in self.down:
            self.down.discard(name)
            out.append(("release", name))

    def feed(self, typ, code, value):
        """[("press"|"release", botón) | ("stick", lado, x, y)]."""
        out = []
        if typ == EV_KEY:
            name = _KEYS.get(code) or _OLD.get(code)
            if name is not None and value in (0, 1):         # 2 = repetición: no cuenta
                self._set(name, value == 1, out)
            return out
        if typ != EV_ABS or code not in self.map:
            return out
        role = self.map[code]
        if role[0] == "h":                                   # la cruceta como eje: -1, 0, 1
            self._set(role[1], value < 0, out)
            self._set(role[2], value > 0, out)
            return out
        lo, hi = self.ranges.get(code) or (-32768, 32767)
        f = min(1.0, max(0.0, (value - lo) / (hi - lo)))
        if role[0] == "t":
            on = role[1] in self.down
            self._set(role[1], f > (TRIGGER_ON - 0.15 if on else TRIGGER_ON), out)
            return out
        st = self.sticks[role[1]]
        v = f * 2 - 1
        v = 0.0 if abs(v) < DEAD else (v - DEAD * (1 if v > 0 else -1)) / (1 - DEAD)
        if abs(v - st[role[2]]) >= STICK_STEP or (v == 0.0) != (st[role[2]] == 0.0):
            st[role[2]] = v
            out.append(("stick", role[1], st[0], st[1]))
        return out

    def release_all(self):
        """El mando se desconectó con algo apretado."""
        out = [("release", n) for n in sorted(self.down)]
        self.down.clear()
        for i, st in enumerate(self.sticks):
            if st != [0.0, 0.0]:
                self.sticks[i] = [0.0, 0.0]
                out.append(("stick", i, 0.0, 0.0))
        return out


class Merge:
    """Varios mandos → una sola historia. Con un juego abierto, Steam crea un
    mando virtual que repite lo del tuyo: sin esto, cada botón contaría doble."""

    def __init__(self):
        self.held = {}                   # botón → {mandos que lo tienen apretado}

    def feed(self, pad, events):
        out = []
        for e in events:
            if e[0] == "stick":
                out.append(e)
                continue
            kind, name = e
            who = self.held.setdefault(name, set())
            if kind == "press":
                if not who:
                    out.append(e)
                who.add(pad)
            elif pad in who:
                who.discard(pad)
                if not who:
                    out.append(e)
        return out


# ═════════════════════════════ Windows ══════════════════════════════════════
_XBITS = ((0x1000, "a"), (0x2000, "b"), (0x4000, "x"), (0x8000, "y"), (0x0100, "lb"),
          (0x0200, "rb"), (0x0020, "select"), (0x0010, "start"), (0x0040, "ls"), (0x0080, "rs"),
          (0x0001, "up"), (0x0002, "down"), (0x0004, "left"), (0x0008, "right"))


def _xinput():
    """La biblioteca XInput del sistema, o None."""
    if sys.platform != "win32":
        return None
    import ctypes
    for name in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
        try:
            return ctypes.WinDLL(name)
        except OSError:
            continue
    return None


def xstate_changes(before, now):
    """Dos lecturas de XInput (botones, gatillo izq., der., lx, ly, rx, ry) →
    los mismos avisos que `Decoder.feed`."""
    out = []

    def names(st):
        s = {n for bit, n in _XBITS if st[0] & bit}
        if st[1] > 255 * TRIGGER_ON:
            s.add("lt")
        if st[2] > 255 * TRIGGER_ON:
            s.add("rt")
        return s

    def stick(st, i):
        vals = []
        for k in (0, 1):
            v = max(-1.0, st[3 + i * 2 + k] / 32767)
            vals.append(0.0 if abs(v) < DEAD else (v - DEAD * (1 if v > 0 else -1)) / (1 - DEAD))
        return vals[0], -vals[1]                             # en Windows arriba es positivo
    was, are = names(before), names(now)
    out += [("press", n) for n in BUTTONS if n in are - was]
    out += [("release", n) for n in BUTTONS if n in was - are]
    for i in (0, 1):
        a, b = stick(before, i), stick(now, i)
        if a != b and (max(abs(a[0] - b[0]), abs(a[1] - b[1])) >= STICK_STEP or b == (0.0, 0.0)):
            out.append(("stick", i, b[0], b[1]))
    return out


# ═════════════════════════════ el vigilante ═════════════════════════════════
class GamepadFeel:
    """Lee los mandos en un hilo y entrega los avisos en el hilo de GTK."""

    def __init__(self, on_button, on_release=None, on_stick=None):
        self._on_button = on_button
        self._on_release = on_release
        self._on_stick = on_stick
        self._lock = threading.Lock()
        self._queue = []
        self._stick = {}
        self._flush_id = 0
        self._thread = None
        self._stop = threading.Event()
        self._wake_r = self._wake_w = None
        self.pads = 0                    # cuántos hay conectados ahora

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        if self.running:
            return True
        if sys.platform == "win32":
            target = self._run_xinput
        elif sys.platform.startswith("linux"):
            target = self._run_evdev
        else:
            return False
        self._stop.clear()
        if sys.platform != "win32":
            self._wake_r, self._wake_w = os.pipe()
        self._thread = threading.Thread(target=self._guard, args=(target,),
                                        name="gamepad", daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._stop.set()
        if self._wake_w is not None:
            try:
                os.write(self._wake_w, b"x")
            except OSError:
                pass
        t = self._thread
        if t is not None and t is not threading.current_thread():
            t.join(timeout=2)
        self._thread = None
        for fd in (self._wake_r, self._wake_w):
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
        self._wake_r = self._wake_w = None
        self.pads = 0
        with self._lock:
            self._queue, self._stick = [], {}
            if self._flush_id:
                GLib.source_remove(self._flush_id)
                self._flush_id = 0

    def _guard(self, target):
        try:
            target()
        except Exception:  # noqa: BLE001
            import traceback
            traceback.print_exc()

    # ── del hilo al de GTK ───────────────────────────────────────────────
    def _emit(self, events):
        if not events:
            return
        with self._lock:
            for e in events:
                if e[0] == "stick":
                    self._stick[e[1]] = (e[2], e[3])         # solo importa la última posición
                elif len(self._queue) < 64:
                    self._queue.append(e)
            if not self._flush_id and not self._stop.is_set():
                self._flush_id = GLib.timeout_add(FLUSH_MS, self._flush)

    def _flush(self):
        with self._lock:
            queue, sticks = self._queue, self._stick
            self._queue, self._stick, self._flush_id = [], {}, 0
        try:
            for kind, name in queue:
                if kind == "press":
                    self._on_button(name)
                elif self._on_release is not None:
                    self._on_release(name)
            if self._on_stick is not None:
                for i, (x, y) in sticks.items():
                    self._on_stick(i, x, y)
        except Exception:  # noqa: BLE001
            import traceback
            traceback.print_exc()
        return False

    # ── Linux ────────────────────────────────────────────────────────────
    def _run_evdev(self):
        fds, dec, rest = {}, {}, {}
        merge = Merge()
        next_scan = 0.0
        size = _EVT.size

        def drop(fd):
            os.close(fd)
            fds.pop(fd, None)
            rest.pop(fd, None)
            self._emit(merge.feed(fd, dec.pop(fd).release_all()))
            self.pads = len(fds)
        try:
            while not self._stop.is_set():
                now = time.monotonic()
                if now >= next_scan:                 # mandos enchufados después
                    next_scan = now + SCAN_S
                    known = set(fds.values())
                    for path, axes in list_pads():
                        if path in known:
                            continue
                        try:
                            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
                        except OSError:
                            continue
                        fds[fd] = path
                        ranges = {c: _axis_range(fd, c) for c in range(0x12) if axes >> c & 1}
                        dec[fd] = Decoder(axes, ranges, _has_trigger_keys(path))
                    self.pads = len(fds)
                r, _w, _x = select.select(list(fds) + [self._wake_r], [], [], SCAN_S)
                for fd in r:
                    if fd == self._wake_r:
                        return
                    try:
                        data = os.read(fd, size * 64)
                    except BlockingIOError:
                        continue
                    except OSError:                  # desenchufado
                        drop(fd)
                        continue
                    if not data:
                        drop(fd)
                        continue
                    data = rest.pop(fd, b"") + data
                    cut = len(data) - len(data) % size
                    if cut < len(data):
                        rest[fd] = data[cut:]
                    out = []
                    for _s, _us, typ, code, value in _EVT.iter_unpack(data[:cut]):
                        out += dec[fd].feed(typ, code, value)
                    self._emit(merge.feed(fd, out))
        finally:
            for fd in fds:
                try:
                    os.close(fd)
                except OSError:
                    pass

    # ── Windows ──────────────────────────────────────────────────────────
    def _run_xinput(self):
        import ctypes
        lib = _xinput()
        if lib is None:
            return

        class State(ctypes.Structure):
            _fields_ = [("packet", ctypes.c_uint32), ("buttons", ctypes.c_uint16),
                        ("lt", ctypes.c_uint8), ("rt", ctypes.c_uint8),
                        ("lx", ctypes.c_int16), ("ly", ctypes.c_int16),
                        ("rx", ctypes.c_int16), ("ry", ctypes.c_int16)]
        zero = (0,) * 7
        last, packet = {}, {}
        merge = Merge()
        next_scan = 0.0
        while not self._stop.is_set():
            now = time.monotonic()
            scan = now >= next_scan
            if scan:                                 # preguntar por uno ausente es lento: solo a ratos
                next_scan = now + SCAN_S
            for i in range(4):
                if i not in last and not scan:
                    continue
                st = State()
                if lib.XInputGetState(i, ctypes.byref(st)) != 0:
                    if i in last:
                        self._emit(merge.feed(i, xstate_changes(last.pop(i), zero)))
                        packet.pop(i, None)
                    continue
                if packet.get(i) == st.packet:
                    continue
                packet[i] = st.packet
                cur = (st.buttons, st.lt, st.rt, st.lx, st.ly, st.rx, st.ry)
                self._emit(merge.feed(i, xstate_changes(last.get(i, zero), cur)))
                last[i] = cur
            self.pads = len(last)
            self._stop.wait(0.012 if last else SCAN_S)


def _has_trigger_keys(path, text=None):
    """¿Ese mando avisa de sus gatillos como BOTONES? (los de PlayStation dan
    las dos cosas a la vez: contarían doble)."""
    if text is None:
        try:
            with open("/proc/bus/input/devices", encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            return False
    node = path.rsplit("/", 1)[-1]
    for block in text.split("\n\n"):
        lines = block.splitlines()
        if any(ln.startswith("H: Handlers=") and node in ln[12:].split() for ln in lines):
            key = next((_bits(ln[7:]) for ln in lines if ln.startswith("B: KEY=")), 0)
            return bool(key >> 0x138 & 1)
    return False
