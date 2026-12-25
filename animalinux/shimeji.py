"""
Importar mascotas de SHIMEJI (Shimeji-ee, Shijima-Qt, Shijima Android).

Un Shimeji es una carpeta con imágenes sueltas de nombre fijo:

    MiShimeji/
        img/                       (a veces las imágenes están en la raíz)
            shime1.png … shime46.png
        conf/actions.xml           (opcional: qué imágenes forma cada acción)

Shimeji-ee también trae VARIOS personajes juntos:  img/<Personaje>/shime1.png
— en ese caso se importa cada uno como una mascota distinta.

Los números de imagen significan siempre lo mismo (shime1 = de pie, shime2/3 =
pasos, shime4 = cayendo…). Si la carpeta trae su propio actions.xml se usa ése;
si no, la tabla estándar de abajo. Con actions.xml los dibujos pueden llamarse
como sea y estar en subcarpetas, y puede venir en japonés (動作.xml), como el
Shimeji original: ShimeLinux y Shimeji-ee abren todo eso.

Las imágenes de Shimeji miran a la IZQUIERDA y las de AnimaLinux a la DERECHA
(la app espeja para caminar al otro lado), así que aquí se voltean.
"""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

from . import paths
from .core import image_processor as importer
from .i18n import tr

# acción de Shimeji -> imágenes (tabla estándar del actions.xml de Shimeji-ee)
STANDARD = {
    "Stand": [1],
    "Walk": [1, 2, 1, 3],
    "Falling": [4],
    "Resisting": [1, 5, 1, 6],
    "Jumping": [22],
    "Sprawl": [21],
    "Sit": [11],
    "SitAndLookUp": [26],
    "ClimbWall": [14, 12, 13],
    "Creep": [20, 21],
    "Bouncing": [18, 19],
}

# pose de AnimaLinux <- acciones de Shimeji (la primera que exista)
POSE_MAP = {
    "default": ["Stand"],
    "walk": ["Walk"],
    "jump": ["Jumping"],
    "fall": ["Falling"],
    "grab": ["Resisting"],      # colgando y pataleando: se ve bien agarrado al cursor
    "sleep": ["Sprawl"],
    "tired": ["Sit"],
    "surprised": ["SitAndLookUp"],
    # poses extra: la app aún no las usa, se guardan para el futuro
    "sit": ["Sit"],
    "climb": ["ClimbWall"],
    "crawl": ["Creep"],
}

AIR = {"jump", "fall", "grab", "climb"}     # sin pies en el suelo: su ancla no dice dónde pisa

# el actions.xml, con los nombres que le dejan los descompresores (los mismos que prueba Shimeji-ee)
XML_NAMES = ("actions.xml", "動作.xml", "õïòõ¢£.xml", "¦-º@.xml", "ô«ìý.xml", "one.xml", "1.xml")
# el Shimeji original va en japonés: etiquetas, atributos y nombres de las acciones
JAPANESE = {
    "動作": "Action", "アニメーション": "Animation", "名前": "Name", "画像": "Image", "長さ": "Duration",
    "基準座標": "ImageAnchor", "種類": "Type", "枠": "BorderType", "クラス": "Class",
    "静止": "Stay", "移動": "Move", "地面": "Floor",
    "立つ": "Stand", "歩く": "Walk", "落ちる": "Falling", "抵抗する": "Resisting", "ジャンプ": "Jumping",
    "寝そべる": "Sprawl", "座る": "Sit", "座って見上げる": "SitAndLookUp", "壁を登る": "ClimbWall",
    "ずりずり": "Creep", "跳ねる": "Bouncing",
}
# packs que llaman a sus acciones de otra forma: se reconocen por lo que hacen
ROLES = {("Stay", "Floor"): "Stand", ("Move", "Floor"): "Walk", "Fall": "Falling", "Regist": "Resisting", "Jump": "Jumping"}

TICK_MS = 40            # las duraciones de Shimeji van en pasos de 40 ms
MAX_HOLD, MAX_FRAMES = 24, 60


def _set_dirs(folder):
    """Carpetas con los dibujos de un personaje (cada una = un personaje)."""
    def is_set(d):
        names = {f.name.lower() for f in d.iterdir()}
        if d.name.lower() == "unused" or not any(n == "conf" or n.endswith((".png", ".xml")) for n in names):
            return False
        if "shime1.png" in names:
            return True
        # dibujos con otros nombres: los que diga su actions.xml
        xml = _find_actions_xml(d, folder)
        acts, roles = _parse_actions(xml) if xml else ({}, {})
        return any(_resolve(d, img) for k in ("Stand", "Walk") for (img, _a), _t in acts.get(k) or roles.get(k) or [])
    return paths.find_dirs(folder, is_set)


def is_shimeji(folder):
    return bool(_set_dirs(folder))


def _find_actions_xml(set_dir, root):
    """El actions.xml de este personaje o, si no tiene, el común del pack."""
    up = [set_dir.parent, set_dir.parent.parent, Path(root)]
    for d in [set_dir / "conf", set_dir] + [b / "conf" / set_dir.name for b in up] + [b / "conf" for b in up]:
        if d.is_dir():
            files = {f.name.lower(): f for f in d.iterdir()}
            for n in XML_NAMES:
                if n in files and files[n].is_file():
                    return files[n]
    return None


def _read_xml(path):
    try:
        return ET.parse(path).getroot()
    except (ValueError, LookupError):           # Shift_JIS y parecidos: el lector de Python no los abre
        raw = Path(path).read_bytes()
        enc = re.search(rb"""encoding=["']([\w.-]+)""", raw[:200])
        return ET.fromstring(re.sub(r"^\s*<\?xml.*?\?>", "", raw.decode(enc.group(1).decode() if enc else "utf-8")))


def _parse_actions(xml_path):
    """Lee un actions.xml, en inglés o en japonés. Devuelve dos tablas
    {acción: [((imagen, ancla), duración)]}: por su nombre y por lo que hace.
    Si una acción trae varias animaciones, cada una es para un caso (subir, bajar…):
    se toma la primera."""
    def tag(el):
        name = el.tag.split("}")[-1] if isinstance(el.tag, str) else ""
        return JAPANESE.get(name, name)

    def attrs(el):
        return {JAPANESE.get(k, k): v for k, v in el.attrib.items()}

    def images(el):
        out = []
        for pose in map(attrs, el.iter()):
            if pose.get("Image"):
                try:
                    ticks = max(1, int(pose.get("Duration") or 1))
                except ValueError:                  # puede ser una fórmula
                    ticks = 1
                try:
                    x, y = (int(float(n)) for n in pose.get("ImageAnchor", "").split(","))
                except ValueError:
                    x = y = None
                out.append(((pose["Image"], None if x is None else (x, y)), ticks))
        return out
    acts, roles = {}, {}
    try:
        tree = _read_xml(xml_path)
    except (ET.ParseError, OSError, ValueError, LookupError):
        return acts, roles
    for el in tree.iter():
        at = attrs(el)
        name = JAPANESE.get(at.get("Name"), at.get("Name"))
        if tag(el) != "Action" or not name or name in acts:
            continue
        imgs = next(filter(None, (images(a) for a in el if tag(a) == "Animation")), None) or images(el)
        if imgs:
            acts[name] = imgs
            kind = tuple(JAPANESE.get(at.get(k), at.get(k)) for k in ("Type", "BorderType"))
            role = ROLES.get(kind) or ROLES.get((at.get("Class") or "").split(".")[-1])
            roles.setdefault(role, imgs)
    return acts, roles


def _timed(imgs, fps):
    """La mascota va a ritmo fijo: lo que dura más se repite (si no, un parpadeo
    de vez en cuando se volvía un parpadeo sin parar)."""
    if len({t for _n, t in imgs}) <= 1:
        return [n for n, _t in imgs]
    reps = [max(1, min(MAX_HOLD, round(t * TICK_MS * fps / 1000))) for _n, t in imgs]
    k = min(1.0, MAX_FRAMES / sum(reps))
    return [n for (n, _t), r in zip(imgs, reps) for _ in range(max(1, int(r * k)))]


def _resolve(set_dir, image):
    """El archivo de un dibujo, tal como lo nombra el actions.xml («/andar/a.png»).
    Si no está ahí se busca solo por su nombre; las mayúsculas dan igual."""
    parts = [p for p in re.split(r"[/\\]+", image.strip()) if p not in ("", ".", "..") and ":" not in p]
    for names in (parts, parts[-1:]):
        p = Path(set_dir)
        for n in names:
            q = p / n
            if not q.exists():
                q = next((f for f in p.iterdir() if f.name.lower() == n.lower()), None) if p.is_dir() else None
            p = q
            if p is None:
                break
        if names and p is not None and p.is_file():
            return p
    return None


def _load(set_dir, image, anchor, cache):
    """(dibujo mirando a la derecha, punto donde pisa), o None si no se puede leer."""
    if image not in cache:
        cache[image] = None
        p = _resolve(set_dir, image)
        try:
            if p is not None:
                im = Image.open(p).convert("RGBA")
                w = im.width
                im = importer._clamp_size(im.transpose(Image.FLIP_LEFT_RIGHT))       # izquierda -> derecha
                cache[image] = im, im.width / w
        except Exception:  # noqa: BLE001
            pass
    if cache[image] is None:
        return None
    im, k = cache[image]
    if anchor is None:
        return im, (im.width // 2, im.height)
    return im, (min(im.width, max(0, im.width - round(anchor[0] * k))), min(im.height, max(0, round(anchor[1] * k))))


def _align(poses):
    """{pose: [dibujo]} con todos los pies en la misma línea. Cada dibujo de Shimeji
    dice en qué punto pisa (ImageAnchor): sin mirarlo, los de distinto tamaño o con
    aire debajo daban saltitos al caminar."""
    poses = {p: [(f, a if p not in AIR else (f.width // 2, f.height)) for f, a in fr] for p, fr in poses.items()}
    every = [x for fr in poses.values() for x in fr]
    if len({(f.size, a) for f, a in every}) == 1 and every[0][1] == (every[0][0].width // 2, every[0][0].height):
        return {p: [f for f, _a in fr] for p, fr in poses.items()}
    floor = [x for p, fr in poses.items() if p not in AIR for x in fr]
    half = max(max(a[0], f.width - a[0]) for f, a in every)
    below = max([0] + [(f.getbbox() or (0, 0, 0, 0))[3] - a[1] for f, a in floor])      # lo que cuelga bajo los pies
    high = max([a[1] + below for _f, a in floor] + [f.height for p in AIR for f, _a in poses.get(p, [])])
    done = {}                       # un dibujo que se repite (lo que dura más) se coloca una sola vez

    def place(f, a, air):
        if (id(f), a, air) in done:
            return done[id(f), a, air]
        c = done[id(f), a, air] = Image.new("RGBA", (2 * half, high), (0, 0, 0, 0))
        c.paste(f, (half - a[0], high - f.height if air else high - below - a[1]))
        return c
    return {p: [place(f, a, p in AIR) for f, a in fr] for p, fr in poses.items()}


def scan_set(set_dir, root=None, fps=8):
    """Devuelve {pose: [frames RGBA]} de un personaje Shimeji."""
    set_dir = Path(set_dir)
    xml = _find_actions_xml(set_dir, root or set_dir)
    acts, roles = _parse_actions(xml) if xml else ({}, {})
    cache = {}
    poses = {}
    for pose, actions in POSE_MAP.items():
        for act in actions:
            standard = [((f"shime{n}.png", None), 1) for n in STANDARD.get(act, [])]
            for imgs in (acts.get(act), standard, roles.get(act)):
                frames = [f for f in (_load(set_dir, *n, cache) for n in _timed(imgs or [], fps)) if f is not None]
                if frames:
                    break
            if frames:
                if len(frames) == 1:          # una sola imagen: se repite (Shimeji usa poses
                    frames = frames * 2       # fijas para saltar/caer; aquí se anima igual)
                poses[pose] = frames
                break
    return _align(poses) if poses else poses


def _save_pet(library, poses, name, fps):
    aid = library.new_id()
    fd = library.frames_dir(aid)
    fd.mkdir(parents=True, exist_ok=True)
    # mismo lienzo para TODAS las poses: así no salta al cambiar de pose
    w = max(f.width for fr in poses.values() for f in fr)
    h = max(f.height for fr in poses.values() for f in fr)
    for pose, frames in poses.items():
        target = fd if pose == "default" else fd / pose
        target.mkdir(parents=True, exist_ok=True)
        for i, f in enumerate(frames):
            if f.size != (w, h):
                c = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                c.alpha_composite(f, ((w - f.width) // 2, h - f.height))
                f = c
            f.save(target / f"frame_{i:04d}.png")
    n = len(list(fd.glob("frame_*.png")))
    library.add(aid, name, n, w, h)
    library.update(aid, fps=fps, poses=list(poses), mode="life", source="shimeji")
    return aid


def import_shimeji(library, folder, fps=8, name=None):
    """Importa todos los personajes Shimeji de la carpeta.
    Devuelve [(anim_id, nombre)]."""
    folder = Path(folder)
    sets = _set_dirs(folder)
    if not sets:
        raise RuntimeError(tr("No es un Shimeji: no encontré shime1.png."))
    out = []
    for s in sets:
        poses = scan_set(s, folder, fps)
        if "default" not in poses:
            continue
        if s == folder or s == folder / "img":
            nm = name or folder.name
        else:
            nm = s.name
        if nm.lower() == "img":                 # Pack/<Personaje>/img/shime1.png
            nm = (s.parent if s.name.lower() == "img" else folder.parent).name
        out.append((_save_pet(library, poses, nm, fps), nm))
    if not out:
        raise RuntimeError(tr("No es un Shimeji: no encontré shime1.png."))
    return out
