"""«Ajustes»: aspecto, idioma, arranque, actualizaciones, descargas que
necesitan algunas funciones y dónde pedir ayuda. Todo se aplica al momento."""
import threading
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402

from .. import __version__, i18n, settings  # noqa: E402
from ..backends import current as backend  # noqa: E402
from ..community import DISCORD, GALLERY  # noqa: E402
from ..core import autostart, updater  # noqa: E402
from ..i18n import t, tr  # noqa: E402
from ..mainloop import on_main, when_free  # noqa: E402
from . import kit, theme  # noqa: E402
from .components_dialog import ComponentsBox  # noqa: E402

NEWS = "https://animalinux.web.app/#cambios"


class SettingsPage(kit.Page):
    def __init__(self, app, shell):
        super().__init__(app, shell, tr("Ajustes"), width=820)
        self.box.append(kit.group(tr("Aspecto e idioma"), self._colors(), self._language()))
        self.box.append(self._start())
        self.box.append(self._updates())
        self._extra = ComponentsBox()
        v = Gtk.Box(orientation=kit.V, spacing=8)
        v.append(kit.label(tr("Descargas opcionales"), "section-head"))
        v.append(kit.label(tr("Solo hacen falta para algunas cosas. Se instalan con un clic."), "dim-label"))
        v.append(self._extra)
        self.box.append(v)

        def link(url):
            return kit.button(tr("Abrir"), lambda: backend.open_url(url))
        self.box.append(kit.group(
            tr("Ayuda y comunidad"),
            kit.row(tr("Tutoriales"), tr("Paso a paso y con dibujos."),
                    kit.button(tr("Ver"), lambda: shell.go("learn")), start="book"),
            kit.row("Discord", tr("Pregunta, enseña tus mascotas o cuenta un fallo."), link(DISCORD), start="chat"),
            kit.row(tr("Web de la comunidad"), tr("Vota y sube mascotas."), link(GALLERY), start="globe"),
            kit.row(tr("Novedades"), tr("Qué cambió en cada versión."), link(NEWS), start="film")))

    def opened(self):
        self._extra.refresh()

    # ── aspecto ─────────────────────────────────────────────────────────
    def _colors(self):
        row, dots = Gtk.Box(spacing=6), {}

        def pick(tid):
            theme.set_theme(tid)
            mark()

        def mark():
            for tid, b in dots.items():
                (b.add_css_class if tid == theme.current_theme() else b.remove_css_class)("swatch-on")
        for tid, (name, color) in theme.PRESETS.items():
            rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            da = Gtk.DrawingArea(content_width=22, content_height=22)
            da.set_draw_func(lambda _a, cr, w, h, rgb=rgb: (cr.set_source_rgb(*rgb), cr.arc(w / 2, h / 2, 10, 0, 6.2832), cr.fill()))
            b = Gtk.Button(child=da, tooltip_text=name)
            b.add_css_class("swatch")
            b.connect("clicked", lambda _b, tid=tid: pick(tid))
            dots[tid] = b
            row.append(b)
        own = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog()) if hasattr(Gtk, "ColorDialogButton") else Gtk.ColorButton()
        own.set_tooltip_text(tr("Otro color"))
        now = Gdk.RGBA()
        now.parse(theme.resolve(theme.current_theme()))
        own.set_rgba(now)

        def custom(*_a):
            c = own.get_rgba()
            pick("#%02x%02x%02x" % tuple(round(x * 255) for x in (c.red, c.green, c.blue)))
        own.connect("notify::rgba", custom)
        row.append(own)
        mark()
        return kit.row(tr("Color"), tr("Los demás tonos se calculan solos."), row)

    def _language(self):
        codes = list(i18n.LANGUAGES)
        dd = Gtk.DropDown.new_from_strings([i18n.LANGUAGES[c] for c in codes])
        dd.set_selected(codes.index(i18n.get_language()))

        def changed(d, _p):
            code = codes[d.get_selected()]
            if code != i18n.get_language():
                i18n.set_language(code)
                when_free(self.shell.reopen)       # con la lista ya cerrada
        dd.connect("notify::selected", changed)
        return kit.row(tr("Idioma"), None, dd)

    # ── arranque ────────────────────────────────────────────────────────
    def _start(self):
        def auto(on):
            try:
                autostart.set_enabled(on)
            except OSError as e:
                self.shell.error(tr("No se pudo cambiar"), str(e))
        rows = [kit.switch_row(tr("Abrir al encender el equipo"), tr("Tus mascotas aparecen solas al iniciar sesión."),
                               autostart.is_enabled(), auto)]
        if backend.NAME == "linux":
            from ..backends.linux import gnome_shell
            if gnome_shell.is_gnome():
                rows.append(kit.switch_row(
                    tr("Dibujarlas dentro de GNOME"),
                    tr("Gastan menos y no se esconden bajo la barra. La primera vez hay que cerrar sesión y volver a entrar."),
                    settings.get("gnome_shell_pets", True), self.app.set_gnome_mode))
        rows.append(kit.row(tr("Al cerrar esta ventana las mascotas se quedan"),
                            tr("Para apagarlo todo usa este botón o el icono de la bandeja."),
                            kit.button(tr("Salir del todo"), self.app.quit_all)))
        return kit.group(tr("Arranque"), *rows)

    # ── actualizaciones ─────────────────────────────────────────────────
    def _updates(self):
        check = kit.button(tr("Buscar ahora"), lambda: look())
        row = kit.row(tr("Tienes la versión {v}", v=__version__), " ", check)
        say = row.get_first_child().get_last_child()
        say.set_visible(False)

        def look():
            check.set_sensitive(False)
            say.set_visible(True)
            say.set_text(t("upd_checking"))

            def work():
                latest = updater.check_latest()
                new = latest if latest and updater.is_newer(latest) else None
                if latest:
                    settings.set_val("last_update_check", time.time())
                    settings.set_val("update_available", new or "")

                def done():
                    check.set_sensitive(True)
                    say.set_text(t("upd_available", v=new) if new else t("upd_uptodate") if latest else t("upd_nonet"))
                    self.shell.refresh_update_banner()
                    return False
                on_main(done)
            threading.Thread(target=work, daemon=True).start()
        return kit.group(
            tr("Actualizaciones"), row,
            kit.switch_row(tr("Avisarme cuando haya una nueva"), None, updater.enabled(),
                           lambda on: settings.set_val("auto_update_check", on)))
