"""
Ventana principal: una barra con los lugares de la app a la izquierda y, al
lado, la página de cada uno (ver ui/kit.py). Las páginas se construyen la
primera vez que se abren.
"""
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from .. import __version__  # noqa: E402
from ..backends import current as backend  # noqa: E402
from ..core.selfusage import Usage  # noqa: E402
from ..editors.icons import icon_image  # noqa: E402
from ..i18n import N_, get_language, t, tr  # noqa: E402
from ..mainloop import on_main  # noqa: E402
from . import kit  # noqa: E402
from .importing import Importer  # noqa: E402

PLACES = (
    ("pets", "paw", N_("Mis mascotas")),
    ("discover", "compass", N_("Descubrir")),
    ("create", "plus_box", N_("Crear")),
    ("play", "gamepad", N_("Jugar")),
    ("company", "heart", N_("Compañía")),
    ("learn", "book", N_("Aprender")),
    ("settings", "settings", N_("Ajustes")),
)
NARROW = 860          # por debajo, la barra enseña solo los iconos


def _page_class(place):
    if place == "pets":
        from .pets_page import PetsPage as cls
    elif place == "pet":
        from .pet_sheet import PetSheet as cls
    elif place == "discover":
        from .discover_page import DiscoverPage as cls
    elif place == "create":
        from .create_page import CreatePage as cls
    elif place == "play":
        from .play_page import PlayPage as cls
    elif place == "company":
        from .company_page import CompanyPage as cls
    elif place == "learn":
        from .learn_page import LearnPage as cls
    else:
        from .settings_page import SettingsPage as cls
    return cls


class ControlWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=backend.APP_NAME)
        self.add_css_class("ctl")
        self.app, self.win = app, self
        self.importer = Importer(app, self)
        self.place, self.width = None, 1120
        self._pages, self._toast_id = {}, 0
        self.set_default_size(self.width, 760)
        # la barra de título va dentro de la ventana (algunos escritorios, como
        # Hyprland, no ponen ninguna y no habría cómo cerrarla)
        self.set_titlebar(Gtk.Box(visible=False))

        over = Gtk.Overlay()
        root = Gtk.Box()
        over.set_child(root)
        self.set_child(over)
        root.append(self._build_side())
        main = Gtk.Box(orientation=kit.V, hexpand=True)
        main.append(self._build_top())
        self._upd = self._strip()
        main.append(self._upd)
        self._work = self._strip(spinner=True)
        main.append(self._work)
        self._stack = Gtk.Stack(vexpand=True, transition_type=Gtk.StackTransitionType.CROSSFADE,
                                transition_duration=160)
        main.append(self._stack)
        root.append(main)

        self._toast = Gtk.Revealer(halign=Gtk.Align.CENTER, valign=Gtk.Align.END, can_target=False,
                                   transition_type=Gtk.RevealerTransitionType.SLIDE_UP)
        self._toast_lbl = kit.label("", "toast", center=True, chars=70)
        self._toast.set_child(self._toast_lbl)
        over.add_overlay(self._toast)
        self._drop = Gtk.Box(can_target=False, visible=False)
        self._drop.add_css_class("drop-hint")
        self._drop.append(Gtk.Label(label=tr("Suéltalo aquí para añadirlo"), hexpand=True, vexpand=True))
        over.add_overlay(self._drop)

        target = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        target.connect("enter", lambda *_: (self._drop.set_visible(True), Gdk.DragAction.COPY)[1])
        target.connect("leave", lambda *_: self._drop.set_visible(False))
        target.connect("drop", self._on_drop)
        self.add_controller(target)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)
        self.connect("realize", lambda *_: self.get_surface().connect("layout", self._on_layout))
        self.connect("close-request", self._on_close)

        self._usage = Usage()
        self._usage_tick()
        self._usage_id = GLib.timeout_add_seconds(3, self._usage_tick)
        self.refresh_update_banner()
        self.go("pets")

    # ── barra de lugares ────────────────────────────────────────────────
    def _build_side(self):
        side = Gtk.Box(orientation=kit.V, spacing=4)
        side.add_css_class("side")
        head = Gtk.Box(spacing=10)
        head.add_css_class("side-head")
        logo = Gtk.Image.new_from_file(str(Path(__file__).with_name("assets") / backend.LOGO))
        logo.set_pixel_size(34)
        logo.set_overflow(Gtk.Overflow.HIDDEN)
        logo.add_css_class("ctl-logo")
        head.append(logo)
        self._side_texts = [kit.label(backend.APP_NAME, "side-title", wrap=False)]
        head.append(self._side_texts[0])
        grip = Gtk.WindowHandle(child=head)
        side.append(grip)
        self._tabs, first = {}, None
        for place, icon, name in PLACES:
            b = Gtk.ToggleButton(group=first)
            first = first or b
            box = Gtk.Box(spacing=12)
            box.append(icon_image(icon, 21, "#dfe6f5"))
            lbl = kit.label(tr(name), wrap=False)
            box.append(lbl)
            self._side_texts.append(lbl)
            b.set_child(box)
            b.set_tooltip_text(tr(name))
            b.connect("clicked", lambda _b, p=place: self.go(p))
            self._tabs[place] = b
            side.append(b)
        side.append(Gtk.Box(vexpand=True))
        self._usage_lbl = kit.label("", "side-foot", wrap=False)
        self._usage_lbl.set_tooltip_text(tr("Lo que gasta AnimaLinux ahora mismo, con todas tus mascotas: "
                                            "procesador (100 % = un núcleo) y memoria."))
        version = kit.label(f"v{__version__}", "side-foot", wrap=False)
        self._side_texts += [self._usage_lbl, version]
        side.append(self._usage_lbl)
        side.append(version)
        self._side = side
        return side

    def _build_top(self):
        """Tira de arriba: volver, mover la ventana y sus botones."""
        bar = Gtk.Box()
        self._back = kit.button("", self.back, icon="back", css=("ghost", "pill"))
        self._back_lbl = self._back.get_child().get_last_child()
        bar.append(self._back)
        bar.append(Gtk.Box(hexpand=True))
        shown = (self.get_settings().get_property("gtk-decoration-layout") or "")
        names = [n for n in ("minimize", "maximize", "close") if n in shown or n == "close"]
        bar.append(Gtk.WindowControls(side=Gtk.PackType.END, decoration_layout=":" + ",".join(names)))
        grip = Gtk.WindowHandle(child=bar)
        grip.add_css_class("top-strip")
        return grip

    @staticmethod
    def _strip(spinner=False):
        """Aviso que se despliega encima de la página."""
        r = Gtk.Revealer()
        box = Gtk.Box(spacing=12)
        box.add_css_class("upd-banner")
        if spinner:
            r.spinner = Gtk.Spinner()
            box.append(r.spinner)
        r.text = kit.label("")
        r.text.set_hexpand(True)
        box.append(r.text)
        r.set_child(box)
        r.box = box
        return r

    def _on_layout(self, _surface, width, _height):
        if width != self.width:
            self.width = width
            on_main(self._fit)

    def _fit(self):
        narrow = self.width < NARROW
        for w in self._side_texts:
            w.set_visible(not narrow)
        (self._side.add_css_class if narrow else self._side.remove_css_class)("narrow")
        for page in self._pages.values():
            page.fit(self.width)
        return False

    # ── moverse ─────────────────────────────────────────────────────────
    def go(self, place, **data):
        """Abre un lugar («pets», «pet» con id=…, «create» con kind=…, «learn»
        con tutorial=…, «play» con sport=…)."""
        old = self._pages.get(self.place)
        page = self._pages.get(place)
        if page is None:
            page = self._pages[place] = _page_class(place)(self.app, self)
            page.fit(self.width)
            self._stack.add_named(page, place)
        tab = self._tabs["pets" if place == "pet" else place]
        if old is not None and old is not page:
            old.closed()
            focus = self.get_focus()
            if focus is not None and focus.is_ancestor(old):
                tab.grab_focus()
        self.place = place
        tab.set_active(True)
        self.set_back(None)
        page.opened(**data)
        self._stack.set_visible_child(page)

    def set_back(self, text, cb=None):
        """Enseña arriba «← texto» (la página decide a dónde vuelve), o nada."""
        self._back_cb = cb
        self._back.set_visible(bool(text))
        self._back_lbl.set_text(text or "")

    def back(self):
        if self._back_cb is not None:
            self._back_cb()
            return True
        return False

    def refresh(self):
        """La biblioteca cambió (también lo llaman los editores al guardar)."""
        self.refresh_others(None)

    def refresh_others(self, me):
        """Lo mismo, avisado por una página que ya enseña el cambio."""
        for page in list(self._pages.values()):
            if page is not me:
                page.refresh()

    # ── avisos ──────────────────────────────────────────────────────────
    def toast(self, text):
        self._toast_lbl.set_text(text)
        self._toast.set_reveal_child(True)
        if self._toast_id:
            GLib.source_remove(self._toast_id)

        def hide():
            self._toast_id = 0
            self._toast.set_reveal_child(False)
            return False
        self._toast_id = GLib.timeout_add(3200 + 35 * len(text), hide)

    def busy(self, text):
        """Trabajo en marcha (None: terminó)."""
        self._work.spinner.set_spinning(bool(text))
        self._work.set_reveal_child(bool(text))
        if text:
            self._work.text.set_text(text)
        return False

    def error(self, title, detail=""):
        dlg = Gtk.AlertDialog(modal=True)
        dlg.set_message(title)
        dlg.set_detail(detail)
        dlg.show(self)

    # ── actualización ───────────────────────────────────────────────────
    def refresh_update_banner(self):
        from ..core import updater
        v = updater.pending()
        self._upd.set_reveal_child(bool(v))
        if v and not hasattr(self._upd, "button"):
            self._upd.button = kit.button(t("upd_now"), self._run_update, css=("pill", "suggested-action"))
            self._upd.box.append(self._upd.button)
        if v:
            self._upd.text.set_text(t("upd_available", v=v))

    def _run_update(self):
        import threading
        from ..core import updater
        v = updater.pending()
        if not v:
            return
        self._upd.button.set_sensitive(False)

        def failed(msg):
            self._upd.text.set_text(f"{t('upd_failed')} {msg}")
            self._upd.button.set_sensitive(True)

        def work():
            try:
                updater.apply_update(v, lambda msg: on_main(self._upd.text.set_text, msg))
            except Exception as e:  # noqa: BLE001
                on_main(failed, str(e))
                return
            on_main(lambda: (self._upd.text.set_text(t("upd_done", v=v)), updater.restart()))
        threading.Thread(target=work, daemon=True).start()

    # ── eventos ─────────────────────────────────────────────────────────
    def _on_key(self, _c, keyval, _code, mods):
        name = (Gdk.keyval_name(keyval) or "").lower()
        if mods & Gdk.ModifierType.CONTROL_MASK:
            if name == "n":
                self.go("create")
            elif name == "f":
                self.go("pets", search=True)
            elif name in "1234567" and name:
                self.go(PLACES[int(name) - 1][0])
            else:
                return False
            return True
        return name == "escape" and self.back()

    def _on_drop(self, _t, value, _x, _y):
        self._drop.set_visible(False)
        return self.importer.drop(value.get_files())

    def _usage_tick(self):
        pct, mb = self._usage.sample()
        if mb is not None:
            cpu = "…" if pct is None else f"{pct:.1f}"
            if get_language() not in ("en", "ja", "zh"):
                cpu = cpu.replace(".", ",")
            self._usage_lbl.set_label(tr("⚡ {cpu} % CPU · {mb} MB", cpu=cpu, mb=int(round(mb))))
        return True

    def _on_close(self, *_):
        page = self._pages.get(self.place)
        if page is not None:
            page.closed()
        for sid in (self._usage_id, self._toast_id):
            if sid:
                GLib.source_remove(sid)
        self._usage_id = self._toast_id = 0
        return False

    def reopen(self, place="settings"):
        """Los textos se fijan al construir la ventana: al cambiar de idioma se
        hace otra igual (y el menú de la bandeja también)."""
        app = self.app
        self._on_close()                 # destroy() no emite «close-request»
        self.destroy()
        app.control = None
        backend.stop_tray()
        backend.start_tray(app)
        app.show_control(place)
        return False
