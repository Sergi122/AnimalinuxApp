"""
Capas que la app dibuja ENCIMA del cuadro de una mascota Contador con teclado
(ver core/counter.py): la tecla iluminada, la pata que teclea y la mano con el
mouse. Todo en fracciones del cuadro, así vale a cualquier escala.

  ("tex", textura, dx, dy)                 una capa del mismo lienzo, desplazada
  ("glow", (r, g, b, a), x0, y0, x1, y1)   una tecla encendida (caja redondeada)
  ("ring", (r, g, b, a), x0, y0, x1, y1)   su contorno, ENCIMA de la pata: así
                                           se ve qué tecla es aunque la tape
  ("trail", (r, g, b), ancho, puntos)      el trazo de la pluma en la tableta:
                                           puntos = [(x, y, opacidad, ancho×)]
"""
import gi

gi.require_version("Gsk", "4.0")
from gi.repository import Gdk, Graphene, Gsk  # noqa: E402


def draw(snapshot, layers, width, height):
    if not layers:
        return
    for item in layers:
        if item[0] == "glow":
            _k, (r, g, b, a), x0, y0, x1, y1 = item
            rect = Graphene.Rect().init(x0 * width, y0 * height,
                                        max(1.0, (x1 - x0) * width), max(1.0, (y1 - y0) * height))
            rr = Gsk.RoundedRect()
            rr.init_from_rect(rect, min(rect.get_width(), rect.get_height()) * 0.25)
            snapshot.push_rounded_clip(rr)
            col = Gdk.RGBA()
            col.red, col.green, col.blue, col.alpha = r, g, b, a
            snapshot.append_color(col, rect)
            snapshot.pop()
        elif item[0] == "ring":
            _k, (r, g, b, a), x0, y0, x1, y1 = item
            col = Gdk.RGBA()
            col.red, col.green, col.blue, col.alpha = r, g, b, a
            X0, Y0, X1, Y1 = x0 * width, y0 * height, x1 * width, y1 * height
            t = max(1.0, (Y1 - Y0) * 0.16)
            for rx, ry, rw, rh in ((X0 - t, Y0 - t, X1 - X0 + 2 * t, t), (X0 - t, Y1, X1 - X0 + 2 * t, t),
                                   (X0 - t, Y0, t, Y1 - Y0), (X1, Y0, t, Y1 - Y0)):
                snapshot.append_color(col, Graphene.Rect().init(rx, ry, rw, rh))
        elif item[0] == "trail" and len(item[3]) > 1:
            _trail(snapshot, item, width, height)
        elif item[0] == "tex" and item[1] is not None:
            _k, tex, dx, dy = item
            snapshot.save()
            snapshot.translate(Graphene.Point().init(dx * width, dy * height))
            tex.snapshot(snapshot, width, height)
            snapshot.restore()


def _trail(snapshot, item, width, height):
    """Trazo con brillo: cada tramo con su opacidad (lo viejo se desvanece)."""
    _k, (r, g, b), w, pts = item
    cr = snapshot.append_cairo(Graphene.Rect().init(0, 0, width, height))
    cr.set_line_cap(1)          # ROUND
    cr.set_line_join(1)
    base = max(1.0, w * width)
    for halo, mul in ((True, 3.2), (False, 1.0)):
        for (x0, y0, a0, k0), (x1, y1, a1, k1) in zip(pts, pts[1:]):
            a = min(a0, a1)
            if a <= 0.02:
                continue
            cr.set_line_width(base * mul * max(k0, k1))
            if halo:
                cr.set_source_rgba(r, g, b, a * 0.22)
            else:
                cr.set_source_rgba(min(1, r * 0.4 + 0.6), min(1, g * 0.4 + 0.6), min(1, b * 0.4 + 0.6), a)
            cr.move_to(x0 * width, y0 * height)
            cr.line_to(x1 * width, y1 * height)
            cr.stroke()
