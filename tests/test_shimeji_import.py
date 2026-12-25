"""Importar mascotas de Shimeji (shime1..46.png + actions.xml opcional)."""
from pathlib import Path

import pytest
from PIL import Image

from animalinux import folderimport, shimeji


def _png(path, color, mark_left=True):
    """128x128 transparente con un cuerpo y una 'nariz' a la IZQUIERDA (Shimeji mira
    a la izquierda); así se puede comprobar que el importador la voltea."""
    im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    for y in range(60, 128):
        for x in range(44, 84):
            im.putpixel((x, y), color)
    if mark_left:
        for y in range(80, 88):
            for x in range(30, 44):
                im.putpixel((x, y), (255, 0, 0, 255))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)


def _make_set(d, n=46):
    for i in range(1, n + 1):
        _png(d / f"shime{i}.png", (i * 5 % 256, 100, 200, 255))


def _red_side(path):
    im = Image.open(path).convert("RGBA")
    left = sum(1 for x in range(0, 64) for y in range(80, 88) if im.getpixel((x, y)) == (255, 0, 0, 255))
    right = sum(1 for x in range(64, 128) for y in range(80, 88) if im.getpixel((x, y)) == (255, 0, 0, 255))
    return "left" if left > right else "right"


def test_detecta_shimeji_en_img_y_en_raiz(tmp_path):
    _make_set(tmp_path / "A" / "img")
    _make_set(tmp_path / "B")
    (tmp_path / "C").mkdir()
    assert shimeji.is_shimeji(tmp_path / "A")
    assert shimeji.is_shimeji(tmp_path / "B")
    assert not shimeji.is_shimeji(tmp_path / "C")


def test_importa_poses_estandar_y_voltea(library, tmp_path):
    _make_set(tmp_path / "Neko" / "img")
    aid, probs = folderimport.import_folder(library, tmp_path / "Neko")
    anim = library.animations[aid]
    assert anim["name"] == "Neko"
    assert anim["mode"] == "life" and anim["source"] == "shimeji"
    # las 3 obligatorias de la app + las que usa el modo Vida
    for p in ("default", "walk", "jump", "fall", "grab", "sleep", "tired", "sit", "climb"):
        assert p in anim["poses"], p
    fd = library.frames_dir(aid)
    assert len(list((fd / "walk").glob("frame_*.png"))) == 4          # 1-2-1-3
    assert len(list((fd / "jump").glob("frame_*.png"))) >= 2          # 1 imagen se repite
    # mira a la derecha como las mascotas de AnimaLinux
    assert _red_side(fd / "frame_0000.png") == "right"
    assert _red_side(fd / "walk" / "frame_0001.png") == "right"
    assert not probs


def test_usa_actions_xml_propio(library, tmp_path):
    root = tmp_path / "Custom"
    _make_set(root / "img", n=46)
    _png(root / "img" / "paso_a.png", (0, 255, 0, 255))
    _png(root / "img" / "paso_b.png", (0, 0, 255, 255))
    (root / "conf").mkdir()
    (root / "conf" / "actions.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Mascot xmlns="http://www.group-finity.com/Mascot"><ActionList>'
        '<Action Name="Walk" Type="Move"><Animation>'
        '<Pose Image="/paso_a.png" ImageAnchor="64,128" Velocity="-2,0" Duration="6"/>'
        '<Pose Image="/paso_b.png" ImageAnchor="64,128" Velocity="-2,0" Duration="6"/>'
        '</Animation></Action></ActionList></Mascot>', encoding="utf-8")
    aid, _ = folderimport.import_folder(library, root)
    walk = sorted((library.frames_dir(aid) / "walk").glob("frame_*.png"))
    assert len(walk) == 2
    assert Image.open(walk[0]).getpixel((64, 100)) == (0, 255, 0, 255)


def test_pack_con_varios_personajes(library, tmp_path):
    _make_set(tmp_path / "Pack" / "img" / "Uno")
    _make_set(tmp_path / "Pack" / "img" / "Dos")
    aid, probs = folderimport.import_folder(library, tmp_path / "Pack")
    names = sorted(a["name"] for a in library.animations.values())
    assert names == ["Dos", "Uno"]
    assert "_general" in probs and "2" in probs["_general"][0]


def test_nombre_cuando_la_carpeta_se_llama_img(library, tmp_path):
    _make_set(tmp_path / "Neuro" / "img")
    aid, _ = folderimport.import_folder(library, tmp_path / "Neuro" / "img")
    assert library.animations[aid]["name"] == "Neuro"


def test_faltan_imagenes_no_rompe(library, tmp_path):
    """Un Shimeji incompleto (solo de pie y caminar) se importa igual."""
    d = tmp_path / "Mini"
    for i in (1, 2, 3):
        _png(d / f"shime{i}.png", (50, 50, 50, 255))
    aid, _ = folderimport.import_folder(library, d)
    poses = library.animations[aid]["poses"]
    assert "default" in poses and "walk" in poses
    assert "jump" not in poses and "fall" not in poses   # la app usa sus respaldos


def test_mismo_lienzo_en_todas_las_poses(library, tmp_path):
    d = tmp_path / "Grande"
    _make_set(d)
    Image.new("RGBA", (160, 150), (9, 9, 9, 255)).save(d / "shime22.png")   # salto más grande
    aid, _ = folderimport.import_folder(library, d)
    fd = library.frames_dir(aid)
    sizes = {Image.open(p).size for p in fd.rglob("frame_*.png")}
    assert sizes == {(160, 150)}


def test_carpeta_normal_sigue_igual(library, tmp_path):
    """Las carpetas con poses de AnimaLinux no se confunden con Shimeji."""
    d = tmp_path / "Propia"
    for pose in ("default", "walk"):
        for i in range(2):
            _png(d / pose / f"frame_{i:04d}.png", (1, 2, 3, 255))
    aid, _ = folderimport.import_folder(library, d)
    assert library.animations[aid].get("source") != "shimeji"


REAL = Path("/tmp/claude-1000/-home-maomao/c7799f1d-c173-4d92-be5e-d1f9430c5080/scratchpad/shimeji_real/ShimejiEE")


@pytest.mark.skipif(not REAL.exists(), reason="pack real de Shimeji-ee no descargado")
def test_pack_real_shimeji_ee(library):
    aid, probs = folderimport.import_folder(library, REAL)
    names = sorted(a["name"] for a in library.animations.values())
    assert names == ["KuroShimeji", "Shimeji"]
    for a in library.animations.values():
        assert {"default", "walk", "jump", "fall", "grab"} <= set(a["poses"])


def _xml(root, body, where="conf"):
    (root / where).mkdir(parents=True, exist_ok=True)
    (root / where / "actions.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?><Mascot xmlns="http://www.group-finity.com/Mascot"><ActionList>'
        + body + '</ActionList></Mascot>', encoding="utf-8")


def _pose(img, ticks):
    return f'<Pose Image="{img}" Duration="{ticks}"/>'


def test_lo_que_dura_mas_se_ve_mas(library, tmp_path):
    """Un parpadeo cada varios segundos no puede volverse un parpadeo continuo."""
    root = tmp_path / "Parpadea"
    _make_set(root / "img", n=5)
    _xml(root, '<Action Name="Stand"><Animation>' + _pose("/shime1.png", 50) + _pose("/shime4.png", 3) + '</Animation></Action>')
    aid, _ = folderimport.import_folder(library, root)
    seen = [Image.open(f).getpixel((64, 100))[0] for f in sorted(library.frames_dir(aid).glob("frame_*.png"))]
    assert seen == [5] * 16 + [20]                       # 2 s quieto y un parpadeo de un cuadro


def test_solo_la_primera_animacion_de_cada_accion(library, tmp_path):
    root = tmp_path / "Trepa"
    _make_set(root / "img", n=20)
    _xml(root, '<Action Name="ClimbWall"><Animation Condition="sube">' + _pose("shime14.png", 4) + _pose("shime12.png", 4)
         + '</Animation><Animation Condition="baja">' + _pose("shime13.png", 4) * 5 + '</Animation></Action>')
    aid, _ = folderimport.import_folder(library, root)
    assert len(list((library.frames_dir(aid) / "climb").glob("frame_*.png"))) == 2


def test_mayusculas_y_carpetas_de_mas(library, tmp_path):
    """Lo normal al descomprimir: Pack/Pack/img/… y nombres como SHIME1.PNG."""
    img = tmp_path / "Descarga" / "Pack-1.0" / "img" / "Gata"
    _make_set(img, n=4)
    for f in list(img.iterdir()): f.rename(img / f.name.upper())
    aid, _ = folderimport.import_folder(library, tmp_path / "Descarga")
    a = library.animations[aid]
    assert a["name"] == "Gata" and "walk" in a["poses"] and a["mode"] == "life"


def test_actions_xml_de_cada_personaje_en_conf(tmp_path):
    root = tmp_path / "ee"
    for n in ("A", "B"): _make_set(root / "img" / n, n=3)
    _xml(root, '<Action Name="Walk"><Animation>' + _pose("shime1.png", 6) + '</Animation></Action>')
    _xml(root, '<Action Name="Walk"><Animation>' + _pose("shime2.png", 6) * 3 + '</Animation></Action>', "conf/B")
    n = {d.name: len(shimeji.scan_set(d, root)["walk"]) for d in shimeji._set_dirs(root)}
    assert n == {"A": 2, "B": 3}


# --- todo lo que abren Shimeji-ee y ShimeLinux ---------------------------------
def _num(p, n, box=(44, 60, 84, 128), size=(128, 128)):
    """Un dibujo que lleva su número en el color: así se sabe cuál salió en cada pose."""
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    im.paste((n, 100, 200, 255), box)
    p.parent.mkdir(parents=True, exist_ok=True)
    im.save(p)


def _nums(library, aid, pose):
    out = []
    for f in sorted((library.frames_dir(aid) / pose).glob("frame_*.png")):
        im = Image.open(f)
        x0, y0, x1, y1 = im.getbbox()
        out.append(im.getpixel(((x0 + x1) // 2, (y0 + y1) // 2))[0])
    return out


def _act(name, *poses, tipo="Move"):
    return (f'<Action Name="{name}" Type="{tipo}" BorderType="Floor"><Animation>'
            + "".join(f'<Pose Image="{i}" ImageAnchor="{a}" Velocity="0,0" Duration="6"/>' for i, a in poses) + '</Animation></Action>')


@pytest.mark.parametrize("nombre", ["動作.xml", "Actions.xml", "one.xml"])
@pytest.mark.parametrize("enc", ["utf-8-sig", "shift_jis"])
def test_actions_xml_en_japones(library, tmp_path, nombre, enc):
    """El Shimeji original: etiquetas y acciones en japonés."""
    r = tmp_path / "ja"
    for i in range(1, 47): _num(r / "img" / "Neko" / f"shime{i}.png", i)
    (r / "conf").mkdir()
    cuerpo = "".join(f'<動作 名前="{n}" 種類="{t}" 枠="地面"><アニメーション>' + "".join(
        f'<ポーズ 画像="/shime{i}.png" 基準座標="64,128" 移動速度="-2,0" 長さ="6"/>' for i in imgs) + '</アニメーション></動作>'
        for n, t, imgs in (("立つ", "静止", [30]), ("歩く", "移動", [40, 41]), ("座る", "静止", [42]), ("ずりずり", "移動", [43])))
    (r / "conf" / nombre).write_bytes((f'<?xml version="1.0" encoding="{enc.removesuffix("-sig")}" ?><マスコット xmlns="http://www.group-finity.com/Mascot">'
                                       f'<動作リスト>{cuerpo}</動作リスト></マスコット>').encode(enc))
    aid, _ = folderimport.import_folder(library, r)
    assert [set(_nums(library, aid, p)) for p in ("", "walk", "sit", "crawl", "fall")] == [{30}, {40, 41}, {42}, {43}, {4}]


def test_dibujos_con_otros_nombres(library, tmp_path):
    """Sin shime1.png: los dibujos son los que diga su actions.xml."""
    r = tmp_path / "shimelinux"
    for i in (1, 2, 3): _num(r / "img" / "Zorro" / f"pose{i}.png", i)
    _xml(r, _act("Stand", ("/pose1.png", "64,128"), tipo="Stay") + _act("Walk", ("/pose2.png", "64,128"), ("/pose3.png", "64,128")), "img/Zorro/conf")
    _xml(r, _act("Stand", ("/shime1.png", "64,128"), tipo="Stay"))           # el común, que no es el suyo
    aid, _ = folderimport.import_folder(library, r)
    assert [a["name"] for a in library.animations.values()] == ["Zorro"]
    assert set(_nums(library, aid, "")) == {1} and _nums(library, aid, "walk") == [2, 3]


def test_acciones_con_otros_nombres(library, tmp_path):
    """Se reconocen por lo que hacen: quieta en el suelo, moverse por el suelo, caer…"""
    r = tmp_path / "Rana"
    for i in (1, 2, 3, 4): _num(r / f"r{i}.png", i)
    _xml(r, _act("Quieta", ("/r1.png", "64,128"), tipo="Stay") + _act("Saltitos", ("/r2.png", "64,128"), ("/r3.png", "64,128"))
         + '<Action Name="Plof" Type="Embedded" Class="com.group_finity.mascot.action.Fall"><Animation>' + _pose("/r4.png", 5) + '</Animation></Action>')
    aid, _ = folderimport.import_folder(library, r)
    assert [_nums(library, aid, p) for p in ("", "walk", "fall")] == [[1, 1], [2, 3], [4, 4]]


def test_dibujos_en_subcarpetas(library, tmp_path):
    r = tmp_path / "Pez"
    _num(r / "shime1.png", 1)
    _num(r / "Andar" / "a.png", 40); _num(r / "b.png", 41); _num(tmp_path / "fuera.png", 99)
    _xml(r, _act("Walk", ("/andar/A.png", "64,128"), ("/no-existe/b.png", "64,128"), ("/../fuera.png", "64,128")))
    aid, _ = folderimport.import_folder(library, r)
    assert _nums(library, aid, "walk") == [40, 41]                # y nunca sale de la carpeta del pack


def test_los_pies_van_donde_dice_el_ancla(library, tmp_path):
    """Dibujos con aire debajo o de otro tamaño: ImageAnchor dice dónde pisan."""
    r = tmp_path / "Alto"
    _num(r / "shime1.png", 1)
    _num(r / "shime2.png", 2, box=(44, 40, 84, 108))
    _num(r / "shime3.png", 3, box=(10, 20, 50, 90), size=(100, 100))
    _num(r / "shime4.png", 4, box=(44, 0, 84, 128))
    _xml(r, _act("Walk", ("/shime1.png", "64,128"), ("/shime2.png", "64,108"), ("/shime3.png", "30,90")))
    aid, _ = folderimport.import_folder(library, r)
    fd = library.frames_dir(aid)
    cajas = [Image.open(f).getbbox() for d in ("", "walk", "fall") for f in sorted((fd / d).glob("frame_*.png"))]
    (ancho, alto), = {Image.open(f).size for f in fd.rglob("frame_*.png")}
    assert {c[3] for c in cajas} == {alto} and {(c[0] + c[2]) / 2 for c in cajas} == {ancho / 2}       # misma línea y mismo centro


def _bongo(d, keys, size=(120, 70)):
    res = d / "resources"
    for sub in ("left-keys", "right-keys"): (res / sub).mkdir(parents=True)
    for name, col in (("cover", (255, 255, 255, 255)), ("background", (200, 200, 200, 255))):
        im = Image.new("RGBA", size, (0, 0, 0, 0)); im.paste(col, (30, 10, 90, 60)); im.save(res / f"{name}.png")
    for sub, names in keys.items():
        for k in names: Image.new("RGBA", size, (0, 0, 0, 0)).save(res / sub / f"{k}.png")


def test_bongocat_dentro_de_otras_carpetas(library, tmp_path):
    from animalinux import bongocat
    base = tmp_path / "BongoCat-0.9" / "src-tauri" / "assets" / "models"
    _bongo(base / "standard", {"left-keys": ["KeyA", "KeyB", "Space"], "right-keys": []})
    _bongo(base / "keyboard", {"left-keys": ["KeyA"], "right-keys": ["UpArrow"]})
    _bongo(base / "gamepad", {"left-keys": ["DpadUp"], "right-keys": ["South"]})
    aid, probs = folderimport.import_folder(library, tmp_path / "BongoCat-0.9")
    names = {a["name"]: a for a in library.animations.values()}
    assert set(names) == {"BongoCat · keyboard", "BongoCat · standard", "BongoCat · gamepad"}
    a = names["BongoCat · keyboard"]
    assert a["mode"] == "counter" and a["key_sides"] == {"KeyA": "right", "UpArrow": "left"}
    assert not bongocat.is_bongocat(tmp_path / "no-existe")
