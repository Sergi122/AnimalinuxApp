"""Las ventanas llaman a métodos de la app, del gestor y de la biblioteca. Si la
llamada no encaja con la firma, el botón no hace nada (pasó con «Editar ▾ → Píxel
art»: pose= no existía). Se comprueba leyendo el código, sin abrir ventanas."""
import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent / "animalinux"
CLASSES = {"app": ("app.py", "AnimaApp"), "manager": ("core/mascot_manager.py", "MascotManager"),
           "library": ("core/library.py", "Library"), "companion": ("core/companion.py", "Companion")}


def _methods(rel, name):
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)
    return {f.name: f.args for f in cls.body if isinstance(f, ast.FunctionDef)
            and not any(isinstance(d, ast.Name) and d.id in ("staticmethod", "property")
                        for d in f.decorator_list)}


def _problem(call, a):
    if any(isinstance(x, ast.Starred) for x in call.args) or any(k.arg is None for k in call.keywords):
        return None
    names = [x.arg for x in a.posonlyargs + a.args][1:]           # sin self
    kwonly = [x.arg for x in a.kwonlyargs]
    given = {k.arg for k in call.keywords}
    if len(call.args) > len(names) and a.vararg is None:
        return f"sobran argumentos ({len(call.args)} de {len(names)})"
    bad = given - set(names) - set(kwonly)
    if bad and a.kwarg is None:
        return f"no acepta {sorted(bad)}"
    need = set(names[:len(names) - len(a.defaults)]) - set(names[:len(call.args)]) - given
    need |= {k for k, d in zip(kwonly, a.kw_defaults) if d is None} - given
    return f"falta {sorted(need)}" if need else None


@pytest.mark.parametrize("receiver", sorted(CLASSES))
def test_calls_match_the_signatures(receiver):
    methods = _methods(*CLASSES[receiver])
    seen, wrong = 0, []
    for f in sorted(ROOT.rglob("*.py")):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)):
                continue
            v = n.func.value
            owner = v.attr if isinstance(v, ast.Attribute) else v.id if isinstance(v, ast.Name) else ""
            if owner != receiver or n.func.attr not in methods:
                continue
            seen += 1
            p = _problem(n, methods[n.func.attr])
            if p:
                wrong.append(f"{f.relative_to(ROOT)}:{n.lineno} {receiver}.{n.func.attr}: {p}")
    assert seen and not wrong, "\n".join(wrong)
