"""
Librería de animaciones: guarda en library.json los metadatos de cada
animación importada y su estado en el escritorio (visible, posición, velocidad).

Estructura del JSON:
{
  "config": { "default_fps": 12 },
  "animations": {
     "<id>": {
        "id": "...",
        "name": "Theresa",
        "frame_count": 24,
        "width": 200, "height": 260,
        "fps": 12,                 # velocidad propia de esta animación
        "on_desktop": true,        # si se muestra ahora mismo
        "x": 100, "y": 400,        # posición en pantalla
        "scale": 1.0
     }, ...
  }
}
Los frames .png viven en  DATA_DIR/animations/<id>/frame_0000.png ...
"""
import json
import locale
import os
import shutil
import threading
import uuid
from .. import paths


def _read_text(path):
    """Siempre UTF-8. Hasta 0.8.8 en Windows se guardaba con la codificación
    del sistema (cp1252…): esas bibliotecas se siguen pudiendo leer."""
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode(locale.getpreferredencoding(False), errors="replace")


class Library:
    def __init__(self):
        self._lock = threading.Lock()     # las importaciones guardan desde otro hilo
        self.config = {"default_fps": 12}
        self.animations = {}
        self.load()

    # ---------- persistencia ----------
    def load(self):
        paths.ensure_dirs()
        if paths.LIBRARY_FILE.exists():
            try:
                data = json.loads(paths.insist(lambda: _read_text(paths.LIBRARY_FILE)))
                if not isinstance(data, dict) or not isinstance(data.get("animations", {}), dict):
                    raise ValueError("library.json con forma inesperada")
                self.config = data.get("config", self.config)
                if not isinstance(self.config, dict):
                    self.config = {}
                self.animations = data.get("animations", {})
                # 0.7.0–0.8.1.4 fijaban las sin vida a un escritorio; ahora
                # todas se ven en todos: se borra esa fijación vieja
                pinned = [a for a in self.animations.values() if a.pop("workspace", None)]
                if pinned:
                    self.save()
            except (ValueError, OSError, AttributeError):
                # archivo corrupto: empezamos limpio sin romper la app, pero
                # SIN perderlo: se aparta una copia (el próximo save lo pisaría)
                self.animations = {}
                try:
                    import time
                    bak = paths.LIBRARY_FILE.with_name(
                        f"library.json.corrupto-{time.strftime('%Y%m%d-%H%M%S')}")
                    paths.LIBRARY_FILE.replace(bak)
                except OSError:
                    pass

    def save(self):
        paths.ensure_dirs()
        # temporal propio de cada proceso e hilo: con un nombre fijo, dos
        # guardados a la vez se lo quitaban y library.json quedaba a medias
        tmp = paths.LIBRARY_FILE.with_name(
            f"{paths.LIBRARY_FILE.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        with self._lock:
            # copia: otro hilo puede añadir una mascota mientras se escribe
            data = {"config": dict(self.config),
                    "animations": {k: dict(v) for k, v in list(self.animations.items())}}
            text = json.dumps(data, indent=2, ensure_ascii=False)
            try:
                tmp.write_bytes(text.encode("utf-8", "replace"))
                paths.swap_in(tmp, paths.LIBRARY_FILE)  # escritura atómica
            finally:
                tmp.unlink(missing_ok=True)

    # ---------- operaciones ----------
    def new_id(self):
        return uuid.uuid4().hex[:12]

    def add(self, anim_id, name, frame_count, width, height):
        self.animations[anim_id] = {
            "id": anim_id,
            "name": name,
            "frame_count": frame_count,
            "width": width,
            "height": height,
            "fps": self.config.get("default_fps", 12),
            "mode": "gif",        # "gif" = quieta | "life" = camina/idle sola
            "author": "",
            "poses": ["default"],
            "on_desktop": False,
            "x": 100,
            "y": 100,
            "scale": 1.0,
        }
        self.save()

    def remove(self, anim_id):
        self.animations.pop(anim_id, None)
        # borrar los frames del disco (incluye subcarpetas de poses: walk/,
        # greet/, kiss/... rmtree en vez de iterdir+unlink porque este
        # último no borra directorios y cortaba la función a mitad de
        # camino con IsADirectoryError, dejando el borrado sin guardar)
        d = paths.ANIMATIONS_DIR / anim_id
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
        self.save()

    def update(self, anim_id, **kwargs):
        if anim_id in self.animations:
            self.animations[anim_id].update(kwargs)
            self.save()

    def frames_dir(self, anim_id):
        return paths.ANIMATIONS_DIR / anim_id

    def active(self):
        """Animaciones marcadas para mostrarse en el escritorio."""
        return [a for a in self.animations.values() if a.get("on_desktop")]
