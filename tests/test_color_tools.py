"""Colores, paletas, hojas de sprites y portapapeles de los dos editores."""
import numpy as np
import pytest
from PIL import Image

from animalinux.editors import color_tools as ct


def _rgba(*px):
    return np.array([px], np.uint8)


def test_adjust_moves_hue_and_leaves_alpha_and_grays_alone():
    a = _rgba((255, 0, 0, 255), (128, 128, 128, 90), (10, 200, 60, 0))
    assert tuple(ct.adjust(a, hue=120)[0, 0]) == (0, 255, 0, 255)
    assert tuple(ct.adjust(a, hue=-120)[0, 0]) == (0, 0, 255, 255)
    assert (ct.adjust(a) == a).all()                        # sin mover nada, idéntico
    assert tuple(ct.adjust(a, sat=100)[0, 1]) == (128, 128, 128, 90)
    assert tuple(ct.adjust(a, sat=-100)[0, 0]) == (255, 255, 255, 255)
    assert tuple(ct.adjust(a, val=-100)[0, 0]) == (0, 0, 0, 255)
    assert (ct.adjust(a, 33, 20, -10)[..., 3] == a[..., 3]).all()


def test_adjust_is_lossless_when_nothing_moves():
    a = np.random.default_rng(3).integers(0, 256, (40, 50, 4), np.uint8)
    assert (ct.adjust(a, 0, 0, 0) == a).all() and (ct.invert(ct.invert(a)) == a).all()


def test_replace_respects_tolerance_and_transparency():
    a = _rgba((10, 20, 30, 255), (14, 20, 30, 255), (10, 20, 30, 0))
    assert [tuple(p) for p in ct.replace(a, (10, 20, 30, 255), (1, 2, 3, 255))[0]] == [(1, 2, 3, 255), (14, 20, 30, 255), (10, 20, 30, 0)]
    assert tuple(ct.replace(a, (10, 20, 30, 255), (1, 2, 3, 255), 4)[0, 1]) == (1, 2, 3, 255)
    soft = _rgba((10, 20, 30, 3), (10, 20, 30, 128))        # un borde suave no se vuelve opaco
    assert ct.replace(soft, (10, 20, 30, 255), (1, 2, 3, 255))[0].tolist() == [[1, 2, 3, 3], [1, 2, 3, 128]]


def test_reduce_uses_the_same_colors_in_every_frame():
    rng = np.random.default_rng(1)
    frames = [np.dstack([rng.integers(0, 256, (16, 16, 3), np.uint8), np.full((16, 16), 255, np.uint8)]) for _ in range(3)]
    fn = ct.reducer(frames, 8)
    assert len(np.unique(np.concatenate([fn(f).reshape(-1, 4) for f in frames]), axis=0)) <= 8


@pytest.mark.parametrize("name", ["p.gpl", "p.hex"])
def test_palette_survives_the_file(tmp_path, name):
    cols = [(0, 0, 0, 255), (12, 200, 7, 255), (255, 254, 253, 255)]
    ct.write_palette(tmp_path / name, cols)
    assert ct.read_palette(tmp_path / name) == cols


def test_other_palette_formats(tmp_path):
    (tmp_path / "a.pal").write_text("JASC-PAL\n0100\n2\n1 2 3\n250 251 252\n")
    (tmp_path / "b.txt").write_text("; paint.net\nFF0A141E\nFFFFFFFF\n")
    Image.new("RGBA", (4, 4), (9, 8, 7, 255)).save(tmp_path / "c.png")
    assert ct.read_palette(tmp_path / "a.pal") == [(1, 2, 3, 255), (250, 251, 252, 255)]
    assert ct.read_palette(tmp_path / "b.txt") == [(10, 20, 30, 255), (255, 255, 255, 255)]
    assert ct.read_palette(tmp_path / "c.png") == [(9, 8, 7, 255)]


def test_sheet_round_trip_drops_empty_cells():
    ims = [Image.new("RGBA", (8, 10), (i * 40, 0, 0, 255)) for i in range(5)]
    sheet = ct.make_sheet(ims, 3)
    assert sheet.size == (24, 20)
    back = ct.cut_sheet(sheet, 3, 2)
    assert [im.tobytes() for im in back] == [im.tobytes() for im in ims]
    assert ct.guess_grid(256, 64) == (4, 1) and ct.guess_grid(101, 37) == (1, 1)


def _pixel():
    from animalinux.editors.pixel_canvas import PixelCanvas
    c = PixelCanvas(8, 6)
    c._set_arr(np.full((6, 8, 4), (200, 10, 10, 255), np.uint8))
    return c, lambda: c._arr().copy()


def _anim():
    from animalinux.editors import anim_engine as ae
    from animalinux.editors.anim_canvas import AnimCanvas
    c = AnimCanvas(ae.Scene(8, 6))
    d = c._cur_drawing(create=True)
    d.arr[:] = (200, 10, 10, 255)
    d.refresh(0, 0, 8, 6)
    c.scene._undo.clear()
    return c, lambda: c._cur_drawing().arr.copy()


@pytest.mark.parametrize("make", [_pixel, _anim])
def test_canvas_colors_preview_undo_and_selection(make):
    c, now = make()
    start = now()
    fn = lambda a: ct.replace(a, (200, 10, 10, 255), (0, 0, 250, 255))      # noqa: E731
    c.preview_colors(fn)
    assert (now()[0, 0] == (0, 0, 250, 255)).all()
    c.preview_colors(fn)                                    # mover el control no acumula
    c.preview_colors(None)
    assert (now() == start).all()
    m = np.zeros((6, 8), bool)
    m[2, 3] = True
    (c.set_selection if hasattr(c, "set_selection") else c._set_sel)(m)
    c.recolor(fn)
    assert (now()[2, 3] == (0, 0, 250, 255)).all() and (now()[0, 0] == (200, 10, 10, 255)).all()
    c.undo()
    assert (now() == start).all()
    c.deselect()
    c.recolor(fn, True)
    assert (now()[..., 2] == 250).all()
    c.undo()
    assert (now() == start).all()


@pytest.mark.parametrize("make", [_pixel, _anim])
def test_image_from_another_app_fits_without_deforming(make):
    c, now = make()
    c.clear_selection_pixels() if hasattr(c, "clear_selection_pixels") else c.clear_selection()
    c.paste_image(Image.new("RGBA", (80, 20), (1, 2, 3, 255)))              # cuatro veces más ancha que alta
    ys, xs = np.nonzero(now()[..., 3])
    assert (xs.max() - xs.min() + 1, ys.max() - ys.min() + 1) == (8, 2)


def test_copy_in_one_editor_and_paste_in_the_other():
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib, Gtk
    a, b = Gtk.Window(), Gtk.Window()
    img = np.random.default_rng(5).integers(0, 256, (6, 9, 4), np.uint8)
    img[..., 3] = 255
    ct.copy_out(a, img)
    got = []
    ct.paste_in(a, lambda: got.append("propio"), got.append)
    assert got == ["propio"]
    ct.paste_in(b, lambda: got.append("propio"), got.append)
    for _ in range(400):
        GLib.MainContext.default().iteration(False)
        if len(got) > 1:
            break
        GLib.usleep(5000)
    assert (np.array(got[1]) == img).all()


def test_pixel_editor_opens_a_sheet_and_undoes_it():
    c, now = _pixel()
    c.load_images([Image.new("RGBA", (5, 7), (i, 0, 0, 255)) for i in range(4)])
    assert (c.cw, c.ch, c.frame_count) == (5, 7, 4)
    c.undo()
    assert (c.cw, c.ch, c.frame_count) == (8, 6, 1) and now()[0, 0, 0] == 200


def test_pixel_import_keeps_the_proportions(tmp_path):
    Image.new("RGBA", (40, 10), (5, 5, 5, 255)).save(tmp_path / "x.png")
    c, now = _pixel()
    c.import_image(tmp_path / "x.png")
    ys, xs = np.nonzero(now()[..., 3])
    assert xs.max() - xs.min() + 1 == 8 and ys.max() - ys.min() + 1 == 2


def test_drawing_editor_turns_90_in_a_wide_scene():
    c, now = _anim()
    d = c._cur_drawing()
    d.arr[:] = 0
    d.arr[2, 2:6] = (9, 9, 9, 255)                          # una raya horizontal junto al centro
    c.rotate_drawing(90)
    ys, xs = np.nonzero(now()[..., 3])
    assert xs.max() == xs.min() and ys.max() - ys.min() + 1 == 4
