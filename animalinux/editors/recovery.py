"""Copia automática de lo que se está dibujando.

Cada poco, si hay cambios, el editor guarda una copia en la carpeta de datos, y
la borra al cerrarse. Si la app o el equipo se apagan de golpe, la copia sigue
ahí y al volver a abrir el editor se ofrece recuperarla."""
import json
import time
import uuid

from gi.repository import GLib, Gtk

from .. import paths
from ..i18n import tr

EVERY = 30                      # segundos
KEEP_DAYS = 30
_ours = set()                   # las de los editores abiertos ahora


def folder():
    return paths.DATA_DIR / "recover"


def orphans(kind):
    """Copias que dejó un editor que no llegó a cerrarse, la más nueva primero."""
    found = []
    for f in folder().glob(f"{kind}-*.json"):
        data = next(iter(f.parent.glob(f.stem + ".data")), None)
        if f.stem in _ours: continue
        try:
            old = time.time() - f.stat().st_mtime > KEEP_DAYS * 86400
            if data is None or old:
                discard(f); continue
            info = json.loads(f.read_text(encoding="utf-8"))
            found.append((f.stat().st_mtime, f, data, info if isinstance(info, dict) else {}))
        except (OSError, ValueError):
            discard(f)
    return sorted(found, key=lambda t: -t[0])


def discard(f):
    for p in (f, f.with_suffix(".data")):
        try: p.unlink(missing_ok=True)
        except OSError: pass


class Backup:
    """`save(ruta)` y `load(ruta) → bool` son los del editor; `stamp()` cambia con
    cada edición (None: todavía no hay nada que perder)."""

    def __init__(self, win, kind, save, load, stamp, info, restore):
        self.win, self.kind = win, kind
        self._save, self._load, self._stamp, self._info, self._restore = save, load, stamp, info, restore
        name = f"{kind}-{uuid.uuid4().hex[:12]}"
        _ours.add(name)
        self.path = folder() / (name + ".json")
        self._mark = stamp()
        self._id = GLib.timeout_add_seconds(EVERY, self._tick)

    def _tick(self):
        now = self._stamp()
        if now is not None and now != self._mark and not getattr(self.win.canvas, "_drawing", False):
            self.write()
        return True

    def write(self):
        mark = self._stamp()
        try:
            folder().mkdir(parents=True, exist_ok=True)
            data, tmp = self.path.with_suffix(".data"), self.path.with_suffix(".tmp")
            self._save(str(tmp)); paths.swap_in(tmp, data)
            self.path.write_text(json.dumps(self._info()), encoding="utf-8")
            self._mark = mark
        except (OSError, ValueError) as e:
            print(f"[copia automática] {e}")

    def close(self):
        """El editor se cierra como es debido: la copia ya no hace falta."""
        if self._id: GLib.source_remove(self._id); self._id = None
        discard(self.path); _ours.discard(self.path.stem)

    def offer(self, otherwise):
        """Ofrece la copia perdida, si la hay; si no (o no se quiere), `otherwise`."""
        lost = orphans(self.kind) if self._id else []
        if not lost:
            otherwise()
        else:
            when, f, data, info = lost[0]
            dlg = Gtk.AlertDialog(); dlg.set_message(tr("¿Recuperar lo que estabas dibujando?"))
            dlg.set_detail(tr("El editor se cerró de golpe. Hay una copia de «{name}» del {when}.",
                              name=info.get("name") or info.get("pose") or tr("Sin nombre"),
                              when=time.strftime("%d/%m %H:%M", time.localtime(when))))
            dlg.set_buttons([tr("Ahora no"), tr("Borrar la copia"), tr("Recuperar")])
            dlg.set_cancel_button(0); dlg.set_default_button(2)
            dlg.choose(self.win, None, self._chosen, (f, data, info, otherwise))
        return False

    def _chosen(self, dlg, result, what):
        f, data, info, otherwise = what
        try: idx = dlg.choose_finish(result)
        except GLib.Error: idx = 0
        if idx == 1: discard(f)
        if idx != 2 or not self.recover(f, data, info): otherwise()

    def recover(self, f, data, info):
        if not self._load(str(data)): return False
        self._restore(info)
        self.write()                    # primero la copia nueva, luego fuera la vieja
        discard(f)
        return True
