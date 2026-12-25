"""Tutorial «Ordena tus carpetas»: para quien dibuja en otro programa. Los dos
árboles, cómo traer la carpeta y las carpetas de ejemplo (core/examples.py)."""
import math

import gi

from ...backends import current as backend
from ...core import examples as ex
from ...i18n import N_, tr
from . import extras
from . import stage as st
from .actors import desk, doing
from .base import Tutorial, done, pick_folder, step

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402


def _card(cr, pose, i, x, y, s=1.0, turn=0.0, back="CARD2"):
    """Un dibujo suelto de Brote."""
    n = ex.LIFE[pose]

    def draw(c):
        c.translate(32, 32)
        st.panel(c, -27, -27, 54, 54, 8, back, shadow=False)
        doing(c, pose, i / n, 0, 24, 0.34, n)
    cr.save()
    cr.translate(x, y)
    if turn:
        cr.rotate(turn)
    if s != 1:
        cr.scale(s, s)
    st.cached(cr, ("card", pose, i, back), -32, -32, 64, 64, draw)
    cr.restore()


@st.scene(8, 0.42)
def one_each(cr, t):
    sets = (("default", 1, 0.5), ("walk", 6, 1.7), ("jump", 6, 4.3))
    for k, (pose, n, start) in enumerate(sets):
        fx, fy = 436, 62 + k * 88
        filled = sum(t >= start + i * 0.3 + 0.62 for i in range(n))
        pop = max((max(0, 1 - abs(t - (start + i * 0.3 + 0.64)) / 0.14) for i in range(n)), default=0)
        st.folder(cr, fx, fy, 2.9 + 0.35 * pop)
        st.text(cr, pose, fx + 44, fy, 14, "TEXT", True, True, 0)
        if filled == n:
            st.tick(cr, fx + 26, fy - 22, 9, k=st.go(t, start + n * 0.3 + 0.5, start + n * 0.3 + 0.8, st.back))
        for i in range(n):
            u = st.go(t, start + i * 0.3, start + i * 0.3 + 0.62)
            if u >= 1:
                continue
            hx, hy = (62 + i * 50, fy) if n > 1 else (62, fy)
            x, y = st.mix((hx, hy), (fx, fy - 6), u)
            _card(cr, pose, i, x, y - 46 * 4 * u * (1 - u) * 0.6, 1 - 0.62 * u, 0.5 * u)


ALPHA = (0, 9, 10, 11, 1, 2, 3, 4, 5, 6, 7, 8)      # cómo ordena 1…12 un programa que mira las letras


@st.scene(6, 0.3)
def numbers(cr, t):
    i = int(t * 8) % 12

    def side(order, name):
        def fn(cr, x, y):
            for j, k in enumerate(order):
                fy, on = 57 + j * 15.6, j == i
                if on:
                    st.color(cr, "ACCENT", 0.35)
                    st.rrect(cr, x - 110, fy - 7.8, 128, 15.6, 5)
                    cr.fill()
                st.picture(cr, x - 100, fy, 0.6)
                st.text(cr, name(k), x - 88, fy, 11, "TEXT" if on else "TEXT2", on, True, 0)
            doing(cr, "walk", order[i] / 12, x + 68, y, 0.95)
        return fn
    st.versus(cr, side(ALPHA, lambda k: f"{k + 1}.png"), side(range(12), lambda k: f"frame_{k:04d}.png"))


@st.scene(6, 0.5)
def clear_back(cr, t):
    def side(good):
        def fn(cr, x, y):
            st.cached(cr, "sky", x - 118, 46, 236, 206, lambda c: _sky(c, 236, 206))
            i = int(t * 10) % 8
            px = x - 40 + 80 * (t % 6) / 6
            if not good:                              # el fondo blanco se ve como una caja
                st.color(cr, "#ffffff")
                cr.rectangle(px - 58, y - 142, 116, 142)
                cr.fill()
            doing(cr, "walk", i / 8, px, y, 1.0, 8)
            st.tag(cr, "PNG" if good else "JPG", x + 88, 62, "TEXT", "BG", 12.5)
        return fn
    st.versus(cr, side(False), side(True))


def _sky(c, w, h):
    st.rrect(c, 0, 0, w, h, 12)
    c.clip()
    c.scale(w / st.W, h / st.H)
    st.desktop(c, bar=False)


LIFE_TREE = ((0, "brote", "", True), (1, "default", N_("nunca puede faltar"), True), (2, "frame_0000.png", "", False),
             (1, "idle", "", True), (1, "walk", "", True), (2, "frame_0000.png", "", False), (2, "frame_0001.png", "", False),
             (2, "…", "", False), (1, "jump", "", True), (1, "greet", "", True), (1, "sleep", "", True))
KEY_TREE = ((0, "brote_teclea", "", True), (1, "default", N_("nunca puede faltar"), True), (1, "mousepad", "", True),
            (1, "keyboard", "", True), (1, "mouse", "", True), (1, "paw", "", True), (1, "keys", "", True), (2, "KeyQ.png", "", False),
            (2, "Space.png", "", False), (1, "keylit", "", True), (2, "KeyQ.png", "", False))


def _tree(cr, rows, t, y=30, gap=24, every=0.5):
    rows = [(a, b, tr(n) if n else "", m) for a, b, n, m in rows]
    return st.tree(cr, 34, y, rows, t, gap, every, 13.5)


@st.scene(9, 0.85)
def tree_life(cr, t):
    n = _tree(cr, LIFE_TREE, t - 0.2)
    folders = [r[1] for r in LIFE_TREE[:n] if r[0] == 1]
    if t > 6.4:
        pose = ("idle", "walk", "jump", "greet", "sleep")[int((t - 6.4) / 0.55) % 5]
    else:
        pose = folders[-1] if folders else None
    if pose:
        c = ex.LIFE[pose]
        st.shadow(cr, 444, 228, 40)
        doing(cr, pose, int(t * 9) % c / c, 444, 226, 1.25, c)
        st.tag(cr, pose, 444, 262, "CARD2", "TEXT", 13, mono=True)


@st.scene(9, 0.85)
def tree_keys(cr, t):
    n = _tree(cr, KEY_TREE, t - 0.2)
    have = [r[1] for r in KEY_TREE[:n]]
    x, y, s = 268, 52, 0.88
    for folder, layer in (("default", "body"), ("mousepad", "pad"), ("keyboard", "keyboard"), ("mouse", "mouse"), ("paw", "hand")):
        if folder in have:
            k = st.go(t, 0.2 + [r[1] for r in KEY_TREE].index(folder) * 0.5, 0.6 + [r[1] for r in KEY_TREE].index(folder) * 0.5)
            keys = (16, 57, 30, 49, 23)
            key = keys[int(t * 2.4) % 5] if t > 5.4 and (t * 2.4) % 1 < 0.72 else None
            if layer == "keyboard":
                desk(cr, x, y - 22 * (1 - k), s, t, key if t > 5.4 else None, layers=("keyboard",))
            elif layer == "hand":
                desk(cr, x, y - 22 * (1 - k), s, t, key if t > 3.8 else None, layers=("hand",))
            else:
                desk(cr, x, y - 22 * (1 - k), s, t, layers=(layer,))


@st.scene(6, 0.55)
def gift(cr, t):
    x, y = 190, 176
    st.shadow(cr, x, 246, 84)
    st.folder(cr, x, y, 7 + 0.5 * math.sin(min(1, max(0, t - 0.5) * 3) * math.pi))
    for i, (pose, f) in enumerate((("walk", 0), ("jump", 2), ("greet", 1), ("dance", 3))):
        u = st.go(t, 1.1 + i * 0.2, 1.8 + i * 0.2, st.back)
        if u > 0:
            tx, ty = 84 + i * 70, 62 + 14 * abs(i - 1.5) + 3 * math.sin(t * 2 + i)
            _card(cr, pose, f, *st.mix((x, y - 30), (tx, ty), u), max(0.05, min(1.1, u)), (i - 1.5) * 0.12 * u)
    if t > 1.6:
        u = st.go(t, 1.6, 2.6)
        px = 270 + 160 * u
        moving = u < 1
        st.shadow(cr, px, 246, 36)
        doing(cr, "walk" if moving else "greet", (t * 1.2) % 1, px, 244, 1.2, ex.LIFE["walk" if moving else "greet"])


@st.scene(7, 0.62)
def bring(cr, t):
    st.window(cr, 236, 22, 298, 256, tr("Mis mascotas"))
    held = 1.0 < t < 3.4
    st.color(cr, "ACCENT2" if held and t > 1.8 else "BORDER2", 1 - st.go(t, 3.4, 3.8))
    cr.set_line_width(2.2)
    cr.set_dash((8, 6), -t * 14 if held else 0)
    st.rrect(cr, 256, 62, 258, 198, 16)
    cr.stroke()
    cr.set_dash(())
    cur = st.path(t, (0.2, (190, 250)), (0.9, (112, 146)), (1.1, (112, 146)), (2.8, (388, 170)), (3.6, (388, 170)), (5, (480, 262)))
    if t < 3.6:
        fx, fy = (102, 132) if t < 1.0 else (cur[0] - 10, cur[1] - 14)
        s = 3.4 * (1 - st.go(t, 3.35, 3.6))
        if s > 0.1:
            st.folder(cr, fx, fy, s)
            if t < 1:
                st.text(cr, "brote", fx, fy + 48, 14, "TEXT", True, True)
    if t > 3.6:
        j = max(0.02, st.go(t, 3.6, 4.2, st.back))
        cr.save()
        cr.translate(385, 240)
        cr.scale(j, j)
        doing(cr, "greet", (t * 1.2) % 1, 0, 0, 1.2, 6)
        cr.restore()
        st.tick(cr, 466, 96, 15, k=st.go(t, 4.2, 4.6, st.back))
    st.cursor(cr, *cur, press=st.press(t, 1.0, 3.4), s=1.1)


@st.scene(7.5, 0.62)
def report(cr, t):
    st.window(cr, 40, 14, 480, 272, tr("Revisa tu carpeta"))
    rows = (("walk", N_("Da saltitos")), ("jump", N_("Los pies suben y bajan")), ("camina_2", N_("No conoce una carpeta")))
    for i, (name, what) in enumerate(rows):
        a, y = 0.5 + i * 0.3, 80 + i * 72
        k = st.go(t, a, a + 0.35)
        fixed = st.go(t, 2.6 + i * 1.1, 2.9 + i * 1.1, st.back)
        if k <= 0:
            continue
        st.panel(cr, 58, y - 30, 444, 62, 12, "CARD2", glow=max(0, 1 - abs(t - 2.7 - i * 1.1) / 0.4), shadow=False)
        st.folder(cr, 88, y, 1.35)
        st.text(cr, "walk" if i == 2 and fixed > 0.5 else name, 112, y - 10, 14, "TEXT", True, True, 0)
        st.text(cr, tr(what), 112, y + 11, 12.5, "TEXT2", align=0, alpha=1 - 0.6 * min(1, max(0, fixed)))
        if fixed > 0:
            st.tick(cr, 474, y, 14, True, fixed)
        else:
            st.tick(cr, 474, y, 14, False, k)


def example(kind):
    """Botón que crea la carpeta de ejemplo donde el usuario elija."""
    def run(page):
        dlg = Gtk.FileDialog(title=tr("¿Dónde creo la carpeta?"))

        def chosen(d, res):
            try:
                where = d.select_folder_finish(res).get_path()
            except GLib.Error:
                return
            create(page, kind, where)
        dlg.select_folder(page.shell.win, None, chosen)
    run.kind = kind
    return run


def create(page, kind, where):
    """La escribe, la enseña en el explorador de archivos y ofrece traerla."""
    try:
        path = ex.write(kind, where)
    except OSError as e:
        page.shell.error(tr("No pude crear la carpeta"), str(e))
        return
    backend.open_folder(path)
    ask = Gtk.AlertDialog(message=tr("Tu carpeta de ejemplo está lista"),
                          detail=tr("Se llama «{nombre}». Mira cómo está ordenada y cambia sus dibujos por los tuyos.", nombre=path.name),
                          buttons=[tr("Ahora no"), tr("Traerla a mis mascotas")], cancel_button=0, default_button=1)

    def answered(d, res):
        try:
            if d.choose_finish(res) == 1:
                page.shell.importer.folder(str(path))
        except GLib.Error:
            pass
    ask.choose(page.shell.win, None, answered)


TUTORIAL = Tutorial(
    "folders", N_("Ordena tus carpetas"), N_("Traerás lo que dibujaste en otro programa."), 5, tree_life, (
        step(N_("Una carpeta por movimiento"),
             N_("Crea una carpeta con el nombre de tu mascota. Dentro, una carpeta para cada movimiento: «default» para cuando está quieta, «walk» para caminar… Y en cada una, sus dibujos."),
             one_each, tip=N_("También entiende los nombres en tu idioma, como «{caminar}». Si la vas a compartir, mejor en inglés y en minúsculas."),
             more=(N_("Los 15 movimientos y sus carpetas"), extras.poses), caminar="Caminar"),
        step(N_("Numera los dibujos con ceros"),
             N_("Llámalos frame_0000.png, frame_0001.png, frame_0002.png… Así salen en orden. Sin los ceros, el 10 va antes que el 2 y camina a trompicones."),
             numbers),
        step(N_("Con el fondo transparente"),
             N_("Guarda en PNG, sin fondo, y todos los dibujos con el mismo tamaño de lienzo. Los pies, siempre a la misma altura."),
             clear_back),
        step(N_("Así queda una «{vida}»"),
             N_("Solo «default» es obligatoria. Añade las demás poco a poco: la app usa las que encuentre."),
             tree_life, vida="Con vida"),
        step(N_("Así queda una «{teclado}»"),
             N_("Aquí cada carpeta es una pieza, y todas usan el mismo lienzo. En «keys» va un dibujo por tecla y en «keylit», la tecla encendida."),
             tree_keys, more=(N_("Todas las piezas y sus nombres"), extras.pieces), teclado="De teclado"),
        step(N_("Mira una ya hecha"),
             N_("Te creo una carpeta de ejemplo, completa y que funciona. Ábrela, mira cómo está ordenada y cambia sus dibujos por los tuyos."),
             gift, do=((N_("Ejemplo con vida"), "paw", example("life")), (N_("Ejemplo de teclado"), "keyboard", example("counter")))),
        step(N_("Tráela"),
             N_("Arrastra la carpeta entera hasta esta ventana. O pulsa el botón y elígela."),
             bring, do=((N_("Elegir mi carpeta"), "folder_open", pick_folder),)),
        step(N_("Si algo falla, te lo dice"),
             N_("La app revisa la carpeta y te enseña qué arreglar. Corrígelo en tu programa de dibujo y vuelve a traerla."),
             report, more=(N_("Los fallos más típicos"), extras.mistakes)),
        done(N_("¡Todo en su sitio!"),
             N_("Ya puedes dibujar en el programa que más te guste y traer tus mascotas. ¿Y si la compartes?"), "Brote"),
    ))
