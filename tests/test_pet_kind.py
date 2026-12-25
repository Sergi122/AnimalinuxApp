"""El tipo de una mascota al crearla: lo que se elige en «Crear» es lo que sale."""
from types import SimpleNamespace

from animalinux.core.mascot_manager import MascotManager


class Library:
    def __init__(self, **anim):
        self.animations = {"a": anim}

    def update(self, key, **kw):
        self.animations[key].update(kw)


def _add(pose, **anim):
    m = SimpleNamespace(library=Library(**anim), reload=lambda _a: None)
    MascotManager.register_pose(m, "a", pose)
    return m.library.animations["a"]["mode"]


def test_a_gif_with_more_movements_comes_alive():
    assert _add("walk", mode="gif", poses=["default"]) == "life"
    assert _add("key", mode="gif", poses=["default"]) == "counter"
    assert _add("default", mode="gif", poses=["default"]) == "gif"


def test_the_chosen_kind_stays():
    assert _add("paw", mode="counter", poses=["default"]) == "counter"
    assert _add("walk", mode="life", poses=["default"]) == "life"
