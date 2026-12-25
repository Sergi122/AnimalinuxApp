"""Las carpetas de una mascota: qué nombres se entienden y cuáles se avisan."""
from PIL import Image

from animalinux import folderimport as F


def test_names_in_any_language_and_spelling():
    for name, pose in {"walk": "walk", "Walk": "walk", "Caminar": "walk", "SALTAR": "jump", "Key Left": "key_left",
                       "key-right": "key_right", "Dormir": "sleep", "Schlafen": "sleep", "歩く": "walk"}.items():
        assert F.pose_of(name) == pose, name
    assert F.pose_of("cosas") is None


def test_unknown_folder_is_reported(tmp_path):
    for name in ("default", "Caminar", "volar", "keys"):
        (tmp_path / name).mkdir()
        for i in range(2):
            Image.new("RGBA", (16, 16), (200, 90, 40, 255)).save(tmp_path / name / f"{i}.png")
    poses = F.scan_folder(tmp_path)
    assert set(poses) == {"default", "walk", "volar"}
    assert set(F.validate_poses(poses)) == {"volar"}
