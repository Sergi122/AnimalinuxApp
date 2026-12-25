"""«Mis mascotas»: una tarjeta por mascota con lo único que se usa a diario —
encenderla y ajustarla— y, si aún no hay ninguna, por dónde empezar."""
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from ..core import gpu  # noqa: E402
from ..i18n import t, tr  # noqa: E402
from ..mainloop import on_main, when_free  # noqa: E402
from ..overlay import BACKEND  # noqa: E402
from . import kit, pet_bits  # noqa: E402
from .previews import Previews  # noqa: E402

ORDER = ("life", "counter", "gif")


class PetsPage(kit.Page):
    def __init__(self, app, shell):
        self._new = kit.button(tr("Nueva mascota"), lambda: shell.go("create"), icon="add",
                               css=("pill", "suggested-action"), tip="Ctrl+N")
        super().__init__(app, shell, tr("Mis mascotas"), tr("Enciende una y aparecerá en tu escritorio."),
                         actions=(self._new,), width=1240)
        self._previews = Previews(shell.win)
        self._kind, self._dirty = "all", True

        self._notes = Gtk.Box(orientation=kit.V, spacing=10)
        self.box.append(self._notes)

        self._bar = Gtk.Box(spacing=12)
        self._chips = Gtk.Box(spacing=2)
        self._chips.add_css_class("seg")
        self._bar.append(self._chips)
        self._bar.append(Gtk.Box(hexpand=True))
        self._search = Gtk.SearchEntry(placeholder_text=tr("Buscar"), width_chars=14)
        self._search.add_css_class("ctl-search")
        self._search.connect("search-changed", lambda _e: self._filter())
        self._search.connect("stop-search", lambda e: e.set_text(""))
        self._bar.append(self._search)
        self.box.append(self._bar)

        self._flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                                 min_children_per_line=1, max_children_per_line=6,
                                 column_spacing=16, row_spacing=16, valign=Gtk.Align.START)
        self._flow.set_filter_func(self._wanted)
        self.box.append(self._flow)
        self._none = kit.label(tr("Ninguna mascota se llama así."), "page-sub", center=True)
        self.box.append(self._none)
        self._hello = self._build_hello()
        self.box.append(self._hello)

    def _build_hello(self):
        """Sin mascotas todavía: tres caminos y ya."""
        v = Gtk.Box(orientation=kit.V, spacing=20, margin_top=20)
        v.append(kit.label(t("empty_title"), "empty-title", center=True))
        v.append(kit.label(tr("Elige cómo quieres empezar"), "page-sub", center=True))
        row = Gtk.Box(spacing=16, homogeneous=True)
        row.append(kit.choice(tr("Elegir una ya hecha"), tr("Mira las de la comunidad y añade la que más te guste."),
                              lambda: self.shell.go("discover"), "compass", tr("Lo más rápido")))
        row.append(kit.choice(tr("Crear la mía"), tr("Desde un GIF, un vídeo, una foto o dibujándola."),
                              lambda: self.shell.go("create"), "pencil"))
        row.append(kit.choice(tr("Ver cómo funciona"), tr("Un tutorial de un minuto, con dibujos."),
                              lambda: self.shell.go("learn", tutorial="first"), "book"))
        v.append(row)
        return v

    # ── página ──────────────────────────────────────────────────────────
    def opened(self, search=False):
        if self._dirty:
            self._fill()
        self._notices()
        if search and self._search.get_visible():
            when_free(self._search.grab_focus)

    def refresh(self):
        self._dirty = True
        if self.shell.place == "pets":
            self._fill()
            self._notices()

    def _pets(self):
        pets = self.app.library.animations.values()
        return sorted(pets, key=lambda a: (ORDER.index(pet_bits.kind(a)), a.get("name", "").lower()))

    def _fill(self):
        self._dirty = False
        self._previews.clear()
        while (c := self._flow.get_first_child()) is not None:
            self._flow.remove(c)
        pets = self._pets()
        for i, anim in enumerate(pets):
            child = Gtk.FlowBoxChild(focusable=False)
            child.anim = anim
            child.set_child(self._card(anim, i))
            self._flow.append(child)
        for w in (self._flow, self.head):
            w.set_visible(bool(pets))
        self._hello.set_visible(not pets)
        self._fill_chips(pets)
        self._filter()

    def _fill_chips(self, pets):
        while (c := self._chips.get_first_child()) is not None:
            self._chips.remove(c)
        kinds = [pet_bits.kind(a) for a in pets]
        have = [k for k in ORDER if k in kinds]
        if self._kind not in have:
            self._kind = "all"
        first = None
        for k in ["all"] + have:
            name = tr("Todas") if k == "all" else tr(pet_bits.KINDS[k])
            b = Gtk.ToggleButton(label=f"{name}  {len(kinds) if k == 'all' else kinds.count(k)}",
                                 group=first, active=k == self._kind)
            first = first or b
            b.connect("toggled", lambda b, k=k: b.get_active() and self._set_kind(k))
            self._chips.append(b)
        self._chips.set_visible(len(have) > 1)
        self._search.set_visible(len(pets) > 6)
        self._bar.set_visible(len(have) > 1 or len(pets) > 6)

    def _set_kind(self, k):
        self._kind = k
        self._filter()

    def _wanted(self, child):
        a = child.anim
        return (self._kind in ("all", pet_bits.kind(a))
                and self._search.get_text().strip().lower() in a.get("name", "").lower())

    def _filter(self):
        self._flow.invalidate_filter()
        pets = [c for c in kit.children(self._flow)]
        self._none.set_visible(bool(pets) and not any(self._wanted(c) for c in pets))

    # ── tarjeta ─────────────────────────────────────────────────────────
    def _card(self, anim, index):
        aid, kind = anim["id"], pet_bits.kind(anim)
        card = Gtk.Box(orientation=kit.V, spacing=0)
        card.add_css_class("mcard")
        card.add_css_class(f"d{min(index, 11)}")
        card.set_size_request(226, -1)
        stage = Gtk.Button(child=pet_bits.picture(self._previews, self.app.library, anim, 140))
        stage.add_css_class("mcard-stage")
        stage.set_size_request(-1, 164)
        stage.set_tooltip_text(tr("Ver y ajustar"))
        stage.connect("clicked", lambda _b: self.shell.go("pet", id=aid))
        card.append(stage)
        info = Gtk.Box(orientation=kit.V, spacing=3)
        info.add_css_class("mcard-info")
        name = kit.label(anim.get("name", ""), "mcard-name", wrap=False)
        name.set_ellipsize(3)
        info.append(name)
        info.append(kit.label(tr(pet_bits.KINDS[kind]), "mbadge", f"mbadge-{kind}", wrap=False))
        info.get_last_child().set_halign(Gtk.Align.START)
        acts = Gtk.Box(spacing=9, margin_top=8)
        sw = Gtk.Switch(active=bool(anim.get("on_desktop")), valign=Gtk.Align.CENTER)
        sw.set_tooltip_text(tr("Mostrarla en el escritorio"))
        sw.update_property([Gtk.AccessibleProperty.LABEL], [tr("Mostrar «{name}» en el escritorio", name=anim.get("name", ""))])
        state = kit.label("", "sw-label", wrap=False)
        acts.append(sw)
        acts.append(state)
        acts.append(Gtk.Box(hexpand=True))
        acts.append(kit.button(tr("Ajustar"), lambda: self.shell.go("pet", id=aid)))
        info.append(acts)
        card.append(info)

        def paint(on):
            (card.add_css_class if on else card.remove_css_class)("on-desktop")
            state.set_text(tr("Encendida") if on else tr("Apagada"))
        paint(sw.get_active())

        def flip(_s, on):
            paint(on)
            turn(self.app, self.shell, aid, on)
            self._notices()
            return False
        sw.connect("state-set", flip)
        return card

    # ── avisos que explican por qué no se ve o no responde algo ─────────
    def _notices(self):
        while (c := self._notes.get_first_child()) is not None:
            self._notes.remove(c)
        comp = self.app.companion
        on = [a for a in self.app.library.animations.values() if a.get("on_desktop")]
        if comp is not None and on and comp.dnd_manual:
            self._notes.append(kit.notice(
                tr("Tus mascotas están escondidas por «No molestar»."), tr("Mostrarlas"),
                lambda: (comp.set_dnd_manual(False), self._notices())))
        if comp is not None and comp.counter_needs() and comp.input_status()[0] == "no_permission":
            self._notes.append(kit.notice(
                tr("Tu mascota de teclado todavía no siente las teclas: le falta un permiso."),
                tr("Darle permiso"), lambda: ask_input(self.app, self.shell, self._notices)))
        if len(on) > 1 and BACKEND == "x11" and gpu.is_software_rendering() is True:
            self._notes.append(kit.notice(tr("Este equipo dibuja sin tarjeta gráfica: con varias "
                                             "mascotas a la vez puede ir lento.")))


def turn(app, shell, aid, on):
    """Enciende o apaga una mascota en el escritorio."""
    app.library.update(aid, on_desktop=on)
    app.set_mascot_visible(aid, on)
    if on and app.companion is not None and app.companion.dnd_manual:
        shell.toast(tr("Encendida, pero escondida: «No molestar» está puesto."))


def ask_input(app, shell, done):
    """Pide a la vez que explica el permiso para sentir el teclado (Wayland)."""
    import subprocess
    import threading
    from ..core import inputfeel

    dlg = Gtk.AlertDialog(modal=True)
    dlg.set_message(tr("Permiso para sentir el teclado"))
    dlg.set_detail(tr("Tu sistema no deja que ningún programa sienta las teclas sin permiso. "
                      "Te pedirá tu contraseña una sola vez.\n\n"
                      "Las teclas se muestran un instante y se olvidan: solo se guarda cuántas "
                      "fueron hoy, y nada sale de tu equipo."))
    dlg.set_buttons([tr("Ahora no"), tr("Dar permiso")])
    dlg.set_cancel_button(0)
    dlg.set_default_button(1)

    def work():
        try:
            ok = subprocess.run(inputfeel.grant_command(), capture_output=True, timeout=300).returncode == 0
        except Exception:  # noqa: BLE001
            ok = False
        on_main(finish, ok)

    def finish(ok):
        if ok:
            app.companion.feel.stop()
            app.companion.apply_input()
        shell.toast(tr("Listo: ya siente tus teclas.") if ok
                    else tr("No se dio el permiso. Puedes intentarlo otra vez cuando quieras."))
        done()
        return False

    def chosen(d, res):
        try:
            if d.choose_finish(res) == 1:
                threading.Thread(target=work, daemon=True).start()
        except GLib.Error:
            pass
    dlg.choose(shell.win, None, chosen)
