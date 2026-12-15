"""
Sentir el teclado y los clics del ratón para las mascotas «Contador».

Lo único que sale de este módulo es:
  on_keys(n, códigos)  «se tocaron n teclas»; códigos = las últimas teclas
                       (código físico de Linux, o None si no se sabe) para que
                       la mascota pulse la misma tecla en su dibujo
  on_click(boton)      «clic con el botón 1 (izq.), 2 (medio) o 3 (der.)»
  on_release(boton)    se soltó ese botón (la mano dibujada deja de apretar)
  on_move(dx, dy)      el mouse se movió (en «cuentas» del ratón, sin saber
                       dónde está el puntero): solo si una mascota tiene la
                       capa «mouse» (want incluye "move")

Solo se enciende mientras haya una mascota Contador en el escritorio (ver
core/companion.py). Las teclas no se guardan, no se escriben en ningún
archivo y no se envían a ninguna parte: se muestran un instante y se olvidan.

Fuentes, en orden de preferencia:
  evdev   Linux (Wayland y X11): lee /dev/input/event*. Hace falta poder
          leerlos (grupo «input», el mismo que usan ydotool o los atajos
          globales); si no se puede, `status()` lo dice y la ventana
          Compañía ofrece pedir el permiso con un clic (pkexec).
  xinput  Linux con sesión X11 y sin ese permiso: eventos «raw» de XInput2,
          que cualquier programa X puede pedir. No hace falta nada.
  win32   Windows: no mira qué tecla fue (solo que hubo una). GetLastInputInfo dice cuándo
          hubo actividad; si el ratón no se movió ni se pulsó, fue el teclado.
"""
import os
import select
import struct
import sys
import threading
import time

from gi.repository import GLib

EV_KEY = 1
EV_REL = 2
EV_ABS = 3
BTN_TOUCH = 0x14a
TOUCH_TO_MOUSE = 1.5      # un touchpad mide en otras unidades: ~«cuentas» de ratón por milímetro
BTN_MOUSE = {0x110: 1, 0x112: 2, 0x111: 3}      # izquierdo, medio, derecho
_EVT = struct.Struct("llHHi")                    # struct input_event (time, type, code, value)
FLUSH_MS = 30                                    # como mucho ~33 avisos por segundo


def _is_key(code):
    """Teclas «de escribir» (también las multimedia): todo lo que no es un
    botón de ratón, joystick o pantalla táctil."""
    return code < 0x100 or 0x160 <= code < 0x2c0


# ═════════════════════════════ dispositivos (Linux) ═════════════════════════
def _bits(hexwords):
    """Mapa de bits de /proc/bus/input/devices («B: KEY=…»): palabras en hex,
    la más significativa primero."""
    n = 0
    for w in hexwords.split():
        n = (n << 64) | int(w, 16)
    return n


def list_devices(text=None):
    """[(ruta, 'kbd'|'mouse')] de los teclados y ratones del equipo."""
    if text is None:
        try:
            with open("/proc/bus/input/devices", encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            return []
    out = []
    for block in text.split("\n\n"):
        handlers, ev, key = "", 0, 0
        for line in block.splitlines():
            if line.startswith("H: Handlers="):
                handlers = line[len("H: Handlers="):]
            elif line.startswith("B: EV="):
                ev = _bits(line[6:])
            elif line.startswith("B: KEY="):
                key = _bits(line[7:])
        node = next((h for h in handlers.split() if h.startswith("event")), None)
        if node is None or not ev & (1 << EV_KEY):
            continue
        path = "/dev/input/" + node
        # teclado de verdad: tiene A, Z y espacio (descarta botones de
        # encendido, tapas de portátil, mandos de volumen...)
        if all(key >> k & 1 for k in (30, 44, 57)):
            out.append((path, "kbd"))
        elif key >> 0x110 & 1:
            out.append((path, "mouse"))
    return out


def evdev_access():
    """'ok' | 'no_permission' | 'unsupported' para leer los dispositivos."""
    if not sys.platform.startswith("linux"):
        return "unsupported"
    devs = list_devices()
    if not any(kind == "kbd" for _p, kind in devs):
        return "unsupported"
    readable = [p for p, kind in devs if kind == "kbd" and os.access(p, os.R_OK)]
    return "ok" if readable else "no_permission"


def grant_command(user=None):
    """Orden (lista) que da el permiso: al usuario se le suma al grupo
    «input» (para siempre, desde el próximo inicio de sesión) y, para no
    tener que salir y entrar, se le da lectura AHORA a los dispositivos que ya
    están conectados (setfacl; se pierde al reiniciar, pero para entonces el
    grupo ya vale)."""
    user = user or os.environ.get("USER") or os.getlogin()
    script = ('set -e; usermod -aG input "$1"; '
              'if command -v setfacl >/dev/null; then '
              'for d in /dev/input/event*; do setfacl -m "u:$1:r" "$d" || true; done; fi')
    return ["pkexec", "/bin/sh", "-c", script, "sh", user]


# ═════════════════════════════ el vigilante ═════════════════════════════════
class InputFeel:
    """Arranca la mejor fuente disponible en un hilo y entrega los avisos en
    el hilo principal de GTK, agrupados (nunca más de ~33 por segundo)."""

    def __init__(self, on_keys, on_click, on_move=None, on_release=None):
        # qué recursos se piden: {"keys", "clicks"}. Con solo «clicks» ni
        # siquiera se abren los teclados (ver core/companion.apply_input)
        self.want = frozenset({"keys", "clicks"})
        self._on_keys = on_keys
        self._on_click = on_click
        self._on_move = on_move
        self._on_release = on_release
        self._dx = self._dy = 0.0
        self._releases = []
        self._lock = threading.Lock()
        self._keys = 0
        self._codes = []
        self._clicks = []
        self._flush_id = 0
        self._thread = None
        self._stop = threading.Event()
        self._wake_r = self._wake_w = None
        self.source = None          # "evdev" | "xinput" | "win32" | None
        self.reason = "off"         # por qué no hay fuente: "no_permission" | "unsupported" | "off"

    # ── estado ────────────────────────────────────────────────────────────
    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def status(self):
        """('ok', fuente) | ('no_permission', None) | ('unsupported', None) | ('off', None)."""
        if self.running and self.source:
            return "ok", self.source
        return self.reason, None

    # ── arranque / parada ────────────────────────────────────────────────
    def start(self, want=None):
        if want is not None:
            self.want = frozenset(want)
        if self.running:
            return True
        self._stop.clear()
        target = None
        if sys.platform == "win32":
            target, self.source = self._run_win32, "win32"
        else:
            acc = evdev_access()
            if acc == "ok":
                target, self.source = self._run_evdev, "evdev"
            elif os.environ.get("XDG_SESSION_TYPE", "").lower() == "x11" and os.environ.get("DISPLAY"):
                target, self.source = self._run_xinput, "xinput"
            else:
                self.reason = acc
        if target is None:
            self.source = None
            return False
        self.reason = "ok"
        self._wake_r, self._wake_w = (os.pipe() if sys.platform != "win32" else (None, None))
        self._thread = threading.Thread(target=self._guard, args=(target,),
                                        name="inputfeel", daemon=True)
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
        self.source = None
        self.reason = "off"
        if self._flush_id:
            GLib.source_remove(self._flush_id)
            self._flush_id = 0

    def _wants_kind(self, kind):
        """Teclados solo si se piden teclas; ratones solo si se piden clics
        (o el movimiento)."""
        if kind == "kbd":
            return "keys" in self.want
        return bool({"clicks", "move"} & self.want)

    def restart(self):
        self.stop()
        return self.start()

    def _guard(self, target):
        try:
            target()
        except Exception:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            self.reason = "unsupported"

    # ── de los hilos al hilo de GTK ──────────────────────────────────────
    def _key(self, code=None):
        with self._lock:
            self._keys += 1
            if len(self._codes) < 16:
                self._codes.append(code)
            self._schedule()

    def _click(self, button):
        with self._lock:
            if len(self._clicks) < 16:
                self._clicks.append(button)
            self._schedule()

    def _release(self, button):
        with self._lock:
            if len(self._releases) < 16:
                self._releases.append(button)
            self._schedule()

    def _move(self, dx, dy):
        with self._lock:
            self._dx += dx
            self._dy += dy
            self._schedule()

    def _schedule(self):
        if not self._flush_id:
            self._flush_id = GLib.timeout_add(FLUSH_MS, self._flush)

    def _flush(self):
        with self._lock:
            keys, codes, clicks = self._keys, self._codes, self._clicks
            rel, dx, dy = self._releases, self._dx, self._dy
            self._keys, self._codes, self._clicks = 0, [], []
            self._releases, self._dx, self._dy = [], 0.0, 0.0
            self._flush_id = 0
        try:
            if keys:
                self._on_keys(keys, codes)
            if (dx or dy) and self._on_move is not None:
                self._on_move(dx, dy)
            for b in clicks:
                self._on_click(b)
            if self._on_release is not None:
                for b in rel:
                    self._on_release(b)
        except Exception:  # noqa: BLE001
            import traceback
            traceback.print_exc()
        return False

    # ── Linux: /dev/input ────────────────────────────────────────────────
    def _run_evdev(self):
        fds = {}                # fd -> ruta
        rest = {}               # fd -> bytes de un evento que llegó a medias
        absk = {}               # fd -> escala de un touchpad (cuentas → «ratón»)
        last = {}               # fd -> [x, y] último punto absoluto del dedo
        next_scan = 0.0
        size = _EVT.size
        try:
            while not self._stop.is_set():
                now = time.monotonic()
                if now >= next_scan:          # teclados/ratones enchufados después
                    next_scan = now + 3.0
                    known = set(fds.values())
                    for path, kind in list_devices():
                        if path in known or not self._wants_kind(kind):
                            continue
                        try:
                            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
                        except OSError:
                            continue
                        fds[fd] = path
                        absk[fd] = _abs_scale(fd)
                    if not fds:
                        self.reason = evdev_access()
                        if self.reason != "ok":
                            return
                r, _w, _x = select.select(list(fds) + [self._wake_r], [], [], 2.0)
                for fd in r:
                    if fd == self._wake_r:
                        return
                    try:
                        data = os.read(fd, size * 64)
                    except BlockingIOError:
                        continue
                    except OSError:               # desenchufado
                        os.close(fd)
                        fds.pop(fd, None)
                        rest.pop(fd, None)
                        last.pop(fd, None)
                        continue
                    if not data:                  # se cerró del otro lado
                        os.close(fd)
                        fds.pop(fd, None)
                        rest.pop(fd, None)
                        last.pop(fd, None)
                        continue
                    data = rest.pop(fd, b"") + data
                    cut = len(data) - len(data) % size
                    if cut < len(data):
                        rest[fd] = data[cut:]
                    move = "move" in self.want
                    for _s, _us, typ, code, value in _EVT.iter_unpack(data[:cut]):
                        if typ == EV_REL:
                            if move and code in (0, 1):          # REL_X / REL_Y
                                self._move(value if code == 0 else 0, value if code == 1 else 0)
                            continue
                        if typ == EV_ABS:
                            if move and code in (0, 1):          # ABS_X / ABS_Y (touchpad)
                                p = last.setdefault(fd, [None, None])
                                if p[code] is not None:
                                    d = (value - p[code]) * absk.get(fd, 0.0)
                                    self._move(d if code == 0 else 0, d if code == 1 else 0)
                                p[code] = value
                            continue
                        if typ != EV_KEY:
                            continue
                        if code == BTN_TOUCH and value == 0:     # levantó el dedo
                            last.pop(fd, None)
                            continue
                        if code in BTN_MOUSE:
                            if "clicks" in self.want:
                                if value == 1:
                                    self._click(BTN_MOUSE[code])
                                elif value == 0:
                                    self._release(BTN_MOUSE[code])
                        elif value == 1 and _is_key(code) and "keys" in self.want:
                            self._key(code)
        finally:
            for fd in fds:
                try:
                    os.close(fd)
                except OSError:
                    pass

    # ── Linux X11: XInput2 «raw» ─────────────────────────────────────────
    def _run_xinput(self):
        from Xlib import display
        from Xlib.ext import ge, xinput
        d = display.Display()
        try:
            info = d.query_extension("XInputExtension")
            if not info or not info.present:
                self.reason = "unsupported"
                return
            root = d.screen().root
            root.xinput_select_events([(xinput.AllMasterDevices,
                                        (xinput.RawKeyPressMask if "keys" in self.want else 0)
                                        | (xinput.RawButtonPressMask | xinput.RawButtonReleaseMask
                                           if "clicks" in self.want else 0)
                                        | (xinput.RawMotionMask if "move" in self.want else 0))])
            d.flush()
            xfd = d.fileno()
            while not self._stop.is_set():
                r, _w, _x = select.select([xfd, self._wake_r], [], [], 2.0)
                if self._wake_r in r:
                    return
                while d.pending_events():
                    ev = d.next_event()
                    if ev.type & 0x7f != ge.GenericEventCode or getattr(ev, "extension", None) != info.major_opcode:
                        continue
                    if ev.evtype == xinput.RawKeyPress:
                        k = _raw_detail(ev)
                        self._key(k - 8 if isinstance(k, int) and k >= 8 else None)
                    elif ev.evtype in (xinput.RawButtonPress, xinput.RawButtonRelease):
                        b = _raw_detail(ev)
                        if b in (1, 2, 3):            # 4–7 = rueda: no es un clic
                            (self._click if ev.evtype == xinput.RawButtonPress else self._release)(b)
                    elif ev.evtype == xinput.RawMotion:
                        dx, dy = _raw_motion(getattr(ev, "data", None))
                        if dx or dy:
                            self._move(dx, dy)
        finally:
            d.close()

    # ── Windows: actividad sin mirar las teclas ──────────────────────────
    def _run_win32(self):
        import ctypes
        from ctypes import wintypes as wt

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]

        user32 = ctypes.windll.user32
        lii = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
        pt = wt.POINT()
        state = None
        while not self._stop.wait(1 / 40):
            if not user32.GetLastInputInfo(ctypes.byref(lii)):
                continue
            user32.GetCursorPos(ctypes.byref(pt))
            buttons = tuple(bool(user32.GetAsyncKeyState(vk) & 0x8000) for vk in (1, 4, 2))
            now = (lii.dwTime, pt.x, pt.y, buttons)
            keys, clicks = win32_step(state, now)
            if state is not None:
                if "move" in self.want and (pt.x, pt.y) != state[1:3]:
                    self._move(pt.x - state[1], pt.y - state[2])
                if "clicks" in self.want:
                    for i, (a, b) in enumerate(zip(state[3], buttons)):
                        if a and not b:
                            self._release((1, 2, 3)[i])
            state = now
            if "clicks" in self.want:
                for b in clicks:
                    self._click(b)
            if keys and "keys" in self.want:
                self._key(None)


def win32_step(prev, now):
    """(teclas, [botones]) entre dos sondeos de Windows. prev/now =
    (último_input_ms, x, y, (izq, medio, der)). Hubo actividad sin que el
    ratón se moviera ni cambiara un botón → fue el teclado."""
    if prev is None:
        return 0, []
    t0, x0, y0, b0 = prev
    t1, x1, y1, b1 = now
    clicks = [i + 1 for i, (a, b) in enumerate(zip(b0, b1)) if b and not a]
    keys = int(t1 != t0 and (x0, y0) == (x1, y1) and b0 == b1)
    return keys, clicks


def _raw_detail(ev):
    """Botón de un XI_RawButtonPress. python-xlib no decodifica los eventos
    raw: guarda lo que sigue a «evtype» y ahí el «detail» va tras
    deviceid(2) + time(4)."""
    data = getattr(ev, "data", None)
    if isinstance(data, (bytes, bytearray)) and len(data) >= 10:
        return struct.unpack_from("=I", data, 6)[0]
    detail = getattr(data, "detail", None) if data is not None else None
    return detail if isinstance(detail, int) else 1


def _abs_scale(fd):
    """Cuántas «cuentas de ratón» vale una unidad del eje X de un touchpad
    (EVIOCGABS: resolución en unidades/mm). 0 si el dispositivo no es absoluto."""
    try:
        import fcntl
        buf = bytearray(24)                 # struct input_absinfo: 6 × int32
        req = (2 << 30) | (24 << 16) | (ord("E") << 8) | 0x40   # EVIOCGABS(ABS_X)
        fcntl.ioctl(fd, req, buf, True)
        _val, lo, hi, _fz, _fl, res = struct.unpack("6i", bytes(buf))
        if res > 0:
            return TOUCH_TO_MOUSE * 4 / res          # ~4 cuentas de ratón por mm
        if hi > lo:
            return TOUCH_TO_MOUSE * 400 / (hi - lo)  # sin resolución: el ancho = 400 cuentas
    except (OSError, ImportError, struct.error):
        pass
    return 0.0


def _raw_motion(data):
    """(dx, dy) de un XI_RawMotion. Tras deviceid(2) time(4) detail(4)
    sourceid(2) valuators_len(2) flags(4) pad(4) va la máscara de valuadores
    (valuators_len × 4 bytes) y luego un FP3232 por cada valuador encendido."""
    if not isinstance(data, (bytes, bytearray)) or len(data) < 22:
        return 0.0, 0.0
    try:
        mlen = struct.unpack_from("=H", data, 12)[0]
        off = 22
        mask = int.from_bytes(data[off:off + mlen * 4], "little")
        off += mlen * 4
        vals = {}
        i = 0
        while mask >> i and i < 32:
            if mask >> i & 1:
                hi, lo = struct.unpack_from("=iI", data, off)
                vals[i] = hi + lo / 2 ** 32
                off += 8
            i += 1
        return vals.get(0, 0.0), vals.get(1, 0.0)
    except struct.error:
        return 0.0, 0.0
