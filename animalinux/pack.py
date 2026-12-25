"""
Formato de PACK compartible (.alpack) — el corazón de la comunidad.

Un .alpack es un .zip con esta estructura:

    mascot.json
    poses/
        default/        (obligatoria; se usa para todo si no hay más)
            frame_0000.png ...
        walk/  idle/  greet/  jump/   (opcionales)
            frame_0000.png ...

mascot.json:
    {
      "format": "animalinux-pack",
      "version": 1,
      "name": "Theresa",
      "author": "tu_nombre",
      "fps": 12,
      "poses": ["default", "walk", "idle"],
      "type": "life"            (opcional: "gif" | "life" | "counter")
    }

Cualquiera puede crear un pack (un solo gif basta: se vuelve la pose 'default')
y compartirlo. Eso es lo que hizo famoso a Shimeji.
"""
import io
import json
import re
import shutil
import zipfile
import zlib
from pathlib import Path, PurePosixPath, PureWindowsPath
from .i18n import tr

from .core import image_processor as importer

POSE_NAMES = ["default", "walk", "idle", "greet", "jump"]
MAGIC = "animalinux-pack"
# cómo se mueve: cuadro donde empieza el bucle de cada pose, píxeles por ciclo de
# caminar y si la animación ya trae todo el movimiento (la app no la deforma)
MOTION = ("loop_from", "walk_px", "drawn")
MAX_PACK_BYTES = 200 * 1024 * 1024   # 200 MB: tope de seguridad al importar
# topes frente a "zip bombs" (un .alpack pequeño que se descomprime enorme)
MAX_MEMBER_BYTES = 20 * 1024 * 1024  # un fotograma PNG
MAX_TOTAL_BYTES = 600 * 1024 * 1024  # todo el pack descomprimido
MAX_MEMBERS = 3000
# nombre de pose que admiten la galería, la web y todas las versiones de la app
_POSE_RE = re.compile(r"[A-Za-z0-9_-]{1,32}")
# lo que se acepta al abrir un pack: hay algunos con «mi baile» o «enojón». Nunca
# rutas ni nombres peligrosos en Windows ("C:", "CON", ".."); se guarda ya limpio
_ODD_POSE_RE = re.compile(r"[^/\\:\x00-\x1f]{1,40}")
_WIN_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
                 *(f"lpt{i}" for i in range(1, 10))}


# ----------------------------------------------------------------------
# NOMBRES DE LOS MOVIMIENTOS
# ----------------------------------------------------------------------
def safe_pose(name):
    """Nombre con el que se guarda un movimiento. Quien dibuja escribe lo que
    quiere («mi baile», «enojón»); la carpeta y el archivo llevan solo letras sin
    tilde, números, - y _: es lo que abren la galería, Windows y las versiones
    anteriores."""
    name = name.strip()
    if _POSE_RE.fullmatch(name) and name.lower() not in _WIN_RESERVED:
        return name
    from .folderimport import _plain, pose_of
    known = pose_of(name)
    if known:
        return known
    s = re.sub(r"[^a-z0-9_]+", "_", _plain(name)).strip("_")[:32].strip("_")
    if not s:                               # ダンス, 跳舞…
        s = f"pose_{zlib.crc32(name.encode('utf-8', 'replace')):08x}"
    return s + "_" if s in _WIN_RESERVED else s


def pose_to_save(library, anim_id, typed):
    """La pose que se escribió en un editor, lista para guardarla. Si la mascota
    ya tiene una con ese nombre, es esa."""
    typed = typed.strip() or "default"
    mine = library.animations.get(anim_id, {}).get("poses") or ()
    return typed if typed in mine else safe_pose(typed)


def safe_names(poses):
    """{pose: nombre limpio}, sin que dos poses acaben en la misma carpeta."""
    out = {p: p for p in poses if safe_pose(p) == p}
    for p in poses:
        if p not in out:
            s = base = safe_pose(p)
            n = 2
            while s in out.values():
                s = f"{base[:28]}_{n}"
                n += 1
            out[p] = s
    return out


# ----------------------------------------------------------------------
# EXPORTAR
# ----------------------------------------------------------------------
def export_pack(library, anim_id, dest_path):
    """Crea un .alpack a partir de una animación de la librería."""
    anim = library.animations.get(anim_id)
    if not anim:
        raise RuntimeError(tr("Esa animación no existe."))
    frames_dir = library.frames_dir(anim_id)
    dest_path = Path(dest_path)
    if dest_path.suffix != ".alpack":
        dest_path = dest_path.with_suffix(".alpack")

    poses_found = _discover_poses(frames_dir)
    names = safe_names(poses_found)
    meta = {
        "format": MAGIC,
        "version": 1,
        "name": anim.get("name", "Mascota"),
        "author": anim.get("author", ""),
        "fps": anim.get("fps", 12),
        "poses": [names[p] for p in poses_found],
        "type": anim.get("mode", "gif"),
        **{k: anim[k] for k in MOTION if anim.get(k)},
    }
    if "loop_from" in meta:
        meta["loop_from"] = {names.get(k, k): v for k, v in meta["loop_from"].items()}
    if anim.get("mode") == "counter":
        meta["counter"] = anim.get("counter", "auto")
        meta["show_key"] = bool(anim.get("show_key", True))
        if anim.get("rig"):
            meta["rig"] = anim["rig"]           # el teclado marcado, el brazo…
        if anim.get("device"):
            meta["device"] = anim["device"]
        if anim.get("key_sides"):
            meta["key_sides"] = anim["key_sides"]
        if anim.get("gamepad") is False:
            meta["gamepad"] = False

    with zipfile.ZipFile(dest_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mascot.json", json.dumps(meta, indent=2, ensure_ascii=False))
        for pose, files in poses_found.items():
            for f in files:
                z.write(f, f"poses/{names[pose]}/{f.name}")
        for sub in ("keys", "keylit"):          # un dibujo por tecla (+ la tecla encendida sola)
            for f in sorted((frames_dir / sub).glob("*.png")):
                z.write(f, f"{sub}/{f.name}")
    return dest_path


def _discover_poses(frames_dir):
    """Devuelve {pose: [archivos frame_*.png]} mirando carpeta plana + subcarpetas."""
    frames_dir = Path(frames_dir)
    poses = {}
    # capa plana = pose 'default'
    flat = sorted(frames_dir.glob("frame_*.png"))
    if flat:
        poses["default"] = flat
    # subcarpetas = poses extra
    for sub in sorted(p for p in frames_dir.iterdir() if p.is_dir()):
        files = sorted(sub.glob("frame_*.png"))
        if files:
            poses[sub.name] = files
    return poses


# ----------------------------------------------------------------------
# IMPORTAR
# ----------------------------------------------------------------------
def import_pack(library, pack_path):
    """Instala un .alpack en la librería. Devuelve el id de la nueva animación."""
    pack_path = Path(pack_path)
    if pack_path.stat().st_size > MAX_PACK_BYTES:
        raise RuntimeError(tr("El pack es demasiado grande (límite 200 MB)."))

    try:
        z = zipfile.ZipFile(pack_path)
    except zipfile.BadZipFile as e:
        raise RuntimeError(tr("Ese archivo no es un pack de AnimaLinux válido.")) from e
    with z:
        _validate_zip(z)
        try:
            meta = json.loads(z.read("mascot.json"))
        except (ValueError, KeyError, zipfile.BadZipFile) as e:   # sin mascot.json, roto o no UTF-8
            raise RuntimeError(tr("Ese archivo no es un pack de AnimaLinux válido.")) from e
        if not isinstance(meta, dict) or meta.get("format") != MAGIC:
            raise RuntimeError(tr("Ese archivo no es un pack de AnimaLinux válido."))
        poses = meta.get("poses", ["default"])
        if not isinstance(poses, list) or len(poses) > 64 or not all(
                isinstance(x, str) and _ODD_POSE_RE.fullmatch(x) and x.strip(". ")
                and x.strip().lower() not in _WIN_RESERVED for x in poses):
            raise RuntimeError(tr("Pack inseguro: contiene rutas no permitidas."))
        names = safe_names(poses)
        poses = [names[p] for p in poses]
        if isinstance(meta.get("loop_from"), dict):
            meta["loop_from"] = {names.get(k, k): v for k, v in meta["loop_from"].items()}

        anim_id = library.new_id()
        frames_dir = library.frames_dir(anim_id)
        frames_dir.mkdir(parents=True, exist_ok=True)
        try:
            _extract_poses(z, names, frames_dir)
            key_images = _extract_keys(z, frames_dir)
            _extract_keys(z, frames_dir, "keylit")
        except BaseException as e:
            # un pack dañado a mitad (descarga cortada…) no debe dejar una
            # carpeta huérfana en la biblioteca
            shutil.rmtree(frames_dir, ignore_errors=True)
            if isinstance(e, (zipfile.BadZipFile, zlib.error, EOFError)):
                raise RuntimeError(tr("Ese archivo no es un pack de AnimaLinux válido.")) from e
            raise

    try:
        # medir tamaño del primer frame default
        first = sorted(frames_dir.glob("frame_*.png"))
        from PIL import Image
        w, h = Image.open(first[0]).size if first else (100, 100)
        fc = len(first)
    except BaseException:
        shutil.rmtree(frames_dir, ignore_errors=True)
        raise

    library.add(anim_id, _clean_text(meta.get("name"), "Mascota"), fc, w, h)
    from .core import counter as _counter
    extra = {}
    mode = _counter.detect_mode(poses, meta.get("type"))
    if mode == "counter":
        if meta.get("counter") in _counter.COUNT_MODES:
            extra["counter"] = meta["counter"]
        if isinstance(meta.get("show_key"), bool):
            extra["show_key"] = meta["show_key"]
        if meta.get("gamepad") is False:
            extra["gamepad"] = False
        if isinstance(meta.get("rig"), dict):
            extra["rig"] = _clean_rig(meta["rig"])
        if key_images:
            extra["key_images"] = key_images
        if meta.get("device") in _counter.DEVICES:
            extra["device"] = meta["device"]
        ks = meta.get("key_sides")
        if isinstance(ks, dict):
            extra["key_sides"] = {str(k)[:24]: v for k, v in list(ks.items())[:320]
                                  if v in ("left", "right")}
    extra.update(_clean_motion(meta))
    library.update(anim_id, fps=_clean_fps(meta.get("fps")),
                   author=_clean_text(meta.get("author"), ""),
                   poses=poses, mode=mode, **extra)
    return anim_id


def _clean_motion(meta):
    """Cómo se mueve, revisado: el archivo puede venir de cualquiera."""
    out = {}
    lf = meta.get("loop_from")
    if isinstance(lf, dict):
        lf = {str(k)[:24]: int(v) for k, v in list(lf.items())[:40]
              if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v < 1000}
        if lf:
            out["loop_from"] = lf
    wp = meta.get("walk_px")
    if isinstance(wp, (int, float)) and not isinstance(wp, bool) and 4 <= wp <= 2000:
        out["walk_px"] = round(float(wp), 1)
    if meta.get("drawn") is True:
        out["drawn"] = True
    return out


def _extract_poses(z, names, frames_dir):
    for pose, folder in names.items():
        members = [n for n in z.namelist()
                   if n.startswith(f"poses/{pose}/") and n.endswith(".png")]
        if not members:
            continue
        if folder == "default":
            target = frames_dir            # 'default' va en la capa plana
        else:
            target = frames_dir / folder
            target.mkdir(parents=True, exist_ok=True)
        for i, name in enumerate(sorted(members)):
            data = z.read(name)
            _check_png(data)
            (target / f"frame_{i:04d}.png").write_bytes(data)


_KEY_RE = re.compile(r"[A-Za-z][A-Za-z0-9]{0,23}")


def _extract_keys(z, frames_dir, sub="keys"):
    """keys/<Tecla>.png → un dibujo por tecla (Contador al estilo BongoCat);
    keylit/<Tecla>.png → solo la tecla encendida (opcional).
    Solo nombres sencillos (KeyA, Num1, Space…) y PNG de verdad."""
    names = []
    for n in sorted(z.namelist()):
        if not (n.startswith(sub + "/") and n.endswith(".png")):
            continue
        stem = n[len(sub) + 1:-4]
        if not _KEY_RE.fullmatch(stem) or len(names) >= 160:
            continue
        data = z.read(n)
        _check_png(data)
        d = frames_dir / sub
        d.mkdir(exist_ok=True)
        (d / f"{stem}.png").write_bytes(data)
        names.append(stem)
    return names


def _clean_text(v, default, limit=60):
    return v.strip()[:limit] if isinstance(v, str) and v.strip() else default


def _clean_fps(v):
    try:
        return max(1, min(60, int(v)))
    except (TypeError, ValueError):
        return 12


def _check_png(data):
    """El fotograma debe ser una imagen real y de tamaño razonable (evita
    PNG diminutos en disco que se expanden a gigas al dibujarlos)."""
    from PIL import Image
    try:
        with Image.open(io.BytesIO(data)) as im:
            w, h = im.size
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(tr("Ese archivo no es un pack de AnimaLinux válido.")) from e
    if w * h > Image.MAX_IMAGE_PIXELS:
        raise RuntimeError(tr("El pack es demasiado grande (límite 200 MB)."))


def _unsafe_member(name):
    """True si el miembro del zip podría escribir fuera de la carpeta destino.
    Se evalúa con las reglas de POSIX *y* de Windows a la vez: un pack malicioso
    no debe depender del sistema en el que se abra (en Windows '/etc/passwd' no
    cuenta como absoluta para pathlib, pero 'C:x' o '\\x' sí escapan)."""
    if not name or "\\" in name or "\x00" in name:
        return True
    posix, win = PurePosixPath(name), PureWindowsPath(name)
    if posix.is_absolute() or win.is_absolute() or win.drive or win.root:
        return True
    return ".." in posix.parts or ".." in win.parts


def _validate_zip(z):
    """Protege contra Zip Slip (rutas tipo ../) y miembros sospechosos."""
    for name in z.namelist():
        if _unsafe_member(name):
            raise RuntimeError(tr("Pack inseguro: contiene rutas no permitidas."))
    infos = z.infolist()
    if len(infos) > MAX_MEMBERS or sum(i.file_size for i in infos) > MAX_TOTAL_BYTES \
            or any(i.file_size > MAX_MEMBER_BYTES for i in infos):
        raise RuntimeError(tr("El pack es demasiado grande (límite 200 MB)."))
    if "mascot.json" not in z.namelist():
        raise RuntimeError(tr("El pack no tiene mascot.json."))


def _clean_rig(rig):
    """Solo números en su sitio: un pack de otra persona no mete nada raro."""
    from .core import counter as _counter
    out = {}

    def pt(v):
        try:
            x, y = v
            return [float(x), float(y)]
        except (TypeError, ValueError):
            return None
    kb = rig.get("keyboard")
    if isinstance(kb, list) and len(kb) == 4 and all(pt(p) for p in kb):
        out["keyboard"] = [pt(p) for p in kb]
    if rig.get("layout") in _counter.LAYOUTS:
        out["layout"] = rig["layout"]
    tab = rig.get("tablet")
    if isinstance(tab, list) and len(tab) == 4 and all(pt(p) for p in tab):
        out["tablet"] = [pt(p) for p in tab]
    if pt(rig.get("pen_tip")):
        out["pen_tip"] = pt(rig["pen_tip"])
    btns = rig.get("buttons")
    if isinstance(btns, dict):
        bb = {}
        for k, v in btns.items():
            if str(k) in ("1", "2", "3") and isinstance(v, list) and len(v) == 4:
                try:
                    bb[str(k)] = [float(x) for x in v]
                except (TypeError, ValueError):
                    pass
        if bb:
            out["buttons"] = bb
    for key in ("mouse_range", "pad_range"):
        if pt(rig.get(key)):
            out[key] = pt(rig[key])
    pads = rig.get("pad_buttons")
    if isinstance(pads, dict):
        good = {}
        for k in _counter.PAD_NAMES:
            v = pads.get(k)
            if isinstance(v, list) and len(v) == 4:
                try:
                    good[k] = [float(x) for x in v]
                except (TypeError, ValueError):
                    pass
        if good:
            out["pad_buttons"] = good
    if pt(rig.get("paw_tip")):
        out["paw_tip"] = pt(rig["paw_tip"])
    kb = rig.get("key_buttons")
    if isinstance(kb, list):
        good = []
        for v in kb[:8]:
            if isinstance(v, list) and len(v) == 4:
                try:
                    good.append([float(x) for x in v])
                except (TypeError, ValueError):
                    pass
        if good:
            out["key_buttons"] = good
    for key in ("arm", "mouse_arm", "arm_left", "tablet_arm"):
        arm = rig.get(key)
        if isinstance(arm, dict) and pt(arm.get("shoulder")):
            a = {"shoulder": pt(arm["shoulder"])}
            try:
                a["width"] = max(1.0, min(64.0, float(arm.get("width", 5))))
            except (TypeError, ValueError):
                a["width"] = 5.0
            if pt(arm.get("wrist")):
                a["wrist"] = pt(arm["wrist"])
            try:
                a["bend"] = max(-64.0, min(64.0, float(arm.get("bend", 0))))
            except (TypeError, ValueError):
                pass
            col = arm.get("color")
            if isinstance(col, list) and len(col) >= 3 and all(
                    isinstance(v, int) and 0 <= v <= 255 for v in col[:3]):
                a["color"] = col[:3]
            shade = arm.get("shade")
            if isinstance(shade, list) and len(shade) >= 3 and all(isinstance(v, int) and 0 <= v <= 255 for v in shade[:3]):
                a["shade"] = shade[:3]
            if arm.get("smooth") is True:
                a["smooth"] = True
            try:
                a["line_width"] = max(0.0, min(12.0, float(arm.get("line_width", 1.5))))
            except (TypeError, ValueError):
                pass
            out[key] = a
    return out
