"""Guardar sin perder nada: biblioteca, ajustes, cuadros, vídeo y versión."""
import json
import re
import shutil
import subprocess
import threading
from pathlib import Path

import pytest
from PIL import Image

import animalinux
from animalinux import paths, settings
from animalinux.core import image_processor, updater
from animalinux.core.library import Library
from animalinux.editors.editor_utils import save_frames


def test_library_is_utf8_and_reads_old_windows_files(library, monkeypatch):
    library.add("a", "猫猫 🐼 ñandú", 1, 8, 8)
    assert "猫猫 🐼" in paths.LIBRARY_FILE.read_bytes().decode("utf-8")
    assert Library().animations["a"]["name"] == "猫猫 🐼 ñandú"
    old = json.dumps({"config": {}, "animations": {"b": {"id": "b", "name": "Ñoño"}}}, ensure_ascii=False)
    paths.LIBRARY_FILE.write_bytes(old.encode("cp1252"))          # como guardaba AnimaWin ≤ 0.8.8
    monkeypatch.setattr("locale.getpreferredencoding", lambda *_: "cp1252")
    assert Library().animations["b"]["name"] == "Ñoño"


def test_library_saves_from_several_threads(library):
    errors = []

    def work(n):
        try:
            for i in range(60):
                library.add(f"{n}-{i}", "x", 1, 8, 8)
                json.loads(paths.read_text(paths.LIBRARY_FILE))
        except Exception as e:  # noqa: BLE001
            errors.append(repr(e))
    ts = [threading.Thread(target=work, args=(n,)) for n in range(3)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errors and len(Library().animations) == 180
    assert not list(paths.LIBRARY_FILE.parent.glob("*.tmp"))


def test_settings_cache_sees_changes_from_outside(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "_PATH", tmp_path / "settings.json")
    settings.set_val("lista", [1])
    settings.get("lista").append(2)                               # no ensucia lo guardado
    assert settings.get("lista") == [1]
    (tmp_path / "settings.json").write_text('{"lista": [7, 8, 9]}', encoding="utf-8")
    assert settings.get("lista") == [7, 8, 9]


def test_saving_fewer_frames_removes_the_old_ones(tmp_path):
    im = Image.new("RGBA", (4, 4), (255, 0, 0, 255))
    (tmp_path / "flip_0000.png").write_bytes(b"x")
    assert save_frames(tmp_path, [im] * 4) == 4
    assert save_frames(tmp_path, (im for _ in range(2))) == 2
    assert sorted(p.name for p in tmp_path.iterdir()) == ["frame_0000.png", "frame_0001.png"]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sin ffmpeg")
def test_mp4_with_odd_size_and_transparency(tmp_path):
    im = Image.new("RGBA", (33, 21), (0, 0, 0, 0))
    im.paste((200, 30, 30, 255), (8, 5, 25, 16))
    save_frames(tmp_path / "f", [im] * 5)
    out = tmp_path / "o.mp4"
    image_processor.export_animation(tmp_path / "f", out, fps=10)
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-frames:v", "1", str(tmp_path / "o.png")], check=True)
    shot = Image.open(tmp_path / "o.png").convert("RGB")
    assert shot.size == (34, 22) and min(shot.getpixel((1, 1))) > 230      # fondo blanco, no negro


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sin ffmpeg")
def test_mp4_without_x264(tmp_path, monkeypatch):
    """El ffmpeg de Fedora viene sin x264: se usa el codificador que haya."""
    save_frames(tmp_path / "f", [Image.new("RGBA", (32, 20), (200, 30, 30, 255))] * 4)
    monkeypatch.setattr(image_processor, "MP4_CODECS", (("no-existe",), ("mpeg4", "-q:v", "3")))
    out = image_processor.export_animation(tmp_path / "f", tmp_path / "o.mp4", fps=10)
    assert out.stat().st_size > 500


def test_updater_fixes_the_version_of_the_downloaded_pkgbuild(tmp_path):
    f = tmp_path / "PKGBUILD"
    f.write_text("pkgname=animalinux\npkgver=0.8.7.2\npkgrel=3\nsource=(v$pkgver.tar.gz)\n", encoding="utf-8")
    updater._set_pkgver(f, "0.8.8")
    assert f.read_text(encoding="utf-8").splitlines()[1:3] == ["pkgver=0.8.8", "pkgrel=1"]
    f.write_text("pkgname=animalinux\n", encoding="utf-8")
    with pytest.raises(RuntimeError):
        updater._set_pkgver(f, "0.8.8")


def test_pkgbuild_version_matches_the_app():
    text = (Path(__file__).resolve().parent.parent / "PKGBUILD").read_text(encoding="utf-8")
    assert re.search(r"(?m)^pkgver=(.+)$", text).group(1) == animalinux.__version__
