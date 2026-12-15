"""
Guía «Cómo crear tu mascota»: dos pestañas, Con vida y Contador.

Explica qué poses usa cada tipo, cómo dibujarlas en la app y cómo ordenar
las carpetas para importarlas. Los nombres de carpeta y de archivo son
LITERALES (la app los busca así): no se traducen.
"""
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ..i18n import N_, t, tr  # noqa: E402
from ..overlay.live_animation import MANDATORY_POSES  # noqa: E402
from . import guide_widgets as gw  # noqa: E402

LIFE_POSES = (
    ("default", "🧍"), ("idle", "💤"), ("walk", "🚶"), ("greet", "👋"),
    ("kiss", "😘"), ("jump", "🦘"), ("angry", "😠"), ("grab", "✊"),
    ("fall", "💫"), ("sleep", "😴"), ("dance", "💃"), ("tired", "🥵"),
    ("worried", "😟"), ("surprised", "😲"), ("stretch", "🙆"),
)

LIFE_STEPS = (
    N_("Pulsa «＋ Nueva mascota», elige «Con vida» y luego «Píxel art» o «Dibujo libre»."),
    N_("Dibuja la pose quieta y guárdala con «Guardar pose» (Ctrl+S): la primera se llama «default»."),
    N_("Escribe el nombre de la siguiente pose en el campo «Pose» (o elígela con el botón ▾ de al lado) y dibuja sus cuadros. Al guardar, el editor te sugiere la siguiente."),
    N_("Como mínimo: default, walk y jump. Después enciende «Escritorio» en su tarjeta."),
    N_("Para añadir o corregir poses más tarde: «Editar ▾» en su tarjeta. En «⋯» eliges qué poses opcionales usa."),
)

LIFE_FOLDER = (
    ("default", True, "frame_0000.png, frame_0001.png…"),
    ("walk", True, "frame_0000.png … frame_0007.png"),
    ("jump", True, None),
    ("idle", False, None), ("greet", False, None), ("kiss", False, None),
    ("angry", False, None), ("grab", False, None), ("fall", False, None),
    ("sleep", False, None), ("dance", False, None), ("tired", False, None),
    ("worried", False, None), ("surprised", False, None), ("stretch", False, None),
)

COUNTER_KINDS = (
    ("⌨", N_("Teclado y mouse"),
     N_("Una pata pulsa la misma tecla que tú (se ilumina en su teclado) y la otra mano mueve el mouse y hace clic.")),
    ("✏️", N_("Tableta de dibujo"),
     N_("Sin teclado: una mano con la pluma dibuja lo que mueves con el mouse y la otra pulsa los botones de la tableta cuando tecleas.")),
    ("⚡", N_("Simple"),
     N_("Como un GIF que avanza un cuadro con cada tecla («key») o cada clic («click»). Lo más fácil para empezar.")),
)

COUNTER_STEPS = (
    N_("Pulsa «＋ Nueva mascota», elige «Contador» y luego «Píxel art» o «Dibujo libre»."),
    N_("Dibuja «default»: el cuerpo SIN las manos y la mesa. Todas las capas van en el MISMO lienzo y en su sitio; lo demás, transparente."),
    N_("Guarda cada capa con su nombre (el botón ▾ junto a «Pose» las lista con su consejo): «keyboard», «paw», «mouse»… o «tablet», «pen», «paw_tablet»."),
    N_("Opcional: un dibujo por tecla con la pose «keys/KeyQ», «keys/Space»… (la mascota con la pata en esa tecla)."),
    N_("En su tarjeta, «⋯»: «⌨ Marcar el teclado de su dibujo» (4 esquinas) o «✎ Marcar la tableta de su dibujo» (zona, punta de la pluma y botones)."),
    N_("Si trae las dos, en «⋯ → Animación:» eliges «Teclado y mouse» o «Tableta de dibujo». «Cuenta:» solo elige qué se cuenta."),
)

# (carpeta, obligatoria, qué va dentro) — None = título de grupo
COUNTER_FOLDER = (
    ("default", True, N_("el cuerpo sin manos (y la mesa)")),
    (None, False, N_("Teclado y mouse")),
    ("keyboard", False, N_("el teclado, aparte (se esconde con la tableta)")),
    ("paw", False, N_("la pata que teclea: 1 arriba, 2 pulsando")),
    ("paw_left", False, N_("la otra mano tecleando la mitad izquierda")),
    ("mouse", False, N_("la mano con el mouse: normal, clic izquierdo, clic derecho")),
    ("mousepad", False, N_("la alfombrilla")),
    ("keys", False, N_("un PNG por tecla: KeyQ.png, Space.png, Num1.png…")),
    ("keylit", False, N_("solo la tecla encendida: KeyQ.png…")),
    (None, False, N_("Tableta de dibujo")),
    ("tablet", False, N_("la tableta")),
    ("pen", False, N_("la mano con la pluma en el centro: normal, apretando")),
    ("paw_tablet", False, N_("la otra mano en los botones: apoyada, pulsando")),
    (None, False, N_("Simple")),
    ("key", False, N_("un cuadro por tecla (o key_left / key_right)")),
    ("click", False, N_("un cuadro por clic")),
)


def _folder_tree(rows, root="📁 mi_mascota/"):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
    box.add_css_class("folder-tree")
    box.append(Gtk.Label(label=root, xalign=0))
    for name, required, what in rows:
        if name is None:                       # título de grupo
            g = Gtk.Label(label="   — " + tr(what) + " —", xalign=0)
            g.add_css_class("dim-label")
            box.append(g)
            continue
        lbl = Gtk.Label(label=f"   📁 {name}/", xalign=0)
        if required:
            lbl.add_css_class("folder-required")
        box.append(lbl)
        if what:
            sub = Gtk.Label(label="      " + (what if what.startswith("frame_") else tr(what)),
                            xalign=0, wrap=True)
            sub.add_css_class("dim-label")
            box.append(sub)
    return box


def _page(children):
    sc = Gtk.ScrolledWindow(vexpand=True)
    sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    for m in ("start", "end", "top", "bottom"):
        getattr(content, f"set_margin_{m}")(18)
    for c in children:
        content.append(c)
    sc.set_child(content)
    return sc


def _steps(lines):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    for i, line in enumerate(lines, start=1):
        box.append(gw.step_row(i, tr(line)))
    return box


def life_page():
    poses = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    for key, emoji in LIFE_POSES:
        name, _, desc = t(f"guide_pose_{key}").partition(" — ")
        mandatory = key in MANDATORY_POSES
        poses.append(gw.item_row(gw.emoji_badge(emoji), name, desc,
                                 tag_text=t("badge_mandatory") if mandatory else t("badge_optional"),
                                 tag_kind="mandatory" if mandatory else "optional",
                                 highlight=mandatory))
    return _page([
        gw.body(t("guide_intro")),
        gw.section_title(t("guide_title_poses")),
        poses,
        gw.note(t("guide_only_default")),
        gw.section_title(tr("CÓMO CREARLA EN LA APP")),
        _steps(LIFE_STEPS),
        gw.note(t("guide_create_intro")),
        gw.section_title(t("guide_title_folder")),
        gw.body(tr("¿Ya tienes los PNG? Ponlos así y usa «⬇ Importar → 📁 Desde mi PC → Carpeta de mascota…». Los nombres de las carpetas van en inglés y en minúsculas, tal cual.")),
        _folder_tree(LIFE_FOLDER),
        gw.note(tr("Los cuadros se ordenan por nombre (frame_0000, frame_0001…). Si la carpeta no tiene subcarpetas, todas sus imágenes forman «default». También puedes compartirla como pack .alpack: «⋯ → Exportar».")),
        gw.note(t("guide_png_note")),
    ])


def counter_page():
    kinds = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    for emoji, name, desc in COUNTER_KINDS:
        kinds.append(gw.item_row(gw.emoji_badge(emoji), tr(name), tr(desc)))
    return _page([
        gw.body(tr("Una Contador se queda en su sitio y reacciona a cada tecla y cada clic, con un cartel que cuenta los de hoy. Solo se guarda el total del día, nunca lo que escribes.")),
        gw.section_title(tr("TRES FORMAS DE ANIMARLA")),
        kinds,
        gw.section_title(tr("CÓMO CREARLA EN LA APP")),
        _steps(COUNTER_STEPS),
        gw.section_title(t("guide_title_folder")),
        gw.body(tr("Con los PNG listos (todos del mismo tamaño), ordénalos así y usa «⬇ Importar → 📁 Desde mi PC → Carpeta de mascota…». Sin «walk», la app la reconoce como Contador. Solo necesitas las capas de la animación que quieras.")),
        _folder_tree(COUNTER_FOLDER, "📁 mi_contador/"),
        gw.note(tr("Los nombres de las teclas son los de BongoCat: KeyA…KeyZ, Num0…Num9, Space, Enter, Backspace, Tab, ShiftLeft, ControlLeft, UpArrow… Las teclas sin dibujo usan el de la más parecida.")),
        gw.note(tr("¿Tienes modelos de BongoCat? Importa su carpeta (la que tiene resources/cover.png) con «Carpeta de mascota…» y se usan su dibujo y sus teclas.")),
        gw.note(tr("Ejemplo completo para estudiar: el «Gato tecleador» (python tools/pets/keycat.py --pack gato.alpack).")),
    ])


def show(parent, tab="life"):
    win = Gtk.Window(title=tr("Cómo crear tu mascota"), transient_for=parent, modal=True)
    gw.close_header(win)
    win.set_default_size(620, 700)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    stack = Gtk.Stack()
    stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
    stack.add_named(life_page(), "life")
    stack.add_named(counter_page(), "counter")
    seg = Gtk.Box(spacing=2, halign=Gtk.Align.CENTER)
    seg.add_css_class("seg")
    seg.add_css_class("type-seg")
    seg.set_margin_top(12)
    labels = {"life": "tab_vida", "counter": "tab_counter"}
    btns = {k: Gtk.ToggleButton() for k in labels}
    btns["counter"].set_group(btns["life"])

    def _sync(*_a):
        on = "counter" if btns["counter"].get_active() else "life"
        for k, b in btns.items():
            b.set_label(("✓ " if k == on else "") + t(labels[k]))
        stack.set_visible_child_name(on)
    for k, b in btns.items():
        b.connect("toggled", _sync)
        seg.append(b)
    box.append(seg)
    box.append(stack)
    foot = Gtk.Box(halign=Gtk.Align.END)
    for m in ("start", "end", "top", "bottom"):
        getattr(foot, f"set_margin_{m}")(12)
    ok = Gtk.Button(label=t("understood_btn"))
    ok.add_css_class("suggested-action")
    ok.connect("clicked", lambda _b: win.destroy())
    foot.append(ok)
    box.append(foot)
    win.set_child(box)
    btns["counter" if tab == "counter" else "life"].set_active(True)
    _sync()
    win.present()
    return win
