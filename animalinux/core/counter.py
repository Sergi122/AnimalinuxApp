"""
Mascotas «Contador»: el tercer tipo, junto a «Con vida» y «Normal (GIF)».

Una mascota Contador se queda en su sitio (como una GIF) y reacciona a CADA
tecla o clic que haces en el equipo, con las poses que dibujó su autor:

  default     quieta (obligatoria)
  key         tocaste una tecla — cada tecla avanza un cuadro
  key_left    (opcional) tecla de la mitad izquierda del teclado
  key_right   (opcional) tecla de la mitad derecha
  click       hiciste clic con el mouse — cada clic avanza un cuadro

Lleva un cartelito con lo que llevas hoy («⌨ 1 234 · 🖱 56») y, si quieres,
muestra un instante la tecla que pulsaste (W, Espacio…).

La escucha del teclado y del mouse es un RECURSO de la app: solo se enciende
mientras haya en el escritorio al menos una mascota Contador que lo use, y
solo se usa para ellas (las demás mascotas reaccionan únicamente cuando las
tocas). Qué tecla fue NO se guarda nunca: el total del día es solo un número.

Este módulo no usa GTK (se prueba solo).
"""
import datetime as _dt
import json

from ..i18n import N_, tr

POSES = ("key", "key_left", "key_right", "click")
KEY_POSES = ("key", "key_left", "key_right")
HISTORY_DAYS = 30

COUNT_MODES = ("auto", "keys", "clicks", "both")
COUNT_LABELS = {
    "auto": N_("Según sus poses"),
    "keys": N_("Solo teclado"),
    "clicks": N_("Solo mouse"),
    "both": N_("Teclado y mouse"),
}


def resources(anim):
    """Qué usa una mascota Contador: subconjunto de {"keys", "clicks"}.
    Con «auto» (por defecto) lo deciden las poses que dibujó: key* → teclado,
    click → mouse. Si no tiene ninguna, cuenta las dos cosas igual."""
    want = anim.get("counter", "auto")
    if want == "keys":
        return {"keys"}
    if want == "clicks":
        return {"clicks"}
    if want == "both":
        return {"keys", "clicks"}
    poses = set(anim.get("poses", ())) - set(anim.get("disabled_poses", ()))
    out = set()
    if poses & set(KEY_POSES):
        out.add("keys")
    if "click" in poses:
        out.add("clicks")
    return out or {"keys", "clicks"}


def missing(anim):
    """Texto de aviso si a la mascota le falta la pose que su recurso pide
    (sin ella solo cuenta, sin animarse), o None si está completa."""
    poses = set(anim.get("poses", ()))
    res = resources(anim)
    need = []
    if "keys" in res and not poses & set(KEY_POSES):
        need.append("key")
    if "clicks" in res and "click" not in poses:
        need.append("click")
    if not need:
        return None
    return tr("Le falta dibujar la pose «{x0}»: sin ella cuenta, pero no se mueve.",
              x0=" / ".join(need))


def fmt(n):
    """1234567 → «1 234 567» (espacio fino: vale en todos los idiomas)."""
    return f"{int(n):,}".replace(",", " ")


def sign_text(res, keys, clicks):
    parts = []
    if "keys" in res:
        parts.append("⌨ " + fmt(keys))
    if "clicks" in res:
        parts.append("🖱 " + fmt(clicks))
    return "  ·  ".join(parts)


# ═════════════════════════════ teclas ══════════════════════════════════════
# Códigos de Linux (evdev). La posición FÍSICA decide la mitad del teclado
# (la pata con la que el gato pulsa); el nombre visible se pide a la
# distribución de teclado real (ver key_label) y esto es solo el respaldo.
_LEFT = frozenset(
    [1, 41, 2, 3, 4, 5, 6, 15, 16, 17, 18, 19, 20, 58, 30, 31, 32, 33, 34,
     42, 86, 44, 45, 46, 47, 48, 29, 125, 56, 59, 60, 61, 62, 63, 64])
_NAMES = {
    1: "Esc", 14: "⌫", 15: "⇥", 28: "⏎", 96: "⏎", 57: N_("Espacio"),
    42: "⇧", 54: "⇧", 29: "Ctrl", 97: "Ctrl", 56: "Alt", 100: "AltGr",
    125: "❖", 126: "❖", 58: "⇪", 111: N_("Supr"), 110: N_("Insert"),
    102: N_("Inicio"), 107: N_("Fin"), 104: "RePág", 109: "AvPág",
    103: "↑", 108: "↓", 105: "←", 106: "→", 99: "ImpPt", 119: "Pausa",
}
_ROWS = {2: "1234567890-=", 16: "QWERTYUIOP[]", 30: "ASDFGHJKL;'`", 44: "ZXCVBNM,./"}
for _start, _chars in _ROWS.items():
    for _i, _c in enumerate(_chars):
        _NAMES.setdefault(_start + _i, _c)
for _i in range(10):
    _NAMES[59 + _i] = f"F{_i + 1}"
_NAMES[87], _NAMES[88] = "F11", "F12"
_NAMES[43] = "\\"
_NAMES[86] = "<"
_KEYPAD = {71: "7", 72: "8", 73: "9", 75: "4", 76: "5", 77: "6", 79: "1", 80: "2",
           81: "3", 82: "0", 83: ".", 98: "/", 55: "*", 74: "-", 78: "+"}
_NAMES.update(_KEYPAD)

# nombres de teclas especiales que da GDK (keyval_name) → lo que se muestra
_GDK_NICE = {
    "space": N_("Espacio"), "Return": "⏎", "KP_Enter": "⏎", "BackSpace": "⌫",
    "Tab": "⇥", "ISO_Left_Tab": "⇥", "Escape": "Esc", "Shift_L": "⇧", "Shift_R": "⇧",
    "Control_L": "Ctrl", "Control_R": "Ctrl", "Alt_L": "Alt", "Alt_R": "AltGr",
    "ISO_Level3_Shift": "AltGr", "Super_L": "❖", "Super_R": "❖", "Caps_Lock": "⇪",
    "Delete": N_("Supr"), "Insert": N_("Insert"), "Home": N_("Inicio"), "End": N_("Fin"),
    "Prior": "RePág", "Next": "AvPág", "Up": "↑", "Down": "↓", "Left": "←", "Right": "→",
    "Print": "ImpPt", "Pause": "Pausa", "Menu": "☰", "dead_acute": "´", "dead_grave": "`",
    "dead_diaeresis": "¨", "dead_circumflex": "^", "dead_tilde": "~",
}


def key_side(code):
    """-1 mitad izquierda, 1 derecha, 0 desconocida (o el espacio: alterna)."""
    if code is None or code == 57:
        return 0
    return -1 if code in _LEFT else 1


def key_label(code, keymap=None):
    """Nombre corto para mostrar de una tecla (código evdev). keymap(code) →
    nombre de keyval de GDK según TU distribución (ñ, ç, ü…) o None."""
    if code is None:
        return None
    name = None
    if keymap is not None:
        try:
            name = keymap(code)
        except Exception:  # noqa: BLE001
            name = None
    if name:
        if name in _GDK_NICE:
            return tr(_GDK_NICE[name])
        if name.startswith("KP_") and len(name) == 4:
            return name[3]
        if len(name) == 1:
            return name.upper()
        try:
            from gi.repository import Gdk
            ch = chr(Gdk.keyval_to_unicode(Gdk.keyval_from_name(name)))
            if ch.isprintable() and ch.strip():
                return ch.upper()
        except Exception:  # noqa: BLE001
            pass
        if len(name) <= 6:
            return name
    raw = _NAMES.get(code)
    return tr(raw) if raw else None


def gdk_keymap():
    """keymap(code) para key_label con la distribución real del escritorio
    (GTK 4: Gdk.Display.map_keycode; el keycode de X/Wayland es evdev + 8)."""
    from gi.repository import Gdk
    disp = Gdk.Display.get_default()

    def look(code):
        ok, keys, vals = disp.map_keycode(code + 8)
        if not ok or not vals:
            return None
        for k, v in zip(keys, vals):
            if k.group == 0 and k.level == 0:
                return Gdk.keyval_name(v)
        return Gdk.keyval_name(vals[0])
    return look


# ═════════════════════════════ el conteo del día ═══════════════════════════
class DayCount:
    """Teclas y clics de HOY (y los totales de los últimos días). Solo
    números: ninguna tecla. Se guarda como JSON en la carpeta de datos."""

    def __init__(self, path=None, today=None):
        self.path = path
        self._today = today or (lambda: _dt.date.today().isoformat())
        self.date = self._today()
        self.keys = self.clicks = 0
        self.history = {}
        self.dirty = False
        self._load()

    def _load(self):
        if self.path is None:
            return
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return
        if not isinstance(d, dict):
            return
        h = d.get("history")
        self.history = {k: v for k, v in (h.items() if isinstance(h, dict) else ())
                        if isinstance(v, list) and len(v) == 2}
        if d.get("date") == self.date:
            self.keys = max(0, int(d.get("keys", 0)))
            self.clicks = max(0, int(d.get("clicks", 0)))
        elif d.get("date"):
            self.history[d["date"]] = [int(d.get("keys", 0)), int(d.get("clicks", 0))]
            self._trim()

    def _trim(self):
        for k in sorted(self.history)[:-HISTORY_DAYS]:
            del self.history[k]

    def _roll(self):
        """¿Cambió el día? El de ayer pasa al historial y hoy empieza en 0."""
        today = self._today()
        if today != self.date:
            if self.keys or self.clicks:
                self.history[self.date] = [self.keys, self.clicks]
                self._trim()
            self.date = today
            self.keys = self.clicks = 0
            self.dirty = True

    def add(self, keys=0, clicks=0):
        self._roll()
        self.keys += max(0, int(keys))
        self.clicks += max(0, int(clicks))
        if keys or clicks:
            self.dirty = True

    def save(self, force=False):
        if self.path is None or not (self.dirty or force):
            return
        data = {"date": self.date, "keys": self.keys, "clicks": self.clicks,
                "history": self.history}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(data), encoding="utf-8")
            tmp.replace(self.path)
            self.dirty = False
        except OSError:
            pass


def detect_mode(poses, declared=None):
    """Tipo de una mascota importada (pack, carpeta, comunidad): el que
    declara el pack, o por sus poses — key/click sin caminar = Contador,
    varias poses = Con vida, una sola = Normal (GIF)."""
    if declared in ("life", "counter"):
        return declared
    s = set(poses or ())
    if s & set(POSES) and "walk" not in s:
        return "counter"
    return "life" if len(s) > 1 else "gif"
