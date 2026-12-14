"""
Lo que hace en pantalla una mascota «Contador» (ver core/counter.py).

  counter_hit(tipo, lado, tecla)  tocaste una tecla ("key") o hiciste clic
      ("click"): pasa a esa pose y AVANZA UN CUADRO por pulsación. Si dejas de
      pulsar, la pose termina de reproducirse sola y vuelve a «default». Así
      un gato con dos cuadros en «key» (pata izquierda / pata derecha) teclea
      a tu ritmo, y un «click» de varios cuadros (la pata baja, el ratón huye)
      se ve entero con un solo clic.
  counter_show(teclas, clics)     cartelito con el conteo de hoy (y, un
      instante, la tecla que pulsaste).

Usa SOLO las poses que dibujó el autor; la app no inventa cuadros. Si le falta
la pose, cuenta igual y da un saltito (como una GIF).
"""
import time

from gi.repository import GLib

from . import bubble as _bubble

KEY_SHOW_S = 0.9         # cuánto se ve la tecla que pulsaste
CONTINUE_S = 0.8         # si vuelves a pulsar antes de esto, sigue desde el cuadro siguiente


class CounterMixin:
    _hit_next = None         # pose -> siguiente cuadro
    _hit_at = None           # pose -> instante de la última pulsación
    _space_alt = 1
    _counter_text = None
    _counter_key = None
    _counter_key_id = 0
    _counter_vals = (0, 0)

    def _counter_pose(self, kind, side):
        if kind == "click":
            return "click" if self._has_pose("click") else None
        if side == 0 and self._has_pose("key_left") and self._has_pose("key_right"):
            self._space_alt = -self._space_alt      # el espacio: una pata y luego la otra
            side = self._space_alt
        if side < 0 and self._has_pose("key_left"):
            return "key_left"
        if side > 0 and self._has_pose("key_right"):
            return "key_right"
        if self._has_pose("key"):
            return "key"
        for p in ("key_left", "key_right"):
            if self._has_pose(p):
                return p
        return None

    def counter_hit(self, kind, side=0, label=None):
        if self._paused or self._dragging or getattr(self, "_leaving", False):
            return
        if label and self.anim.get("show_key", True):
            self._counter_key = label
            if self._counter_key_id:
                GLib.source_remove(self._counter_key_id)
            self._counter_key_id = GLib.timeout_add(int(KEY_SHOW_S * 1000), self._counter_key_off)
            self._counter_render()
        pose = self._counter_pose(kind, side)
        frames = self._frames_for(pose) if pose else []
        if not frames:
            self._gif_bop(0.6, side or 1)          # sin su pose: al menos un saltito
            return
        if self._hit_next is None:
            self._hit_next, self._hit_at = {}, {}
        now = time.monotonic()
        n = len(frames)
        if self._pose == pose:
            idx = (self._index + 1) % n
        elif now - self._hit_at.get(pose, -1e9) < CONTINUE_S:
            idx = self._hit_next.get(pose, 0) % n
        else:
            idx = 0
        self._pose = pose
        self._index = idx
        self._hit_next[pose] = (idx + 1) % n
        self._hit_at[pose] = now
        self._paintable.set_texture(frames[idx])
        self._schedule_anim()          # el cuadro se ve un tick entero antes de seguir

    def _counter_tick(self, frames):
        """Gancho de _anim_tick. True si manejó el cuadro."""
        if self._pose == "default":
            return False
        nxt = self._index + 1
        if nxt < len(frames):
            self._index = nxt
            self._paintable.set_texture(frames[nxt])
            return True
        # terminó la pose: vuelve a quieta
        if self._hit_next is not None:
            self._hit_next[self._pose] = 0
        self._pose = "default"
        self._index = 0
        base = self._frames_for("default")
        if base:
            self._paintable.set_texture(base[0])
        return True

    # ── el cartelito ─────────────────────────────────────────────────────
    def counter_show(self, keys, clicks):
        from ..core import counter as _c
        self._counter_vals = (keys, clicks)
        text = _c.sign_text(_c.resources(self.anim), keys, clicks)
        if text != self._counter_text:
            self._counter_text = text
            self._counter_render()

    def _counter_key_off(self):
        self._counter_key_id = 0
        self._counter_key = None
        self._counter_render()
        return False

    def _counter_render(self):
        if self.mode != "counter" or self._counter_text is None:
            return
        self._sign_text = None
        self._sign_bubble = _bubble.render_counter(
            self._counter_text, self._counter_key if self.anim.get("show_key", True) else None)
        if self._say_bubble is None:
            self._show_bubble(self._sign_bubble)

    def counter_off(self):
        """Dejó de ser Contador (cambió de tipo): quita el cartel."""
        self._counter_text = self._counter_key = None
        self._sign_bubble = None
        if self._say_bubble is None:
            self._show_bubble(None)
