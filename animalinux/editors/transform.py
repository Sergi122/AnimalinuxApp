"""Transformar lo seleccionado (Ctrl+T): mover, escalar y girar con tiradores.

`Transform` guarda el trozo original y calcula siempre desde él cómo queda, así
que ajustarlo diez veces no lo emborrona. `TransformMixin` es lo común a los dos
lienzos: cada uno dice de dónde sale el trozo (`_tf_begin`), cómo se enseña el
resultado (`_tf_show`) y cómo se deshace (`_tf_undo`)."""
import math

import numpy as np
from PIL import Image

from ..i18n import tr

HANDLES = ((-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0))
MAX_SIDE = 4096


def scale2x(a):
    """Dobla un dibujo de píxeles redondeando sus esquinas (Scale2x)."""
    p = np.pad(a, ((1, 1), (1, 1), (0, 0)), mode="edge")
    up, down, left, right = p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]
    same = lambda x, y: (x == y).all(-1)
    ok = ~same(up, down) & ~same(left, right)
    out = a.repeat(2, 0).repeat(2, 1)
    for oy, ox, one, two in ((0, 0, left, up), (0, 1, right, up), (1, 0, left, down), (1, 1, right, down)):
        m = ok & same(one, two)
        out[oy::2, ox::2][m] = one[m]
    return out


def paste_over(base, img, x, y):
    """Copia de `base` con `img` encima en (x, y); los bordes suaves se funden."""
    under = Image.fromarray(base)
    layer = Image.new("RGBA", under.size)
    layer.paste(Image.fromarray(img), (x, y))
    out = np.array(Image.alpha_composite(under, layer))
    keep = np.asarray(layer)[..., 3] == 0
    out[keep] = base[keep]
    return out


def place_mask(m, x, y, w, h):
    """La máscara `m` puesta en (x, y) de un lienzo de w×h (lo que sobra se corta)."""
    out = np.zeros((h, w), bool)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x + m.shape[1]), min(h, y + m.shape[0])
    if x1 > x0 and y1 > y0: out[y0:y1, x0:x1] = m[y0 - y:y1 - y, x0 - x:x1 - x]
    return out


class Transform:
    def __init__(self, w, h, x, y, img=None, mask=None, smooth=True):
        self.w, self.h, self.smooth = w, h, smooth
        self.img, self.mask = img, mask
        self.x0, self.y0 = x + w / 2, y + h / 2            # centro de partida
        self.cx, self.cy = self.x0, self.y0
        self.sx = self.sy = 1.0
        self.ang = 0.0
        self._grab = None

    def _turn(self, x, y, way=1):
        c, s = math.cos(self.ang), math.sin(self.ang) * way
        return x * c - y * s, x * s + y * c

    def map(self, x, y):
        """Dónde acaba un punto del dibujo original."""
        dx, dy = self._turn((x - self.x0) * self.sx, (y - self.y0) * self.sy)
        return self.cx + dx, self.cy + dy

    def point(self, hx, hy):
        return self.map(self.x0 + hx * self.w / 2, self.y0 + hy * self.h / 2)

    def hit(self, x, y, tol):
        """Qué se coge en (x, y): un tirador, «move» por dentro o «turn» por fuera."""
        far = lambda q: math.dist(self.point(*q), (x, y))
        best = min(HANDLES, key=far)
        if far(best) <= tol: return best
        lx, ly = self._turn(x - self.cx, y - self.cy, -1)
        inside = abs(lx) <= abs(self.w * self.sx) / 2 and abs(ly) <= abs(self.h * self.sy) / 2
        return "move" if inside else "turn"

    def press(self, x, y, tol):
        what = self.hit(x, y, tol)
        # el tirador contrario es el que no se mueve al escalar
        anchor = self.point(-what[0], -what[1]) if isinstance(what, tuple) else None
        self._grab = (what, x, y, self.cx, self.cy, self.sx, self.sy, self.ang, anchor)

    def drag(self, x, y, keep=False):
        """keep (Mayús): en línea recta, sin perder la proporción o de 15° en 15°."""
        what, x0, y0, cx, cy, sx, sy, ang, anchor = self._grab
        if what == "move":
            dx, dy = x - x0, y - y0
            if keep: dx, dy = (dx, 0) if abs(dx) > abs(dy) else (0, dy)
            if not self.smooth: dx, dy = round(dx), round(dy)
            self.cx, self.cy = cx + dx, cy + dy
        elif what == "turn":
            a = ang + math.atan2(y - cy, x - cx) - math.atan2(y0 - cy, x0 - cx)
            self.ang = round(a / (math.pi / 12)) * math.pi / 12 if keep else a
        else:
            hx, hy = what
            lx, ly = self._turn(x - anchor[0], y - anchor[1], -1)
            nx = lx / (self.w * hx) if hx else sx
            ny = ly / (self.h * hy) if hy else sy
            if keep:
                k = max(abs(nx / sx) if hx else 0, abs(ny / sy) if hy else 0)
                nx, ny = math.copysign(sx * k, nx * sx * sx), math.copysign(sy * k, ny * sy * sy)
            self.sx, self.sy = self._side(nx, self.w), self._side(ny, self.h)
            dx, dy = self._turn(hx * self.w * self.sx / 2, hy * self.h * self.sy / 2)
            self.cx, self.cy = anchor[0] + dx, anchor[1] + dy

    def _side(self, k, size):
        """Escala con al menos 1 px de lado (y lados enteros en pixel art)."""
        n = min(MAX_SIDE, max(1, abs(k) * size))
        return math.copysign((n if self.smooth else round(n)) / size, k)

    def render(self):
        """(colores, máscara, x, y) de cómo queda, listo para pegar."""
        w, h = max(1, round(abs(self.w * self.sx))), max(1, round(abs(self.h * self.sy)))
        im, m = Image.fromarray(self.img), Image.fromarray(self.mask.astype(np.uint8) * 255)
        if self.sx < 0: im, m = (i.transpose(Image.Transpose.FLIP_LEFT_RIGHT) for i in (im, m))
        if self.sy < 0: im, m = (i.transpose(Image.Transpose.FLIP_TOP_BOTTOM) for i in (im, m))
        deg = -math.degrees(self.ang) % 360
        quarter = abs(deg / 90 - round(deg / 90)) < 1e-6
        near = Image.Resampling.NEAREST
        k = 1
        if not self.smooth and not quarter:                 # girar píxeles: a 4× y sin mezclar colores
            k = 4
            im = Image.fromarray(scale2x(scale2x(np.asarray(im))))
        soft = near if (not self.smooth) else Image.Resampling.BICUBIC
        if im.size != (w * k, h * k): im = im.resize((w * k, h * k), soft)
        if m.size != (w * k, h * k): m = m.resize((w * k, h * k), near)
        if deg:
            deg = round(deg / 90) * 90 if quarter else deg
            im = im.rotate(deg, near if quarter else soft, expand=True)
            m = m.rotate(deg, near, expand=True)
        W, H = im.width / k, im.height / k
        x, y = math.floor(self.cx - W / 2 + 0.5), math.floor(self.cy - H / 2 + 0.5)
        a, mm = np.array(im), np.asarray(m) > 0
        if k > 1:                                           # el centro de cada píxel del lienzo
            nw, nh = math.ceil(W) + 1, math.ceil(H) + 1
            ix = np.floor((x + np.arange(nw) + 0.5 - self.cx + W / 2) * k).astype(int)
            iy = np.floor((y + np.arange(nh) + 0.5 - self.cy + H / 2) * k).astype(int)
            ok = ((iy >= 0) & (iy < im.height))[:, None] & ((ix >= 0) & (ix < im.width))[None, :]
            pick = np.ix_(iy.clip(0, im.height - 1), ix.clip(0, im.width - 1))
            a, mm = a[pick], mm[pick] & ok
            a[~ok] = 0
        return a, mm, x, y

    def text(self):
        return tr("Ancho {w} % · Alto {h} % · Giro {a}°", w=round(self.sx * 100), h=round(self.sy * 100),
                  a=round(math.degrees(self.ang)) % 360)

    def draw(self, cr, to_screen):
        pts = [to_screen(*self.point(*q)) for q in HANDLES]
        for color, wide in (((0, 0, 0, .8), 3), ((.35, .75, 1, 1), 1.2)):
            cr.set_source_rgba(*color); cr.set_line_width(wide)
            for i, p in enumerate(pts[::2]): (cr.line_to if i else cr.move_to)(*p)
            cr.close_path(); cr.stroke()
        for x, y in pts:
            cr.rectangle(x - 4.5, y - 4.5, 9, 9)
            cr.set_source_rgb(1, 1, 1); cr.fill_preserve()
            cr.set_source_rgb(.1, .35, .8); cr.set_line_width(1.4); cr.stroke()


class TransformMixin:
    """`_tf` deja de valer solo: en cuanto cambian la capa, el fotograma, la
    herramienta, la selección o el historial, lo hecho se queda como está."""
    _tf = None
    _tf_mark = None

    @property
    def transforming(self):
        if self._tf is not None and self._tf_mark != self._tf_now(): self._tf = None
        return self._tf

    def transform(self):
        """Empieza a transformar (o aplica lo que se estaba transformando)."""
        if self.transforming: self.finish_transform(); return
        t = self._tf_begin()
        if t is None: return
        self._tf = t
        self._tf_update()
        self._status(tr("Dentro: mover · Tiradores: tamaño · Fuera: girar · Mayús: proporción o 15° · Enter: aplicar · Esc: cancelar"))

    def _tf_update(self):
        self._tf_show(self._tf)
        self._tf_mark = self._tf_now()
        self.queue_draw()

    def _tf_press(self, x, y, zoom):
        self._tf.press(x, y, 10 / zoom)

    def _tf_drag(self, x, y, keep):
        t = self._tf
        if t is None: return
        t.drag(x, y, keep)
        self._tf_update()
        self._status(t.text())

    def finish_transform(self, ok=True):
        if not self.transforming: return
        self._tf = None
        self._tf_undo(ok)
        self._status(""); self.queue_draw()
