"""
Lo que comparten el editor de píxeles y el de dibujo: ajustar y cambiar
colores, paletas de archivo, hojas de sprites y el portapapeles del sistema.

La primera mitad son cuentas con numpy/Pillow (se prueban sin pantalla). La
segunda, los diálogos: valen para cualquier editor cuyo lienzo tenga
`recolor(fn, every)` y `preview_colors(fn)`.
"""
import io
import re
from pathlib import Path

import gi
gi.require_version("Gtk", "4.0")
from gi.repository import GLib, GObject, Gdk, Gio, Gtk

import numpy as np
from PIL import Image

from ..backends import current as backend
from ..i18n import tr

MAX_PALETTE = 256


# ── colores ──────────────────────────────────────────────────────────────────
def adjust(arr, hue=0, sat=0, val=0):
    """Gira el tono (−180…180°) y sube o baja saturación y brillo (−100…100 %)."""
    rgb = arr[..., :3].astype(np.float32) / 255
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    v, low = rgb.max(-1), rgb.min(-1)
    d = v - low
    dd = np.where(d > 0, d, 1)
    h = np.where(v == r, ((g - b) / dd) % 6, np.where(v == g, (b - r) / dd + 2, (r - g) / dd + 4))
    h = (np.where(d > 0, h, 0) + hue / 60) % 6
    s = np.where(v > 0, d / np.where(v > 0, v, 1), 0)
    gray = s == 0
    s = s * (1 + sat / 100) if sat < 0 else s + (1 - s) * sat / 100
    s = np.where(gray, 0, s)                                # un gris no tiene tono que avivar
    v = v * (1 + val / 100) if val < 0 else v + (1 - v) * val / 100
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    out = arr.copy()
    for k, tri in enumerate(((v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q))):
        m = i == k
        for c in range(3):
            out[..., c][m] = np.rint(tri[c][m] * 255).astype(np.uint8)
    return out


def replace(arr, old, new, tol=0):
    """Cambia un color por otro (con tolerancia por canal). Los bordes suaves siguen igual de transparentes."""
    if old[3] == 0:
        m = arr[..., 3] == 0
    else:
        m = (np.abs(arr[..., :3].astype(int) - np.array(old[:3])) <= tol).all(-1) & (arr[..., 3] > 0)
    out = arr.copy()
    out[m, :3] = new[:3]
    out[m, 3] = new[3] if old[3] == 0 else (arr[m, 3].astype(int) * new[3] + 127) // 255
    return out


def invert(arr):
    out = arr.copy()
    out[..., :3] = 255 - out[..., :3]
    return out


def reducer(arrays, n):
    """fn(arr) que deja solo los `n` colores que mejor representan `arrays`."""
    px = [a[a[..., 3] > 0][:, :3] for a in arrays]
    px = np.concatenate(px) if px else np.zeros((0, 3), np.uint8)
    if not len(px):
        return lambda a: a
    pal = Image.fromarray(px.reshape(-1, 1, 3)).quantize(max(1, min(256, n)))

    def fn(a):
        out = a.copy()
        out[..., :3] = np.asarray(Image.fromarray(a[..., :3].copy()).quantize(palette=pal, dither=Image.Dither.NONE).convert("RGB"))
        return out
    return fn


def colors_of(arrays, limit=64):
    """Los colores del dibujo, de oscuro a claro. Si hay demasiados, los que mejor lo resumen."""
    px = [a[a[..., 3] > 0][:, :3] for a in arrays]
    px = np.concatenate(px) if px else np.zeros((0, 3), np.uint8)
    cols = np.unique(px, axis=0)
    if len(cols) > limit:
        im = Image.fromarray(px.reshape(-1, 1, 3)).quantize(limit)
        cols = np.unique(np.asarray(im.convert("RGB")).reshape(-1, 3), axis=0)
    return sorted(((int(r), int(g), int(b), 255) for r, g, b in cols), key=lambda c: .3 * c[0] + .59 * c[1] + .11 * c[2])


# ── paletas de archivo ───────────────────────────────────────────────────────
def read_palette(path):
    """.gpl (GIMP, Aseprite), .hex (Lospec), .pal (JASC), .txt (Paint.NET) o los colores de una imagen."""
    path = Path(path)
    if path.suffix.lower() in (".png", ".gif", ".webp", ".bmp", ".jpg", ".jpeg"):
        return colors_of([np.asarray(Image.open(path).convert("RGBA"))], MAX_PALETTE)
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        rgb = re.match(r"(\d{1,3})[\s,]+(\d{1,3})[\s,]+(\d{1,3})(?!\d)", line)
        hexa = re.fullmatch(r"#?([0-9a-fA-F]{6}|[0-9a-fA-F]{8})", line)
        if rgb:
            c = tuple(min(255, int(v)) for v in rgb.groups())
        elif hexa:                                          # Paint.NET pone el alfa delante
            c = tuple(int(hexa[1][-6:][i:i + 2], 16) for i in (0, 2, 4))
        else:
            continue
        if (*c, 255) not in out:
            out.append((*c, 255))
    return out[:MAX_PALETTE]


def write_palette(path, colors):
    path = Path(path)
    if path.suffix.lower() == ".hex":
        text = "".join("%02x%02x%02x\n" % tuple(c[:3]) for c in colors)
    else:
        text = f"GIMP Palette\nName: {path.stem}\nColumns: 8\n#\n" + "".join("%3d %3d %3d\t%02x%02x%02x\n" % (*c[:3], *c[:3]) for c in colors)
    path.write_text(text, encoding="utf-8")


# ── hojas de sprites ─────────────────────────────────────────────────────────
def make_sheet(images, cols=0):
    """Todos los fotogramas en una sola imagen (por defecto, en una fila)."""
    cols = max(1, min(cols or len(images), len(images)))
    w, h = images[0].size
    sheet = Image.new("RGBA", (w * cols, h * -(-len(images) // cols)), (0, 0, 0, 0))
    for i, im in enumerate(images):
        sheet.paste(im, (i % cols * w, i // cols * h))
    return sheet


def cut_sheet(im, cols, rows):
    """Los fotogramas de una hoja, de izquierda a derecha y de arriba abajo; sin las casillas vacías del final."""
    im = im.convert("RGBA")
    w, h = im.width // cols, im.height // rows
    out = [im.crop((c * w, r * h, c * w + w, r * h + h)) for r in range(rows) for c in range(cols)]
    while len(out) > 1 and not out[-1].getchannel("A").getextrema()[1]:
        out.pop()
    return out


def guess_grid(w, h):
    """Columnas y filas más probables: casillas cuadradas del mayor tamaño que encaje."""
    side = np.gcd(w, h)
    return (w // side, h // side) if side >= 8 and w // side <= 64 and h // side <= 64 else (1, 1)


# ── portapapeles del sistema ─────────────────────────────────────────────────
_copied_from = None        # editor donde se copió lo último


def copy_out(widget, arr):
    """Lo copiado queda también disponible para el otro editor y las demás aplicaciones."""
    global _copied_from
    _copied_from = widget
    h, w = arr.shape[:2]
    tex = Gdk.MemoryTexture.new(w, h, Gdk.MemoryFormat.R8G8B8A8, GLib.Bytes.new(np.ascontiguousarray(arr).tobytes()), w * 4)
    widget.get_clipboard().set_content(Gdk.ContentProvider.new_for_value(GObject.Value(Gdk.Texture, tex)))


def paste_in(widget, ours, image):
    """Pega lo último que se copió: si fue aquí mismo, ours(); si fue una imagen de otro sitio, image(PIL)."""
    cb = widget.get_clipboard()
    f = cb.get_formats()
    if (cb.is_local() and _copied_from is widget) or not (f.contain_gtype(Gdk.Texture) or any(m.startswith("image/") for m in f.get_mime_types() or ())):
        ours()
        return

    def done(c, res):
        try:
            tex = c.read_texture_finish(res)
            im = Image.open(io.BytesIO(tex.save_to_png_bytes().get_data())).convert("RGBA")
        except (GLib.Error, OSError, AttributeError):
            ours()
            return
        image(im)
    cb.read_texture_async(None, done)


def shrink_to(im, w, h, smooth):
    """La imagen, reducida si no cabe (sin deformarla)."""
    k = min(1, w / im.width, h / im.height)
    if k == 1:
        return im
    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS if smooth else Image.NEAREST)


# ── diálogos ─────────────────────────────────────────────────────────────────
def _hex(c):
    return "#%02x%02x%02x" % tuple(c[:3])


def _dialog(ed, title, accept, cancel=None):
    """Un diálogo con Cancelar / Aceptar → (ventana, caja)."""
    dlg, box = ed._dlg(title)
    done = [False]

    def close(ok):
        if done[0]:
            return
        done[0] = True
        if ok:
            accept()
        elif cancel:
            cancel()
        dlg.destroy()
    row = Gtk.Box(spacing=8, halign=Gtk.Align.END)
    no = Gtk.Button(label=tr("Cancelar"))
    no.connect("clicked", lambda _: close(False))
    yes = Gtk.Button(label=tr("Aceptar"))
    yes.add_css_class("suggested-action")
    yes.connect("clicked", lambda _: close(True))
    row.append(no)
    row.append(yes)
    dlg.connect("close-request", lambda *_: (close(False), False)[1])
    dlg.ok_button = yes
    return dlg, box, row


def text_image(text, font, color, smooth):
    """Un texto como imagen, ajustada a lo que ocupa. Sin suavizar, para pixel art."""
    import cairo
    from gi.repository import PangoCairo

    def layout(cr):
        lay = PangoCairo.create_layout(cr)
        o = cairo.FontOptions()
        o.set_antialias(cairo.Antialias.GRAY if smooth else cairo.Antialias.NONE)
        PangoCairo.context_set_font_options(lay.get_context(), o)
        lay.set_font_description(font)
        lay.set_text(text, -1)
        return lay
    ink = layout(cairo.Context(cairo.ImageSurface(cairo.Format.ARGB32, 1, 1))).get_pixel_extents()[0]
    w, h = ink.width + 4, ink.height + 4                    # con margen: el trazo puede salirse un pelo
    surf = cairo.ImageSurface(cairo.Format.ARGB32, w, h)
    cr = cairo.Context(surf)
    cr.translate(2 - ink.x, 2 - ink.y)
    cr.set_source_rgba(*(v / 255 for v in color))
    PangoCairo.show_layout(cr, layout(cr))
    surf.flush()
    im = Image.frombytes("RGBA", (w, h), bytes(surf.get_data()), "raw", "BGRa", surf.get_stride())
    return im.crop(im.getbbox() or (0, 0, 1, 1))


def text_dialog(ed, smooth, color):
    """Escribe un texto en el dibujo y lo deja listo para moverlo, girarlo o escalarlo."""
    from gi.repository import Pango
    view = Gtk.TextView(top_margin=8, bottom_margin=8, left_margin=8, right_margin=8)
    view.set_size_request(320, 90)
    font = Gtk.FontDialogButton(dialog=Gtk.FontDialog())
    font.set_font_desc(Pango.FontDescription(f"{backend.FONT} Bold 40" if smooth else "Monospace 8"))

    def accept():
        b = view.get_buffer()
        text = b.get_text(b.get_start_iter(), b.get_end_iter(), False).strip("\n")
        if text.strip():
            ed.canvas.paste_image(text_image(text, font.get_font_desc(), color, smooth))
            ed.canvas.transform()
    dlg, box, row = _dialog(ed, tr("Insertar texto…").rstrip("…"), accept)
    box.append(Gtk.Frame(child=view))
    box.append(font)
    box.append(row)
    dlg.present()
    view.grab_focus()
    dlg.view, dlg.font = view, font
    return dlg


def _every():
    w = Gtk.CheckButton(label=tr("En todas las capas y fotogramas"))
    return w


def adjust_dialog(ed):
    """Tono, saturación y brillo, viendo el resultado mientras se mueve."""
    cv = ed.canvas
    every = _every()
    vals = [0, 0, 0]
    fn = lambda a: adjust(a, *vals)                         # noqa: E731
    dlg, box, row = _dialog(ed, tr("Tono, saturación y brillo…").rstrip("…"), lambda: (cv.preview_colors(None), any(vals) and cv.recolor(fn, every.get_active())),
                            lambda: cv.preview_colors(None))
    for i, (label, m) in enumerate(((tr("Tono"), 180), (tr("Saturación"), 100), (tr("Brillo"), 100))):
        box.append(Gtk.Label(label=label, xalign=0))
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, -m, m, 1)
        sc.set_value(0)
        sc.set_draw_value(True)
        sc.add_mark(0, Gtk.PositionType.BOTTOM, None)

        def moved(w, i=i):
            vals[i] = int(w.get_value())
            cv.preview_colors(fn)
        sc.connect("value-changed", moved)
        box.append(sc)
    box.append(every)
    box.append(row)
    dlg.present()
    return dlg


def _color_button(c):
    b = Gtk.ColorDialogButton.new(Gtk.ColorDialog())
    v = Gdk.RGBA()
    v.parse(_hex(c))
    b.set_rgba(v)
    b.set_hexpand(True)
    return b


def _picked(b):
    v = b.get_rgba()
    return tuple(round(x * 255) for x in (v.red, v.green, v.blue)) + (255,)


def replace_dialog(ed, old, new):
    """Cambia un color por otro en todo el dibujo o solo aquí."""
    cv = ed.canvas
    a, b, tol, every = _color_button(old), _color_button(new), Gtk.SpinButton.new_with_range(0, 128, 1), _every()
    every.set_active(True)
    fn = lambda x: replace(x, _picked(a), _picked(b), int(tol.get_value()))     # noqa: E731
    dlg, box, row = _dialog(ed, tr("Reemplazar color…").rstrip("…"), lambda: (cv.preview_colors(None), cv.recolor(fn, every.get_active())), lambda: cv.preview_colors(None))
    grid = Gtk.Grid(row_spacing=6, column_spacing=8)
    for r, (label, w) in enumerate(((tr("Color que hay"), a), (tr("Color nuevo"), b), (tr("Tolerancia"), tol))):
        grid.attach(Gtk.Label(label=label, xalign=0), 0, r, 1, 1)
        grid.attach(w, 1, r, 1, 1)
    for w, sig in ((a, "notify::rgba"), (b, "notify::rgba"), (tol, "value-changed")):
        w.connect(sig, lambda *_: cv.preview_colors(fn))
    box.append(grid)
    box.append(every)
    box.append(row)
    cv.preview_colors(fn)
    dlg.present()
    return dlg


def file_filter(name, *patterns):
    f = Gtk.FileFilter()
    f.set_name(name)
    for p in patterns:
        f.add_pattern(p)
    store = Gio.ListStore.new(Gtk.FileFilter)
    store.append(f)
    return store


def ask_open(ed, title, cb, filters=None):
    d = Gtk.FileDialog()
    d.set_title(title)
    if filters:
        d.set_filters(filters)

    def done(d, res):
        try:
            gf = d.open_finish(res)
        except GLib.Error:
            return
        _try(ed, tr("No se pudo abrir: {err}", err="{err}"), cb, gf.get_path())
    d.open(ed, None, done)


def ask_save(ed, title, name, cb, ext):
    d = Gtk.FileDialog()
    d.set_title(title)
    d.set_initial_name(name)

    def done(d, res):
        try:
            gf = d.save_finish(res)
        except GLib.Error:
            return
        path = gf.get_path()
        if not Path(path).suffix:
            path += ext
        if _try(ed, tr("No se pudo guardar: {err}", err="{err}"), cb, path):
            ed._flash(tr("Guardado: {name}", name=Path(path).name))
    d.save(ed, None, done)


def _try(ed, msg, cb, path):
    try:
        cb(path)
        return True
    except (OSError, ValueError, SyntaxError) as e:
        ed._flash(msg.replace("{err}", str(e)))
        return False


def sheet_dialog(ed, path, accept):
    """Pregunta en cuántas columnas y filas se corta la hoja → accept([imágenes])."""
    im = Image.open(path).convert("RGBA")
    c0, r0 = guess_grid(*im.size)
    cols, rows = Gtk.SpinButton.new_with_range(1, 64, 1), Gtk.SpinButton.new_with_range(1, 64, 1)
    dlg, box, row = _dialog(ed, tr("Importar hoja de sprites…").rstrip("…"), lambda: accept(cut_sheet(im, int(cols.get_value()), int(rows.get_value()))))
    grid = Gtk.Grid(row_spacing=6, column_spacing=8)
    note = Gtk.Label(xalign=0)

    def update(*_):
        w, h = im.width // int(cols.get_value()), im.height // int(rows.get_value())
        note.set_text(tr("Cada fotograma: {w}×{h} píxeles", w=w, h=h))
        dlg.ok_button.set_sensitive(w > 0 and h > 0)
    for r, (label, w, v) in enumerate(((tr("Columnas"), cols, c0), (tr("Filas"), rows, r0))):
        w.set_value(v)
        w.set_hexpand(True)
        w.connect("value-changed", update)
        grid.attach(Gtk.Label(label=label, xalign=0), 0, r, 1, 1)
        grid.attach(w, 1, r, 1, 1)
    update()
    for w in (grid, note, row):
        box.append(w)
    dlg.present()
    return dlg
