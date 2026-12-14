"""
El ritmo de tu trabajo: convierte «tocó una tecla» y «hizo clic» en lo que
hacen las mascotas. Sin GTK (se prueba solo); core/companion.py lo conecta.

Teclado — las mascotas te acompañan mientras escribes:
  · cada tecla es un «compás»: dejan de pasear, te miran y asienten (cada
    una un poquito desfasada, como un coro);
  · el nivel sube con tu velocidad: 0 tranquilo, 1 con ganas, 2 «en racha»
    (bailan con su pose dance si la dibujaste);
  · si llevas un buen rato escribiendo sin parar, una te anima con un globo;
  · al parar, se quedan mirándote un momento y vuelven a lo suyo;
  · si vuelves tras un rato lejos del teclado, una se estira y te saluda.
Clics:
  · un clic: miran hacia donde hiciste clic;
  · muchos clics seguidos: la más cercana salta a perseguir el cursor.

Nada de esto sabe qué tecla tocaste: solo cuántas y cuándo.
"""
from collections import deque

from ..i18n import N_

WINDOW_S = 2.0          # ventana para medir la velocidad
CALM, LIVELY, STREAK = 0, 1, 2
LIVELY_KPS = 3.0        # teclas por segundo
STREAK_KPS = 6.0
GAP_S = 3.0             # más que esto sin teclas corta la racha
PAUSE_S = 1.2           # tras esto sin teclas, «pararon»
AWAY_S = 5 * 60         # tanto sin tocar nada = estabas lejos
MILESTONES_S = (60, 4 * 60, 10 * 60, 20 * 60, 40 * 60)
CHEER_COOLDOWN_S = 120
GLANCE_EVERY_S = 0.35
FRENZY_CLICKS, FRENZY_WINDOW_S, FRENZY_COOLDOWN_S = 5, 1.6, 5.0

CHEERS = (
    N_("¡Vas volando!"), N_("¡Qué ritmo!"), N_("¡Sigue así!"), N_("¡Eso, eso!"),
    N_("¡Imparable!"), N_("Te estoy echando porras ✨"), N_("¡Qué concentración!"),
    N_("¡Tú puedes!"),
)
LONG_CHEERS = (
    N_("¡Llevas un buen rato! ¿Un sorbito de agua? 💧"),
    N_("¡Cuánto trabajo! Estira la espalda un momento 🙆"),
    N_("¡Qué racha! Acuérdate de parpadear 👀"),
)
WELCOME = (
    N_("¡Volviste! 👋"), N_("¡Hola otra vez!"), N_("Te estaba esperando…"),
    N_("¡A seguir!"),
)


class Rhythm:
    def __init__(self, now=0.0):
        self.keys = deque()            # instantes de las últimas teclas
        self.last_key = None
        self.last_input = now
        self.streak_from = None        # inicio de la racha de escritura
        self.milestone = 0             # hitos ya celebrados en esta racha
        self.cheer_at = -1e9
        self.paused = True
        self.clicks = deque()
        self.glance_at = -1e9
        self.frenzy_at = -1e9
        self.beat = 0                  # nº de compás (alterna el lado del cabeceo)

    # ── teclado ──────────────────────────────────────────────────────────
    def level(self, now):
        while self.keys and now - self.keys[0] > WINDOW_S:
            self.keys.popleft()
        kps = len(self.keys) / WINDOW_S
        return STREAK if kps >= STREAK_KPS else (LIVELY if kps >= LIVELY_KPS else CALM)

    def on_keys(self, now, n=1):
        """Llegaron n teclas. Devuelve acciones:
        ("beat", nivel, lado) · ("welcome", frase) · ("cheer", frase)."""
        acts = []
        if now - self.last_input > AWAY_S:
            acts.append(("welcome", WELCOME))
        if self.last_key is None or now - self.last_key > GAP_S:
            self.streak_from = now
            self.milestone = 0
        self.last_key = self.last_input = now
        self.paused = False
        for _ in range(min(n, 20)):
            self.keys.append(now)
        lvl = self.level(now)
        self.beat += 1
        acts.append(("beat", lvl, 1 if self.beat % 2 else -1))
        typed = now - self.streak_from
        if (self.milestone < len(MILESTONES_S) and typed >= MILESTONES_S[self.milestone]):
            pool = LONG_CHEERS if self.milestone >= 2 else CHEERS
            self.milestone += 1
            if now - self.cheer_at >= CHEER_COOLDOWN_S:
                self.cheer_at = now
                acts.append(("cheer", pool))
        return acts

    def tick(self, now):
        """Llamar seguido (4/s). ("pause",) una vez cuando dejas de escribir."""
        if not self.paused and self.last_key is not None and now - self.last_key > PAUSE_S:
            self.paused = True
            self.keys.clear()
            return [("pause",)]
        return []

    def typing(self, now):
        return self.last_key is not None and now - self.last_key <= PAUSE_S

    # ── clics ────────────────────────────────────────────────────────────
    def on_click(self, now, button):
        """("glance", botón) · ("frenzy",)."""
        acts = []
        if now - self.last_input > AWAY_S:
            acts.append(("welcome", WELCOME))
        self.last_input = now
        self.clicks.append(now)
        while self.clicks and now - self.clicks[0] > FRENZY_WINDOW_S:
            self.clicks.popleft()
        if len(self.clicks) >= FRENZY_CLICKS and now - self.frenzy_at >= FRENZY_COOLDOWN_S:
            self.frenzy_at = now
            self.clicks.clear()
            acts.append(("frenzy",))
        elif now - self.glance_at >= GLANCE_EVERY_S:
            self.glance_at = now
            acts.append(("glance", button))
        return acts
