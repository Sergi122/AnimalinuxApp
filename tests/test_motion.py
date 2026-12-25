"""El movimiento: pasos que no patinan y animaciones completas sin deformar."""
import pytest

from animalinux.overlay.live_animation import LiveAnimationMixin


class Pet(LiveAnimationMixin):
    def __init__(self, **anim):
        self.anim, self._walk_phase, self._cat_w, self._cat_h = {"scale": 2.0, **anim}, 0.0, 100, 100
        self._paintable, self.sent = self, {}

    def get_scale_factor(self):
        return 1

    def set_squash(self, sx, sy):
        self.sent["squash"] = (sx, sy)

    def set_lean(self, deg):
        self.sent["lean"] = deg

    def set_bob(self, frac):
        self.sent["bob"] = frac


@pytest.mark.parametrize("n", [1, 2, 3, 8, 12])
def test_walk_cycle_is_two_steps_whatever_its_frames(n):
    p, seen = Pet(), []
    for _ in range(90):                       # 90 px = dos pasos de una mascota de 100 px
        seen.append(p._walk_frame(n))
        p._walk_on(1)
    assert sorted(set(seen)) == list(range(n))
    assert seen == sorted(seen)               # una sola vuelta, en orden


def test_walk_distance_comes_from_the_drawing():
    p = Pet(walk_px=24.0)
    p._walk_on(48)                            # 24 px de dibujo a escala 2 = un ciclo
    assert p._walk_phase == pytest.approx(2.0)


def test_drawn_animation_is_never_deformed():
    p = Pet(drawn=True)
    p._pose_body(1.2, 0.8, 9.0, 0.05)
    assert p.sent == {"squash": (1.0, 1.0), "lean": 0.0, "bob": 0.0}
    p = Pet()
    p._pose_body(1.2, 0.8, 9.0, 0.05)
    assert p.sent["squash"] != (1.0, 1.0)
