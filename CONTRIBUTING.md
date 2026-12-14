# Contributing to AnimaLinux

Thanks for wanting to help! [Español abajo](#en-español).

## The easiest way: make a pet

1. Open AnimaLinux → **New living animation** → **Pixel art** (or **Free drawing**).
2. Draw at least `default` and `walk`; the [poses guide](docs/poses.md) lists all 15
   and when each one is used.
3. Export it as `.alpack` (pet menu → **Export**) and upload it to the
   [community catalog](https://animalinux-community.web.app).

Pets in the catalog must be your own work (or have a license that allows sharing).
Please don't upload characters from games, anime or other brands.

## Code

- Python 3.10+, GTK 4. Run from the repo with `python -m animalinux --show`.
- Tests: `python -m pytest tests` (they don't open windows).
- Layout:
  - `animalinux/overlay/` the pet windows (layer-shell on Wayland, X11/EWMH elsewhere)
  - `animalinux/core/` behaviour that doesn't draw: companion director, rhythm, input, autostart…
  - `animalinux/editors/` pixel and animation editors
  - `animalinux/ui/` main window and dialogs
  - `animalinux/sports/` the five sports
  - `animalinux/backends/` Linux and Windows specifics
- UI text is written in Spanish and translated with `tr()`; add the translations
  to `animalinux/i18n_data.py` (a test checks every string has all 6).
- Keep commits small and describe *why* in the message.

Issues labelled [good first issue](https://github.com/Sergi122/AnimalinuxApp/labels/good%20first%20issue)
are a good place to start.

---

## En español

La forma más fácil de ayudar es **dibujar una mascota**: **Nueva animación con vida →
Píxel art**, dibuja al menos `default` y `walk` (la [guía de poses](docs/es/poses.md)
explica las 15), expórtala como `.alpack` y súbela al
[catálogo de la comunidad](https://animalinux-community.web.app). Tiene que ser
tuya (o con una licencia que permita compartirla): nada de personajes de juegos,
anime u otras marcas.

Para código: Python 3.10+ y GTK 4, `python -m animalinux --show` desde el repo y
`python -m pytest tests` para las pruebas. Los textos de la interfaz van en español
con `tr()` y sus traducciones en `animalinux/i18n_data.py`.
