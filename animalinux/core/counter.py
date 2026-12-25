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

Mascota «con teclado» (la forma más viva): el autor dibuja, en el MISMO
lienzo y en su sitio de descanso,

  default     el cuerpo y el teclado (con todas las teclas que quiera)
  paw         (capa) la pata que teclea: cuadro 1 arriba, cuadro 2 pulsando
  mouse       (capa) la mano con el mouse: cuadro 1 normal, cuadro 2 apretando
              (y, si hay «paw_left», cuadro 3: el mouse solo, sin la mano)
  paw_left    (capa, opcional) esa misma mano tecleando: para las teclas de la
              mitad izquierda suelta el mouse, y vuelve a él al moverlo o hacer clic

y en la app marca las 4 esquinas de su teclado (anim["rig"]).

Con un mando de juego (core/gamepad.py) también: cada botón cuenta y, si el
autor dibujó estas capas, la mascota suelta el teclado y toma el mando
mientras juegas:

  gamepad     (capa) el mando, sin las manos
  stick       (capa, opcional) cuadro 1 la palanca izquierda, cuadro 2 la
              derecha, en su sitio: la app las mueve con las tuyas
  pad_left    (capa) la mano que aprieta lo de la izquierda del mando: cuadro 1
              en reposo, cuadro 2 apretando;  pad_right, la otra

y en el rig «pad_buttons» (la caja de cada botón, para encenderlo) y
«pad_range» (cuántos píxeles se mueve una palanca). Sin esas capas, los
botones pulsan sus teclas: la cruceta hace de WASD, etc. Los modelos «gamepad»
de BongoCat traen un dibujo por botón en keys/ (South.png, DpadUp.png…).

La forma más natural (como BongoCat): una carpeta «keys/» con UN DIBUJO POR
TECLA — la pata pulsando esa tecla, en el mismo lienzo, con la tecla ya
pintada — con los mismos nombres de archivo que BongoCat (KeyA.png,
Num1.png, Space.png, Enter.png…). Mientras pulsa, la capa «paw» (la pata en
reposo) se oculta; las teclas sin dibujo usan el de la más parecida. La app sabe
entonces dónde está cada tecla: ilumina la que pulsas EN el dibujo, lleva la
pata hasta ella, y mueve la mano del mouse cuando mueves el tuyo.

La escucha del teclado y del mouse es un RECURSO de la app: solo se enciende
mientras haya en el escritorio al menos una mascota Contador que lo use, y
solo se usa para ellas (las demás mascotas reaccionan únicamente cuando las
tocas). Qué tecla fue NO se guarda nunca: el total del día es solo un número.

Este módulo no usa GTK (se prueba solo).
"""
import datetime as _dt
import json
import re
from pathlib import Path

from .. import paths
from ..i18n import N_, tr

PAD_LAYERS = ("gamepad", "stick", "pad_left", "pad_right")
POSES = ("key", "key_left", "key_right", "click", "paw", "paw_left", "mouse",
         "pen", "mousepad", "tablet", "keyboard", "paw_tablet", "paw_idle_left") + PAD_LAYERS
KEY_POSES = ("key", "key_left", "key_right", "paw", "paw_left")
LAYERS = ("paw", "paw_left", "mouse", "pen", "mousepad", "tablet", "keyboard", "paw_tablet",
          "paw_idle_left") + PAD_LAYERS

# ── qué animación usa: teclado y mouse, o tableta de dibujo ──────────────────
# «mouse»: capas «keyboard» (opcional; si no, el teclado va en «default»),
#   «paw» + keys/, «mouse» y «mousepad».
# «tablet» (como CatTuber, SIN teclado): capas «tablet», «pen» (la mano con la
#   pluma, dibuja donde mueves el mouse) y «paw_tablet» (la otra mano en los
#   botones de la tableta: los pulsa cuando tecleas); rig «tablet», «pen_tip»,
#   «buttons», «key_buttons» y «tablet_arm».
# Si la mascota trae las dos, el usuario elige en el panel; si una, esa.
DEVICES = ("mouse", "tablet")
DEVICE_LABELS = {"mouse": N_("Teclado y mouse"), "tablet": N_("Tableta de dibujo")}


def devices(anim):
    poses = set(anim.get("poses") or ())
    out = []
    if "mouse" in poses:
        out.append("mouse")
    if "pen" in poses and keyboard_quad({"rig": {"keyboard": (anim.get("rig") or {}).get("tablet")}}):
        out.append("tablet")
    return out


def rest_layers(anim, dev=None):
    """Capas en reposo que acompañan a «default» según la animación elegida
    (para la miniatura del panel): la tableta, o la alfombrilla y el teclado."""
    dev = dev or device(anim)
    poses = set(anim.get("poses") or ())
    if dev == "tablet":
        order = ("tablet", "pen", "paw_tablet")
    elif dev == "mouse":
        order = ("mousepad", "keyboard", "mouse", "paw_idle_left", "paw")
    else:
        order = ("keyboard", "paw_idle_left", "paw")
    return [p for p in order if p in poses]


def device(anim):
    """La que está elegida (o la primera que tenga)."""
    have = devices(anim)
    want = anim.get("device")
    if want in have:
        return want
    return have[0] if have else None
HISTORY_DAYS = 30

COUNT_MODES = ("auto", "keys", "clicks", "both")
COUNT_LABELS = {
    "auto": N_("Según sus poses"),
    "keys": N_("Solo teclas"),
    "clicks": N_("Solo clics"),
    "both": N_("Teclas y clics"),
}


def resources(anim):
    """Qué usa una mascota Contador: subconjunto de {"keys", "clicks", "move", "pad"}.
    Con «auto» (por defecto) lo deciden las poses que dibujó: key* → teclado,
    click → mouse. Si no tiene ninguna, cuenta las dos cosas igual. «pad» (el
    mando de juego) va siempre, salvo que lo apagues o solo cuente clics."""
    want = anim.get("counter", "auto")
    poses = set(anim.get("poses", ())) - set(anim.get("disabled_poses", ()))
    if only_pad(anim):
        return {"pad"}                  # un modelo de mando de BongoCat: no tiene teclas
    if want == "keys":
        out = {"keys"}
    elif want == "clicks":
        out = {"clicks"}
    elif want == "both":
        out = {"keys", "clicks"}
    else:
        out = set()
        if poses & set(KEY_POSES) or keyboard_quad(anim) or anim.get("key_images"):
            out.add("keys")
        if "click" in poses or "mouse" in poses or "pen" in poses:
            out.add("clicks")
        out = out or {"keys", "clicks"}
    if ("mouse" in poses or "pen" in poses) and "clicks" in out:
        out.add("move")                 # la mano sigue a tu mouse
    if anim.get("gamepad", True) and out != {"clicks"}:
        out.add("pad")
    return out


def missing(anim):
    """Texto de aviso si a la mascota le falta la pose que su recurso pide
    (sin ella solo cuenta, sin animarse), o None si está completa."""
    poses = set(anim.get("poses", ()))
    res = resources(anim)
    need = []
    if "keys" in res and not poses & set(KEY_POSES) and not anim.get("key_images"):
        need.append("key")
    if "clicks" in res and not poses & {"click", "mouse", "pen"}:
        need.append("click")
    if not need:
        if "paw" in poses and not keyboard_quad(anim) and not anim.get("key_images"):
            return tr("Marca su teclado (⋯ → «Marcar el teclado»): así la pata sabe "
                      "a qué tecla ir.")
        return None
    return tr("Le falta dibujar la pose «{x0}»: sin ella cuenta, pero no se mueve.",
              x0=" / ".join(need))


def fmt(n):
    """1234567 → «1 234 567» (espacio fino: vale en todos los idiomas)."""
    return f"{int(n):,}".replace(",", " ")


def sign_text(res, keys, clicks, pad=0):
    parts = []
    if "keys" in res:
        parts.append("⌨ " + fmt(keys))
    if "clicks" in res:
        parts.append("🖱 " + fmt(clicks))
    if "pad" in res and (pad or not parts):     # solo el día que juegas
        parts.append("🎮 " + fmt(pad))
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
        self.keys = self.clicks = self.pad = 0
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
                        if isinstance(v, list) and len(v) in (2, 3)}
        now = []
        for k in ("keys", "clicks", "pad"):
            try:
                now.append(max(0, int(d.get(k, 0))))
            except (TypeError, ValueError, OverflowError):
                now.append(0)
        if d.get("date") == self.date:
            self.keys, self.clicks, self.pad = now
        elif d.get("date"):
            self.history[str(d["date"])] = self._day(*now)
            self._trim()

    @staticmethod
    def _day(keys, clicks, pad):
        """Un día del historial: [teclas, clics] y, si jugaste, los botones."""
        return [keys, clicks, pad] if pad else [keys, clicks]

    def _trim(self):
        for k in sorted(self.history)[:-HISTORY_DAYS]:
            del self.history[k]

    def _roll(self):
        """¿Cambió el día? El de ayer pasa al historial y hoy empieza en 0."""
        today = self._today()
        if today != self.date:
            if self.keys or self.clicks or self.pad:
                self.history[self.date] = self._day(self.keys, self.clicks, self.pad)
                self._trim()
            self.date = today
            self.keys = self.clicks = self.pad = 0
            self.dirty = True

    def add(self, keys=0, clicks=0, pad=0):
        self._roll()
        self.keys += max(0, int(keys))
        self.clicks += max(0, int(clicks))
        self.pad += max(0, int(pad))
        if keys or clicks or pad:
            self.dirty = True

    def save(self, force=False):
        if self.path is None or not (self.dirty or force):
            return
        data = {"date": self.date, "keys": self.keys, "clicks": self.clicks,
                "history": self.history}
        if self.pad:
            data["pad"] = self.pad
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(data), encoding="utf-8")
            paths.swap_in(tmp, self.path)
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


# ═════════════════════════════ el teclado dibujado ═══════════════════════════
# Filas de la distribución, de arriba abajo: (código evdev, ancho en teclas).
# None = hueco. Se usan para saber dónde cae cada tecla dentro del teclado
# que marcó el autor (sus 4 esquinas), sin que tenga que marcar tecla a tecla.
LAYOUTS = {
    "60": [   # teclado normal sin teclado numérico (5 filas, la mayoría de las teclas)
        [(41, 1)] + [(c, 1) for c in range(2, 14)] + [(14, 2)],
        [(15, 1.5)] + [(c, 1) for c in range(16, 28)] + [(43, 1.5)],
        [(58, 1.75)] + [(c, 1) for c in range(30, 41)] + [(28, 2.25)],
        [(42, 2.25)] + [(c, 1) for c in range(44, 54)] + [(54, 2.75)],
        [(29, 1.25), (125, 1.25), (56, 1.25), (57, 6.25), (100, 1.25), (126, 1.25),
         (127, 1.25), (97, 1.25)],
    ],
    "compact": [   # compacto de 5 filas: números, letras (con Ñ), y la fila del espacio
        [(c, 1) for c in range(2, 12)] + [(14, 1)],
        [(c, 1) for c in range(16, 26)] + [(28, 1)],
        [(None, 0.25)] + [(c, 1) for c in range(30, 40)],
        [(42, 1)] + [(c, 1) for c in range(44, 53)],
        [(29, 1.5), (56, 1.5), (57, 5), (100, 1.5), (97, 1.5)],
    ],
    "letters": [   # solo letras y espacio (teclados pequeños)
        [(c, 1) for c in range(16, 26)],
        [(None, 0.25)] + [(c, 1) for c in range(30, 40)],
        [(None, 0.75)] + [(c, 1) for c in range(44, 51)],
        [(None, 2.5), (57, 5)],
    ],
}
LAYOUT_LABELS = {"60": N_("Teclado completo (5 filas)"),
                 "compact": N_("Compacto: números, letras y espacio"),
                 "letters": N_("Solo letras y espacio")}
# teclas que no están dibujadas: se iluminan en la más parecida
ALIAS = {86: 42, 69: 14, 1: 41, 111: 14, 110: 14, 102: 14, 107: 28, 104: 14, 109: 28,
         **{59 + i: 2 + i for i in range(10)}, 87: 12, 88: 13,        # F1-F12 → fila de números
         103: 127, 108: 127, 105: 126, 106: 97,                        # flechas → abajo a la derecha
         96: 28, 98: 53, 55: 9, 74: 12, 78: 13, 83: 52,                # teclado numérico
         **{c: d for c, d in zip((79, 80, 81, 75, 76, 77, 71, 72, 73, 82),
                                 (2, 3, 4, 5, 6, 7, 8, 9, 10, 11))},
         99: 127, 70: 14, 119: 14, 125: 125}
LETTERS_ALIAS = {**{c: 30 for c in range(2, 7)}, **{c: 38 for c in range(7, 12)}, 41: 16,
                 15: 16, 58: 30, 42: 44, 29: 57, 56: 57, 100: 57, 97: 57, 54: 50,
                 14: 25, 28: 39, 12: 25, 13: 25, 26: 25, 27: 25, 43: 25, 40: 39,
                 51: 50, 52: 50, 53: 50, 125: 57, 126: 57, 127: 57}


def keyboard_quad(anim):
    """Las 4 esquinas del teclado dibujado [(x, y)×4] (arriba-izq., arriba-der.,
    abajo-der., abajo-izq., en píxeles del dibujo) o None si no se marcó."""
    q = (anim.get("rig") or {}).get("keyboard")
    try:
        q = [(float(x), float(y)) for x, y in q]
    except (TypeError, ValueError):
        return None
    return q if len(q) == 4 else None


def _lerp_quad(q, s, t):
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = q
    x = (1 - s) * (1 - t) * ax + s * (1 - t) * bx + s * t * cx + (1 - s) * t * dx
    y = (1 - s) * (1 - t) * ay + s * (1 - t) * by + s * t * cy + (1 - s) * t * dy
    return x, y


def key_cells(quad, layout="60"):
    """{código: (x0, y0, x1, y1)} — la caja de cada tecla dentro del teclado
    marcado. Sirve también para teclados en perspectiva o dibujados del
    revés (de cara a la mascota): solo importa el orden de las esquinas."""
    rows = LAYOUTS.get(layout) or LAYOUTS["60"]
    width = max(sum(w for _c, w in r) for r in rows)
    out = {}
    for ri, row in enumerate(rows):
        u = 0.0
        t0, t1 = ri / len(rows), (ri + 1) / len(rows)
        for code, w in row:
            if code is not None:
                s0, s1 = u / width, (u + w) / width
                pts = [_lerp_quad(quad, s, t) for s in (s0, s1) for t in (t0, t1)]
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                out[code] = (min(xs), min(ys), max(xs), max(ys))
            u += w
    return out


def key_cell(cells, code, layout="60"):
    """Caja de una tecla, o de la más parecida si no está dibujada (F1, flechas…)."""
    if code in cells:
        return cells[code]
    tables = (LETTERS_ALIAS,) if layout == "letters" else (ALIAS, LETTERS_ALIAS)
    for _ in range(2):                       # alias de un alias (F1 → 2 → …)
        for t in tables:
            alias = t.get(code)
            if alias in cells:
                return cells[alias]
        code = next((t[code] for t in tables if code in t), None)
        if code is None:
            break
    return None


# ═════════════════════ un dibujo por tecla (al estilo BongoCat) ═══════════════
KEYS_DIR = "keys"
KEYLIT_DIR = "keylit"     # opcional: SOLO la tecla encendida (varias a la vez al teclear rápido)
KEY_NAMES = {
    **{c: "Key" + ch for c, ch in zip(range(16, 26), "QWERTYUIOP")},
    **{c: "Key" + ch for c, ch in zip(range(30, 39), "ASDFGHJKL")},
    **{c: "Key" + ch for c, ch in zip(range(44, 51), "ZXCVBNM")},
    **{c: "Num%d" % ((c - 1) % 10) for c in range(2, 12)},
    1: "Escape", 41: "BackQuote", 12: "Minus", 13: "Equal", 14: "Backspace", 15: "Tab",
    26: "BracketLeft", 27: "BracketRight", 43: "Backslash", 58: "CapsLock",
    39: "Semicolon", 40: "Quote", 28: "Enter", 42: "ShiftLeft", 54: "ShiftRight",
    51: "Comma", 52: "Period", 53: "Slash", 29: "ControlLeft", 97: "ControlRight",
    56: "AltLeft", 100: "AltRight", 125: "Meta", 126: "Meta", 57: "Space", 111: "Delete",
    103: "UpArrow", 108: "DownArrow", 105: "LeftArrow", 106: "RightArrow", 464: "Fn",
}
_NAME_CODE = {}
for _c, _n in KEY_NAMES.items():
    _NAME_CODE.setdefault(_n, _c)


def key_image(code, names):
    """Nombre del dibujo («KeyW») para la tecla pulsada, entre los que hay
    (names); si esa tecla no tiene dibujo, el de la más parecida."""
    if not names or code is None:
        return None
    n = KEY_NAMES.get(code)
    if n in names:
        return n
    seen = {code}
    for _ in range(3):
        nxt = next((t[code] for t in (ALIAS, LETTERS_ALIAS) if code in t), None)
        if nxt is None or nxt in seen:
            break
        seen.add(nxt)
        code = nxt
        n = KEY_NAMES.get(code)
        if n in names:
            return n
    return None


# ── el mando de juego ─────────────────────────────────────────────────────────
# cómo llama BongoCat al dibujo de cada botón (los nombres de «gilrs»)
PAD_NAMES = {"a": "South", "b": "East", "x": "West", "y": "North",
             "lb": "LeftTrigger", "rb": "RightTrigger", "lt": "LeftTrigger2", "rt": "RightTrigger2",
             "ls": "LeftThumb", "rs": "RightThumb", "select": "Select", "start": "Start",
             "guide": "Mode", "up": "DpadUp", "down": "DpadDown", "left": "DpadLeft",
             "right": "DpadRight"}
# sin su dibujo, el de otro botón de la misma mano
_PAD_NEAR = {"lb": "lt", "lt": "lb", "ls": "down", "select": "lb", "up": "left", "down": "right",
             "left": "up", "right": "down", "rb": "rt", "rt": "rb", "rs": "a", "start": "rb",
             "guide": "start", "a": "b", "b": "a", "x": "y", "y": "x"}
# en una mascota con teclado (sin mando dibujado), qué tecla pulsa cada botón
PAD_KEYS = {"up": 17, "left": 30, "down": 31, "right": 32, "lb": 16, "lt": 2, "ls": 42, "select": 15,
            "a": 57, "b": 38, "x": 36, "y": 23, "rb": 24, "rt": 11, "rs": 54, "start": 28, "guide": 1}
PAD_LABELS = {"a": "A", "b": "B", "x": "X", "y": "Y", "lb": "LB", "rb": "RB", "lt": "LT", "rt": "RT",
              "ls": "L3", "rs": "R3", "select": "⧉", "start": "☰", "guide": "◉",
              "up": "↑", "down": "↓", "left": "←", "right": "→"}


def pad_image(button, names):
    """Nombre del dibujo de ese botón entre los que hay (sin mirar mayúsculas:
    unos escriben DpadUp y otros DPadUp), el de uno vecino, o None."""
    low = {n.lower(): n for n in names}
    for _ in range(3):
        if button is None:
            return None
        hit = low.get(PAD_NAMES.get(button, "").lower())
        if hit:
            return hit
        button = _PAD_NEAR.get(button)
    return None


def only_pad(anim):
    """¿Sus dibujos son todos de botones de mando? (modelo «gamepad» de BongoCat)."""
    names = anim.get("key_images")
    if not names:
        return False
    known = {n.lower() for n in PAD_NAMES.values()}
    return all(str(n).lower() in known for n in names)


# ── dibujos por tecla que crea el usuario (editor o carpeta) ──────────────────
_KEY_STEM = re.compile(r"[A-Za-z][A-Za-z0-9]{0,23}")


def key_target(pose):
    """«keys/KeyQ» o «keylit/Space» (lo que se escribe como pose en el editor)
    → ("keys", "KeyQ"); cualquier otra pose → None. Acepta el nombre sin
    mayúsculas exactas («keys/q», «keys/space») si corresponde a una tecla."""
    if not isinstance(pose, str) or "/" not in pose:
        return None
    sub, name = pose.strip().split("/", 1)
    sub = sub.strip().lower()
    name = name.strip()
    if sub not in (KEYS_DIR, KEYLIT_DIR) or not re.fullmatch(r"[A-Za-z0-9]{1,24}", name):
        return None
    known = {n.lower(): n for n in (*_NAME_CODE, *PAD_NAMES.values())}
    low = name.lower()
    name = known.get(low) or known.get("key" + low) or known.get("num" + low) or name
    return (sub, name) if _KEY_STEM.fullmatch(name) else None


def key_names(frames_dir):
    """Las teclas que tienen su propio dibujo («KeyQ», «Space»…)."""
    return sorted(f.stem for f in (Path(frames_dir) / KEYS_DIR).glob("*.png"))


def import_key_folder(frames_dir, folder, size=None, loose=True):
    """Copia los dibujos por tecla de una carpeta: sus PNG sueltos (o los de
    su subcarpeta keys/) van a keys/, y los de keylit/ a keylit/. Solo
    nombres de tecla válidos; si se da size (lienzo de la mascota), cada
    dibujo se ajusta a ese tamaño. Devuelve cuántos copió."""
    from PIL import Image
    folder = Path(folder)
    frames_dir = Path(frames_dir)
    n = 0
    keys = folder / KEYS_DIR
    plan = [(keys if keys.is_dir() else (folder if loose else keys), KEYS_DIR),
            (folder / KEYLIT_DIR, KEYLIT_DIR)]
    for src, sub in plan:
        if not src.is_dir():
            continue
        for f in sorted(src.iterdir()):
            if f.suffix.lower() not in (".png", ".webp"):
                continue
            t = key_target(f"{sub}/{f.stem}")
            if t is None:
                continue
            try:
                im = Image.open(f).convert("RGBA")
            except Exception:  # noqa: BLE001
                continue
            if size and im.size != tuple(size):
                c = Image.new("RGBA", tuple(size))
                im.thumbnail(tuple(size))
                c.alpha_composite(im, ((size[0] - im.width) // 2, size[1] - im.height))
                im = c
            d = frames_dir / sub
            d.mkdir(parents=True, exist_ok=True)
            im.save(d / f"{t[1]}.png")
            n += 1
            if n >= 320:
                return n
    return n
