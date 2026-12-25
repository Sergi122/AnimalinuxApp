"""
Lo que algunas funciones necesitan descargar (recorte de fondo, vídeos,
sonido): qué está listo y, con un clic, instalar lo que falta (ver
core/components.py). Está en «Ajustes» y, en una ventana, donde hace falta.
"""
import threading

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ..core import components as comp  # noqa: E402
from ..i18n import tr  # noqa: E402
from ..mainloop import on_main, when_free  # noqa: E402
from . import guide_widgets as gw  # noqa: E402
from . import kit  # noqa: E402


class ComponentsBox(Gtk.Box):
    """La lista, con su botón y su barra de progreso cada una."""

    def __init__(self):
        super().__init__(orientation=kit.V, spacing=12)
        self._rows, self._busy = {}, False
        card = Gtk.Box(orientation=kit.V)
        card.add_css_class("kit-group")
        for cid in comp.ORDER:
            card.append(self._row(cid))
        self.append(card)
        self._err = kit.label("", "dim-label")
        self._err.set_selectable(True)
        self.append(self._err)
        self.refresh()

    def _row(self, cid):
        title, desc, mb = comp.describe(cid)
        state = kit.label("", "dim-label", wrap=False)
        btn = kit.button(tr("Instalar ({mb} MB)", mb=mb), lambda: self.install([cid]), css=("pill", "suggested-action"))
        end = Gtk.Box(spacing=10)
        end.append(state)
        end.append(btn)
        v = Gtk.Box(orientation=kit.V)
        v.add_css_class("kit-row")
        r = kit.row(title, desc, end)
        r.remove_css_class("kit-row")
        v.append(r)
        bar = Gtk.ProgressBar(show_text=True, visible=False, margin_top=8)
        v.append(bar)
        self._rows[cid] = (state, btn, bar)
        return v

    def refresh(self):
        for cid, (state, btn, _bar) in self._rows.items():
            s = comp.status(cid)
            state.set_text({"ok": tr("✅ Listo"), "missing": "",
                            "unsupported": tr("No disponible en este sistema")}[s])
            btn.set_visible(s == "missing")
            btn.set_sensitive(not self._busy)

    def install(self, cids):
        if self._busy or not cids:
            return
        self._busy = True
        self._err.set_text("")
        self.refresh()

        def progress(bar, text, frac):
            bar.set_visible(True)
            bar.set_text(f"{text}  {int(frac * 100)} %" if frac is not None else text)
            bar.pulse() if frac is None else bar.set_fraction(max(0.0, min(1.0, frac)))
            return False

        def work():
            errs = []
            for cid in cids:
                bar = self._rows[cid][2]
                on_main(progress, bar, tr("Empezando…"), None)
                try:
                    comp.install(cid, lambda text, frac, bar=bar: on_main(progress, bar, text, frac))
                except Exception as e:  # noqa: BLE001
                    errs.append(f"{comp.describe(cid)[0]}: {e}")
                on_main(bar.set_visible, False)
            on_main(done, errs)

        def done(errs):
            self._busy = False
            self._err.set_text("\n".join(errs))
            self.refresh()
            return False
        threading.Thread(target=work, daemon=True).start()


class ComponentsWindow(Gtk.Window):
    """La misma lista en una ventana: la abre quien necesita una de ellas."""

    def __init__(self, app, parent=None, focus=None):
        super().__init__(title=tr("Falta descargar algo"), transient_for=parent, modal=True)
        self.app = app
        gw.close_header(self)
        self.set_default_size(620, 420)
        box = Gtk.Box(orientation=kit.V, spacing=14)
        for m in ("start", "end", "top", "bottom"):
            getattr(box, f"set_margin_{m}")(22)
        box.append(kit.label(tr("Esto se descarga e instala solo, una vez. Pulsa «Instalar» en lo que necesites.")))
        self.list = ComponentsBox()
        box.append(self.list)
        sc = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER, child=box)
        self.set_child(sc)
        if focus in comp.ORDER and comp.status(focus) == "missing":
            when_free(self.list.install, [focus])
