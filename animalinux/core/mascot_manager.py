"""
Gestor de mascotas (CRUD del escritorio).

Extrae de app.py toda la lógica de crear / mostrar / ocultar / reescalar /
recargar mascotas y de generar sus poses. AnimaApp mantiene la API pública
(set_mascot_*, reload_mascot, register_pose…) delegando aquí, así el resto de
módulos no cambia.

El manager NO crea bucles GTK ni bandeja: solo gestiona las ventanas overlay
(MascotWindow) y los datos de la librería.
"""
from gi.repository import GLib

from ..backends import current as backend
from ..overlay import MascotWindow


class MascotManager:
    def __init__(self, app):
        self.app = app
        self.library = app.library
        self.mascots = {}          # anim_id -> MascotWindow
        self.toys = {}             # id -> MascotWindow en modo "toy"
        self._toy_n = 0
        self.hidden = False        # modo no molestar: todo oculto
        # Idea 5: plataformas = bordes superiores de las ventanas abiertas
        # (coords GLOBALES de Hyprland). Las mascotas se suben/caminan por ellas.
        # Se refresca en segundo plano para no bloquear el bucle GTK.
        self.platforms = []
        self._platforms_busy = False
        # Modo GNOME: las mascotas Con vida las dibuja la extensión de GNOME Shell
        # (ver backends/linux/gnome_shell.py). Aquí solo se lleva la lista.
        self.shell_mode = False
        self.shell = {}            # anim_id -> rev (recarga de poses)

    # ---------- modo GNOME (extensión de GNOME Shell) ----------
    def init_shell(self):
        """Decide al arrancar si las mascotas Con vida van por la extensión."""
        if backend.NAME != "linux":
            return "off"
        from ..backends.linux import gnome_shell
        try:
            status = gnome_shell.ensure()
        except Exception:  # noqa: BLE001 — nunca impedir que arranquen las mascotas
            status = "off"
        self.shell_mode = status == "active"
        if self.shell_mode:
            self._sync_shell()                 # lista vacía hasta que se restauren
            GLib.timeout_add_seconds(20, self._shell_watch)
        return status

    def _use_shell(self, anim):
        return self.shell_mode and anim.get("mode", "life") == "life"

    def _sync_shell(self):
        if not self.shell_mode:
            return
        from ..backends.linux import gnome_shell
        pets = []
        for aid, rev in self.shell.items():
            a = self.library.animations.get(aid, {})
            pets.append({"id": aid, "scale": float(a.get("scale", 1.0)),
                         "fps": int(a.get("fps", 8)), "rev": rev})
        try:
            gnome_shell.write_sync(pets, self.hidden)
        except OSError:
            pass

    def _shell_watch(self):
        """Si el usuario apaga la extensión desde GNOME, volver a las ventanas."""
        if not self.shell_mode:
            return False
        from ..backends.linux import gnome_shell
        if gnome_shell.is_active() or not gnome_shell.info():
            # sin respuesta del shell (p.ej. reiniciándose): no tocar nada
            return True
        self.leave_shell()
        return False

    def leave_shell(self):
        """Pasar las mascotas de la extensión a ventanas normales."""
        ids = list(self.shell)
        self.shell.clear()
        self._sync_shell()
        self.shell_mode = False
        for aid in ids:
            anim = self.library.animations.get(aid)
            if anim:
                self.spawn(anim)

    def enter_shell(self):
        """Pasar las mascotas Con vida de ventanas a la extensión (si está activa)."""
        status = self.init_shell()
        if not self.shell_mode:
            return status
        for aid, win in list(self.mascots.items()):
            if win.mode == "life":
                self.mascots.pop(aid)
                win.destroy_window()
                self.shell[aid] = 0
        self._sync_shell()
        return status

    # ---------- plataformas (andar por ventanas) ----------
    def start_platform_watch(self, interval_ms=1500):
        GLib.timeout_add(interval_ms, self._refresh_platforms)
        self._refresh_platforms()

    def _refresh_platforms(self):
        # las plataformas solo las usa el modo Vida (andar/trepar por
        # bordes de ventana); sin ninguna mascota en ese modo, consultarlas
        # cada tick es gasto puro (wakeups constantes, malo para batería).
        if not self._platforms_busy and (self.toys or any(
                w.mode == "life" for w in self.mascots.values())):
            self._platforms_busy = True
            backend.platforms_async(self._on_platforms)
        return True   # seguir repitiendo

    def _on_platforms(self, plats):
        """Llamado por el backend en el hilo principal."""
        if plats is not None:
            self.platforms = plats
        self._platforms_busy = False
        return False

    # ---------- escritorios ----------
    # Las mascotas CON VIDA te acompañan a todos los escritorios. Las SIN VIDA
    # (GIF quietos) se quedan en el escritorio donde las pusiste: al cambiar
    # de escritorio se esconden y al volver reaparecen en su sitio.
    def start_floor_watch(self):
        """Si aparece, se mueve o desaparece una barra (Waybar, Quickshell,
        panel de KDE...), mover el suelo y las paredes de las mascotas. KDE
        avisa solo; en el resto se vuelve a medir cada pocos segundos (la
        medida es una consulta barata al compositor, con caché)."""
        if backend.NAME != "linux":
            return
        from ..backends.linux import kwin
        if kwin.active():
            kwin.bridge().on_area(self._on_area)
        else:
            from gi.repository import GLib
            GLib.timeout_add_seconds(6, self._area_tick)

    def _area_tick(self):
        if not self.hidden:
            self._on_area()
        return True

    def _on_area(self):
        for win in list(self.mascots.values()) + list(self.toys.values()):
            if hasattr(win, "refresh_floor_gap"):
                win.refresh_floor_gap()

    # ---------- ciclo de vida de las ventanas ----------
    def spawn(self, anim):
        if anim["id"] in self.mascots or anim["id"] in self.shell:
            return
        if self._use_shell(anim):
            self.shell[anim["id"]] = 0
            self._sync_shell()
            return
        frames_dir = self.library.frames_dir(anim["id"])
        win = MascotWindow(self.app, anim, frames_dir, on_moved=self.on_moved)
        self.mascots[anim["id"]] = win
        win.start()
        if self.hidden:
            win.set_paused(True)
            win.set_visible(False)
        comp = getattr(self.app, "companion", None)
        if comp is not None:
            win.set_mood(comp.mood_now())
        if self.hidden:
            win.set_paused(True)
            win.set_visible(False)
        # hay un partido: si no juega, no se ve hasta que termine
        from .. import sports
        m = sports.current()
        if m is not None and not m.over and all(p.win is not win for p in m.players):
            win.set_paused(True)
            win.set_visible(False)
            m.benched.append(win)
        if win.mode == "counter":
            self._input_changed()

    def _input_changed(self):
        """Una Contador apareció/se fue: el director decide si escuchar el
        teclado/mouse (solo mientras alguna lo use)."""
        comp = getattr(self.app, "companion", None)
        if comp is not None:
            try:
                comp.apply_input()
            except Exception:  # noqa: BLE001
                pass

    # ---------- juguetes ----------
    def spawn_toy(self, kind="ball"):
        from pathlib import Path
        if kind not in ("ball", "yarn"):
            kind = "ball"
        frames = Path(__file__).resolve().parent.parent / "ui" / "assets" / "toys" / kind
        if not (frames / "frame_0000.png").exists():
            return None
        self._toy_n += 1
        tid = f"toy-{kind}-{self._toy_n}"
        # aparece arriba, cerca de una mascota (o en el centro)
        x = 400
        if self.mascots:
            w = next(iter(self.mascots.values()))
            x = int(w.center_x())
        anim = {"id": tid, "name": kind, "toy": kind, "mode": "toy",
                "width": 48, "height": 48, "scale": 1.0, "fps": 1,
                "x": x, "y": 60}
        win = MascotWindow(self.app, anim, frames, on_moved=None)
        self.toys[tid] = win
        win.start()
        if self.hidden:
            win.set_paused(True)
            win.set_visible(False)
        return win

    def remove_toy(self, tid):
        win = self.toys.pop(tid, None)
        if win is not None:
            win.destroy_window()
        return False

    def set_hidden_all(self, hidden):
        """No molestar: esconde (y duerme del todo) mascotas y juguetes."""
        self.hidden = hidden
        for win in list(self.mascots.values()) + list(self.toys.values()):
            win.set_paused(hidden)
            win.set_visible(not hidden)
        self._sync_shell()

    def on_moved(self, anim_id, x, y):
        self.library.update(anim_id, x=x, y=y)

    def set_visible(self, anim_id, visible):
        if visible:
            anim = self.library.animations.get(anim_id)
            if anim:
                self.spawn(anim)
        else:
            if self.shell.pop(anim_id, None) is not None:
                self._sync_shell()
            win = self.mascots.pop(anim_id, None)
            if win:
                win.destroy_window()
                if win.mode == "counter":
                    self._input_changed()


    def set_fps(self, anim_id, fps):
        if anim_id in self.shell:
            self._sync_shell()             # la librería ya tiene el valor nuevo
        win = self.mascots.get(anim_id)
        if win:
            win.set_fps(fps)

    def set_scale(self, anim_id, scale):
        if anim_id in self.shell:
            self._sync_shell()
        win = self.mascots.get(anim_id)
        if win:
            win.set_scale(scale)

    def set_mode(self, anim_id, mode):
        # cambia quién la dibuja (extensión ↔ ventana): recrearla
        anim = self.library.animations.get(anim_id)
        in_shell = anim_id in self.shell
        if anim is not None and (in_shell or anim_id in self.mascots) and \
                in_shell != self._use_shell({**anim, "mode": mode}):
            self.set_visible(anim_id, False)
            self.spawn({**anim, "mode": mode})
            self._input_changed()
            return
        win = self.mascots.get(anim_id)
        if win:
            win.set_mode(mode)
            self._input_changed()

    def reload(self, anim_id):
        """Recrea la ventana para que cargue las nuevas poses."""
        if anim_id in self.shell:
            self.shell[anim_id] += 1           # la extensión recarga sus poses
            self._sync_shell()
            return
        if anim_id in self.mascots:
            self.set_visible(anim_id, False)
            anim = self.library.animations.get(anim_id)
            if anim:
                self.spawn(anim)

    def pause_all(self, active):
        if self.hidden:
            return
        for win in list(self.mascots.values()) + list(self.toys.values()):
            if win.get_visible():          # las de otro escritorio siguen dormidas
                win.set_paused(active)

    def check_proximity(self):
        """Saludo entre mascotas que se cruzan (modo Vida). Idea 7: se miran,
        se saludan y luego se ALEJAN (meet) para no quedarse pegadas/trabadas."""
        life = [w for w in self.mascots.values() if w.mode == "life"]
        if len(life) < 2:
            return True
        for i in range(len(life)):
            for j in range(i + 1, len(life)):
                a, b = life[i], life[j]
                if abs(a.center_x() - b.center_x()) < 90:
                    a.meet(b.center_x())
                    b.meet(a.center_x())
        return True

    def destroy_all(self):
        for win in list(self.mascots.values()) + list(self.toys.values()):
            win.destroy_window()
        self.mascots.clear()
        self.toys.clear()
        if self.shell:
            self.shell.clear()
            self._sync_shell()                 # al cerrar la app se van también

    def register_pose(self, anim_id, pose, fps=None):
        anim = self.library.animations.get(anim_id, {})
        poses = anim.get("poses", ["default"])
        if pose not in poses:
            poses = poses + [pose]
        kw = {"poses": poses}
        if fps:
            kw["fps"] = fps
        self.library.update(anim_id, **kw)
        self.reload(anim_id)
