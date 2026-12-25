"""
Lo que hace en pantalla una mascota «Contador» (ver core/counter.py).

  counter_hit(tipo, lado, tecla)  tocaste una tecla ("key") o hiciste clic
      ("click"): pasa a esa pose y AVANZA UN CUADRO por pulsación. Si dejas de
      pulsar, la pose termina de reproducirse sola y vuelve a «default». Así
      un gato con dos cuadros en «key» (pata izquierda / pata derecha) teclea
      a tu ritmo, y un «click» de varios cuadros (la pata baja, el ratón huye)
      se ve entero con un solo clic.
  counter_show(teclas, clics)     cartelito con el conteo de hoy (y, un
      instante, la tecla que pulsaste).

Usa SOLO las poses que dibujó el autor; la app no inventa cuadros. Si le falta
la pose, cuenta igual y da un saltito (como una GIF).

Con teclado (capas «paw» / «mouse» y las 4 esquinas en anim["rig"]): la
tecla que pulsas se ilumina en su sitio del dibujo, la pata va hasta ella y
la mano del mouse se mueve con tu mouse y aprieta mientras haces clic.

Con mando (capa «gamepad»): al tocar el tuyo, guarda el teclado y toma el
mando; sus botones se encienden, las palancas se mueven y las manos aprietan.
Un rato después de soltarlo, o en cuanto tecleas, vuelve a lo de antes.
"""
import json
import time
from pathlib import Path

from gi.repository import GLib

from ..core.gamepad import side as pad_side
from . import bubble as _bubble

HELD = float("inf")      # el dibujo de un botón se queda mientras lo aprietas
KEY_SHOW_S = 0.9         # cuánto se ve la tecla que pulsaste
CONTINUE_S = 0.8         # si vuelves a pulsar antes de esto, sigue desde el cuadro siguiente
GLOW_S = 0.22            # cuánto queda encendida una tecla
PRESS_S = 0.11           # la pata pulsa y se levanta
REST_S = 0.9             # sin teclear: la pata vuelve a su sitio
GLOW = (1.0, 0.86, 0.25, 0.62)
RING = (1.0, 0.78, 0.12, 0.95)
PAW_AT = 0.2             # la punta de la pata apoya arriba de la tecla: la letra se sigue viendo
MOUSE_SPAN = (1400.0, 800.0)  # cuentas de ratón ≈ una pantalla: la mano va donde está tu cursor
TICK_MS = 16
KEY_HOLD_S = 0.16        # cuánto se ve el dibujo de la tecla pulsada
LIT_S = 0.35             # cuánto queda encendida cada tecla (keylit/), aunque teclees rápido
TRAIL_S = 1.8            # cuánto tarda en borrarse lo que dibuja en la tableta
TRAIL_RGB = (0.35, 0.95, 1.0)
TRAIL_W = 0.006          # grosor del trazo (fracción del ancho)
BTN_GLOW = (0.45, 0.95, 1.0, 0.75)
KPS_WINDOW = 2.0         # teclas por segundo: las de los últimos 2 s
PAD_REST_S = 8.0         # sin tocar el mando: vuelve al teclado
PAD_LEAN = 0.45          # cuánto acompaña la mano a su palanca


class CounterMixin:
    _hit_next = None         # pose -> siguiente cuadro
    _hit_at = None           # pose -> instante de la última pulsación
    _space_alt = 1
    _counter_text = None
    _counter_key = None
    _counter_key_id = 0
    _counter_vals = (0, 0, 0)

    # ── con teclado: capas ───────────────────────────────────────────────
    _rig = None              # dict listo (celdas, puntas…) o False si no tiene

    def _rig_setup(self):
        """Prepara lo que hace falta para las capas (una vez, o si cambió rig)."""
        from ..core import counter as _c
        dev = _c.device(self.anim)
        key = json.dumps([self.anim.get("rig") or {}, dev], sort_keys=True)
        if self._rig is not None and (self._rig is False or self._rig.get("key") == key):
            return self._rig
        tab = dev == "tablet"                      # tableta de dibujo: sin teclado
        pawpose = "paw_tablet" if tab and self._has_pose("paw_tablet") else "paw"
        paw = self._has_pose(pawpose)
        pawl = not tab and self._has_pose("paw_left")
        hand = "pen" if tab else "mouse"           # la otra mano: pluma o mouse
        mouse = dev is not None and self._has_pose(hand)
        unders = []
        for u in (("tablet",) if tab else ("mousepad", "keyboard")):
            if dev is not None and self._has_pose(u):
                unders.append(self._frames_for(u)[0])
        quad = None if tab else _c.keyboard_quad(self.anim)
        kdir = Path(self._frames_dir) / _c.KEYS_DIR
        knames = {f.stem: f for f in kdir.glob("*.png")} if kdir.is_dir() and not tab else {}
        ldir = Path(self._frames_dir) / _c.KEYLIT_DIR
        lnames = {f.stem: f for f in ldir.glob("*.png")} if ldir.is_dir() and not tab else {}
        rig = self.anim.get("rig") or {}
        pad = self._pad_setup(rig)
        if not (paw or mouse or quad or knames or pad):
            self._rig = False
            return False
        layout = rig.get("layout", "60")
        cells = {}
        if quad:
            cells = {c: self._frac_box(b) for c, b in _c.key_cells(quad, layout).items()}
        ow, oh = self._orig_canvas()
        rng = rig.get("mouse_range") or (ow * 0.07, oh * 0.05)
        self._rig = {
            "key": key, "layout": layout, "cells": cells,
            "paw": self._frames_for(pawpose) if paw else None,
            "mouse": self._frames_for(hand) if mouse else None,
            "under": unders,          # alfombrilla y teclado, o la tableta (debajo de las manos)
            "tip": self._paw_tip(pawpose) if paw else (0.0, 0.0),
            "range": (rng[0] / ow, rng[1] / oh),
            "glows": {},            # código → hasta cuándo
            "paw_at": [0.0, 0.0], "paw_to": [0.0, 0.0], "paw_down": 0.0, "paw_last": 0.0,
            "ms": [0.0, 0.0], "ms_down": False, "ms_last": 0.0,
            "tick": 0,
            "arm": self._arm_setup(rig.get("arm"), "paw") if paw and not tab else None,
            "marm": (self._arm_setup((rig.get("tablet_arm") if tab else None) or rig.get("mouse_arm"), hand)
                     if mouse else None),
            # segunda pata (opcional): la mano del mouse lo suelta para la mitad izquierda
            "pawl": self._frames_for("paw_left") if pawl else None,
            "tipl": self._paw_tip("paw_left") if pawl else (0.0, 0.0),
            "arml": self._arm_setup(rig.get("arm_left"), "paw_left") if pawl else None,
            "pl_on": False, "pl_at": [0.0, 0.0], "pl_to": [0.0, 0.0], "pl_down": 0.0, "pl_last": 0.0,
            "split": (sum((b[0] + b[2]) / 2 for b in cells.values()) / len(cells)) if cells else 0.5,
            # un dibujo por tecla (carpeta keys/): se cargan al usarlos
            # y el que se ve ahora de cada lado: lado → [textura, hasta cuándo, nombre]
            "kfiles": knames, "ktex": {}, "kshow": {},
            # de qué lado es cada dibujo de tecla (BongoCat: left-keys/right-keys)
            "kside": dict(self.anim.get("key_sides") or {}),
            # la otra pata en reposo (levantada); se esconde con una tecla de su lado
            "idle_l": (self._frames_for("paw_idle_left")[0]
                       if not tab and self._has_pose("paw_idle_left") else None),
            "lfiles": lnames, "ltex": {}, "lit": {},    # teclas encendidas (nombre → hasta)
            # tableta (opcional): la pluma dibuja donde mueves el mouse
            "tablet": ([self._frac(*p) for p in rig["tablet"]]
                       if tab and _quad_ok(rig.get("tablet")) else None),
            # botones de la tableta que pulsa la otra mano cuando tecleas
            "kbtns": [self._frac_box(b) for b in (rig.get("key_buttons") or []) if _box_ok(b)][:8]
            if tab else [],
            "kb_lit": {}, "kb_i": 0,
            "pen_tip": self._frac(*rig["pen_tip"]) if _pt_ok(rig.get("pen_tip")) else None,
            "trail": [],            # (instante, x, y, apretando)
            # botones dibujados que se encienden con cada botón del mouse
            "btns": {int(k): self._frac_box(v) for k, v in (rig.get("buttons") or {}).items()
                     if tab and str(k) in ("1", "2", "3") and _box_ok(v)},
            "ms_btn": 1,
            "btn_down": set(),
            "pad": pad,
        }
        self._rig_render()
        return self._rig

    def _pad_setup(self, rig):
        """El mando de su dibujo (capas «gamepad», «stick», «pad_left» y «pad_right»), o None."""
        if not self._has_pose("gamepad"):
            return None
        ow, oh = self._orig_canvas()
        rng = rig.get("pad_range") if _pt_ok(rig.get("pad_range")) else (ow * 0.012, oh * 0.012)
        boxes = rig.get("pad_buttons")
        return {
            "body": self._frames_for("gamepad")[0],
            "sticks": self._frames_for("stick")[:2] if self._has_pose("stick") else [],
            "hands": [self._frames_for(p) if self._has_pose(p) else [] for p in ("pad_left", "pad_right")],
            "btns": {str(k): self._frac_box(v) for k, v in (boxes.items() if isinstance(boxes, dict) else ())
                     if _box_ok(v)},
            "range": (rng[0] / ow, rng[1] / oh),
            "down": set(), "lit": {}, "at": [[0.0, 0.0], [0.0, 0.0]], "on": False, "last": 0.0, "id": 0,
        }

    def _arm_setup(self, arm, layer="paw"):
        """Brazo opcional (rig["arm"] para la pata, rig["mouse_arm"] para la mano
        del mouse = {"shoulder": [x, y], "width": px, "wrist": [x, y]}): la app
        lo dibuja en píxeles del hombro (fijo) a la muñeca (que se mueve con la
        capa), así la mano no queda flotando ni el hombro se desliza. Colores
        sacados de la propia capa. Con "smooth": true el brazo es de bordes
        limpios (para dibujos que no son pixel art), con "line_width" y "shade"."""
        if not arm or not arm.get("shoulder"):
            return None
        files = sorted((Path(self._frames_dir) / layer).glob("frame_*.png"))
        if not files:
            return None
        try:
            from PIL import Image
            im = Image.open(str(files[0])).convert("RGBA")
        except Exception:  # noqa: BLE001
            return None
        b = im.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox()
        if not b:
            return None
        # colores del pelaje: de la pata que teclea (la capa del mouse tiene el
        # mouse, que no es del color del brazo), o los que fijó el autor
        src = im
        pfiles = sorted((Path(self._frames_dir) / "paw").glob("frame_*.png"))
        if layer != "paw" and pfiles:
            try:
                src = Image.open(str(pfiles[0])).convert("RGBA")
            except Exception:  # noqa: BLE001
                src = im
        cols = [c for n, c in sorted(src.getcolors(1 << 16) or [], reverse=True) if c[3] > 200]
        if not cols:
            return None
        fill = cols[0]
        line = min(cols, key=lambda c: c[0] + c[1] + c[2])
        if arm.get("color"):
            try:
                fill = tuple(int(v) for v in arm["color"][:3]) + (255,)
            except (TypeError, ValueError):
                pass
        if self._crop_box and self._orig_size:
            x0, y0, x1, y1 = self._crop_box
        else:
            x0, y0 = 0, 0
            x1, y1 = self._orig_canvas()
        wrist = arm.get("wrist") or ((b[0] + b[2]) / 2, b[1] + 1)
        sx, sy = arm["shoulder"]
        try:
            bend = float(arm.get("bend", 0.0))
        except (TypeError, ValueError):
            bend = 0.0
        return {"size": (x1 - x0, y1 - y0), "shoulder": (sx - x0, sy - y0),
                "wrist": (wrist[0] - x0, wrist[1] - y0), "w": float(arm.get("width", 5)),
                "bend": bend, "fill": fill, "line": line, "cache": {}, "smooth": bool(arm.get("smooth")),
                "line_w": float(arm.get("line_width", 1.5)), "shade": arm.get("shade")}

    def _arm_layer(self, a, fx, fy):
        """La capa del brazo, con la mano desplazada (fx, fy) del lienzo."""
        w, h = a["size"]
        dx, dy = fx * w, fy * h
        if not a["smooth"]:
            dx, dy = round(dx), round(dy)
            if (dx, dy) in a["cache"]:
                return a["cache"][(dx, dy)]
        p0 = a["shoulder"]
        p1 = (a["wrist"][0] + dx, a["wrist"][1] + dy)
        # curva (como el brazo de Bongo Cat Mver): el codo sale hacia un lado
        vx, vy = p1[0] - p0[0], p1[1] - p0[1]
        ln = max(1e-6, (vx * vx + vy * vy) ** 0.5)
        c = ((p0[0] + p1[0]) / 2 - vy / ln * a["bend"], (p0[1] + p1[1]) / 2 + vx / ln * a["bend"])
        if a["smooth"]:
            return ("arm", a, p0, c, p1)
        from PIL import Image, ImageDraw
        from gi.repository import Gdk
        n = max(8, int(ln))
        pts = [tuple((1 - t) ** 2 * p0[k] + 2 * (1 - t) * t * c[k] + t * t * p1[k] for k in (0, 1))
               for t in (i / n for i in range(n + 1))]
        ww = max(2.0, a["w"])
        # solo el trozo del brazo: guardar el lienzo entero por postura eran cientos de MB
        m = int(ww / 2) + 3
        x0, y0 = (int(min(p[k] for p in pts)) - m for k in (0, 1))
        x1, y1 = (int(max(p[k] for p in pts)) + m for k in (0, 1))
        im = Image.new("RGBA", (x1 - x0, y1 - y0))
        d = ImageDraw.Draw(im)
        for col, r in ((a["line"], ww / 2 + 1), (a["fill"], ww / 2)):
            for x, y in pts:
                d.ellipse([x - x0 - r, y - y0 - r, x - x0 + r, y - y0 + r], fill=col)
        tex = Gdk.MemoryTexture.new(im.width, im.height, Gdk.MemoryFormat.R8G8B8A8,
                                    GLib.Bytes.new(im.tobytes()), im.width * 4)
        if len(a["cache"]) > 100:
            a["cache"].clear()
        a["cache"][(dx, dy)] = ("box", tex, x0 / w, y0 / h, x1 / w, y1 / h)
        return a["cache"][(dx, dy)]

    def _orig_canvas(self):
        if self._crop_box and self._orig_size:
            return self._orig_size
        return tuple(self._base_size or (1, 1))

    def _frac(self, x, y):
        """Píxel del dibujo original → fracción del cuadro que se muestra."""
        if self._crop_box and self._orig_size:
            x0, y0, x1, y1 = self._crop_box
        else:
            x0, y0 = 0, 0
            x1, y1 = self._orig_canvas()
        return (x - x0) / max(1, x1 - x0), (y - y0) / max(1, y1 - y0)

    def _frac_box(self, b):
        fx0, fy0 = self._frac(b[0], b[1])
        fx1, fy1 = self._frac(b[2], b[3])
        return fx0, fy0, fx1, fy1

    def _paw_tip(self, layer="paw"):
        """Punta de la pata (fracción): el centro de abajo del dibujo del
        cuadro que pulsa (el 2.º si hay; si no, el 1.º), o la que marcó el autor."""
        name = {"paw": "paw_tip", "paw_left": "paw_left_tip"}.get(layer)
        tip = (self.anim.get("rig") or {}).get(name) if name else None
        if tip:
            return self._frac(*tip)
        folder = Path(self._frames_dir) / layer
        files = sorted(folder.glob("frame_*.png"))
        if not files:
            return 0.5, 0.5
        try:
            from PIL import Image
            im = Image.open(str(files[min(1, len(files) - 1)])).convert("RGBA")
            b = im.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox()
        except Exception:  # noqa: BLE001
            b = None
        if not b:
            return 0.5, 0.5
        return self._frac((b[0] + b[2]) / 2, b[3] - 1)

    def _rig_render(self):
        r = self._rig
        if not r:
            return
        now = time.monotonic()
        if r["pad"] and r["pad"]["on"]:
            self._paintable.set_layers(self._pad_layers(r["pad"], now))
            return
        layers = []
        rings = []
        for u in r.get("under") or ():
            layers.append(("tex", u, 0.0, 0.0))
        for i, until in list(r["kb_lit"].items()):
            if until < now:
                del r["kb_lit"][i]
            else:
                layers.append(("glow", BTN_GLOW) + tuple(r["kbtns"][i]))
        for code, until in list(r["glows"].items()):
            if until < now:
                del r["glows"][code]
                continue
            box = r["cells"].get(code)
            if box:
                layers.append(("glow", GLOW) + tuple(box))
                rings.append(("ring", RING) + tuple(box))
        for name, until in list(r["lit"].items()):
            if until < now:
                del r["lit"][name]
            elif r["ltex"].get(name) is not None:
                layers.append(("tex", r["ltex"][name], 0.0, 0.0))
        typing_left = bool(r["pawl"]) and r["pl_on"]
        shown = {s: k[0] for s, k in r["kshow"].items() if now < k[1]}
        if r["mouse"]:
            if typing_left:          # la mano está tecleando: el mouse solo (3.er cuadro si hay)
                fr = r["mouse"][2] if len(r["mouse"]) > 2 else None
            else:
                i = 0
                if r["ms_down"]:
                    # 2.º cuadro: clic izquierdo; 3.º (si hay y no es la mano suelta): derecho
                    i = 2 if (r["ms_btn"] == 3 and len(r["mouse"]) > 2 and not r["pawl"]) else 1
                fr = r["mouse"][min(i, len(r["mouse"]) - 1)]
            mx, my = r["ms"][0] * r["range"][0], r["ms"][1] * r["range"][1]
            if r["tablet"]:
                px, py = self._pen_at()
                tip = r["pen_tip"] or (0.0, 0.0)
                mx, my = px - tip[0], py - tip[1]
                pts = []
                for t, x, y, down in r["trail"]:
                    a = 1.0 - (now - t) / TRAIL_S
                    pts.append((x, y, max(0.0, a), 1.8 if down else 1.0))
                if len(pts) > 1:
                    layers.append(("trail", TRAIL_RGB, TRAIL_W, pts))
            for b in r["btn_down"]:
                box = r["btns"].get(b)
                if box:
                    layers.append(("glow", BTN_GLOW) + tuple(box))
            if r.get("marm") and not typing_left:
                layers.append(self._arm_layer(r["marm"], mx, my))
            if fr is not None:
                layers.append(("tex", fr, mx, my))
        if typing_left:
            down = now < r["pl_down"] and len(r["pawl"]) > 1
            if r.get("arml"):
                layers.append(self._arm_layer(r["arml"], *r["pl_at"]))
            layers.append(("tex", r["pawl"][1 if down else 0], r["pl_at"][0], r["pl_at"][1]))
        if r.get("idle_l") is not None and "left" not in shown:
            layers.append(("tex", r["idle_l"], 0.0, 0.0))
        for tex in shown.values():
            layers.append(("tex", tex, 0.0, 0.0))       # la pata pulsando ESA tecla
        if r["paw"] and "right" not in shown:
            down = now < r["paw_down"] and len(r["paw"]) > 1
            fr = r["paw"][1 if down else 0]
            if r.get("arm"):
                layers.append(self._arm_layer(r["arm"], *r["paw_at"]))
            layers.append(("tex", fr, r["paw_at"][0], r["paw_at"][1]))
        self._paintable.set_layers(layers + rings)

    def _rig_wake(self):
        r = self._rig
        if r and not r["tick"]:
            r["tick"] = GLib.timeout_add(TICK_MS, self._rig_step)

    def _rig_step(self):
        r = self._rig
        if not r:
            return False
        now = time.monotonic()
        busy = (bool(r["glows"]) or bool(r["lit"]) or bool(r["kb_lit"]) or now < r["paw_down"]
                or now < r["pl_down"])
        if r["pad"] and r["pad"]["lit"]:
            busy = True
        for s, k in list(r["kshow"].items()):
            if now >= k[1]:
                del r["kshow"][s]
            elif k[1] != HELD:                 # un botón mantenido no necesita reloj
                busy = True
        if r["pl_on"]:
            if now - r["pl_last"] > REST_S:
                r["pl_on"] = False             # vuelve al mouse
            else:
                busy = True
                for i in (0, 1):
                    d = r["pl_to"][i] - r["pl_at"][i]
                    r["pl_at"][i] = r["pl_to"][i] if abs(d) <= 0.002 else r["pl_at"][i] + d * 0.55
        # la pata vuelve a su sitio si dejas de teclear
        if r["paw"] and now - r["paw_last"] > REST_S:
            r["paw_to"] = [0.0, 0.0]
        for i in (0, 1):
            d = r["paw_to"][i] - r["paw_at"][i]
            if abs(d) > 0.002:
                r["paw_at"][i] += d * 0.55
                busy = True
            else:
                r["paw_at"][i] = r["paw_to"][i]
        if r["paw"] and r["paw_at"] != [0.0, 0.0]:
            busy = True                       # aún espera para volver
        # el mouse se queda donde lo dejas (como tu cursor); topa en los bordes
        if r["trail"]:
            while r["trail"] and now - r["trail"][0][0] > TRAIL_S:
                r["trail"].pop(0)
            busy = busy or bool(r["trail"])
        self._rig_render()
        if not busy:
            r["tick"] = 0
            return False
        return True

    def _rig_key(self, code):
        """La pata va a la tecla y la ilumina. True si la mascota tiene pata/teclado."""
        r = self._rig_setup()
        if not r:
            return False
        from ..core import counter as _c
        self._pad_away()
        now = time.monotonic()
        name = _c.key_image(code, r["kfiles"]) if r["kfiles"] else None
        if name is None and r["kfiles"] and code is None:
            name = "Space" if "Space" in r["kfiles"] else next(iter(sorted(r["kfiles"])))
        if name is not None and self._key_picture(name, now + KEY_HOLD_S):
            return True
        if r["kbtns"]:                           # tableta: pulsa uno de sus botones
            r["kb_i"] = (r["kb_i"] + 1) % len(r["kbtns"])
            r["kb_lit"][r["kb_i"]] = now + GLOW_S
        box = _c.key_cell(r["cells"], code, r["layout"]) if r["cells"] else None
        if box is not None:
            code_key = next((k for k, v in r["cells"].items() if v == box), code)
            r["glows"][code_key] = now + GLOW_S
            cx, cy = (box[0] + box[2]) / 2, box[1] + (box[3] - box[1]) * PAW_AT
            if r["pawl"] and cx < r["split"]:
                to = [cx - r["tipl"][0], cy - r["tipl"][1]]
                if not r["pl_on"]:
                    r["pl_at"] = list(to)        # suelta el mouse y aparece en la tecla
                r["pl_on"], r["pl_to"] = True, to
                r["pl_down"] = r["pl_last"] = now
                r["pl_down"] += PRESS_S
                self._rig_render()
                self._rig_wake()
                return True
            if r["paw"]:
                r["paw_to"] = [cx - r["tip"][0], cy - r["tip"][1]]
        if r["paw"]:
            r["paw_down"] = now + PRESS_S
            r["paw_last"] = now
        self._rig_render()
        self._rig_wake()
        return bool(r["paw"] or box is not None)

    def _key_picture(self, name, until):
        """Enseña el dibujo de esa tecla (o botón) hasta `until`. False si no se pudo leer."""
        r = self._rig
        tex = r["ktex"].get(name)
        if tex is None:
            tex = r["ktex"][name] = self._load_texture(r["kfiles"][name])
        if name in r["lfiles"]:
            if name not in r["ltex"]:
                r["ltex"][name] = self._load_texture(r["lfiles"][name])
            r["lit"][name] = time.monotonic() + LIT_S
        if tex is None:
            return False
        r["kshow"][r["kside"].get(name, "right")] = [tex, until, name]
        self._rig_render()
        self._rig_wake()
        return True

    # ── el mando de juego ────────────────────────────────────────────────
    def _pad_layers(self, p, now):
        for b, until in list(p["lit"].items()):
            if until < now:
                del p["lit"][b]
        lit = p["down"] | set(p["lit"])
        layers = [("tex", p["body"], 0.0, 0.0)]
        for b in sorted(lit):
            if b in p["btns"]:
                layers.append(("light", BTN_GLOW) + tuple(p["btns"][b]))
        rx, ry = p["range"]
        for i, tex in enumerate(p["sticks"]):
            x, y = p["at"][i]
            press = ("ls", "rs")[i] in lit
            layers.append(("tex", tex, x * rx, y * ry + (0.3 * ry if press else 0.0)))
        for i, hand in enumerate(p["hands"]):
            if hand:
                down = any((pad_side(b) < 0) == (i == 0) for b in lit)
                x, y = p["at"][i]
                layers.append(("tex", hand[1 if down and len(hand) > 1 else 0], x * rx * PAD_LEAN, y * ry * PAD_LEAN))
        return layers

    def _pad_take(self):
        """Guarda el teclado y toma el mando (o sigue con él)."""
        p = self._rig["pad"]
        p["last"] = time.monotonic()
        if not p["on"]:
            p["on"] = True
            self._gif_bop(0.35, 1)
        if not p["id"]:
            p["id"] = GLib.timeout_add_seconds(2, self._pad_check)

    def _pad_check(self):
        """¿Hace rato que no tocas el mando? Lo deja y vuelve al teclado."""
        p = self._rig["pad"] if self._rig else None
        if not p:
            return False
        if p["on"] and (p["down"] or time.monotonic() - p["last"] < PAD_REST_S):
            return True
        p["id"] = 0
        self._pad_away()
        return False

    def _pad_away(self):
        p = self._rig["pad"] if self._rig else None
        if p and p["on"]:
            p["on"] = False
            p["down"].clear()
            p["lit"].clear()
            p["at"] = [[0.0, 0.0], [0.0, 0.0]]
            self._rig_render()

    def counter_pad(self, button, side=1):
        """Apretaste un botón del mando."""
        if self._paused or self._dragging or getattr(self, "_leaving", False):
            return
        from ..core import counter as _c
        r = self._rig_setup()
        if self.anim.get("kps", False):
            self._kps_note()
        if r and r["pad"]:
            self._pad_take()
            r["pad"]["down"].add(button)
            r["pad"]["lit"][button] = time.monotonic() + GLOW_S   # un toque muy corto también se ve
            self._rig_render()
            self._rig_wake()
            return
        name = _c.pad_image(button, r["kfiles"]) if r and r["kfiles"] else None
        if name is not None and self._key_picture(name, HELD):
            return
        self.counter_hit("key", side, _c.PAD_LABELS.get(button), _c.PAD_KEYS.get(button), kps=False)

    def counter_pad_release(self, button):
        r = self._rig
        if not r:
            return
        if r["pad"]:
            r["pad"]["down"].discard(button)
            r["pad"]["last"] = time.monotonic()
            if r["pad"]["on"]:
                self._rig_render()
        elif r["kfiles"]:
            from ..core import counter as _c
            name = _c.pad_image(button, r["kfiles"])
            for k in r["kshow"].values():
                if k[2] == name and k[1] == HELD:
                    k[1] = time.monotonic() + KEY_HOLD_S / 2
                    self._rig_wake()

    def counter_stick(self, side, x, y):
        """Moviste una palanca (0 izquierda, 1 derecha)."""
        if self._paused or self._dragging or getattr(self, "_leaving", False):
            return
        r = self._rig_setup()
        if not r or not r["pad"]:
            return
        p = r["pad"]
        if not p["on"] and abs(x) + abs(y) < 0.3:        # (las palancas gastadas bailan solas)
            return                             # un roce no le hace soltar el teclado
        self._pad_take()
        p["at"][side] = [x, y]
        self._rig_render()

    def counter_move(self, dx, dy):
        r = self._rig_setup()
        if not r or not r["mouse"] or self._paused:
            return
        r["ms"][0] = max(-1.0, min(1.0, r["ms"][0] + dx / MOUSE_SPAN[0]))
        r["ms"][1] = max(-1.0, min(1.0, r["ms"][1] + dy / MOUSE_SPAN[1]))
        r["ms_last"] = time.monotonic()
        if r["tablet"]:
            self._pen_dot(r["ms_last"])
        r["pl_on"] = False                       # la mano vuelve al mouse
        if r["pad"] and r["pad"]["on"]:
            return                               # un codazo al mouse no le quita el mando
        self._rig_render()
        self._rig_wake()

    def _pen_at(self):
        """Dónde está la punta de la pluma: tu cursor llevado a la tableta."""
        from ..core import counter as _c
        r = self._rig
        return _c._lerp_quad(r["tablet"], (r["ms"][0] + 1) / 2, (r["ms"][1] + 1) / 2)

    def _pen_dot(self, now):
        r = self._rig
        x, y = self._pen_at()
        tr = r["trail"]
        if tr and abs(tr[-1][1] - x) + abs(tr[-1][2] - y) < 0.0015 and tr[-1][3] == r["ms_down"]:
            tr[-1] = (now, x, y, r["ms_down"])
            return
        tr.append((now, x, y, r["ms_down"]))
        if len(tr) > 600:
            del tr[0]

    def counter_release(self, button=1):
        r = self._rig
        if r and button in r["btn_down"]:
            r["btn_down"].discard(button)
            self._rig_render()
        if r and r["mouse"] and r["ms_down"] and not r["btn_down"]:
            r["ms_down"] = False
            r["ms_last"] = time.monotonic()
            self._rig_render()
            self._rig_wake()

    def _rig_click(self, button=1):
        r = self._rig_setup()
        if not r or not r["mouse"]:
            return False
        self._pad_away()
        r["ms_down"] = True
        r["ms_last"] = time.monotonic()
        if button in (1, 2, 3):
            r["btn_down"].add(button)
            r["ms_btn"] = button
        if r["tablet"]:
            self._pen_dot(r["ms_last"])
            self._rig_wake()
        r["pl_on"] = False
        self._rig_render()
        return True

    def rig_reset(self):
        """Cambió el teclado marcado o las capas: rehacer."""
        self._rig_drop()
        self._rig_setup()

    def _rig_drop(self):
        if self._rig:
            if self._rig["tick"]:
                GLib.source_remove(self._rig["tick"])
            if self._rig["pad"] and self._rig["pad"]["id"]:
                GLib.source_remove(self._rig["pad"]["id"])
            self._paintable.set_layers(None)
        self._rig = None

    def _counter_pose(self, kind, side):
        if kind == "click":
            return "click" if self._has_pose("click") else None
        if side == 0 and self._has_pose("key_left") and self._has_pose("key_right"):
            self._space_alt = -self._space_alt      # el espacio: una pata y luego la otra
            side = self._space_alt
        if side < 0 and self._has_pose("key_left"):
            return "key_left"
        if side > 0 and self._has_pose("key_right"):
            return "key_right"
        if self._has_pose("key"):
            return "key"
        for p in ("key_left", "key_right"):
            if self._has_pose(p):
                return p
        return None

    def counter_hit(self, kind, side=0, label=None, code=None, kps=True):
        if self._paused or self._dragging or getattr(self, "_leaving", False):
            return
        rigged = (self._rig_key(code) if kind == "key" else
                  self._rig_click(code or 1) if kind == "click" else False)
        if kps and kind == "key" and self.anim.get("kps", False):
            self._kps_note()
        if rigged and kind == "key" and self._rig.get("cells"):
            label = None                        # la tecla ya se ve en el teclado dibujado
        if label and self.anim.get("show_key", True):
            self._counter_key = label
            if self._counter_key_id:
                GLib.source_remove(self._counter_key_id)
            self._counter_key_id = GLib.timeout_add(int(KEY_SHOW_S * 1000), self._counter_key_off)
            self._counter_render()
        pose = self._counter_pose(kind, side)
        frames = self._frames_for(pose) if pose else []
        if not frames:
            if not rigged:
                self._gif_bop(0.6, side or 1)      # sin su pose: al menos un saltito
            return
        if self._hit_next is None:
            self._hit_next, self._hit_at = {}, {}
        now = time.monotonic()
        n = len(frames)
        if self._pose == pose:
            idx = (self._index + 1) % n
        elif now - self._hit_at.get(pose, -1e9) < CONTINUE_S:
            idx = self._hit_next.get(pose, 0) % n
        else:
            idx = 0
        self._pose = pose
        self._index = idx
        self._hit_next[pose] = (idx + 1) % n
        self._hit_at[pose] = now
        self._paintable.set_texture(frames[idx])
        self._schedule_anim()          # el cuadro se ve un tick entero antes de seguir

    def _counter_tick(self, frames):
        """Gancho de _anim_tick. True si manejó el cuadro."""
        if self._rig is None:
            self._rig_setup()                  # capas en su sitio desde el principio
        if self._pose == "default":
            return False
        nxt = self._index + 1
        if nxt < len(frames):
            self._index = nxt
            self._paintable.set_texture(frames[nxt])
            return True
        # terminó la pose: vuelve a quieta
        if self._hit_next is not None:
            self._hit_next[self._pose] = 0
        self._pose = "default"
        self._index = 0
        base = self._frames_for("default")
        if base:
            self._paintable.set_texture(base[0])
        return True

    # ── el cartelito ─────────────────────────────────────────────────────
    _kps = None
    _kps_id = 0

    def _kps_note(self):
        """Teclas por segundo, como el KPS de los videos."""
        now = time.monotonic()
        if self._kps is None:
            self._kps = []
        self._kps.append(now)
        if not self._kps_id:
            self._kps_id = GLib.timeout_add(250, self._kps_tick)

    def _kps_value(self):
        now = time.monotonic()
        k = [t for t in (self._kps or []) if now - t <= KPS_WINDOW]
        self._kps = k
        return len(k) / KPS_WINDOW

    def _kps_tick(self):
        self.counter_show(*self._counter_vals)
        if not self._kps:
            self._kps_id = 0
            return False
        return True

    def counter_show(self, keys, clicks, pad=0):
        from ..core import counter as _c
        self._counter_vals = (keys, clicks, pad)
        res = _c.resources(self.anim)
        text = _c.sign_text(res, keys, clicks, pad)
        if self.anim.get("kps", False) and res & {"keys", "pad"}:
            kps = self._kps_value()
            if kps > 0:
                text += "  ·  %.1f/s" % kps
        if text != self._counter_text:
            self._counter_text = text
            self._counter_render()

    def _counter_key_off(self):
        self._counter_key_id = 0
        self._counter_key = None
        self._counter_render()
        return False

    def _counter_render(self):
        if self.mode != "counter" or self._counter_text is None:
            return
        self._sign_text = None
        self._sign_bubble = _bubble.render_counter(
            self._counter_text, self._counter_key if self.anim.get("show_key", True) else None)
        if self._say_bubble is None:
            self._show_bubble(self._sign_bubble)

    def counter_off(self):
        """Dejó de ser Contador (cambió de tipo): quita el cartel y las capas."""
        self._rig_drop()
        self._counter_text = self._counter_key = None
        self._sign_bubble = None
        if self._say_bubble is None:
            self._show_bubble(None)


def _pt_ok(p):
    try:
        x, y = p
        return isinstance(x, (int, float)) and isinstance(y, (int, float))
    except (TypeError, ValueError):
        return False


def _quad_ok(q):
    return isinstance(q, (list, tuple)) and len(q) == 4 and all(_pt_ok(p) for p in q)


def _box_ok(b):
    return isinstance(b, (list, tuple)) and len(b) == 4 and all(isinstance(v, (int, float)) for v in b)
