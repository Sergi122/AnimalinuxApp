"""
«Marcar el teclado» de una mascota Contador.

El autor dibujó un teclado dentro de su mascota (en «default»). Aquí marca
sus 4 esquinas con el mouse y la app calcula dónde queda cada tecla (ver
core/counter.key_cells): no hace falta marcar tecla por tecla. Mientras la
ventana está abierta, lo que tecleas se ilumina en el dibujo, para comprobar
que cae en su sitio. Se guarda en anim["rig"].
"""
import io

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from ..core import counter as _c  # noqa: E402
from ..i18n import N_, tr  # noqa: E402
from ..mainloop import when_free  # noqa: E402
from . import guide_widgets as gw  # noqa: E402

STEPS = tuple(N_(x) for x in (
    "1/4 · Haz clic en la esquina de ARRIBA a la IZQUIERDA del teclado (antes de la primera tecla).",
    "2/4 · Ahora la esquina de ARRIBA a la DERECHA.",
    "3/4 · Ahora la de ABAJO a la DERECHA.",
    "4/4 · Y la de ABAJO a la IZQUIERDA.",
))
DONE = N_("Listo. Teclea algo: cada tecla debe encenderse en su sitio. Arrastra una "
        "esquina para ajustar.")
HELP = N_("Si dibujaste el teclado de cara a la mascota (del revés), marca las esquinas "
        "como las vería ella: arriba-izquierda es donde está su primera tecla.")


class KeyboardDialog(Gtk.Window):
    def __init__(self, parent, app, anim):
        super().__init__(title=tr("Teclado de {x0}", x0=anim.get("name", "")))
        self.set_transient_for(parent)
        self.set_modal(True)
        gw.close_header(self)
        self.set_default_size(760, 640)
        self.app, self.anim = app, anim
        rig = dict(anim.get("rig") or {})
        self._quad = [list(p) for p in (_c.keyboard_quad(anim) or [])]
        self._layout = rig.get("layout", "60")
        self._lit = {}                       # código → id del temporizador
        self._drag = None
        self._img, self._iw, self._ih = self._load_image()
        self._has_mouse = "mouse" in anim.get("poses", ())

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for m in ("start", "end", "top", "bottom"):
            getattr(box, f"set_margin_{m}")(14)
        self.set_child(box)

        self._msg = Gtk.Label(xalign=0, wrap=True)
        self._msg.add_css_class("title-4")
        box.append(self._msg)
        hint = Gtk.Label(label=tr(HELP), xalign=0, wrap=True)
        hint.add_css_class("dim-label")
        box.append(hint)

        self._area = Gtk.DrawingArea(hexpand=True, vexpand=True)
        self._area.set_draw_func(self._draw)
        self._area.set_focusable(True)
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self._on_begin)
        drag.connect("drag-update", self._on_update)
        drag.connect("drag-end", lambda *_: setattr(self, "_drag", None))
        self._area.add_controller(drag)
        box.append(self._area)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)

        row = Gtk.Box(spacing=8)
        row.append(Gtk.Label(label=tr("Teclas:")))
        self._layouts = list(_c.LAYOUTS)
        dd = Gtk.DropDown.new_from_strings([tr(_c.LAYOUT_LABELS[k]) for k in self._layouts])
        dd.set_selected(self._layouts.index(self._layout) if self._layout in self._layouts else 0)
        dd.connect("notify::selected", self._on_layout)
        row.append(dd)
        if self._has_mouse:
            row.append(Gtk.Label(label=tr("Cuánto se mueve la mano del mouse:")))
            rng = rig.get("mouse_range") or (self._iw * 0.07, self._ih * 0.05)
            self._range = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 0.3, 0.01)
            self._range.set_value(min(0.3, rng[0] / max(1, self._iw)))
            self._range.set_hexpand(True)
            row.append(self._range)
        else:
            self._range = None
        box.append(row)

        btns = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        again = Gtk.Button(label=tr("Marcar de nuevo"))
        again.connect("clicked", self._on_again)
        btns.append(again)
        drop = Gtk.Button(label=tr("Quitar teclado"))
        drop.connect("clicked", self._on_remove)
        btns.append(drop)
        cancel = Gtk.Button(label=tr("Cancelar"))
        cancel.connect("clicked", lambda _b: self.destroy())
        btns.append(cancel)
        self._ok = Gtk.Button(label=tr("Guardar"))
        self._ok.add_css_class("suggested-action")
        self._ok.connect("clicked", self._on_save)
        btns.append(self._ok)
        box.append(btns)
        self._refresh()
        when_free(self._area.grab_focus)

    # ── la imagen: default + capas en reposo ─────────────────────────────
    def _load_image(self):
        from PIL import Image
        base = self.app.library.frames_dir(self.anim["id"])
        im = None
        for sub in ("", "default", "mousepad", "keyboard", "mouse", "paw"):
            folder = base / sub if sub else base
            files = sorted(folder.glob("frame_*.png"))
            if not files:
                continue
            fr = Image.open(str(files[0])).convert("RGBA")
            if im is None:
                im = fr
            elif fr.size == im.size:
                im.alpha_composite(fr)
        if im is None:
            im = Image.new("RGBA", (64, 64))
        buf = io.BytesIO()
        im.save(buf, "PNG")
        buf.seek(0)
        return cairo.ImageSurface.create_from_png(buf), im.width, im.height

    def _fit(self, w, h):
        k = min(w / self._iw, h / self._ih)
        return k, (w - self._iw * k) / 2, (h - self._ih * k) / 2

    def _to_img(self, x, y):
        w, h = self._area.get_width(), self._area.get_height()
        k, ox, oy = self._fit(w, h)
        return (x - ox) / k, (y - oy) / k

    # ── dibujo ───────────────────────────────────────────────────────────
    def _draw(self, _a, cr, w, h):
        k, ox, oy = self._fit(w, h)
        cr.set_source_rgb(0.16, 0.17, 0.22)
        cr.paint()
        cr.save()
        cr.translate(ox, oy)
        cr.scale(k, k)
        cr.set_source_surface(self._img, 0, 0)
        pat = cr.get_source()
        pat.set_filter(cairo.FILTER_NEAREST if max(self._iw, self._ih) <= 256 else cairo.FILTER_GOOD)
        cr.paint()
        cr.restore()

        def P(x, y):
            return ox + x * k, oy + y * k
        if len(self._quad) == 4:
            for code, (x0, y0, x1, y1) in _c.key_cells(self._quad, self._layout).items():
                a, b = P(x0, y0)
                c, d = P(x1, y1)
                if code in self._lit:
                    cr.set_source_rgba(1, 0.86, 0.25, 0.7)
                    cr.rectangle(a, b, c - a, d - b)
                    cr.fill()
                cr.set_source_rgba(0.35, 0.85, 1, 0.55)
                cr.set_line_width(1)
                cr.rectangle(a + 0.5, b + 0.5, c - a - 1, d - b - 1)
                cr.stroke()
        if self._quad:
            cr.set_source_rgba(1, 0.4, 0.6, 0.9)
            cr.set_line_width(2)
            pts = [P(*p) for p in self._quad]
            cr.move_to(*pts[0])
            for p in pts[1:]:
                cr.line_to(*p)
            if len(pts) == 4:
                cr.close_path()
            cr.stroke()
            for i, (x, y) in enumerate(pts):
                cr.arc(x, y, 7, 0, 6.3)
                cr.set_source_rgb(1, 0.4, 0.6)
                cr.fill()
                cr.set_source_rgb(1, 1, 1)
                cr.move_to(x - 3.5, y + 4)
                cr.set_font_size(11)
                cr.show_text(str(i + 1))

    def _refresh(self):
        n = len(self._quad)
        self._msg.set_label(tr(STEPS[n]) if n < 4 else tr(DONE))
        self._ok.set_sensitive(n == 4 or n == 0)
        self._area.queue_draw()

    # ── interacción ─────────────────────────────────────────────────────
    def _on_begin(self, g, x, y):
        self._area.grab_focus()
        ix, iy = self._to_img(x, y)
        k, _ox, _oy = self._fit(self._area.get_width(), self._area.get_height())
        near = [(abs(px - ix) + abs(py - iy), i) for i, (px, py) in enumerate(self._quad)]
        if near and min(near)[0] * k < 16:
            self._drag = (min(near)[1], ix, iy)
            return
        if len(self._quad) < 4:
            self._quad.append([ix, iy])
            self._refresh()

    def _on_update(self, g, dx, dy):
        if self._drag is None:
            return
        i, x0, y0 = self._drag
        k, _ox, _oy = self._fit(self._area.get_width(), self._area.get_height())
        self._quad[i] = [x0 + dx / k, y0 + dy / k]
        self._area.queue_draw()

    def _on_key(self, _c2, _keyval, keycode, _state):
        if len(self._quad) != 4:
            return False
        code = keycode - 8
        cells = _c.key_cells(self._quad, self._layout)
        box = _c.key_cell(cells, code, self._layout)
        if box is None:
            return True
        code = next(c for c, b in cells.items() if b == box)
        if code in self._lit:
            GLib.source_remove(self._lit[code])
        self._lit[code] = GLib.timeout_add(300, self._unlit, code)
        self._area.queue_draw()
        return True                       # no dejes que Esc/Enter cierren la ventana

    def _unlit(self, code):
        self._lit.pop(code, None)
        self._area.queue_draw()
        return False

    def _on_layout(self, dd, _p):
        self._layout = self._layouts[dd.get_selected()]
        self._area.queue_draw()

    def _on_again(self, _b):
        self._quad = []
        self._refresh()

    def _on_remove(self, _b):
        self._quad = []
        self._save()

    def _on_save(self, _b):
        self._save()

    def _save(self):
        rig = dict(self.anim.get("rig") or {})
        if len(self._quad) == 4:
            rig["keyboard"] = [[round(x, 1), round(y, 1)] for x, y in self._quad]
            rig["layout"] = self._layout
        else:
            rig.pop("keyboard", None)
        if self._range is not None:
            f = self._range.get_value()
            rig["mouse_range"] = [round(self._iw * f, 1), round(self._ih * f * 0.7, 1)]
        aid = self.anim["id"]
        self.app.library.update(aid, rig=rig)
        self.anim["rig"] = rig
        self.app.reload_mascot(aid)
        comp = getattr(self.app, "companion", None)
        if comp is not None:
            comp.apply_input()
        self.destroy()
