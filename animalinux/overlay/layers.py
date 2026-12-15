"""
Capas que la app dibuja ENCIMA del cuadro de una mascota Contador con teclado
(ver core/counter.py): la tecla iluminada, la pata que teclea y la mano con el
mouse. Todo en fracciones del cuadro, así vale a cualquier escala.

  ("tex", textura, dx, dy)                 una capa del mismo lienzo, desplazada
  ("glow", (r, g, b, a), x0, y0, x1, y1)   una tecla encendida (caja redondeada)
  ("ring", (r, g, b, a), x0, y0, x1, y1)   su contorno, ENCIMA de la pata: así
                                           se ve qué tecla es aunque la tape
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
        elif item[0] == "tex" and item[1] is not None:
            _k, tex, dx, dy = item
            snapshot.save()
            snapshot.translate(Graphene.Point().init(dx * width, dy * height))
            tex.snapshot(snapshot, width, height)
            snapshot.restore()
