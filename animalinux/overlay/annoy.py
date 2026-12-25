"""
«¡Ya me molestaste mucho, me voy!»: si le das muchísimos clics seguidos a una
mascota (más allá de enojarse y agarrarte el mouse), se enoja de verdad, lo
dice en un globo, se va caminando hasta el borde (o se desvanece, si no
camina) y se desactiva. Para que vuelva hay que encenderla otra vez en el
panel. Se puede apagar en Compañía («Si la molestas mucho, se va»).

  annoy_click()   cuenta un clic sobre la mascota. True si ya se va.
"""
import random
import time
from collections import deque

from gi.repository import GLib

from ..i18n import N_, tr
from ..mainloop import on_main
from .clock import Clock

ANNOY_CLICKS = 10        # tantos clics…
ANNOY_WINDOW_S = 6.0     # …en tantos segundos = demasiado
LEAVE_WALK_MAX_S = 7.0   # si no llega al borde en este rato, se desvanece igual
FADE_MS = 40

LEAVE_LINES = (
    N_("¡Ya me molestaste mucho! Me voy 😤"),
    N_("¡Basta de clics! Me voy de aquí 😠"),
    N_("¡Uf, qué pesado! Adiós 💢"),
    N_("¡No me toques más! Me voy 😤"),
)


class AnnoyMixin:
    _annoy = None
    _leaving = False
    _fading = False
    _fade_id = None

    def _annoy_enabled(self):
        try:
            from ..core.companion import cfg
            return bool(cfg("annoy_leave"))
        except Exception:  # noqa: BLE001
            return True

    def annoy_click(self):
        if self._leaving:
            return True
        if self.mode == "toy":
            return False
        now = time.monotonic()
        if self._annoy is None:
            self._annoy = deque()
        self._annoy.append(now)
        while self._annoy and now - self._annoy[0] > ANNOY_WINDOW_S:
            self._annoy.popleft()
        if len(self._annoy) >= ANNOY_CLICKS and self._annoy_enabled():
            self.leave_angry()
            return True
        return False

    def leave_angry(self):
        """Se enoja de verdad y se va."""
        if self._leaving:
            return
        self._leaving = True
        if getattr(self, "_grabbing", False) or getattr(self, "_grab_ttl", 0) > 0:
            self._grab_ttl = 0
            self._grabbing = False
            try:
                self._end_grab_restore()
            except Exception:  # noqa: BLE001
                pass
        self.say(tr(random.choice(LEAVE_LINES)), 8)
        if self._has_pose("angry"):
            self._set_pose("angry") if self.mode == "life" else self._force_pose("angry")
        if self.mode == "life":
            # se da la vuelta y se va caminando (rápido, ofendida) al borde
            # más cercano; ver el estado "leave" en overlay/companion.py
            cx = self.center_x()
            self._leave_x = self._x_lo() if cx < self._screen_w / 2 else self._x_hi()
            self._state = "leave"
            self._chase_ttl = 10_000
            self._speed = max(2, round(7 * self._phys_k))
            GLib.timeout_add(1300, self._leave_walk_pose)
            GLib.timeout_add(int(LEAVE_WALK_MAX_S * 1000), self._leave_fade)
        else:
            self._gif_bop(1.6, 1)
            GLib.timeout_add(1800, self._leave_fade)

    def _force_pose(self, name):
        frames = self._frames_for(name)
        if frames:
            self._pose, self._index = name, 0
            self._paintable.set_texture(frames[0])

    def _leave_walk_pose(self):
        if self._leaving and self._state == "leave":
            self._set_pose(self._pose_or("walk"))
        return False

    def _leave_fade(self):
        """Se desvanece y queda desactivada (hay que encenderla en el panel)."""
        if self._fading:
            return False
        self._fading = True
        self._fade_a = 1.0
        self._fade_id = Clock.get().every(FADE_MS, self._fade_tick)
        return False

    def _fade_tick(self):
        self._fade_a -= 0.06
        try:
            self.picture.set_opacity(max(0.0, self._fade_a))
        except Exception:  # noqa: BLE001
            pass
        if self._fade_a > 0:
            return True
        self._fade_id = None
        aid = self.anim.get("id")
        app = self._app
        on_main(app.pet_left, aid)
        return False
