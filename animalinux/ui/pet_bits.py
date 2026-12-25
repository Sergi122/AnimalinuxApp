"""
Lo que comparten las páginas que enseñan mascotas: su tipo, su dibujo en
movimiento y los nombres de sus movimientos en palabras de todos los días.
"""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from ..core import counter as _counter  # noqa: E402
from ..i18n import N_, tr  # noqa: E402
from . import kit  # noqa: E402

KINDS = {
    "life": N_("Con vida"),
    "counter": N_("De teclado"),
    "gif": N_("GIF"),
}
# movimiento → (emoji, nombre, cuándo lo hace)
POSES = {
    "default": ("🧍", N_("Quieta"), N_("Cuando no hace nada.")),
    "idle": ("😌", N_("Respirar"), N_("Mientras está quieta.")),
    "walk": ("🚶", N_("Caminar"), N_("Cuando pasea por tu pantalla.")),
    "jump": ("⤴️", N_("Saltar"), N_("Cuando sube a una ventana o se pone contenta.")),
    "greet": ("👋", N_("Saludar"), N_("Cuando le pasas el cursor por encima o se cruza con otra.")),
    "kiss": ("😘", N_("Lanzar un beso"), N_("A veces, en lugar de saludarte.")),
    "angry": ("😠", N_("Enojarse"), N_("Cuando le haces clic varias veces.")),
    "grab": ("🤏", N_("Atrapar el cursor"), N_("Cuando le haces cuatro clics seguidos.")),
    "fall": ("💫", N_("Caerse"), N_("Cuando la sueltas en el aire.")),
    "sleep": ("😴", N_("Dormir"), N_("Cuando lleva un rato quieta, y de noche.")),
    "dance": ("🎵", N_("Bailar"), N_("Cuando suena música.")),
    "tired": ("🥵", N_("Cansarse"), N_("Cuando el procesador va al máximo.")),
    "worried": ("😟", N_("Preocuparse"), N_("Cuando queda poca batería.")),
    "surprised": ("❗", N_("Sorprenderse"), N_("Cuando te llega una notificación.")),
    "stretch": ("🙆", N_("Estirarse"), N_("En los descansos del Pomodoro.")),
}


def kind(anim):
    """«life», «counter» o «gif»."""
    m = anim.get("mode")
    return m if m in ("life", "counter") else "gif"


def pose_name(pose):
    return tr(POSES[pose][1]) if pose in POSES else pose.replace("_", " ").capitalize()


def _with_layers(folder, layers, box):
    """Cuadros de «default» con las capas en reposo encima (máx. 12)."""
    from PIL import Image
    try:
        tops = []
        for name in layers:
            f = sorted((folder / name).glob("frame_*.png"))
            if f:
                tops.append(Image.open(f[0]).convert("RGBA"))
        out = []
        for p in sorted(folder.glob("frame_*.png"))[:12]:
            im = Image.open(p).convert("RGBA")
            for t in tops:
                if t.size == im.size:
                    im.alpha_composite(t)
            im.thumbnail((box, box), Image.LANCZOS)
            out.append(Gdk.MemoryTexture.new(im.width, im.height, Gdk.MemoryFormat.R8G8B8A8,
                                             GLib.Bytes.new(im.tobytes()), im.width * 4))
        return out
    except Exception:  # noqa: BLE001
        return []


def show(pic, previews, library, anim, size, pose="default"):
    """Pone a moverse en `pic` la mascota (o uno de sus movimientos)."""
    folder = library.frames_dir(anim["id"])
    layers = _counter.rest_layers(anim) if pose == "default" and kind(anim) == "counter" else []
    textures = _with_layers(folder, layers, size * max(1, pic.get_scale_factor())) if layers else []
    files = [] if textures else sorted((folder if pose == "default" else folder / pose).glob("frame_*.png"))
    previews.add(pic, size, anim.get("fps", 12), files=files, textures=textures or None)


def picture(previews, library, anim, size):
    pic = Gtk.Picture(content_fit=Gtk.ContentFit.SCALE_DOWN)
    show(pic, previews, library, anim, size)
    return kit.sized(pic, size, size, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
