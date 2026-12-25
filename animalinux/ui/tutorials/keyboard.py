"""Tutorial «Una mascota que teclea contigo»: las piezas, el teclado, el mouse,
la tableta, el mando y el permiso (ver core/counter.py)."""
import math
import sys

from ...core import examples as ex
from ...i18n import N_, tr
from . import extras
from . import stage as st
from .actors import (PARTS, cat_body, cat_draws, cat_mouse, cat_plays, cat_types, desk, key_at, on_tablet, part, posed)
from .base import Tutorial, done, draw_it, go_to, step


def _now(t, keys, hold=0.34):
    """La tecla que está pulsada en `t`, de una lista de (instante, tecla)."""
    return next((k for a, k in keys if a <= t < a + hold), None)


def _letter(key):
    return {"Space": "␣", "Enter": "Enter"}.get(key, key.replace("Key", "")) if key else ""


def _word(seq, start=0.6, gap=0.42):
    return tuple((start + i * gap, "Space" if c == " " else "Enter" if c == "\n" else "Key" + c) for i, c in enumerate(seq))


ANIMA = _word("ANIMA\n")


def _your_side(cr, t, keys, x=462, y=150):
    """Lo que haces tú: la tecla grande y lo que llevas escrito."""
    key = _now(t, keys)
    typed = "".join(_letter(k) for a, k in keys if t >= a and k.startswith("Key"))
    st.field(cr, typed, x - 74, y - 86, 148, 34, True, caret=(t % 1) < 0.55, size=17)
    st.keycap(cr, _letter(key), x, y, 92 if key == "Enter" else 62, 56, 1 if key else 0, 1 if key else 0, 20)


@st.scene(7.6, 0.13)
def works(cr, t):
    x, y, s = 22, 26, 0.84
    cat_body(cr, x, y, s, t)
    moving = t > 3.8
    dx, dy = (15 * math.sin((t - 3.8) * 2.6), 8 * math.sin((t - 3.8) * 4.1)) if moving else (0, 0)
    click = 1 if moving and st.press(t, 5.2, 6.3) else 0
    cat_mouse(cr, x, y, s, dx, dy, click)
    cat_types(cr, x, y, s, _now(t, ANIMA))
    if not moving:
        _your_side(cr, t, ANIMA)
    else:
        st.panel(cr, 398, 84, 138, 100, 12, "PANEL")
        st.cursor(cr, 460 + dx * 2.9, 126 + dy * 3, press=st.press(t, 5.2, 6.3), s=1.35)


@st.scene(6.4, 0.2)
def easy(cr, t):
    taps = [0.5 + i * 0.36 for i in range(9)]
    n = sum(t >= a for a in taps)
    clicking = 4.5 < t < 5.9
    down = any(a <= t < a + 0.18 for a in taps)
    x, y, i = 214, 192, n % 2
    if clicking:
        u = st.go(t, 4.6, 5.0) - st.go(t, 5.3, 5.7)
        posed(cr, "easy_click", x, y - 12 * u, 1.12, lambda: dict(arms=(140, 140), eyes="happy", mouth="open"))
    elif n and t < 4.2:
        posed(cr, ("easy", i), x, y, 1.12, lambda: dict(arms=(30, 110) if i else (110, 30), eyes="happy", tilt=4 if i else -4))
    else:
        posed(cr, "easy_rest", x, y, 1.12, dict)
    st.panel(cr, x - 82, 152, 164, 46, 12, "WIDGET2")
    for k in range(18):
        st.rrect(cr, x - 72 + (k % 6) * 24.4, 158 + (k // 6) * 12, 21, 9, 3)
        st.color(cr, "ACCENT2" if down and k == (n * 5) % 18 else "TEXT2", 1 if down and k == (n * 5) % 18 else 0.5)
        cr.fill()
    if t < 4.4:
        st.keycap(cr, "HOLACOMOVAS"[n % 11], 440, 108, 62, 56, int(down), int(down), 22)
    else:
        st.cursor(cr, 430, 90, press=st.press(t, 4.55), s=1.8)
    names = ("default", "key", "key", "click")
    cur = 3 if clicking else (1 + i if n and t < 4.2 else 0)
    hows = (dict, lambda: dict(arms=(110, 30), eyes="happy", tilt=-4), lambda: dict(arms=(30, 110), eyes="happy", tilt=4),
            lambda: dict(arms=(140, 140), eyes="happy", mouth="open"))
    st.strip(cr, 280, 214, 4, cur, lambda c, j, cx, low: posed(c, ("easy_strip", j), cx, low, 0.33, hows[j]), 54, 26, labels=names)


PIECES = (                       # pieza, a dónde sale, tamaño, dónde va su nombre
    ("mousepad", (30, 208), 0.62), ("keyboard", (410, 206), 0.52),
    ("mouse0", (62, 62), 1.25), ("paw", (456, 58), 1.25))


@st.scene(9, 0.5)
def layers(cr, t):
    x, y, s = 162, 54, 0.56
    cat_body(cr, x, y, s, t)
    st.tag(cr, "default", 280, 262, "CARD2", "TEXT", 13, mono=True, alpha=st.go(t, 1, 1.5) - st.go(t, 6.6, 7))
    outs = [st.go(t, 0.9 + i * 0.28, 1.7 + i * 0.28) - st.go(t, 5.6 + i * 0.32, 6.2 + i * 0.32) for i in range(4)]
    if max(outs) <= 0 and t > 6:
        cat_mouse(cr, x, y, s, 6 * math.sin(t * 3), 0)
        cat_types(cr, x, y, s, _now(t, _word("AMIN\n", 7.1, 0.34), 0.3))
        return
    if outs[2] < 0.05:
        cat_mouse(cr, x, y, s, pad=False)
    for (name, to, big), k in zip(PIECES, outs):
        _, _, w, h, ox, oy = PARTS[name]
        z = st.mix(s, big, k)
        px, py = st.mix((x + ox * s, y + oy * s), to, k)
        part(cr, name, px - ox * z, py - oy * z, z)
        if k > 0.6:
            st.tag(cr, name.rstrip("0"), px + w * z / 2, py + h * z + 16, "CARD2", "TEXT", 13, k, mono=True)


@st.scene(6, 0.55)
def same_canvas(cr, t):
    s = 0.62
    k = st.go(t, 0.9, 1.9)

    def side(right):
        def fn(cr, cx, y):
            x0, y0 = cx - 160 * s, 74
            st.paper(cr, x0 - 6, y0 - 6, 320 * s + 12, 240 * s + 12, 8)
            desk(cr, x0, y0, s, t, layers=("body", "pad", "mouse"))
            dx = (1 - k) * 210
            cr.save()
            if not right:                             # recortada: va a parar a la esquina
                cr.translate(-40 * s, -142 * s)
            desk(cr, x0 + dx, y0, s, layers=("keyboard",))
            cr.restore()
            cr.set_dash((6, 5))
            cr.set_line_width(2)
            st.color(cr, "ACCENT2" if right else "RED")
            st.rrect(cr, *((x0 + dx, y0, 320 * s, 240 * s) if right else (x0 + dx, y0, 192 * s, 70 * s)), 6)
            cr.stroke()
            cr.set_dash(())
            st.tick(cr, cx, y + 13, 11, right, st.go(t, 2.1, 2.5, st.back))
        return fn
    st.versus(cr, side(False), side(True))


@st.scene(9.6, 0.42)
def save_layers(cr, t):
    rows = ("paw", "keyboard", "default")
    half = t >= 5.0
    u = t - 5.0 if half else t
    name = "keyboard" if half else "paw"
    if not half:
        seen = [1, 0 if u > 1.9 else 1, 0 if u > 1.2 else 1]
    else:
        seen = [0 if u > 0.7 else 1, 1 if u > 1.3 else 0, 0]
    typed = name[:max(0, int((u - 2.1) * 12))]
    ok = 3.6 < u < 4.5
    st.editor(cr, typed, caret=2 < u < 3.4, glow=1 if 2 < u < 3.4 else 0, down=st.go(u, 3.3, 3.6), ok=ok)
    x, y, w, h = st.CANVAS
    s = h / 240
    x0 = x + (w - 320 * s) / 2
    if seen[2]:
        desk(cr, x0, y, s, layers=("body",))
    if seen[1]:
        desk(cr, x0, y, s, layers=("keyboard",))
    if seen[0]:
        desk(cr, x0, y, s, layers=("hand",))
    for i, (r, on) in enumerate(zip(rows, seen)):     # las capas del editor, con su ojo
        ry = 92 + i * 34
        st.panel(cr, 402, ry - 14, 112, 28, 8, "CARD2", shadow=False)
        _eye(cr, 419, ry, on)
        st.text(cr, r, 436, ry, 12.5, "TEXT" if on else "MUTED", True, True, 0)
    a, b, c = (419, 126), (419, 160), (419, 92)
    stops = ((0.3, (470, 220)), (1.1, b), (1.3, b), (1.8, a), (2.0, a), (3.2, (440, 58)), (4.2, (440, 58)), (5.0, (470, 150)),
             (5.6, c), (5.8, c), (6.2, a), (6.5, a), (8.2, (440, 58)), (9.2, (440, 58)))
    st.cursor(cr, *st.path(t, *stops), press=st.press(t, 1.2, 1.9, 3.3, 5.7, 6.3, 8.3))


def _eye(cr, x, y, on):
    cr.save()
    cr.translate(x, y)
    st.color(cr, "ACCENT2" if on else "MUTED")
    cr.set_line_width(1.8)
    cr.move_to(-8, 0)
    cr.curve_to(-4, -7, 4, -7, 8, 0)
    cr.curve_to(4, 7, -4, 7, -8, 0)
    cr.stroke()
    if on:
        st.dot(cr, 0, 0, 2.8, "ACCENT2")
    else:
        st.line(cr, -7, 6, 7, -6, "MUTED", 1.8)
    cr.restore()


@st.scene(6.4, 0.25)
def paw(cr, t):
    word = _word("NIMAP\n", 0.7, 0.85)
    key = _now(t, word, 0.42)
    x, y, s = 198, 30, 0.8
    cat_body(cr, x, y, s, t)
    part(cr, "keyboard", x, y, s)
    nxt = next((k for a, k in word if t < a + 0.42), "KeyN")
    since = next((a for a, k in reversed(word) if t >= a), None)
    prev = next((k for a, k in reversed(word) if t >= a + 0.42), None)
    rest = (344, 209)
    src = key_at(prev) if prev else rest
    if since is None or key:
        tip = key_at(key) if key else st.mix(rest, key_at("KeyN"), st.go(t, 0.35, 0.7))
    else:
        tip = st.mix(src, key_at(nxt) if t < word[-1][0] else rest, st.go(t, since + 0.42, since + 0.82))
    if key:
        part(cr, f"keylit/{key}", x, y, s)
    lift = 0 if key else 9
    part(cr, "paw", x, y, s, tip[0] - 344, tip[1] - 209 - lift)
    st.dot(cr, x + tip[0] * s, y + (tip[1] - lift) * s, 4.5, "GREEN")
    for i, name in enumerate(("1", "2")):             # los dos dibujos
        on = bool(key) == bool(i)
        bx = 22 + i * 82
        st.panel(cr, bx, 78, 72, 118, 12, "CARD2", glow=1 if on else 0, shadow=False)
        z = 1.2
        part(cr, "paw", bx + 12 - 324 * z, 90 + 12 * i - 145 * z, z)
        st.dot(cr, bx + 12 + 20 * z, 90 + 12 * i + 64 * z, 4.5, "GREEN")
        st.line(cr, bx + 12, 180, bx + 60, 180, "TEXT2", 2, 0.7)
        st.text(cr, name, bx + 36, 212, 14, "TEXT" if on else "TEXT2", True)
    st.tag(cr, "paw", 98, 52, "CARD2", "TEXT", 13, mono=True)


CORNERS = ex.QUAD


@st.scene(9.4, 0.36)
def corners(cr, t):
    x, y, s = 100, 12, 1.14
    word = tuple((5.2 + i * 0.5, c) for i, c in enumerate((16, 30, 49, 23, 50, 57, 25)))
    key = _now(t, word, 0.36)
    at = [(x + px * s, y + py * s) for px, py in CORNERS]
    clicks = [1.0 + i * 0.85 for i in range(4)]
    desk(cr, x, y, s, t, key, layers=("body", "pad", "keyboard", "mouse", "hand") if t > 4.7 else ("body", "pad", "keyboard", "mouse"))
    n = sum(t >= c for c in clicks)
    fade = 1 - st.go(t, 4.6, 5.0)
    if fade > 0:
        st.color(cr, "ACCENT2", fade)
        cr.set_line_width(3)
        for i in range(min(n, 3)):                    # de esquina a esquina
            k = st.go(t, clicks[i] + 0.2, clicks[i + 1])
            cr.move_to(*at[i])
            cr.line_to(*st.mix(at[i], at[i + 1], k))
        if n == 4:
            cr.move_to(*at[3])
            cr.line_to(*st.mix(at[3], at[0], st.go(t, clicks[3] + 0.1, clicks[3] + 0.5)))
        cr.stroke()
        if n == 4:
            st.color(cr, "ACCENT2", 0.28 * fade * st.go(t, clicks[3] + 0.3, clicks[3] + 0.7))
            for i, p in enumerate(at):
                (cr.move_to if i == 0 else cr.line_to)(*p)
            cr.close_path()
            cr.fill()
        for i in range(n):
            k = st.go(t, clicks[i], clicks[i] + 0.3, st.back)
            st.dot(cr, *at[i], 12 * k, "ACCENT", fade)
            st.text(cr, str(i + 1), *at[i], 14, "ON_ACCENT", True, alpha=fade)
        stops = [(0.2, (500, 60))]
        for c, p in zip(clicks, at):
            stops += [(c - 0.15, p), (c + 0.15, p)]
        stops.append((4.8, (520, 250)))
        st.cursor(cr, *st.path(t, *stops), press=st.press(t, *clicks), s=1.2)
    if t > 5:
        st.keycap(cr, {57: "␣"}.get(key, "QANIMP"[[16, 30, 49, 23, 50, 25].index(key)] if key in (16, 30, 49, 23, 50, 25) else ""),
                  510, 140, 58, 52, 1 if key else 0, 1 if key else 0, 20)


@st.scene(6.6, 0.2)
def per_key(cr, t):
    files = ((16, "KeyQ"), (30, "KeyA"), (57, "Space"), (49, "KeyN"), (25, "KeyP"), (28, "Enter"))
    word = tuple((0.6 + i * 0.95, f) for i, f in enumerate(files))
    now = _now(t, word, 0.6)
    x, y, s = 14, 50, 0.84
    desk(cr, x, y, s, t, now[0] if now else None)
    st.folder(cr, 306, 28, 1.2)
    st.text(cr, "keys", 326, 28, 14, "TEXT", True, True, 0)
    for i, (code, name) in enumerate(files):
        cx, cy = 296 + (i % 3) * 86, 48 + (i // 3) * 116
        on = now is not None and now[0] == code
        st.panel(cr, cx, cy, 80, 84, 10, "CARD2", glow=1 if on else 0, shadow=False)
        z = 0.34
        st.cached(cr, ("ghost", code), cx + 1, cy + 3, 78, 78, lambda c, code=code: _ghost(c, code, z))
        st.text(cr, f"{name}.png", cx + 40, cy + 96, 10.5, "TEXT" if on else "TEXT2", on, True)


def _ghost(c, code, z):
    """El brazo sobre una tecla, con lo demás apenas insinuado (en su archivo va transparente)."""
    c.rectangle(0, 0, 78, 78)
    c.clip()
    c.translate(-14, -6)
    c.scale(z, z)
    c.push_group()
    ex.desk_body(c, 0)
    ex.desk_keyboard(c)
    c.pop_group_to_source()
    c.paint_with_alpha(0.22)
    ex.desk_hand(c, *ex.key_center(code), down=True)


@st.scene(6.4, 0.42)
def mouse(cr, t):
    x, y, s = 14, 26, 0.84
    left, right = st.press(t, 1.6, 2.3), st.press(t, 4.0, 4.7)
    u, v = math.sin(t * 1.96), math.sin(t * 2.94)
    click = 1 if left else 2 if right else 0
    cat_body(cr, x, y, s, t)
    cat_mouse(cr, x, y, s, 15 * u, 8 * v, click)
    cat_types(cr, x, y, s)
    st.panel(cr, 396, 28, 148, 104, 12, "PANEL")
    st.cursor(cr, 462 + 46 * u, 72 + 28 * v, press=left or right, s=1.35)
    for i in range(3):
        bx = 396 + i * 51
        st.panel(cr, bx, 158, 46, 66, 9, "CARD2", glow=1 if click == i else 0, shadow=False)
        _, _, w, h, ox, oy = PARTS[f"mouse{i}"]
        z = 0.84
        part(cr, f"mouse{i}", bx + 23 - (ox + w / 2) * z, 191 - (oy + h / 2) * z, z)
        st.text(cr, str(i + 1), bx + 23, 240, 13, "TEXT" if click == i else "TEXT2", True)
    st.tag(cr, "mouse", 470, 268, "CARD2", "TEXT", 13, mono=True)


def _doodle(p):
    """Un corazón: el punto `p` (0…1) de su contorno, dentro de un cuadro 0…1."""
    a = st.TAU * p
    return (0.5 + 0.021 * 16 * math.sin(a) ** 3,
            0.47 - 0.021 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)))


@st.scene(7, 0.7)
def tablet(cr, t):
    x, y, s = 14, 26, 0.84
    k = st.go(t, 0.7, 4.6, lambda q: q)
    u, v = _doodle(k)
    down = 0 < k < 1
    cat_body(cr, x, y, s, t)
    part(cr, "tablet", x, y, s)
    n = int(60 * k)
    for on_screen in (False, True):
        if on_screen:
            st.panel(cr, 392, 70, 152, 118, 12, "PANEL")
        st.color(cr, "#ff7a9c")
        cr.set_line_width(4 if on_screen else 2.6)
        cr.set_line_join(1)
        cr.set_line_cap(1)
        for i in range(n + 1):
            q = _doodle(min(i / 60, k))
            px, py = (392 + 152 * q[0], 70 + 118 * q[1]) if on_screen else (lambda p: (x + p[0] * s, y + p[1] * s))(on_tablet(*q))
            (cr.move_to if i == 0 else cr.line_to)(px, py)
        cr.stroke()
        if not on_screen:
            cat_draws(cr, x, y, s, u, v, down, button=bool(st.press(t, 5.3, 6.0)))
    st.cursor(cr, 392 + 152 * u, 70 + 118 * v, s=1.3)
    for i, name in enumerate(("tablet", "pen", "paw_tablet")):
        st.tag(cr, name, 468, 214 + i * 27, "CARD2", "TEXT", 12.5, mono=True)


def _pad(cr, x, y, stick, a, trigger):
    """Tu mando, visto de frente."""
    def body(c):
        c.translate(80, 56)
        st.color(c, "TEXT2")
        c.move_to(-46, -34)
        c.curve_to(-78, -36, -84, 44, -62, 46)
        c.curve_to(-46, 47, -42, 18, -26, 16)
        c.line_to(26, 16)
        c.curve_to(42, 18, 46, 47, 62, 46)
        c.curve_to(84, 44, 78, -36, 46, -34)
        c.close_path()
        c.fill()
        st.dot(c, -42, -8, 14, "BG")
        for ang in range(4):
            st.dot(c, 42 + 12 * math.cos(ang * math.pi / 2), -8 + 12 * math.sin(ang * math.pi / 2), 5.4, "BG")
    for i in (-1, 1):
        st.color(cr, "ACCENT2" if trigger and i < 0 else "MUTED")
        st.rrect(cr, x + i * 44 - 17, y - 44 + (3 if trigger and i < 0 else 0), 34, 16, 7)
        cr.fill()
    st.cached(cr, "pad", x - 80, y - 56, 160, 112, body)
    st.dot(cr, x - 42 + stick[0] * 7, y - 8 + stick[1] * 7, 9.5, "ACCENT2" if abs(stick[0]) + abs(stick[1]) > 0.1 else "MUTED")
    if a:
        st.dot(cr, x + 42, y + 4, 6, "ACCENT2")


@st.scene(7.6, 0.45)
def pad(cr, t):
    x, y, s = 14, 26, 0.84
    k = st.go(t, 1.0, 1.4)
    cat_body(cr, x, y, s, t)
    a = bool(st.press(t, 2.4, 3.1, 4.6, 5.1, 5.6)) and t > 1.4
    ang = t * 3.2
    stick = (math.cos(ang), math.sin(ang)) if 2 < t < 6.6 else (0, 0)
    left = bool(st.press(t, 3.7, 6.1))
    if k < 0.5:
        cat_mouse(cr, x, y, s)
        cat_types(cr, x, y, s, _now(t, ((0.35, "KeyM"),)))
    else:
        cat_plays(cr, x, y, s, (stick[0] * 3, stick[1] * 2), left, a)
    if t < 1.2:
        st.keycap(cr, "M", 466, 120, 62, 56, 1 if _now(t, ((0.35, "KeyM"),)) else 0, 1 if _now(t, ((0.35, "KeyM"),)) else 0, 20)
    else:
        _pad(cr, 466, 120, stick, a, left)
    for i, name in enumerate(("gamepad", "stick", "pad_left", "pad_right")):
        st.tag(cr, name, 466, 196 + i * 25, "CARD2", "TEXT", 12, mono=True)


def _lock(cr, x, y, k):
    """Un candado que se abre con `k`."""
    cr.save()
    cr.translate(x, y)
    st.color(cr, "TEXT2")
    cr.set_line_width(6)
    cr.save()
    cr.translate(13, -12)
    cr.rotate(0.6 * k)
    cr.translate(-13, -6 * k)
    cr.arc(0, -6, 13, math.pi, 0)
    cr.line_to(13, 4)
    cr.move_to(-13, -6)
    cr.line_to(-13, 4 - 6 * k)
    cr.stroke()
    cr.restore()
    cr.set_source_rgb(*st.mix(st.rgb("#ffc46b"), st.rgb("GREEN"), k))
    st.rrect(cr, -21, -10, 42, 34, 8)
    cr.fill()
    st.dot(cr, 0, 5, 4.6, "BG")
    st.line(cr, 0, 6, 0, 14, "BG", 3.4)
    cr.restore()


@st.scene(8, 0.75)
def permission(cr, t):
    opened = st.go(t, 3.0, 3.4)
    taps = tuple((0.3 + i * 0.62, k) for i, k in enumerate(("KeyA", "KeyN", "KeyI", "KeyM", "KeyA", "KeyP", "KeyI", "KeyN", "KeyA", "KeyM", "KeyI", "Enter")))
    key = _now(t, taps, 0.3)
    st.keycap(cr, _letter(key), 66, 112, 84 if key == "Enter" else 62, 56, 1 if key else 0, 1 if key else 0, 20)
    x, y, s = 268, 40, 0.66
    arrived = _now(t - 0.42, taps, 0.3) if t > 3.6 else None
    cat_body(cr, x, y, s, t)
    cat_mouse(cr, x, y, s)
    cat_types(cr, x, y, s, arrived)
    for a, _k in taps:                                # cada pulsación viaja hasta la mascota
        u = (t - a) / 0.42
        if 0 <= u < 1:
            far = 1 if a > 3.2 else 0.27
            st.dot(cr, 108 + 190 * min(u, far), 112, 6, "ACCENT2", 1 if u < far else max(0, 1 - (u - far) * 4))
    _lock(cr, 180, 112, opened)
    st.button(cr, tr("Darle permiso"), 180, 200, 156, 32, down=st.go(t, 2.6, 2.9), ok=t > 2.95)
    if t < 4:
        st.cursor(cr, *st.path(t, (0.6, (270, 270)), (2.4, (194, 206)), (3.1, (194, 206)), (4, (280, 280))), press=st.press(t, 2.6), s=1.1)
    n = sum(1 for a, _k in taps if a > 3.2 and t >= a + 0.42)
    st.tag(cr, f"      {240 + n}", 478, 30, "TEXT", "BG", 14)
    st.color(cr, "BG")
    st.rrect(cr, 449, 23.5, 21, 13, 3)
    cr.fill()
    for i in range(7):
        st.dot(cr, 453 + (i % 4) * 4.4, 27.5 + (i // 4) * 4.6, 1.2, "TEXT")


@st.scene(8, 0.4)
def test(cr, t):
    st.desktop(cr)
    keys = _word("ANIMA\n", 0.7, 0.36) + _word("MANIA\n", 3.4, 0.36)
    key = _now(t, keys, 0.3)
    st.window(cr, 26, 30, 236, 176, tr("Notas"))
    for i, (lo, hi) in enumerate(((0, 3.2), (3.2, 7.4))):
        typed = "".join(_letter(k) for a, k in keys if lo < a < hi and t >= a and k.startswith("Key"))
        st.text(cr, typed, 44, 78 + i * 28, 17, "TEXT", mono=True, align=0)
        if lo <= t < hi and (t % 0.8) < 0.45:
            w = st.measure(typed, 17, False, True)[0] if typed else 0
            st.line(cr, 46 + w, 68 + i * 28, 46 + w, 88 + i * 28, "ACCENT2", 2)
    x, y, s = 262, 84, 0.66
    cat_body(cr, x, y, s, t)
    late = t > 5.9
    cat_mouse(cr, x, y, s, 14 * math.sin((t - 5.9) * 4) if late else 0, 0, 1 if st.press(t, 7) else 0)
    cat_types(cr, x, y, s, key)
    if late:
        st.cursor(cr, 170 + 50 * math.sin((t - 5.9) * 4), 150, press=st.press(t, 7), s=1.1)


WINDOWS = sys.platform == "win32"

TUTORIAL = Tutorial(
    "keyboard", N_("Una mascota que teclea contigo"), N_("Pulsará en su teclado la misma tecla que tú."), 8, works, (
        step(N_("Hace lo mismo que tú"),
             N_("Tú pulsas una tecla y ella pulsa la suya. Mueves el mouse y mueve el suyo. Se queda en su mesa, donde tú la dejes."),
             works, tip=N_("En Windows la app sabe que pulsaste una tecla, pero no cuál: la pata teclea y no se enciende la tecla exacta.") if WINDOWS else ""),
        step(N_("Empieza por la versión fácil"),
             N_("Con dos movimientos basta: «default», quieta, y «key», con 2 o más dibujos tecleando. Cada tecla que pulsas pasa al dibujo siguiente. «click» hace lo mismo con el mouse."),
             easy, tip=N_("En el editor, escribe «key» en la casilla «{pose}» antes de guardar."), do=draw_it("counter"), pose="Pose"),
        step(N_("La versión completa va por piezas"),
             N_("Para que solo se mueva lo que hace falta, se dibuja en piezas: el cuerpo sin manos y, aparte, el teclado, la pata que teclea y la mano con el mouse. La app las pone una sobre otra."),
             layers, more=(N_("Todas las piezas y sus nombres"), extras.pieces)),
        step(N_("Todas en el mismo lienzo"),
             N_("Cada pieza se guarda en un dibujo del mismo tamaño, en su sitio y con lo demás transparente. Si la recortas, acaba en otro lado."),
             same_canvas),
        step(N_("Dibuja y guarda cada pieza"),
             N_("Haz cada pieza en su propia capa del editor. Antes de guardar, esconde las otras con el ojo: solo se guarda lo que se ve. En «{pose}» va el nombre de la pieza."),
             save_layers, tip=N_("La flecha ▾ que está junto a «{pose}» enseña los nombres, con un consejo para cada pieza."), do=draw_it("counter"), pose="Pose"),
        step(N_("La pata son dos dibujos"),
             N_("Uno con la pata levantada y otro pulsando, un poco más abajo. La punta de abajo es la que toca la tecla: la app la lleva sola de una a otra."),
             paw),
        step(N_("Enséñale dónde está su teclado"),
             N_("En «{mis}» pulsa «{ajustar}» y busca «{donde}». Haz clic en las cuatro esquinas de sus teclas, en el orden que te pide. Después escribe algo: se enciende la misma tecla."),
             corners, tip=N_("Elige también cuántas filas de teclas dibujaste. Si algo queda torcido, arrastra la esquina."),
             do=((N_("Ir a Mis mascotas"), "paw", go_to("pets")),),
             mis="Mis mascotas", ajustar="Ajustar", donde="Dónde está su teclado"),
        step(N_("O un dibujo para cada tecla"),
             N_("Si prefieres dibujar tú cada pulsación, crea una carpeta «keys» con un dibujo por tecla: el brazo encima de esa tecla. Las que no dibujes usan la más parecida."),
             per_key, tip=N_("También puedes hacerlo en el editor: escribe «keys/KeyQ» en «{pose}» y guarda. En «keylit» va la tecla encendida."),
             more=(N_("Cómo se llama cada tecla"), extras.keys), pose="Pose"),
        step(N_("La mano del mouse"),
             N_("La pieza «mouse» tiene tres dibujos: normal, clic izquierdo y clic derecho. La app la mueve cuando mueves el tuyo, así que deja sitio libre alrededor."),
             mouse),
        step(N_("¿Mejor una tableta de dibujo?"),
             N_("Dibuja las piezas «tablet», «pen» y «paw_tablet». Luego marca la tableta y la punta de la pluma en «{donde}». Lo que haces con el mouse, ella lo dibuja."),
             tablet, donde="Dónde está su tableta"),
        step(N_("Y también un mando"),
             N_("Con las piezas «gamepad», «stick», «pad_left» y «pad_right», cuando tocas tu mando ella suelta el teclado y toma el suyo. Sin esas piezas, cada botón pulsa una de sus teclas."),
             pad, tip=N_("Vuelve al teclado en cuanto escribes.")),
        step(N_("Deja que sienta tus teclas"),
             N_("En Windows no hace falta ningún permiso. No guarda lo que escribes: solo cuenta cuántas teclas llevas hoy, y eso no sale de tu computadora.") if WINDOWS else
             N_("En muchos Linux hace falta un permiso. Si es tu caso, verás el botón «{permiso}»: púlsalo y escribe tu contraseña, solo la primera vez."),
             permission, tip="" if WINDOWS else
             N_("No guarda lo que escribes: solo cuenta cuántas teclas llevas hoy, y eso no sale de tu computadora."), permiso="Darle permiso"),
        step(N_("Pruébala"),
             N_("Enciéndela y escribe en cualquier programa. Si la pata cae fuera de la tecla, marca otra vez las esquinas. Si no se mueve, mira en «{ajustar}» si le falta el permiso."),
             test, do=((N_("Ir a Mis mascotas"), "paw", go_to("pets")),), ajustar="Ajustar"),
        done(N_("¡Ya teclea contigo!"),
             N_("Conoces las piezas, el teclado, el mouse, la tableta y el mando. Si dibujas en otro programa, sigue con las carpetas."), "Gato"),
    ))
