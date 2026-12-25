"""Carpeta de una mascota de teclado: un dibujo por tecla, las piezas del mando y dónde se marca el teclado."""
from PIL import Image

from animalinux import folderimport, tips
from animalinux.core import counter


def _png(path, box=(4, 4, 12, 12), color=(200, 80, 60, 255), size=(32, 32)):
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGBA", size)
    im.paste(color, box)
    im.save(path)


def test_folder_with_a_drawing_per_key_needs_no_corners(library, tmp_path):
    src = tmp_path / "gato"
    _png(src / "default" / "frame_0000.png")
    for k in ("KeyQ", "KeyW", "Space"):
        _png(src / "keys" / f"{k}.png")
    aid, avisos = folderimport.import_folder(library, src)
    anim = library.animations[aid]
    assert anim["mode"] == "counter" and anim["key_images"] == ["KeyQ", "KeyW", "Space"]
    assert counter.missing(anim) is None and not avisos


def test_gamepad_pieces_are_known(library, tmp_path):
    src = tmp_path / "gato"
    _png(src / "default" / "frame_0000.png")
    for p in ("paw", "mouse", "gamepad", "stick", "pad_left", "pad_right", "paw_idle_left"):
        for i in (0, 1):
            _png(src / p / f"frame_{i:04d}.png")
    _aid, avisos = folderimport.import_folder(library, src)
    assert not avisos


def test_every_piece_in_the_menu_has_its_own_advice():
    from animalinux.editors.keydraw import COUNTER_MENU
    assert set(counter.PAD_LAYERS) <= set(COUNTER_MENU) and {"key", "click"} <= set(COUNTER_MENU)
    assert not [n for n in COUNTER_MENU if n not in tips.TIPS]
