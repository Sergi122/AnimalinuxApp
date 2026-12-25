"""Backend Linux: Wayland (wlr-layer-shell, Hyprland/Sway) y X11 (EWMH)."""
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

NAME = "linux"
APP_NAME = "AnimaLinux"   # nombre visible del producto en este sistema
LOGO = "logo.png"         # archivo de ui/assets
FONT = "Sans"             # letra de lo que se dibuja a mano (globos, carteles, tutoriales)
SUBPROCESS_KW = {}                       # sin flags especiales
PIP_EXTRA = ("--break-system-packages",)  # pip --user en distros con PEP 668


# ── rutas (XDG) ─────────────────────────────────────────────────────────────
def _xdg(env, default):
    return Path(os.environ.get(env, str(Path.home() / default)))


def dirs():
    data = _xdg("XDG_DATA_HOME", ".local/share") / "animalinux"
    config = _xdg("XDG_CONFIG_HOME", ".config") / "animalinux"
    rt = os.environ.get("XDG_RUNTIME_DIR")
    if rt:
        runtime = Path(rt) / "animalinux"
    else:   # sin XDG_RUNTIME_DIR: nada de una ruta fija y compartida en /tmp
        import tempfile
        runtime = Path(tempfile.gettempdir()) / f"animalinux-{os.getuid()}"
    return data, config, runtime


# ── arranque: relanzados previos a GTK ──────────────────────────────────────
def _is_wayland():
    session = os.environ.get("XDG_SESSION_TYPE", "").lower()
    return session == "wayland" or bool(os.environ.get("WAYLAND_DISPLAY"))


def _has_layer_shell():
    try:
        import gi
        gi.require_version("Gtk4LayerShell", "1.0")
        from gi.repository import Gtk4LayerShell  # noqa: F401
    except Exception:  # noqa: BLE001
        return False
    return True


def _is_gnome():
    """GNOME (Mutter) no implementa wlr-layer-shell: ahí va por XWayland."""
    desk = os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
    return any(k in desk for k in ("GNOME", "PANTHEON", "UNITY"))


def _ensure_x11_backend_for_non_wlroots_wayland():
    """
    wlr-layer-shell solo existe en compositores wlroots (Hyprland, Sway...).
    En una sesión Wayland de GNOME/KDE el overlay usa el backend X11, pero GTK
    conectaría por Wayland puro y ese backend perdería los hints EWMH y el
    click-through. Si hay Wayland SIN layer-shell, se fuerza GDK_BACKEND=x11 y
    nos relanzamos para conectar por XWayland. En Hyprland/Sway no hace nada.
    """
    if os.environ.get("ANIMALINUX_X11_FORCED"):
        return
    if not _is_wayland():
        return
    if _has_layer_shell() and not _is_gnome():
        return    # Hyprland, Sway, KDE Plasma (KWin), niri, labwc…
    if not os.environ.get("DISPLAY"):
        return  # sin XWayland: Wayland puro (degradado)
    os.environ["GDK_BACKEND"] = "x11"
    os.environ["ANIMALINUX_X11_FORCED"] = "1"
    os.execv(sys.executable, [sys.executable, "-m", "animalinux"] + sys.argv[1:])


def _ensure_layer_shell_preload():
    """
    gtk4-layer-shell DEBE precargarse antes que GTK, o init_for_window() no
    funciona y las mascotas salen como ventanas normales. LD_PRELOAD se lee al
    arrancar, así que nos relanzamos con la variable puesta.
    """
    import glob

    if os.environ.get("ANIMALINUX_PRELOADED"):
        return
    libs = []
    for base in ("/usr/lib", "/usr/lib64", "/lib", "/usr/lib/x86_64-linux-gnu"):
        libs += glob.glob(os.path.join(base, "libgtk4-layer-shell.so*"))
    if not libs:
        return
    lib = next((p for p in libs if p.endswith(".so")), sorted(libs)[0])
    preload = os.environ.get("LD_PRELOAD", "")
    if lib not in preload:
        os.environ["LD_PRELOAD"] = (preload + ":" + lib).strip(":")
    os.environ["ANIMALINUX_PRELOADED"] = "1"
    os.execv(sys.executable, [sys.executable, "-m", "animalinux"] + sys.argv[1:])


# Pantallas virtuales o básicas: GTK dibujaría con OpenGL emulado por la CPU.
_VIRTUAL_DRM = {"vmwgfx", "vboxvideo", "virtio-pci", "virtio_gpu", "qxl", "bochs-drm", "cirrus",
                "simple-framebuffer", "simpledrm", "efi-framebuffer", "hyperv_drm", "vkms",
                "udl", "ast", "mgag200"}


def _has_gpu(drm="/sys/class/drm", nvidia="/proc/driver/nvidia"):
    """¿Hay una tarjeta gráfica de verdad? (sin arrancar OpenGL para averiguarlo)"""
    if os.path.isdir(nvidia):
        return True
    try:
        cards = [c for c in os.listdir(drm) if c.startswith("card") and "-" not in c]
    except OSError:
        return False
    for c in cards:
        link = os.path.join(drm, c, "device", "driver")
        if os.path.exists(link) and os.path.basename(os.path.realpath(link)) not in _VIRTUAL_DRM:
            return True
    return False


def _pick_renderer(env, gpu, mint):
    """Sin tarjeta gráfica (máquinas virtuales, equipos muy básicos) el dibujo
    directo por CPU gasta la mitad y ocupa menos de la mitad de memoria que el
    OpenGL emulado, que además deja la ventana siempre ocupada. Linux Mint pone
    «ngl» al entrar cuando OpenGL va emulado, y solo entonces: no lo eligió el
    usuario. Cualquier otro GSK_RENDERER se respeta."""
    now = env.get("GSK_RENDERER", "")
    if (not gpu and now in ("", "ngl")) or (mint and now == "ngl"):
        env["GSK_RENDERER"] = "cairo"


def prepare_process():
    _pick_renderer(os.environ, _has_gpu(), os.path.exists("/etc/X11/Xsession.d/01mint"))
    _ensure_x11_backend_for_non_wlroots_wayland()
    _ensure_layer_shell_preload()


# ── overlay ─────────────────────────────────────────────────────────────────
def overlay():
    if os.environ.get("ANIMALINUX_X11_FORCED"):
        from ...overlay.x11_animation import MascotWindow
        return MascotWindow, "x11"
    if _is_wayland() and _has_layer_shell() and not _is_gnome():
        from ...overlay.normal_animation import MascotWindow
        return MascotWindow, "wayland"
    from ...overlay.x11_animation import MascotWindow
    return MascotWindow, "x11"


# ── plataformas (bordes de ventanas) ────────────────────────────────────────
_LAST_RECTS = []      # (x0, y0, x1, y1) globales de las ventanas visibles


def window_rects():
    """Rectángulos de las ventanas visibles (de la última consulta de
    plataformas): para esconderse detrás de una en las escondidas."""
    return list(_LAST_RECTS)


def _platforms_hyprctl():
    global _LAST_RECTS
    from .hyprcursor import clients as hypr_clients, monitors as hypr_monitors
    try:
        clients = hypr_clients()   # socket IPC, sin fork/exec
        if clients is None:
            out = subprocess.run(
                ["hyprctl", "-j", "clients"],
                capture_output=True, text=True, timeout=2).stdout
            clients = json.loads(out)
        # solo las ventanas de los escritorios que se VEN: antes la mascota
        # podía subirse a una ventana de otro escritorio (flotaba en el aire)
        active = None
        mons = hypr_monitors()
        if mons:
            active = {m.get("activeWorkspace", {}).get("id") for m in mons}
            active |= {m.get("specialWorkspace", {}).get("id") for m in mons}
            active.discard(None)
            active.discard(0)
        plats, rects = [], []
        for c in clients:
            if c.get("hidden") or not c.get("mapped", True):
                continue
            ws = c.get("workspace", {}).get("id", 1)
            if ws < 0:
                continue   # special/scratchpad
            if active is not None and ws not in active:
                continue
            at = c.get("at") or [0, 0]
            size = c.get("size") or [0, 0]
            if size[0] < 80 or size[1] < 40:
                continue
            plats.append((at[0], at[0] + size[0], at[1]))
            rects.append((at[0], at[1], at[0] + size[0], at[1] + size[1]))
        _LAST_RECTS = rects
        return plats
    except Exception:  # noqa: BLE001
        return None


def _platforms_sway():
    """Sway: las ventanas a la vista, por su propio IPC (sin lanzar swaymsg)."""
    global _LAST_RECTS
    sock = os.environ.get("SWAYSOCK")
    if not sock:
        return None
    from . import workarea
    try:
        tree = workarea._i3_query(sock, workarea._GET_TREE)
    except (OSError, ValueError):
        return None
    rects, todo = [], [tree] if tree else []
    while todo:
        n = todo.pop()
        todo += (n.get("nodes") or []) + (n.get("floating_nodes") or [])
        r = n.get("rect")
        if not (r and n.get("pid") and n.get("visible")):
            continue
        title = (n.get("deco_rect") or {}).get("height", 0)     # va aparte del rect
        if r["width"] >= 80 and r["height"] >= 40:
            rects.append((r["x"], r["y"] - title, r["x"] + r["width"], r["y"] + r["height"]))
    _LAST_RECTS = rects
    return [(x0, x1, y0) for (x0, y0, x1, _y1) in rects]


def _platforms_cinnamon(width):
    """Cinnamon en Wayland: se le pregunta por D-Bus al propio escritorio."""
    global _LAST_RECTS
    from . import cinnamon
    rects = cinnamon.windows(width)
    if rects is None:
        return None
    _LAST_RECTS = rects
    return [(x0, x1, y0) for (x0, y0, x1, y1) in rects if x1 - x0 >= 80 and y1 - y0 >= 40]


def desk_width():
    """Ancho de todo el escritorio, en las unidades de GTK."""
    try:
        from gi.repository import Gdk
        return max(g.x + g.width for g in (m.get_geometry() for m in Gdk.Display.get_default().get_monitors()))
    except Exception:  # noqa: BLE001
        return 0


def _x11_scale():
    """Aumento de la pantalla: X11 cuenta en píxeles reales y GTK, en los suyos."""
    try:
        from gi.repository import Gdk
        return Gdk.Display.get_default().get_monitors()[0].get_scale_factor()
    except Exception:  # noqa: BLE001
        return 1


def _platforms_x11(scale):
    """Cinnamon, MATE, Xfce… (y XWayland). Las mascotas quedan fuera solas:
    llevan SKIP_TASKBAR."""
    global _LAST_RECTS
    from . import x11win
    snap = x11win.snapshot(scale)
    if snap is None:
        return None
    _LAST_RECTS = snap[0]
    return [(x0, x1, y0) for (x0, y0, x1, _y1) in snap[0]]


def warp_cursor(x, y):
    """Lleva el cursor a (x, y) globales. Hyprland por su socket; X11 con
    XWarpPointer. KDE/GNOME en Wayland no lo permiten: False."""
    from .hyprcursor import move_cursor
    if move_cursor(x, y):
        return True
    if os.environ.get("WAYLAND_DISPLAY") and not os.environ.get("ANIMALINUX_X11_FORCED"):
        return False
    try:
        from Xlib import display as xd
        d = xd.Display()
        d.screen().root.warp_pointer(int(x), int(y))
        d.sync()
        d.close()
        return True
    except Exception:  # noqa: BLE001
        return False


def start_bridges(app):
    """KDE Plasma en Wayland: carga el script-puente de KWin (ventanas,
    cursor, escritorios, pantalla completa). En el resto no hace nada."""
    from . import kwin
    try:
        if kwin.start(app):
            kwin.bridge().want_cursor("play", 200)
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


def stop_bridges():
    from . import kwin
    if kwin.active():
        kwin.bridge().stop()


def platforms_async(callback):
    """En un hilo, sin tocar GDK: Sway, Hyprland, Cinnamon o X11. KDE Wayland:
    lo que mandó el puente de KWin."""
    from ...mainloop import on_main
    from . import cinnamon, kwin
    if kwin.active():
        global _LAST_RECTS
        rects = kwin.bridge().rects
        if rects is not None:
            _LAST_RECTS = list(rects)
            plats = [(x0, x1, y0) for (x0, y0, x1, y1) in rects
                     if x1 - x0 >= 80 and y1 - y0 >= 40]
            on_main(callback, plats)
            return

    scale = _x11_scale()
    width = desk_width() if cinnamon.is_cinnamon_wayland() else 0

    def work():
        plats = _platforms_sway() if os.environ.get("SWAYSOCK") else None
        if plats is None and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            plats = _platforms_hyprctl()
        if plats is None and width:
            plats = _platforms_cinnamon(width)
        if plats is None:
            plats = _platforms_x11(scale)
        on_main(callback, plats)

    threading.Thread(target=work, daemon=True).start()


# ── pantalla completa ───────────────────────────────────────────────────────
class _X11Fullscreen:
    """Cada 2 s, en un hilo, si la ventana activa está a pantalla completa."""

    def __init__(self, pause):
        from gi.repository import GLib
        self._glib, self._pause = GLib, pause
        self._active, self._busy = None, False
        self._id = GLib.timeout_add_seconds(2, self._tick)

    def _tick(self):
        if not self._busy:
            self._busy = True
            threading.Thread(target=self._ask, args=(_x11_scale(),), daemon=True).start()
        return True

    def _ask(self, scale):
        from ...mainloop import on_main
        from . import x11win
        snap = x11win.snapshot(scale, windows=False)
        on_main(self._told, snap[1] if snap else None)

    def _told(self, rect):
        self._busy = False
        if self._id and rect != self._active:
            self._active = rect
            self._pause(rect or False)
        return False

    def stop(self):
        if self._id:
            self._glib.source_remove(self._id)
            self._id = None


def fullscreen_watch(pause, cfg):
    """Wayland/layer-shell: la mascota vive en la capa OVERLAY y se ve siempre,
    así que pausar sería visible: opt-in (cfg is True). X11: una ventana
    fullscreen ajena tapa la mascota, así que animar sin verse es gasto puro:
    activo salvo cfg is False."""
    from ... import overlay as _ov
    from . import kwin
    if _ov.BACKEND == "wayland" and kwin.active():
        if cfg is True:
            kwin.bridge().on_fullscreen(pause)
        return None
    if _ov.BACKEND == "wayland":
        if cfg is True:
            from .hypr import HyprMonitor
            mon = HyprMonitor(pause)
            mon.start()
            return mon
        return None
    if cfg is not False:
        return _X11Fullscreen(pause)
    return None


def forward_to_running(args):
    """La instancia única la resuelve GApplication por D-Bus."""
    return False


# ── bandeja (proceso GTK3 aparte: no se puede mezclar con GTK4) ─────────────
_tray_proc = None


def start_tray(app=None):
    global _tray_proc
    try:
        from gi.repository import Gio, GLib
        env = os.environ.copy()
        # el tray es GTK3: no debe heredar el LD_PRELOAD de gtk4-layer-shell
        env.pop("LD_PRELOAD", None)
        env.pop("ANIMALINUX_PRELOADED", None)
        launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.NONE)
        launcher.set_environ([f"{k}={v}" for k, v in env.items()])
        _tray_proc = launcher.spawnv(
            [sys.executable or "python3", "-m", "animalinux.backends.linux.tray"])
    except GLib.Error:
        pass  # sin bandeja; se puede abrir con `animalinux --show`


def stop_tray():
    global _tray_proc
    if _tray_proc:
        try:
            _tray_proc.force_exit()
        except Exception:  # noqa: BLE001
            pass
        _tray_proc = None


from . import autostart  # noqa: E402,F401


# ── utilidades del sistema ──────────────────────────────────────────────────
def _clean_env():
    """Entorno sin el LD_PRELOAD de gtk4-layer-shell: los programas GTK3
    (Firefox, el tray) abortan al mezclarlo con GTK4."""
    env = os.environ.copy()
    env.pop("LD_PRELOAD", None)
    env.pop("ANIMALINUX_PRELOADED", None)
    return env


def open_url(url):
    try:
        subprocess.Popen(["xdg-open", url], env=_clean_env(), start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        import webbrowser
        webbrowser.open(url)


def open_folder(path):
    for cmd in ("xdg-open", "dolphin", "nautilus", "thunar", "pcmanfm"):
        try:
            subprocess.Popen([cmd, str(path)], env=_clean_env())
            return
        except FileNotFoundError:
            continue


def system_language():
    """Código de idioma de 2 letras del sistema ('es', 'en'...) o ''."""
    import locale
    return (locale.getlocale()[0] or "")[:2].lower()


def ffmpeg_hint():
    return None   # el comando depende del gestor de paquetes (ver image_processor)


def restart_app():
    subprocess.Popen(
        ["sh", "-c", "animalinux --quit; sleep 2; exec animalinux --show"],
        env=_clean_env(), start_new_session=True,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
