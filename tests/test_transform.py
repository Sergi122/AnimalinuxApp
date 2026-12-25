"""Ctrl+T en los dos editores: mover, escalar y girar lo seleccionado."""
import math

import numpy as np
import pytest

from animalinux.editors.anim_canvas import AnimCanvas
from animalinux.editors.pixel_canvas import PixelCanvas
from animalinux.editors.transform import Transform, scale2x

RED, BLUE = (255, 0, 0, 255), (0, 0, 255, 255)


def _box(w, h, x, y, smooth=False, color=RED):
    img = np.zeros((h, w, 4), np.uint8); img[:] = color
    return Transform(w, h, x, y, img, np.ones((h, w), bool), smooth)


def test_nothing_moves_until_you_move_it():
    a, m, x, y = _box(5, 3, 7, 2).render()
    assert a.shape[:2] == (3, 5) and (x, y) == (7, 2) and m.all() and (a == RED).all()


def test_scaling_keeps_the_opposite_side_still():
    t = _box(4, 4, 10, 10)
    t.press(14, 14, 1); t.drag(18, 22)                     # tirador de abajo a la derecha
    a, m, x, y = t.render()
    assert (x, y) == (10, 10) and a.shape[:2] == (12, 8) and m.all()
    t.press(*t.point(-1, 0), 1); t.drag(14, 0)             # y ahora el de la izquierda
    assert t.render()[2] == 14 and t.render()[0].shape[:2] == (12, 4)


def test_shift_keeps_the_proportion_and_turns_in_steps():
    t = _box(4, 2, 0, 0)
    t.press(4, 2, 1); t.drag(12, 3, keep=True)
    assert math.isclose(t.sx, 3) and math.isclose(t.sy, 3)
    t.press(100, 1, 1); t.drag(100, 30, keep=True)
    assert round(math.degrees(t.ang), 6) == 15


def test_quarter_turn_is_exact_and_scaling_past_zero_flips():
    img = np.zeros((2, 3, 4), np.uint8); img[0, 0] = RED; img[1, 2] = BLUE
    t = Transform(3, 2, 0, 0, img, img[..., 3] > 0, False)
    t.ang = math.pi / 2
    a = t.render()[0]
    assert a.shape[:2] == (3, 2) and tuple(a[0, 1]) == RED and tuple(a[2, 0]) == BLUE
    t.ang = 0; t.sx = -1
    assert tuple(t.render()[0][0, 2]) == RED


def test_turning_pixels_never_mixes_colors():
    img = np.zeros((9, 9, 4), np.uint8); img[:, :4] = RED; img[:, 4:] = BLUE
    t = Transform(9, 9, 10, 10, img, np.ones((9, 9), bool), False)
    for deg in (7, 30, 45, 200):
        t.ang = math.radians(deg)
        a, m, x, y = t.render()
        colors = {tuple(c) for c in a.reshape(-1, 4)}
        assert colors <= {RED, BLUE, (0, 0, 0, 0)}
        assert abs(int(m.sum()) - 81) <= 8                  # ni crece ni mengua
        ys, xs = np.nonzero(m)
        assert abs(xs.mean() + x - 14) < .6 and abs(ys.mean() + y - 14) < .6


def test_scale2x_only_rounds_corners():
    a = np.zeros((4, 4, 4), np.uint8); a[1:3, 1:3] = RED
    b = scale2x(a)
    assert b.shape == (8, 8, 4) and {tuple(c) for c in b.reshape(-1, 4)} == {RED, (0, 0, 0, 0)}


@pytest.fixture
def pixel():
    c = PixelCanvas(); c.reset(32, 32)
    a = c._arr().copy(); a[4:8, 4:8] = RED; a[20:24, 20:24] = BLUE; c._set_arr(a)
    m = np.zeros((32, 32), bool); m[4:8, 4:8] = True; c.set_selection(m)
    return c


def _drag(c, frm, to, keep=False):
    c._tf_press(*frm, 10); c._tf_drag(*to, keep)


def test_pixel_editor_apply_undo_and_cancel(pixel):
    c = pixel; before = c._arr().copy()
    c.transform(); assert c.transforming
    _drag(c, (8, 8), (12, 12))
    assert (c._arr()[4:12, 4:12] == RED).all() and (c._arr()[20:24, 20:24] == BLUE).all()
    c.finish_transform(); assert not c.transforming and c.sel.sum() == 64
    c.undo(); assert (c._arr() == before).all()
    c.transform(); _drag(c, (6, 6), (16, 16)); c.finish_transform(False)
    assert (c._arr() == before).all() and c.sel.sum() == 64


def test_pixel_editor_without_selection_takes_the_drawing(pixel):
    c = pixel; c.set_selection(None); c.transform()
    assert c._tf.w == 20
    c.finish_transform(); assert c.sel is None
    c.transform(); c.set_tool("eraser"); assert not c.transforming


def test_drawing_editor_apply_undo_and_cancel():
    c = AnimCanvas(); c.new_scene(64, 64)
    d = c._cur_drawing(create=True); d.arr[10:20, 10:20] = RED; before = d.arr.copy()
    m = np.zeros((64, 64), bool); m[10:20, 10:20] = True; c._set_sel(m)
    c.transform(); _drag(c, (20, 20), (40, 40))
    now = c._cur_drawing().arr
    assert tuple(now[25, 25]) == RED and now[..., 3].astype(bool).sum() >= 880
    c.finish_transform(); c.undo(); assert (c._cur_drawing().arr == before).all()
    c._set_sel(m); c.transform(); _drag(c, (15, 15), (45, 45)); c.finish_transform(False)
    assert (c._cur_drawing().arr == before).all()


def test_drawing_editor_moves_and_scales_vector_strokes():
    c = AnimCanvas(); c.new_scene(64, 64)
    c.add_layer("vector"); d = c._cur_drawing(create=True)
    d.strokes.append({"pts": [(10, 10, 1.0), (20, 20, .5)], "color": RED, "width": 2.0, "closed": False, "fill": None})
    c.transform(); _drag(c, (20, 20), (40, 40))
    s = c._cur_drawing().strokes[0]
    assert s["pts"][0][:2] == pytest.approx((10, 10)) and s["pts"][1] == pytest.approx((40, 40, .5)) and s["width"] == pytest.approx(6)
    c.finish_transform(); c.undo()
    assert c._cur_drawing().strokes[0]["pts"][1][:2] == (20, 20)
