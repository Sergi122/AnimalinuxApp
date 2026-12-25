"""
Importador de animaciones.

Acepta:  GIF, APNG, WebP animado, PNG/JPG (estático o secuencia), MP4/WebM.
Saca todos los frames como RGBA y, opcionalmente, les quita el fondo dejando
solo la mascota. Luego guarda cada frame como PNG con transparencia.

Quitar el fondo:
  - "ai":     modelo 'isnet-anime' con onnxruntime (core/cutout.py, sin
              rembg), entrenado para personajes anime -> recorte mucho más
              limpio para tus mascotas. Motor y modelo se preparan solos.
  - "chroma": quita un fondo plano usando las esquinas (rápido, sin IA).
  - "none":   no toca nada (animaciones que ya vienen transparentes).

Seguridad: límites contra "bombas de descompresión" (imágenes que se inflan a
gigas y cuelgan el equipo) y topes de tamaño/cantidad de frames.
"""
import re
import shutil
import subprocess

from ..backends import current as backend
import tempfile
from pathlib import Path
from ..i18n import tr

from PIL import Image, ImageSequence

# --- Límites de seguridad ---------------------------------------------------
Image.MAX_IMAGE_PIXELS = 40_000_000      # ~6300x6300: frena bombas de descompresión
MAX_FRAMES = 300                          # tope de frames por animación
MAX_DIMENSION = 1024                       # si un frame es más grande, se reduce


def _guard_open(path):
    """Abre con Pillow protegiendo contra archivos maliciosos."""
    try:
        img = Image.open(path)
        img.verify()              # valida que sea una imagen real
    except Exception as e:        # noqa: BLE001
        raise RuntimeError(tr("El archivo no es una imagen/animación válida: {e}", e=e))
    return Image.open(path)       # reabrir tras verify()


# ----------------------------------------------------------------------
# 1) Cargar frames segun el formato
# ----------------------------------------------------------------------
def load_frames(path):
    """Devuelve (lista_de_imagenes_RGBA, fps_sugerido)."""
    path = Path(path)
    ext = path.suffix.lower()

    if ext in (".mp4", ".webm", ".mov", ".mkv", ".avi", ".m4v"):
        return _load_video(path)

    img = _guard_open(path)       # gif / apng / webp / png / jpg
    frames = []
    durations = []
    for i, frame in enumerate(ImageSequence.Iterator(img)):
        if i >= MAX_FRAMES:
            break
        frames.append(_clamp_size(frame.convert("RGBA")))
        durations.append(frame.info.get("duration", 0))

    valid = [d for d in durations if d and d > 0]
    if valid:
        avg_ms = sum(valid) / len(valid)
        fps = max(1, min(60, round(1000.0 / avg_ms)))
    else:
        fps = 12
    return frames, fps


def _clamp_size(img):
    """Reduce el frame si excede MAX_DIMENSION (memoria/rendimiento)."""
    w, h = img.size
    m = max(w, h)
    if m > MAX_DIMENSION:
        ratio = MAX_DIMENSION / m
        img = img.resize((max(1, int(w * ratio)), max(1, int(h * ratio))))
    return img


def _install_ffmpeg_hint():
    """El proyecto soporta tanto Arch/Hyprland como Mint/Ubuntu/Xfce; el
    comando de instalación no es el mismo, así que se detecta el gestor de
    paquetes disponible en vez de asumir pacman."""
    hint = backend.ffmpeg_hint()
    if hint:
        return hint
    for cmd, pkg_cmd in (
        ("pacman", "sudo pacman -S ffmpeg"),
        ("apt", "sudo apt install ffmpeg"),
        ("dnf", "sudo dnf install ffmpeg"),
        ("zypper", "sudo zypper install ffmpeg"),
    ):
        if shutil.which(cmd):
            return pkg_cmd
    return tr("el gestor de paquetes de tu distro (paquete 'ffmpeg')")


MAX_VIDEO_SECONDS = 10   # los vídeos más largos hay que recortarlos antes de importar


# Contenedores que en realidad son LISTAS de otros archivos: un «vídeo»
# malicioso de este tipo hace que ffmpeg lea archivos locales (o URLs) y los
# pinte en los fotogramas (ataque conocido). Los ffmpeg nuevos ya lo bloquean;
# los viejos (distros LTS, Windows) no siempre, así que se comprueba aquí.
_UNSAFE_DEMUXERS = {"hls", "applehttp", "concat", "ffconcat", "tee", "data",
                    "tty", "image2pipe", "lavfi"}
_FF_SAFE = ["-protocol_whitelist", "file"]       # nada de http/ftp/tcp/…


def _video_container_ok(path):
    """False si ffprobe ve que el archivo es una lista/playlist, no un vídeo."""
    if not shutil.which("ffprobe"):
        return True
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", *_FF_SAFE, "-show_entries", "format=format_name",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=20, **backend.SUBPROCESS_KW,
        )
    except (OSError, subprocess.SubprocessError):
        return True
    names = set(r.stdout.strip().lower().split(","))
    # ffprobe nombra el demuxer en sus errores: «[hls @ 0x…] …»
    names |= {m.lower() for m in re.findall(r"\[(\w+) @", r.stderr or "")}
    if names & _UNSAFE_DEMUXERS:
        return False
    # si ni siquiera ffprobe lo reconoce como vídeo, tampoco se importa
    return r.returncode == 0 and bool(r.stdout.strip())


def _video_duration_seconds(path):
    """Duración vía ffprobe (viene con el paquete ffmpeg). Si no se puede
    determinar (ffprobe ausente, contenedor raro...), no bloquea el import:
    devuelve None y _load_video sigue de largo sin el chequeo de duración."""
    if not shutil.which("ffprobe"):
        return None
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", *_FF_SAFE, "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            check=True, capture_output=True, text=True, **backend.SUBPROCESS_KW,
        ).stdout.strip()
        return float(out)
    except (subprocess.CalledProcessError, ValueError):
        return None


def _load_video(path):
    """Extrae frames de un video usando ffmpeg (debe estar instalado)."""
    if not shutil.which("ffmpeg"):
        from . import components         # se instala solo (Linux: pkexec)
        try:
            components.install("ffmpeg")
        except components.ComponentError as e:
            raise RuntimeError(
                tr("ffmpeg no está instalado. Instálalo con: {hint}", hint=_install_ffmpeg_hint())
                + f"\n({e})") from e
    if not _video_container_ok(path):
        raise RuntimeError(tr("Ese archivo no es un vídeo válido."))
    duration = _video_duration_seconds(path)
    if duration is not None and duration > MAX_VIDEO_SECONDS:
        raise RuntimeError(
            tr("El vídeo dura {dur}s — el máximo para importar como mascota es {max}s. "
               "Recórtalo e intenta de nuevo.", dur=f"{duration:.0f}", max=MAX_VIDEO_SECONDS)
        )
    tmp = Path(tempfile.mkdtemp(prefix="animalinux_"))
    try:
        subprocess.run(
            ["ffmpeg", "-y", *_FF_SAFE, "-i", str(path),
             "-vf", "fps=15", "-frames:v", str(MAX_FRAMES),
             str(tmp / "f_%04d.png")],
            check=True, capture_output=True, **backend.SUBPROCESS_KW,
        )
        frames = [_clamp_size(Image.open(p).convert("RGBA"))
                  for p in sorted(tmp.glob("f_*.png"))[:MAX_FRAMES]]
        if not frames:
            raise RuntimeError(tr("ffmpeg no produjo frames de ese video."))
        return frames, 15
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ----------------------------------------------------------------------
# 2) Quitar el fondo
# ----------------------------------------------------------------------
def already_has_transparency(frames, sample=3, min_ratio=0.02):
    """Detecta si los frames YA traen fondo transparente (típico de stickers/
    emotes GIF/WebP/APNG exportados con alfa). Si es así, pasarlos por la IA
    de recorte es contraproducente: rembg recalcula una máscara nueva desde
    los colores RGB e ignora el alfa que ya venía bien, y en los bordes de
    zonas oscuras/finas (guantes, correas) puede confundir el borde real con
    ruido y dejar manchas o decolorar esa zona. Mejor no tocar nada (bg_method
    "none") cuando el archivo ya viene recortado."""
    if not frames:
        return False
    for f in frames[:sample]:
        alpha = f.getchannel("A")
        hist = alpha.histogram()          # 256 buckets, uno por valor de alfa
        total = alpha.width * alpha.height
        transparent = sum(hist[:250])     # alfa < 250 = ya viene con recorte
        if total and (transparent / total) >= min_ratio:
            return True
    return False


def remove_background(frames, method="ai", chroma_tolerance=40,
                      model="isnet-anime", progress=None):
    if method == "none":
        return frames
    if method == "ai":
        return _remove_bg_ai(frames, model=model, progress=progress)
    if method == "chroma":
        out = []
        n = len(frames)
        for i, f in enumerate(frames):
            out.append(_remove_bg_chroma(f, chroma_tolerance))
            if progress:
                progress("Quitando fondo", (i + 1) / n)
        return out
    return frames


def _remove_bg_ai(frames, model="isnet-anime", progress=None):
    from . import cutout                   # import perezoso: numpy/onnxruntime
    session = cutout.ensure_ready(progress)
    out = []
    n = len(frames)
    for i, f in enumerate(frames):
        out.append(cutout.remove(f, session).convert("RGBA"))
        if progress:
            progress(tr("Recortando con IA"), (i + 1) / n)
    return out


def _remove_bg_chroma(img, tol):
    """Quita el fondo asumiendo que el color de las 4 esquinas es el fondo."""
    img = img.convert("RGBA")
    px = img.load()
    w, h = img.size
    corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    bg = tuple(sum(c[i] for c in corners) // 4 for i in range(3))

    new_data = []
    for r, g, b, a in img.getdata():
        if abs(r - bg[0]) <= tol and abs(g - bg[1]) <= tol and abs(b - bg[2]) <= tol:
            new_data.append((r, g, b, 0))
        else:
            new_data.append((r, g, b, a))
    img.putdata(new_data)
    return img


# ----------------------------------------------------------------------
# 3) Recortar al contenido y guardar
# ----------------------------------------------------------------------
def _autocrop(frames):
    box = None
    for f in frames:
        b = f.getbbox()
        if b:
            box = b if box is None else (
                min(box[0], b[0]), min(box[1], b[1]),
                max(box[2], b[2]), max(box[3], b[3]))
    if box:
        frames = [f.crop(box) for f in frames]
    return frames


def import_animation(src_path, dest_dir, bg_method="ai",
                     model="isnet-anime", autocrop=True, progress=None,
                     pre_loaded=None):
    """
    Pipeline completo. Devuelve (frame_count, width, height, fps).
    progress: callback opcional progress(texto, fraccion 0..1) para la barra.
    pre_loaded: (frames, fps) ya cargados con load_frames() — evita releer y
    redecodificar el archivo si quien llama ya los cargó antes (ej. para
    decidir el método de recorte según already_has_transparency()).
    """
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    if progress:
        progress(tr("Leyendo archivo"), 0.0)
    frames, fps = pre_loaded if pre_loaded else load_frames(src_path)
    frames = remove_background(frames, method=bg_method, model=model,
                               progress=progress)
    if autocrop:
        frames = _autocrop(frames)
    if not frames:
        raise RuntimeError(tr("No se obtuvo ningún frame de ese archivo."))

    w, h = frames[0].size
    n = len(frames)
    for i, f in enumerate(frames):
        if f.size != (w, h):
            f = f.resize((w, h))
        f.save(dest_dir / f"frame_{i:04d}.png")
        if progress:
            progress("Guardando", (i + 1) / n)

    # generar también los frames espejados (para el modo Vida: mirar a la izq.)
    return n, w, h, fps


# El ffmpeg de Fedora y otras distribuciones viene sin x264: se prueban en orden
# hasta que uno funcione (el último lo tienen todos).
MP4_CODECS = (("libx264", "-preset", "medium"), ("libopenh264", "-b:v", "4M"), ("mpeg4", "-q:v", "3"))


def encode_mp4(inputs, out):
    """Entradas de ffmpeg → MP4 que se abre en todas partes. False si no se pudo;
    FileNotFoundError si no hay ffmpeg."""
    for codec in MP4_CODECS:
        # yuv420p exige ancho y alto pares
        cmd = ["ffmpeg", "-y", *inputs, "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2:color=white",
               "-c:v", *codec, "-pix_fmt", "yuv420p", str(out)]
        if subprocess.run(cmd, capture_output=True, **backend.SUBPROCESS_KW).returncode == 0:
            return True
    return False


def export_animation(frames_dir, out_path, fps=12):
    """Exporta una animación 'sin vida' (frame_NNNN.png sueltos, sin poses) como
    GIF o MP4 según la extensión de out_path. Para mascotas con vida se usa
    pack.export_pack (.alpack) en cambio — esto es solo para el modo GIF."""
    frames_dir = Path(frames_dir)
    out_path = Path(out_path)
    frames = [Image.open(p).convert("RGBA")
              for p in sorted(frames_dir.glob("frame_*.png"))]
    if not frames:
        raise RuntimeError(tr("Esta animación no tiene frames para exportar."))

    if out_path.suffix.lower() == ".gif":
        delay_ms = max(20, 1000 // fps)
        frames[0].save(
            out_path, format="GIF", save_all=True, append_images=frames[1:],
            loop=0, duration=delay_ms, disposal=2)
        return out_path

    # MP4 (requiere ffmpeg)
    tmp = tempfile.mkdtemp(prefix="animalinux_mp4_")
    try:
        for i, f in enumerate(frames):
            bg = Image.new("RGB", f.size, (255, 255, 255))   # el MP4 no tiene transparencia
            bg.paste(f, mask=f.getchannel("A"))
            bg.save(f"{tmp}/frame_{i:04d}.png")
        try:
            done = encode_mp4(["-framerate", str(fps), "-i", f"{tmp}/frame_%04d.png"], out_path)
        except FileNotFoundError:
            raise RuntimeError(tr("Error: ffmpeg no está instalado.")) from None
        if not done:
            raise RuntimeError(tr("ffmpeg no encontrado o falló al exportar el MP4."))
        return out_path
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
