"""Tutoriales «Trae mascotas de Shimeji y BongoCat» y «Comparte la tuya»."""
import math

from ...backends import current as backend
from ...i18n import N_, tr
from . import stage as st
from .actors import brote, cat_body, cat_mouse, cat_types, doing, pet
from .base import Tutorial, done, go_to, pick_folder, step

FLOOR = st.H - 26


# ── de otros programas ────────────────────────────────────────────────────────
@st.scene(7.4, 0.8)
def unzip(cr, t):
    k = st.go(t, 1.3, 1.9, st.back)
    x, y = 112, 128
    if k < 0.98:                                      # el .zip tiembla y se abre
        j = 3 * math.sin(t * 44) * max(0, 1 - abs(t - 1.2) / 0.35)
        st.panel(cr, x - 38 + j, y - 46, 76, 92, 10, "#ffc46b", line="#d9a04c")
        for i in range(6):
            st.color(cr, "#2b2140", 0.7)
            cr.rectangle(x - 4 + j + (i % 2) * 5, y - 44 + i * 9, 5, 6)
            cr.fill()
        st.text(cr, ".zip", x + j, y + 28, 16, "#2b2140", True, True)
    else:
        st.folder(cr, x, y, 4)
    for i in range(6):
        u = st.go(t, 1.6 + i * 0.14, 2.3 + i * 0.14)
        if u <= 0:
            continue
        tx, ty = 246 + (i % 3) * 96, 82 + (i // 3) * 104
        px, py = st.mix((x, y), (tx, ty), u)
        cr.save()
        cr.translate(px, py)
        cr.scale(max(0.05, u), max(0.05, u))
        st.panel(cr, -40, -42, 80, 78, 10, "CARD2", shadow=False)
        pet(cr, "Oso", "walk", (t * 9 if t > 4 else 0) + i, 0, 32, 1.05)
        cr.restore()
        st.text(cr, f"shime{i + 1}.png", tx, ty + 48, 11.5, "TEXT", False, True, alpha=st.go(t, 2.4 + i * 0.1, 2.8 + i * 0.1))


SHIMEJI = ((0, "mi_shimeji", "", False), (1, "conf", "", False), (1, "img", "", False), (2, "Personaje", "", True),
           (3, "shime1.png", "", True), (3, "shime2.png", "", True), (3, "shime3.png", "", True), (3, "…", "", False))
BONGO = ((0, "mi_modelo", "", True), (1, "resources", "", True), (2, "background.png", "", False), (2, "left-keys", "", True), (3, "KeyQ.png", "", False),
         (2, "right-keys", "", True), (3, "Space.png", "", False))


@st.scene(7, 0.7)
def right_folder(cr, t):
    st.tree(cr, 40, 40, SHIMEJI, t - 0.2, 29, 0.28, 14.5, hot=3 if t > 3 else None)
    k = st.go(t, 3.2, 3.7, st.back)
    st.tick(cr, 352, 127, 13, k=k)
    st.shadow(cr, 456, 246, 40 * min(1, max(0, k)))
    if k > 0:
        pet(cr, "Oso", "walk", t * 9, 456, 246, 2.5, sx=max(0.02, k), sy=max(0.02, k))
    if t < 3.6:
        st.cursor(cr, *st.path(t, (1.6, (420, 250)), (2.9, (190, 132)), (3.6, (190, 132))), press=st.press(t, 3.0), s=1.1)


@st.scene(7.4, 0.7)
def bongo(cr, t):
    st.tree(cr, 34, 46, BONGO, t - 0.2, 32, 0.28, 14, hot=0 if t > 2.8 else None)
    keys = ("KeyA", "KeyN", "Space", "KeyI", "KeyM", "KeyQ")
    key = keys[int(t * 2.6) % 6] if t > 3 and (t * 2.6) % 1 < 0.7 else None
    a = st.go(t, 2.6, 3.1)
    if a > 0:
        x, y, s = 292, 66 + 14 * (1 - a), 0.59
        cat_body(cr, x, y, s, t)
        cat_mouse(cr, x, y, s)
        cat_types(cr, x, y, s, key)
        st.tick(cr, 520, 60, 13, k=st.go(t, 3.2, 3.6, st.back))


@st.scene(6, 0.5)
def credit(cr, t):
    st.panel(cr, 180, 26, 200, 226, 14, "TEXT", line="BORDER2")
    st.color(cr, "ACCENT", 0.22)
    st.rrect(cr, 194, 40, 172, 150, 10)
    cr.fill()
    pet(cr, "Oso", "walk", t * 8, 280, 182, 2.0)
    k = st.go(t, 0.8, 2.4, lambda x: x)               # la firma de quien lo dibujó
    st.color(cr, "#2b2140")
    cr.set_line_width(2.6)
    cr.set_line_cap(1)
    cr.move_to(212, 222)
    px, py = 212, 222
    for i in range(1, int(60 * k) + 1):
        px, py = 212 + i * 1.7, 222 - 10 * math.sin(i * 0.55) * (1 - i / 90) - 3 * math.sin(i * 0.21)
        cr.line_to(px, py)
    cr.stroke()
    if 0 < k < 1:
        st.pencil(cr, px, py)
    if t > 2.6:
        for i in range(3):
            u = ((t - 2.6) * 0.5 + i / 3) % 1
            st.heart(cr, 404 + i * 26, 170 - 70 * u, 9, 1 - u)


def _bongocat(page):
    backend.open_url("https://github.com/ayangweb/BongoCat")


OTHERS = Tutorial(
    "others", N_("Trae mascotas de Shimeji y BongoCat"), N_("Usarás aquí las mascotas de otros programas."), 2, unzip, (
        step(N_("Un pack de Shimeji"),
             N_("Shimeji es un programa clásico de mascotas, con muchísimos personajes hechos por fans. Descarga el pack que te guste y descomprímelo."),
             unzip),
        step(N_("Elige su carpeta"),
             N_("Es la que tiene dentro shime1.png, shime2.png, shime3.png… Si eliges una de más afuera, la app la busca. Si trae varios personajes, salen todos."),
             right_folder, do=((N_("Elegir la carpeta"), "folder_open", pick_folder),)),
        step(N_("Un modelo de BongoCat"),
             N_("BongoCat es el gato que golpea la mesa cuando escribes. Elige la carpeta de un modelo: la que tiene dentro «resources», con «left-keys» y «right-keys»."),
             bongo, tip=N_("Si eliges la carpeta «models» entera, los trae todos de una vez."),
             do=((N_("Elegir la carpeta"), "folder_open", pick_folder), (N_("Ver BongoCat en GitHub"), "globe", _bongocat))),
        step(N_("Alguien los dibujó"),
             N_("Úsalos en tu pantalla todo lo que quieras. Pero no los subas a la comunidad si no son tuyos: su autor es otra persona."),
             credit),
        done(N_("¡Más compañía!"),
             N_("Ya sabes traer mascotas de otros programas. En «{ajustar}» les cambias el tamaño y los movimientos, como a las demás."), "Zorro", ajustar="Ajustar"),
    ))


# ── compartir la tuya ─────────────────────────────────────────────────────────
def _box(cr, x, y, s=1.0, lid=0.0):
    """La caja del .alpack; `lid` abre las tapas."""
    cr.save()
    cr.translate(x, y)
    cr.scale(s, s)
    st.color(cr, "#d99a5b")
    st.rrect(cr, -38, -30, 76, 58, 5)
    cr.fill()
    for i in (-1, 1):
        cr.save()
        cr.translate(i * 38, -30)
        cr.rotate(-i * 2.2 * lid)
        st.color(cr, "#f0b87b")
        cr.rectangle(-38 if i > 0 else 0, -9, 38, 11)
        cr.fill()
        cr.restore()
    st.color(cr, "#ffffff", 0.85)
    st.rrect(cr, -30, -14, 60, 22, 5)
    cr.fill()
    st.text(cr, ".alpack", 0, -3, 12.5, "#2b2140", True, True)
    cr.restore()


@st.scene(7.6, 0.2)
def pack(cr, t):
    for x in (24, 306):
        st.window(cr, x, 40, 230, 200, tr("Mis mascotas"))
    inside = st.go(t, 0.9, 1.5)
    if inside < 1:
        cr.save()
        cr.translate(139, 214 - 6 * inside)
        cr.scale(max(0.02, 1 - inside), max(0.02, 1 - inside))
        doing(cr, "idle", (t * 0.9) % 1, 0, 0, 1.0, 6)
        cr.restore()
    u = st.go(t, 2.0, 3.6)
    bx, by = 139 + 282 * u, 188 - 150 * 4 * u * (1 - u) * 0.62
    shown = st.go(t, 0.7, 1.0, st.back) * (1 - st.go(t, 4.6, 4.9))
    if shown > 0.02:
        _box(cr, bx, by, 0.95 * shown, (1 - st.go(t, 1.5, 1.8)) + st.go(t, 3.8, 4.1))
    k = st.go(t, 4.1, 4.7, st.back)
    if k > 0:
        cr.save()
        cr.translate(421, 214)
        cr.scale(max(0.02, k), max(0.02, k))
        doing(cr, "greet", (t * 1.2) % 1, 0, 0, 1.0, 6)
        cr.restore()
        st.tick(cr, 506, 88, 13, k=st.go(t, 4.8, 5.1, st.back))


@st.scene(7, 0.7)
def sticker(cr, t):
    st.panel(cr, 150, 12, 260, 276, 18, "PANEL")
    st.dot(cr, 176, 38, 11, "G1")
    st.line(cr, 196, 38, 262, 38, "TEXT2", 6, 0.6)
    st.line(cr, 151, 60, 409, 60, "BORDER", 1)
    for a, x, y, w, mine in ((0.4, 166, 74, 118, False), (1.0, 296, 108, 98, True)):
        k = st.go(t, a, a + 0.3, st.back)
        if k > 0:
            st.color(cr, "ACCENT" if mine else "WIDGET2", min(1, k))
            st.rrect(cr, x + (w * (1 - k) if mine else 0), y, max(1, w * min(1, k)), 26, 12)
            cr.fill()
            st.line(cr, x + 14, y + 13, x + w - 16, y + 13, "ON_ACCENT" if mine else "TEXT2", 5, 0.55 * min(1, max(0, k)))
    k = st.go(t, 1.8, 2.3, st.back)
    if k > 0:
        cr.save()
        cr.translate(336, 270)
        cr.scale(max(0.02, k), max(0.02, k))
        doing(cr, "greet", (t * 1.2) % 1, 0, 0, 1.05, 6)
        cr.restore()
    if t > 3:
        for i in range(3):
            u = ((t - 3) * 0.6 + i / 3) % 1
            st.heart(cr, 196 + i * 22, 262 - 60 * u, 8, 1 - u)
    for i, name in enumerate(("Telegram", "Discord", "WhatsApp")):
        st.tag(cr, name, 78, 104 + i * 40, "CARD2", "TEXT", 13)
        st.tag(cr, "GIF", 482, 144, "CARD2", "TEXT", 13) if i == 0 else None


@st.scene(8.4, 0.3)
def upload(cr, t):
    k = st.go(t, 4.4, 4.9)
    if k < 1:
        cr.save()
        cr.push_group()
        st.window(cr, 90, 12, 380, 276, tr("Subirla a la comunidad"))
        st.panel(cr, 108, 50, 120, 150, 12, "CARD2", shadow=False)
        doing(cr, "greet", (t * 1.2) % 1, 168, 186, 0.92, 6)
        for i, (name, value, a) in enumerate(((N_("Nombre"), "Brote", 0.5), (N_("Autor (opcional)"), "Luz", 1.4))):
            y = 66 + i * 58
            st.text(cr, tr(name), 246, y, 12, "TEXT2", True, align=0)
            typed = value[:max(0, int((t - a) * 9))]
            st.field(cr, typed, 246, y + 12, 206, 26, caret=a < t < a + 0.8, size=13)
        st.color(cr, "ACCENT" if t > 2.6 else "WIDGET2")
        st.rrect(cr, 110, 214, 20, 20, 5)
        cr.fill()
        if t > 2.6:
            st.tick(cr, 120, 224, 8)
        st.text(cr, tr("Es mía o tengo permiso para compartirla"), 140, 224, 11.5, "TEXT", align=0, width=312)
        st.button(cr, tr("Subir"), 386, 262, 132, 30, down=st.go(t, 3.7, 4.0))
        cr.pop_group_to_source()
        cr.paint_with_alpha(1 - k)
        cr.restore()
    else:
        st.window(cr, 34, 14, 492, 272, tr("Descubrir"))
        j = st.go(t, 5.0, 5.5, st.back)
        for i, who in enumerate(("Conejo", None, "Panda")):
            x = 116 + i * 164
            st.panel(cr, x - 72, 58, 144, 196, 14, "CARD2", glow=1 if who is None else 0, shadow=False)
            if who:
                pet(cr, who, "walk", t * 7 + i, x, 188, 1.7)
            elif j > 0:
                cr.save()
                cr.translate(x, 190)
                cr.scale(max(0.02, j), max(0.02, j))
                doing(cr, "greet", (t * 1.2) % 1, 0, 0, 1.0, 6)
                cr.restore()
            st.button(cr, tr("Añadir"), x, 228, 112, 26, size=12)
    if t < 4.6:
        st.cursor(cr, *st.path(t, (1.8, (500, 270)), (2.5, (120, 224)), (2.8, (120, 224)), (3.6, (388, 264)), (4.6, (388, 264))),
                  press=st.press(t, 2.55, 3.7), s=1.1)


@st.scene(6, 0.6)
def yours(cr, t):
    k = st.go(t, 0.4, 3.0, lambda x: x)
    st.paper(cr, 40, 30, 220, 206)
    tip = st.scribble(cr, "yours", 60, 36, 180, 194, lambda c: brote(c, 90, 186, 1.42), k, 10)
    if k < 1:
        st.pencil(cr, *tip)
    st.tick(cr, 150, 264, 15, True, st.go(t, 3.1, 3.5, st.back))
    st.panel(cr, 330, 44, 120, 176, 12, "TEXT", shadow=False)       # uno copiado: el original y su calco
    j = st.go(t, 1.2, 2.2)
    st.panel(cr, 330 + 60 * j, 44 + 14 * j, 120, 176, 12, "TEXT")
    for i, a in ((0, 1.0), (1, j)):
        st.dot(cr, 390 + 60 * j * i, 118 + 14 * j * i, 34, "BORDER2", a)
        st.text(cr, "©", 390 + 60 * j * i, 118 + 14 * j * i, 42, "TEXT", True, alpha=a)
    st.tick(cr, 420, 264, 15, False, st.go(t, 3.5, 3.9, st.back))


SHARE = Tutorial(
    "share", N_("Comparte la tuya"), N_("Otras personas tendrán tu mascota en su pantalla."), 2, upload, (
        step(N_("Guárdala en un archivo"),
             N_("En «{ajustar}», «{guardar}» crea un .alpack con todos sus dibujos. Quien lo reciba solo tiene que soltarlo en su ventana."),
             pack, do=((N_("Ir a Mis mascotas"), "paw", go_to("pets")),), ajustar="Ajustar", guardar="Guardarla en un archivo"),
        step(N_("Haz un sticker"),
             N_("«{sticker}» la prepara para Telegram, Discord o WhatsApp. Elige el movimiento que más te guste y guárdalo."),
             sticker, sticker="Hacer un sticker"),
        step(N_("Súbela a la comunidad"),
             N_("Pulsa «{subirla}», ponle un nombre y, si quieres, tu firma y una frase. Pasa una revisión automática y aparece en «{descubrir}» para todos."),
             upload, tip=N_("Antes de subirla, enciéndela y mira que camine bien y que no le quede fondo."),
             subirla="Subirla a la comunidad", descubrir="Descubrir"),
        step(N_("Solo lo que sea tuyo"),
             N_("Sube lo que dibujaste tú, o lo que su autor te dejó compartir. Los personajes de series y juegos tienen dueño."),
             yours),
        done(N_("¡Ya eres parte de la comunidad!"),
             N_("Crear, ordenar y compartir: ya lo sabes todo. Nos encantará ver la tuya."), "Brote"),
    ))
