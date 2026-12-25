"""Los resultados llegan aunque la ventana no pare de dibujar.

Pasaba en Linux Mint sin tarjeta gráfica: el repintado (que va antes que las
tareas «cuando haya un momento libre») no dejaba hueco y traer una foto se
quedaba para siempre en «Preparando la mascota…».
"""
import re
import time
from pathlib import Path

import pytest

import animalinux
from animalinux.mainloop import on_main, when_free
from gi.repository import GLib

REDRAW = GLib.PRIORITY_HIGH_IDLE + 20         # la prioridad con la que GTK repinta
pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")      # PyGObject avisa en cada vuelta


@pytest.fixture()
def always_drawing():
    ids = [GLib.idle_add(lambda: True, priority=REDRAW)]
    yield
    for i in ids:
        GLib.source_remove(i)


def _spin(until, seconds=3):
    ctx, end = GLib.MainContext.default(), time.monotonic() + seconds
    while time.monotonic() < end and not until():
        ctx.iteration(False)
    return until()


def test_a_plain_idle_never_runs_while_drawing(always_drawing):
    got = []
    i = GLib.idle_add(got.append, 1)
    assert not _spin(lambda: got, .3)          # el motivo de que exista mainloop.py
    GLib.source_remove(i)


def test_results_arrive_while_drawing(always_drawing):
    got = []
    when_free(got.append, "a la vista", at_most=40)
    on_main(got.append, "resultado")
    assert _spin(lambda: len(got) == 2) and got == ["resultado", "a la vista"]
    assert not _spin(lambda: len(got) > 2, .2)         # y una sola vez


def test_when_free_does_not_wait_if_nothing_is_drawing():
    got, t0 = [], time.monotonic()
    when_free(got.append, 1, at_most=2000)
    assert _spin(lambda: got) and time.monotonic() - t0 < 1
    assert not _spin(lambda: len(got) > 1, .1)


def test_an_import_finishes_while_drawing(always_drawing):
    from animalinux.ui.importing import Importer

    class Shell:
        def __init__(self):
            self.notes, self.errors = [], []

        def busy(self, text):
            self.notes.append(text)

        def error(self, *a):
            self.errors.append(a)
    shell, done = Shell(), []
    imp = Importer(None, shell)
    imp._run("Preparando…", lambda: 7, done.append)
    assert _spin(lambda: done) and done == [7] and shell.notes == ["Preparando…", None]
    imp._run("Preparando…", lambda: 1 / 0, done.append)
    assert _spin(lambda: shell.errors) and done == [7] and shell.notes[-1] is None


def test_nobody_waits_for_a_free_moment_by_hand():
    root = Path(animalinux.__file__).parent
    # aquí sí vale esperar: adelantar poses si sobra tiempo, y Windows, que tiene su propio reloj
    allowed = {"mainloop.py", "overlay/poses.py", "sports/pitch.py"}
    bad = [f"{p.relative_to(root)}: {line.strip()}" for p in root.rglob("*.py")
           if p.relative_to(root).as_posix() not in allowed and "windows" not in p.parts
           for line in p.read_text(encoding="utf-8").splitlines() if re.search(r"\bidle_add\(", line)]
    assert bad == []
