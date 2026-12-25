"""
Capas que la app dibuja ENCIMA del cuadro de una mascota Contador con teclado
(ver core/counter.py): la tecla iluminada, la pata que teclea y la mano con el
mouse. Todo en fracciones del cuadro, así vale a cualquier escala.

  ("tex", textura, dx, dy)                 una capa del mismo lienzo, desplazada
  ("box", textura, x0, y0, x1, y1)         una imagen pequeña en su sitio
  ("arm", brazo, p0, c, p1)                el brazo, de un trazo (en píxeles del
                                           dibujo: ver Counter._arm_setup)
  ("glow", (r, g, b, a), x0, y0, x1, y1)   una tecla encendida (caja redondeada)
  ("ring", (r, g, b, a), x0, y0, x1, y1)   su contorno, ENCIMA de la pata: así
                                           se ve qué tecla es aunque la tape
  ("light", (r, g, b, a), x0, y0, x1, y1)  un botón redondo encendido, con halo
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
            _k, col, x0, y0, x1, y1 = item
            _patch(snapshot, col, x0 * width, y0 * height, x1 * width, y1 * height, 0.25)
        elif item[0] == "light":
            _k, (r, g, b, a), x0, y0, x1, y1 = item
            t = (y1 - y0) * height * 0.3
            for grow, alpha in ((t, a * 0.35), (0.0, a)):
                _patch(snapshot, (r, g, b, alpha), x0 * width - grow, y0 * height - grow,
                       x1 * width + grow, y1 * height + grow, 0.5)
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
        elif item[0] == "arm":
            _arm(snapshot, item, width, height)
        elif item[0] == "box" and item[1] is not None:
            _k, tex, x0, y0, x1, y1 = item
            snapshot.save()
            snapshot.translate(Graphene.Point().init(x0 * width, y0 * height))
            tex.snapshot(snapshot, (x1 - x0) * width, (y1 - y0) * height)
            snapshot.restore()
        elif item[0] == "tex" and item[1] is not None:
            _k, tex, dx, dy = item
            snapshot.save()
            snapshot.translate(Graphene.Point().init(dx * width, dy * height))
            tex.snapshot(snapshot, width, height)
            snapshot.restore()


def _patch(snapshot, color, x0, y0, x1, y1, corner):
    """Un parche de color de esquinas redondas (corner: fracción del lado corto)."""
    rect = Graphene.Rect().init(x0, y0, max(1.0, x1 - x0), max(1.0, y1 - y0))
    rr = Gsk.RoundedRect()
    rr.init_from_rect(rect, min(rect.get_width(), rect.get_height()) * corner)
    snapshot.push_rounded_clip(rr)
    col = Gdk.RGBA()
    col.red, col.green, col.blue, col.alpha = color
    snapshot.append_color(col, rect)
    snapshot.pop()


def _arm(snapshot, item, width, height):
    """Un brazo de bordes limpios. Los extremos van rectos y sin contorno: el
    hombro se funde con el cuerpo, del mismo color, y la mano tapa la muñeca."""
    _k, a, p0, c, p1 = item
    (w, h), ww, o = a["size"], a["w"], a["line_w"]
    r = ww / 2 + o + 1
    xs, ys = [p[0] for p in (p0, c, p1)], [p[1] for p in (p0, c, p1)]
    kx, ky = width / w, height / h
    x0, y0, x1, y1 = min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r
    cr = snapshot.append_cairo(Graphene.Rect().init(x0 * kx, y0 * ky, (x1 - x0) * kx, (y1 - y0) * ky))
    cr.scale(kx, ky)

    def stroke(col, width_, ox=0.0, oy=0.0, before=0.0):
        cr.set_source_rgb(*(v / 255 for v in col[:3]))
        cr.set_line_width(width_)
        k = before / (((c[0] - p0[0]) ** 2 + (c[1] - p0[1]) ** 2) ** 0.5 or 1)
        cr.move_to(p0[0] - (c[0] - p0[0]) * k + ox, p0[1] - (c[1] - p0[1]) * k + oy)
        cr.line_to(p0[0] + ox, p0[1] + oy)
        cr.curve_to(*(v for p in (p0, p1) for v in (p[0] + (c[0] - p[0]) * 2 / 3 + ox, p[1] + (c[1] - p[1]) * 2 / 3 + oy)),
                    p1[0] + ox, p1[1] + oy)
        cr.stroke()
    stroke(a["line"], ww + 2 * o)
    stroke(a["shade"] or a["fill"], ww)
    if a["shade"]:
        stroke(a["fill"], ww * 0.8, -ww * 0.08, -ww * 0.09, 4)     # la luz empieza antes: se funde con el cuerpo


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
