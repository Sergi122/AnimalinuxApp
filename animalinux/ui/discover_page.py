"""
«Descubrir»: las mascotas que comparte la comunidad (animalinux-community.web.app).
«Añadir» la descarga y la deja en «Mis mascotas»; de ahí, encenderla es un clic.
"""
import io
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from .. import community, paths  # noqa: E402
from ..backends import current as backend  # noqa: E402
from ..core import counter as _counter  # noqa: E402
from ..i18n import N_, tr  # noqa: E402
from ..mainloop import on_main  # noqa: E402
from . import kit, pet_bits  # noqa: E402
from .pets_page import turn  # noqa: E402

ORDERS = (("downloads", N_("Las más descargadas")), ("votes", N_("Las más votadas")), ("new", N_("Las más nuevas")))
THUMB = 140


def _texture(data):
    """PNG/GIF (bytes) → textura del primer cuadro, a tamaño de miniatura."""
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    im.seek(0)
    im = im.convert("RGBA")
    im.thumbnail((THUMB, THUMB), Image.LANCZOS)
    return Gdk.MemoryTexture.new(im.width, im.height, Gdk.MemoryFormat.R8G8B8A8,
                                 GLib.Bytes.new(im.tobytes()), im.width * 4)


def _pack_kind(p):
    return "gif" if p.get("kind") != "alpack" else _counter.detect_mode(p.get("poses") or [])


class DiscoverPage(kit.Page):
    def __init__(self, app, shell):
        web = kit.button(tr("Ver la web"), lambda: backend.open_url(community.GALLERY), icon="globe",
                         tip=tr("Ahí puedes votar y subir las tuyas"))
        super().__init__(app, shell, tr("Descubrir"), tr("Mascotas gratis hechas por la comunidad. Añade la que te guste."),
                         actions=(web,), width=1240)
        self._packs, self._gen = [], 0
        bar = Gtk.Box(spacing=12)
        self._search = Gtk.SearchEntry(placeholder_text=tr("Buscar por nombre o autor"), hexpand=True)
        self._search.add_css_class("ctl-search")
        self._search.connect("search-changed", lambda _e: self._render())
        bar.append(self._search)
        self._order = Gtk.DropDown.new_from_strings([tr(n) for _k, n in ORDERS])
        self._order.connect("notify::selected", lambda *_a: self.reload())
        bar.append(self._order)
        self.box.append(bar)
        self._say = Gtk.Box(orientation=kit.V)
        self.box.append(self._say)
        self._flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                                 min_children_per_line=2, max_children_per_line=6,
                                 column_spacing=16, row_spacing=16, valign=Gtk.Align.START)
        self.box.append(self._flow)

    def opened(self):
        if not self._packs:
            self.reload()
        else:
            self.refresh()

    def refresh(self):
        if self._packs and self.shell.place == "discover":
            self._render()

    def _tell(self, widget=None):
        while (c := self._say.get_first_child()) is not None:
            self._say.remove(c)
        self._say.set_visible(widget is not None)
        if widget is not None:
            self._say.append(widget)

    # ── datos ───────────────────────────────────────────────────────────
    def reload(self):
        self._gen += 1
        gen, order = self._gen, ORDERS[self._order.get_selected()][0]
        self._tell(kit.label(tr("Buscando mascotas…"), "page-sub", center=True))

        def work():
            try:
                packs, err = community.list_packs(order), ""
            except Exception as e:  # noqa: BLE001
                packs, err = [], str(e)[:200]
            on_main(done, packs, err)

        def done(packs, err):
            if gen != self._gen:
                return False
            if err:
                self._tell(kit.notice(tr("No pude conectar con la comunidad. ¿Tienes internet?") + f"\n{err}",
                                      tr("Probar otra vez"), self.reload))
                return False
            self._packs = packs
            self._render()
            return False
        threading.Thread(target=work, daemon=True).start()

    def _render(self):
        while (c := self._flow.get_first_child()) is not None:
            self._flow.remove(c)
        q = self._search.get_text().strip().lower()
        mine = {a.get("community_id"): a for a in self.app.library.animations.values() if a.get("community_id")}
        shown = [p for p in self._packs
                 if q in (p.get("name") or "").lower() or q in (p.get("author") or "").lower()]
        for p in shown:
            child = Gtk.FlowBoxChild(focusable=False)
            child.set_child(self._card(p, mine.get(p["id"])))
            self._flow.append(child)
        self._tell(None if shown else kit.label(tr("Ninguna mascota se llama así."), "page-sub", center=True))

    # ── tarjeta ─────────────────────────────────────────────────────────
    def _card(self, p, mine):
        card = Gtk.Box(orientation=kit.V)
        card.add_css_class("mcard")
        card.set_size_request(206, -1)
        pic = Gtk.Picture(content_fit=Gtk.ContentFit.SCALE_DOWN)
        stage = Gtk.Box()
        stage.add_css_class("mcard-stage")
        stage.append(kit.sized(pic, THUMB, THUMB, halign=Gtk.Align.CENTER, hexpand=True))
        card.append(stage)
        self._thumb(p, pic)
        info = Gtk.Box(orientation=kit.V, spacing=3)
        info.add_css_class("mcard-info")
        name = kit.label(p.get("name") or "?", "mcard-name", wrap=False)
        name.set_ellipsize(3)
        info.append(name)
        by = tr("de {autor}", autor=p["author"][:24]) if p.get("author") else ""
        sub = kit.label("  ·  ".join(x for x in (by, f"⬇ {p.get('downloads') or 0}") if x), "dim-label", wrap=False)
        sub.set_ellipsize(3)
        info.append(sub)
        kind = _pack_kind(p)
        chip = kit.label(tr(pet_bits.KINDS[kind]), "mbadge", f"mbadge-{kind}", wrap=False)
        chip.set_halign(Gtk.Align.START)
        info.append(chip)
        act = Gtk.Box(margin_top=8)
        info.append(act)
        card.append(info)
        if p.get("description"):
            card.set_tooltip_text(p["description"][:300])
        self._button(act, p, mine)
        return card

    def _button(self, box, p, mine):
        while (c := box.get_first_child()) is not None:
            box.remove(c)
        if mine is None:
            b = kit.button(tr("Añadir"), lambda: self._add(p, box), icon="add", css=("pill", "suggested-action"))
        elif not mine.get("on_desktop"):
            def on():
                turn(self.app, self.shell, mine["id"], True)
                self.shell.refresh()
                self.shell.toast(tr("«{name}» ya está en tu escritorio.", name=mine["name"]))
            b = kit.button(tr("Encender"), on)
        else:
            b = kit.button(tr("Ajustar"), lambda: self.shell.go("pet", id=mine["id"]))
        b.set_hexpand(True)
        box.append(b)

    def _thumb(self, p, pic):
        def work():
            try:
                data = community.preview_bytes(p)
                tex = _texture(data) if data else None
            except Exception:  # noqa: BLE001
                tex = None
            if tex is not None:
                on_main(pic.set_paintable, tex)
        threading.Thread(target=work, daemon=True).start()

    # ── añadir ──────────────────────────────────────────────────────────
    def _add(self, p, box):
        box.get_first_child().set_sensitive(False)
        box.get_first_child().set_child(Gtk.Label(label=tr("Descargando…")))

        def work():
            path = aid = None
            try:
                path = community.download_pack(p, paths.RUNTIME_DIR)
                aid, err = self._install(p, path), ""
            except Exception as e:  # noqa: BLE001
                err = str(e)[:200]
            finally:
                if path is not None:
                    path.unlink(missing_ok=True)
            on_main(done, aid, err)

        def done(aid, err):
            self._button(box, p, self.app.library.animations.get(aid))
            if err:
                self.shell.error(tr("No se pudo añadir «{name}»", name=p.get("name")), err)
            else:
                self.shell.refresh_others(self)
                self.shell.toast(tr("«{name}» ya es tuya. Enciéndela para verla en tu escritorio.", name=p.get("name")))
            return False
        threading.Thread(target=work, daemon=True).start()

    def _install(self, p, path):
        lib = self.app.library
        if p["kind"] == "alpack":
            aid = self.app.import_pack(str(path))
            a = lib.animations.get(aid, {})
            lib.update(aid, mode=_counter.detect_mode(a.get("poses", []), a.get("mode")))
        else:
            from ..core import image_processor as importer
            aid = lib.new_id()
            n, w, h, fps = importer.import_animation(str(path), lib.frames_dir(aid), bg_method="none")
            lib.add(aid, (p.get("name") or tr("Mascota"))[:60], n, w, h)
            lib.update(aid, fps=fps, source_animated=(n > 1))
        lib.update(aid, community_id=p["id"])
        return aid
