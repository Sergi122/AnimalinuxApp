"""Dibujos por tecla desde los editores: si la «pose» es «keys/KeyQ» (o
«keylit/Space»), el cuadro se guarda como el dibujo de esa tecla de una
mascota Contador (ver core/counter.key_target) en vez de como una pose."""
from ..core import counter as _c
from ..i18n import tr


def save_if_key(editor, pose, image):
    """Devuelve True si pose era un dibujo de tecla (y lo guardó o avisó)."""
    kt = _c.key_target(pose)
    if kt is None:
        if isinstance(pose, str) and pose.strip().lower().split("/")[0] in (_c.KEYS_DIR, _c.KEYLIT_DIR):
            editor._flash(tr("Esa tecla no existe. Ejemplos: keys/KeyQ, keys/Space, keys/Num1."))
            return True
        return False
    if editor.anim_id is None:
        editor._flash(tr("Guarda primero la pose «default»; después dibuja cada tecla."))
        return True
    sub, name = kt
    d = editor.app.library.frames_dir(editor.anim_id) / sub
    d.mkdir(parents=True, exist_ok=True)
    image.save(d / f"{name}.png")
    editor.app.reload_mascot(editor.anim_id)
    editor._flash(tr("Dibujo de la tecla «{x0}» guardado.", x0=name))
    return True


COUNTER_MENU = ("default", "keyboard", "paw", "paw_left", "mouse", "mousepad",
                "tablet", "pen", "paw_tablet", "key", "click",
                "gamepad", "stick", "pad_left", "pad_right", "keys/KeyQ")


def pose_menu(editor):
    """Botón ▾ junto a «Pose»: lista las poses/capas que entiende la app
    (las del Contador: teclado, mouse, tableta, una por tecla… o las de
    Vida), con su consejo al elegirla."""
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk
    from .. import tips

    btn = Gtk.MenuButton()
    btn.set_icon_name("pan-down-symbolic")
    btn.set_tooltip_text(tr("Poses y capas que entiende la app"))
    pop = Gtk.Popover()
    btn.set_popover(pop)

    def fill(*_a):
        anim = editor.app.library.animations.get(editor.anim_id, {}) if editor.anim_id else {}
        counter = (anim.get("mode") or ("counter" if editor._guided == "counter" else None)) == "counter"
        names = COUNTER_MENU if counter else tuple(tips.GUIDED_ORDER) + tuple(
            p for p in ("kiss", "sleep", "dance", "tired", "worried", "surprised", "stretch", "fall")
            if p not in tips.GUIDED_ORDER)
        done = set(anim.get("poses", ()))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        for m in ("start", "end", "top", "bottom"):
            getattr(box, f"set_margin_{m}")(6)
        for n in names:
            info = tips.tip_for(n)
            mark = "✓ " if n in done else ""
            b = Gtk.Button(label=f"{mark}{n} — {info['titulo']}")
            b.add_css_class("flat")
            b.get_child().set_xalign(0)

            def pick(_b, n=n):
                pop.popdown()
                editor.pose_entry.set_text(n)
                if hasattr(editor, "_show_tip"):
                    editor._show_tip(n)
            b.connect("clicked", pick)
            box.append(b)
        pop.set_child(box)
    pop.connect("show", fill)
    return btn
