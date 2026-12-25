"""Duración por fotograma, texto y copia automática de los editores."""
from types import SimpleNamespace

import numpy as np
import pytest

from animalinux import paths
from animalinux.editors import color_tools as ct
from animalinux.editors import recovery
from animalinux.editors.pixel_canvas import PixelCanvas


@pytest.fixture
def canvas():
    c = PixelCanvas(8, 8)
    for _ in range(2): c.new_frame()
    c.go_to(1); c.change_hold(2)
    return c


def test_each_frame_keeps_its_own_duration(canvas):
    c = canvas
    assert [c.hold(i) for i in range(3)] == [1, 3, 1]
    c.duplicate_frame(); assert [c.hold(i) for i in range(4)] == [1, 3, 3, 1]
    c.delete_frame(); c.go_to(1); c.move_frame(1); assert [c.hold(i) for i in range(3)] == [1, 1, 3]
    c.undo(); assert [c.hold(i) for i in range(3)] == [1, 3, 1]
    c.go_to(0); c.change_hold(-1); assert c.hold(0) == 1       # nunca menos de lo normal


def test_durations_survive_aseprite_files(canvas):
    spr = canvas.to_aseprite(100)
    assert spr.durations == [100, 300, 100]
    c = PixelCanvas(8, 8); assert c.load_aseprite(spr)
    assert [c.hold(i) for i in range(3)] == [1, 3, 1]
    spr.durations = [120, 80, 83]                              # sin paso común razonable: manda el más corto
    c.load_aseprite(spr); assert [c.hold(i) for i in range(3)] == [2, 1, 1]


def test_text_has_the_color_and_hard_edges_in_pixel_art():
    from gi.repository import Pango
    font = Pango.FontDescription("Sans Bold 20")
    im = np.array(ct.text_image("Hola\nñ", font, (200, 30, 40, 255), False))
    assert im.shape[0] > 20 and set(np.unique(im[..., 3])) == {0, 255}
    assert (im[im[..., 3] > 0][:, :3] == (200, 30, 40)).all()
    assert im[:, 0, 3].any() and im[0, :, 3].any()             # sin márgenes de sobra
    soft = np.array(ct.text_image("Hola", font, (0, 0, 0, 255), True))
    assert len(np.unique(soft[..., 3])) > 4


@pytest.fixture
def backup(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path)
    made = []

    def make(state):
        def load(path):
            state["text"] = open(path, encoding="utf-8").read(); return True
        b = recovery.Backup(SimpleNamespace(canvas=None), "pixel", lambda p: open(p, "w", encoding="utf-8").write(state["text"]),
                            load, lambda: state["mark"], lambda: {"name": "Gato"}, lambda info: state.update(info=info))
        made.append(b); return b
    yield make
    for b in made: b.close()


def test_backup_only_after_changes_and_gone_when_closed(backup):
    state = {"text": "uno", "mark": None}; b = backup(state)
    b._tick(); assert not list(recovery.folder().glob("*"))
    state["mark"] = 1; b._tick(); assert b.path.exists() and not recovery.orphans("pixel")
    b.close(); assert not list(recovery.folder().glob("*"))


def test_a_crash_leaves_a_copy_that_can_be_recovered(backup):
    old = {"text": "lo de antes", "mark": 1}; b = backup(old); b.write()
    recovery._ours.clear()                                      # la app se cayó y se vuelve a abrir
    new = {"text": "", "mark": None}; b2 = backup(new)
    [(when, f, data, info)] = recovery.orphans("pixel")
    assert b2.recover(f, data, info) and new["text"] == "lo de antes" and new["info"] == {"name": "Gato"}
    assert not f.exists() and b2.path.exists()
    asked = []; b2.offer(lambda: asked.append(1)); assert asked == [1]


def test_broken_or_half_written_copies_are_ignored(backup):
    recovery.folder().mkdir(parents=True)
    (recovery.folder() / "pixel-a.json").write_text("{", encoding="utf-8"); (recovery.folder() / "pixel-a.data").write_text("x")
    (recovery.folder() / "pixel-b.json").write_text("{}", encoding="utf-8")
    assert recovery.orphans("pixel") == [] and not list(recovery.folder().glob("*"))
