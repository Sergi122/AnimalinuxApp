"""
«Marcar la tableta» de una mascota Contador (animación «Tableta de dibujo»).

El autor dibujó una tableta (capa «tablet») y una mano con la pluma (capa
«pen»). Aquí marca, con el mouse y paso a paso:
  1-4. las 4 esquinas de la zona donde se dibuja,
  5.   la punta de la pluma (en la capa «pen»),
  6-7. los botones del clic izquierdo y derecho (opcional, arrastrando),
  8.   los botones que pulsa la otra mano al teclear (opcional, varios).
Se guarda en anim["rig"]: tablet, pen_tip, buttons y key_buttons.
"""
import io

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ..i18n import N_, tr  # noqa: E402
from . import guide_widgets as gw  # noqa: E402

CORNERS = tuple(N_(x) for x in (
    "1/8 · Haz clic en la esquina de ARRIBA a la IZQUIERDA de la zona donde se dibuja.",
    "2/8 · Ahora la esquina de ARRIBA a la DERECHA.",
    "3/8 · Ahora la de ABAJO a la DERECHA.",
    "4/8 · Y la de ABAJO a la IZQUIERDA.",
))
TIP = N_("5/8 · Haz clic en la PUNTA de la pluma (donde toca la tableta).")
BTN1 = N_("6/8 · Arrastra un rectángulo sobre el botón del CLIC IZQUIERDO (o «Omitir este paso»).")
BTN3 = N_("7/8 · Arrastra un rectángulo sobre el botón del CLIC DERECHO (o «Omitir este paso»).")
KEYB = N_("8/8 · Arrastra rectángulos sobre los botones que pulsa la otra mano al "
          "teclear (hasta 8), o «Guardar».")
HELP = N_("Lo que mueves con el mouse se dibujará dentro de esa zona, con la punta de "
          "la pluma encima. La capa «pen» es la mano con la pluma en el centro de la zona.")


class TabletDialog(Gtk.Window):
    def __init__(self, parent, app, anim):
        super().__init__(title=tr("Tableta de {x0}", x0=anim.get("name", "")))
        self.set_transient_for(parent)
        self.set_modal(True)
        gw.close_header(self)
        self.set_default_size(760, 640)
        self.app, self.anim = app, anim
        rig = dict(anim.get("rig") or {})
        self._quad = [list(p) for p in (rig.get("tablet") or [])][:4]
        tip = rig.get("pen_tip")
        self._tip = list(tip) if isinstance(tip, (list, tuple)) and len(tip) == 2 else None
        btns = rig.get("buttons") or {}
        self._b1 = list(btns["1"]) if "1" in btns else None
        self._b3 = list(btns["3"]) if "3" in btns else None
        self._kb = [list(b) for b in (rig.get("key_buttons") or [])][:8]
        self._skipped = set()
        self._rect = None                    # rectángulo que se arrastra ahora
        self._img, self._iw, self._ih = self._load_image()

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
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self._on_begin)
        drag.connect("drag-update", self._on_update)
        drag.connect("drag-end", self._on_end)
        self._area.add_controller(drag)
        box.append(self._area)

        row = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        self._skip = Gtk.Button(label=tr("Omitir este paso"))
        self._skip.connect("clicked", self._on_skip)
        row.append(self._skip)
        again = Gtk.Button(label=tr("Marcar de nuevo"))
        again.connect("clicked", self._on_again)
        row.append(again)
        cancel = Gtk.Button(label=tr("Cancelar"))
        cancel.connect("clicked", lambda _b: self.destroy())
        row.append(cancel)
        self._ok = Gtk.Button(label=tr("Guardar"))
        self._ok.add_css_class("suggested-action")
        self._ok.connect("clicked", lambda _b: self._save())
        row.append(self._ok)
        box.append(row)
        self._refresh()

    # ── la imagen: default + tableta + pluma + la otra mano ──────────────
    def _load_image(self):
        from PIL import Image
        base = self.app.library.frames_dir(self.anim["id"])
        im = None
        for sub in ("", "tablet", "pen", "paw_tablet"):
            files = sorted((base / sub if sub else base).glob("frame_*.png"))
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
        k, ox, oy = self._fit(self._area.get_width(), self._area.get_height())
        return (x - ox) / k, (y - oy) / k

    # ── en qué paso vamos ────────────────────────────────────────────────
    def _step(self):
        if len(self._quad) < 4:
            return "corner"
        if self._tip is None:
            return "tip"
        if self._b1 is None and "b1" not in self._skipped:
            return "b1"
        if self._b3 is None and "b3" not in self._skipped:
            return "b3"
        if len(self._kb) < 8 and "kb" not in self._skipped:
            return "kb"
        return "done"

    def _refresh(self):
        st = self._step()
        self._msg.set_label({"corner": lambda: tr(CORNERS[len(self._quad)]),
                             "tip": lambda: tr(TIP), "b1": lambda: tr(BTN1), "b3": lambda: tr(BTN3),
                             "kb": lambda: tr(KEYB),
                             "done": lambda: tr("Listo. Guarda, o «Marcar de nuevo».")}[st]())
        self._skip.set_sensitive(st in ("b1", "b3", "kb"))
        self._ok.set_sensitive(len(self._quad) == 4 and self._tip is not None)
        self._area.queue_draw()

    # ── dibujo ───────────────────────────────────────────────────────────
    def _draw(self, _a, cr, w, h):
        k, ox, oy = self._fit(w, h)
        cr.set_source_rgb(0.16, 0.17, 0.22)
        cr.paint()
        cr.save()
        cr.translate(ox, oy)
        cr.scale(k, k)
        cr.set_source_surface(self._img, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_NEAREST if max(self._iw, self._ih) <= 512
                                   else cairo.FILTER_GOOD)
        cr.paint()
        cr.restore()

        def P(x, y):
            return ox + x * k, oy + y * k
        if self._quad:
            cr.set_source_rgba(0.35, 0.95, 1, 0.95)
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
                cr.fill()
                cr.set_source_rgb(0.1, 0.1, 0.15)
                cr.move_to(x - 3.5, y + 4)
                cr.set_font_size(11)
                cr.show_text(str(i + 1))
                cr.set_source_rgba(0.35, 0.95, 1, 0.95)
        if self._tip:
            x, y = P(*self._tip)
            cr.set_source_rgb(1, 0.4, 0.6)
            cr.arc(x, y, 5, 0, 6.3)
            cr.fill()
        boxes = [(self._b1, (1, 0.85, 0.3), "1"), (self._b3, (1, 0.55, 0.3), "3")]
        boxes += [(b, (0.6, 1, 0.5), "⌨") for b in self._kb]
        if self._rect:
            boxes.append((self._rect, (1, 1, 1), ""))
        for b, col, label in boxes:
            if not b:
                continue
            a, c = P(min(b[0], b[2]), min(b[1], b[3])), P(max(b[0], b[2]), max(b[1], b[3]))
            cr.set_source_rgba(*col, 0.35)
            cr.rectangle(a[0], a[1], c[0] - a[0], c[1] - a[1])
            cr.fill_preserve()
            cr.set_source_rgba(*col, 0.95)
            cr.set_line_width(1.5)
            cr.stroke()
            if label:
                cr.move_to(a[0] + 2, a[1] - 3)
                cr.set_font_size(11)
                cr.show_text(label)

    # ── interacción ─────────────────────────────────────────────────────
    def _on_begin(self, _g, x, y):
        ix, iy = self._to_img(x, y)
        st = self._step()
        if st == "corner":
            self._quad.append([ix, iy])
        elif st == "tip":
            self._tip = [ix, iy]
        elif st in ("b1", "b3", "kb"):
            self._rect = [ix, iy, ix, iy]
            self._start = (ix, iy)
        self._refresh()

    def _on_update(self, _g, dx, dy):
        if self._rect is None:
            return
        k, _ox, _oy = self._fit(self._area.get_width(), self._area.get_height())
        self._rect[2] = self._start[0] + dx / k
        self._rect[3] = self._start[1] + dy / k
        self._area.queue_draw()

    def _on_end(self, *_a):
        r, self._rect = self._rect, None
        if r is None:
            return
        box = [round(min(r[0], r[2]), 1), round(min(r[1], r[3]), 1),
               round(max(r[0], r[2]), 1), round(max(r[1], r[3]), 1)]
        if box[2] - box[0] < 2 or box[3] - box[1] < 2:      # un clic suelto: no es un botón
            self._refresh()
            return
        st = self._step()
        if st == "b1":
            self._b1 = box
        elif st == "b3":
            self._b3 = box
        elif st == "kb":
            self._kb.append(box)
        self._refresh()

    def _on_skip(self, _b):
        self._skipped.add(self._step())
        self._refresh()

    def _on_again(self, _b):
        self._quad, self._tip, self._b1, self._b3, self._kb = [], None, None, None, []
        self._skipped = set()
        self._refresh()

    def _save(self):
        rig = dict(self.anim.get("rig") or {})
        rig["tablet"] = [[round(x, 1), round(y, 1)] for x, y in self._quad]
        rig["pen_tip"] = [round(self._tip[0], 1), round(self._tip[1], 1)]
        btns = {}
        if self._b1:
            btns["1"] = self._b1
        if self._b3:
            btns["3"] = self._b3
        if btns:
            rig["buttons"] = btns
        else:
            rig.pop("buttons", None)
        if self._kb:
            rig["key_buttons"] = self._kb
        else:
            rig.pop("key_buttons", None)
        aid = self.anim["id"]
        upd = {"rig": rig}
        if "mouse" not in (self.anim.get("poses") or ()):
            upd["device"] = "tablet"           # sin mouse: la tableta es su única animación
        self.app.library.update(aid, **upd)
        self.anim.update(upd)
        self.app.reload_mascot(aid)
        self.destroy()


def needs_tablet(anim):
    """¿Tiene capas de tableta (pluma o tableta) para marcar?"""
    poses = set(anim.get("poses") or ())
    return "pen" in poses or "tablet" in poses
