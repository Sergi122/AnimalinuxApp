"""Los tutoriales de «Aprender»: pasos completos, escenas que se dibujan y se
mueven, botones que llevan a algo que existe, textos en los siete idiomas y
carpetas de ejemplo que entran limpias por el importador de verdad."""
import ast
import re
from pathlib import Path
from types import SimpleNamespace

import cairo
import pytest

from animalinux import folderimport, i18n, i18n_data, i18n_learn, settings
from animalinux.core import counter, examples
from animalinux.editors import icons
from animalinux.ui import control, importing
from animalinux.ui.pet_bits import POSES
from animalinux.ui.tutorials import BY_ID, TUTORIALS, extras, stage

ROOT = Path(__file__).resolve().parents[1] / "animalinux"
MINE = [*(ROOT / "ui" / "tutorials").glob("*.py"), ROOT / "ui" / "learn_page.py", ROOT / "core" / "examples.py"]
STEPS = [(t, i, s) for t in TUTORIALS for i, s in enumerate(t.steps)]
SCENES = [(f"{t.id}-{i}", s.scene) for t, i, s in STEPS] + [(f"{t.id}-tarjeta", t.cover) for t in TUTORIALS]


def _texts(files):
    """Los textos que pasan por tr()/N_() en esos archivos."""
    return {n.args[0].value for f in files for n in ast.walk(ast.parse(f.read_text(encoding="utf-8")))
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") in ("tr", "N_") and n.args
            and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)}


@pytest.fixture
def language():
    yield i18n.set_language
    i18n.set_language("es")


@pytest.fixture
def saved(monkeypatch):
    """Los ajustes, en memoria."""
    data = {}
    monkeypatch.setattr(settings, "get", lambda k, d=None: data.get(k, d))
    monkeypatch.setattr(settings, "set_val", data.__setitem__)
    return data


# ── contenido ────────────────────────────────────────────────────────────────
def test_the_eight_tutorials():
    assert [t.id for t in TUTORIALS] == ["first", "import", "life", "animate", "keyboard", "folders", "others", "share"]
    for t in TUTORIALS:
        assert t.title and t.promise and t.minutes >= 1 and t.cover and len(t.steps) >= 5, t.id
        for s in t.steps:
            assert s.title and s.text and s.scene, (t.id, s.title)


@pytest.mark.parametrize("lang", ["es", *i18n._TR_LANGS])
def test_every_text_is_complete(language, lang):
    language(lang)
    for t, i, s in STEPS:
        for text in (s.title, s.text, s.tip):
            assert not re.search(r"[{}]", s.say(text)), (lang, t.id, i, s.say(text))


def test_translations_are_all_used_once():
    texts = _texts(MINE)
    assert not texts - set(i18n_data.TR), "sin traducir"
    assert not set(i18n_learn.TR) - texts, "traducciones que sobran"


def test_names_of_buttons_are_the_real_ones():
    """Si alguien renombra un botón, el tutorial que lo nombra tiene que enterarse."""
    app = _texts(f for f in ROOT.rglob("*.py") if f not in MINE and not f.name.startswith("i18n"))
    old = {k for k, v in i18n._T.items()} | {v["es"] for v in i18n._T.values()}
    for t, i, s in STEPS:
        for name in s.names.values():
            assert name in app or name in old, f"{t.id} {i}: «{name}» ya no existe en la app"


# ── escenas ──────────────────────────────────────────────────────────────────
def _photo(scene, t):
    im = cairo.ImageSurface(cairo.FORMAT_ARGB32, stage.W, stage.H)
    cr = cairo.Context(im)
    scene(cr, t, stage.W, stage.H)
    cr.get_source()                      # si algo dejó el lienzo con error, salta aquí
    im.flush()
    return bytes(im.get_data())


@pytest.mark.parametrize("name,scene", SCENES, ids=[n for n, _ in SCENES])
def test_scene_draws_and_moves(name, scene):
    photos = [_photo(scene, scene.T * k / 9) for k in range(9)] + [_photo(scene, scene.still)]
    assert len(set(photos)) >= 4, "casi no se mueve"
    assert _photo(scene, 0.4) == _photo(scene, 0.4 + scene.T), "da un salto al volver a empezar"


@pytest.mark.parametrize("lang", ["de", "ja"])
def test_scenes_draw_in_other_languages(language, lang):
    language(lang)
    stage.forget()
    for _name, scene in SCENES:
        _photo(scene, scene.still)
    stage.forget()


# ── botones ──────────────────────────────────────────────────────────────────
def test_buttons_do_something_that_exists():
    from animalinux.app import AnimaApp
    places = {p for p, _icon, _name in control.PLACES}
    done = []

    class Fake:
        """Anota lo que se le pide y comprueba que la clase de verdad lo tiene."""
        def __init__(self, real):
            self._real = real

        def __getattr__(self, name):
            assert hasattr(self._real, name), f"{self._real.__name__}.{name} no existe"
            return lambda *a, **k: done.append((name, a, k))
    shell = Fake(control.ControlWindow)
    shell.importer = Fake(importing.Importer)
    page = SimpleNamespace(app=Fake(AnimaApp), shell=shell)
    n = 0
    for t, i, s in STEPS:
        for text, icon, fn in s.do:
            assert icons.icon_texture(icon, 18) is not None, f"{t.id} {i}: no hay icono «{icon}»"
            if hasattr(fn, "place"):
                assert fn.place in places, (t.id, i, fn.place)
            if hasattr(fn, "kind"):                      # las carpetas de ejemplo se prueban aparte
                assert fn.kind in examples.NAMES
            elif fn.__name__ != "_bongocat":             # abre el navegador
                fn(page)
                n += 1
    assert len(done) == n >= 12


# ── nombres de piezas, movimientos y teclas ──────────────────────────────────
def test_reference_lists_match_the_app():
    assert set(examples.LIFE) == set(POSES) and len(POSES) == 15
    assert set(POSES) <= set(folderimport.KNOWN_POSES)
    pieces = {p for name in extras.PIECES for p in name.split(", ")}
    known = {*folderimport.KNOWN_POSES, *counter.PAD_LAYERS, counter.KEYS_DIR, counter.KEYLIT_DIR}
    assert pieces <= known, pieces - known
    names = {k.strip() for _what, line in extras.KEYS for k in re.split(r",|…", line)}
    real = {*counter.KEY_NAMES.values(), *counter.PAD_NAMES.values()}
    assert names <= real, names - real


# ── carpetas de ejemplo ──────────────────────────────────────────────────────
@pytest.mark.parametrize("kind", ["life", "counter"])
def test_example_folder_imports_clean(library, tmp_path, kind):
    folder = Path(examples.write(kind, tmp_path))
    aid, problems = folderimport.import_folder(library, folder)
    anim = library.animations[aid]
    assert problems == {}
    assert anim["mode"] == kind
    if kind == "life":
        assert set(anim["poses"]) == set(POSES)
    else:
        assert set(anim["poses"]) == set(examples.COUNTER)
        drawn = {counter.KEY_NAMES[code] for code, *_ in examples.keys_of()}
        for sub in (counter.KEYS_DIR, counter.KEYLIT_DIR):
            assert {f.stem for f in (library.frames_dir(aid) / sub).glob("*.png")} == drawn
    again = Path(examples.write(kind, tmp_path))
    assert again != folder and folder.is_dir(), "no debe pisar una carpeta que ya estaba"


# ── la página ────────────────────────────────────────────────────────────────
def test_page_opens_every_step_and_remembers(saved):
    from gi.repository import Gtk
    if not Gtk.init_check():
        pytest.skip("sin pantalla")
    from animalinux.ui.learn_page import LearnPage
    back = []
    shell = SimpleNamespace(set_back=lambda text, cb=None: back.append(text), go=lambda *a, **k: None, importer=None)
    page = LearnPage(SimpleNamespace(), shell)
    page.opened()
    assert page.scroller.get_visible() and not page._player.get_visible() and back[-1] is None
    for t, i, s in STEPS:
        page.opened(tutorial=t.id, step=i)
        assert page._player.get_visible() and not page.scroller.get_visible() and back[-1]
        if s.more:
            assert isinstance(s.more[1](), Gtk.Widget)
    assert saved["learn_done"] == [t.id for t in TUTORIALS]
    page.opened(tutorial="keyboard", step=6)
    page.closed()
    page.opened()                        # vuelve de otro lugar: sigue en su paso
    assert page._tut is BY_ID["keyboard"] and page._step == 6
    page.opened()                        # pulsa «Aprender» estando dentro: la lista
    assert page._tut is None


def test_only_one_picture_moves_in_the_list(saved):
    from gi.repository import Gtk
    if not Gtk.init_check():
        pytest.skip("sin pantalla")
    from animalinux.ui import kit
    from animalinux.ui.learn_page import Cover, LearnPage

    def covers(w):
        for c in kit.children(w):
            if isinstance(c, Cover):
                yield c
            yield from covers(c)
    page = LearnPage(SimpleNamespace(), SimpleNamespace(set_back=lambda *a: None))
    page.opened()
    first, *rest = covers(page._list)
    assert len(rest) == len(TUTORIALS) - 1
    assert [c.playing for c in (first, *rest)].count(True) == 1 and first.playing
    page._play(rest[2])
    assert rest[2].playing and not first.playing
    page._play(None)
    assert first.playing and not rest[2].playing
