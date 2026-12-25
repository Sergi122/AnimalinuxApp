"""Ficha de una mascota: verla en grande y, en un solo sitio, todo lo que se le
puede cambiar — tamaño, velocidad, movimientos, teclado, dibujo, compartir."""
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

from ..core import counter as _counter  # noqa: E402
from ..i18n import tr  # noqa: E402
from ..overlay.live_animation import MANDATORY_POSES  # noqa: E402
from . import kit, pet_bits  # noqa: E402
from .pets_page import ask_input, turn  # noqa: E402
from .previews import Previews  # noqa: E402


class PetSheet(kit.Page):
    narrow_at = 1080

    def __init__(self, app, shell):
        super().__init__(app, shell, width=1020)
        self._previews = Previews(shell.win)
        self.aid = None
        self._cols = Gtk.Box(spacing=28)
        self.box.append(self._cols)

    # ── página ──────────────────────────────────────────────────────────
    def opened(self, id=None):  # noqa: A002
        self.shell.set_back(tr("Mis mascotas"), lambda: self.shell.go("pets"))
        self.aid = id or self.aid
        self._fill()
        self.scroller.get_vadjustment().set_value(0)

    def closed(self):
        self._previews.clear()

    def refresh(self):
        if self.shell.place == "pet":
            self._fill()

    def set_narrow(self, narrow):          # dos columnas, o una debajo de la otra
        self._cols.set_orientation(kit.V if narrow else kit.H)

    @property
    def anim(self):
        return self.app.library.animations.get(self.aid)

    def _fill(self):
        self._previews.clear()
        while (c := self._cols.get_first_child()) is not None:
            self._cols.remove(c)
        if self.anim is None:                 # la borraron
            self.shell.go("pets")
            return
        self.pose = "default"
        self._cols.append(self._left())
        right = Gtk.Box(orientation=kit.V, spacing=22, hexpand=True)
        kind = pet_bits.kind(self.anim)
        right.append(self._look())
        if kind == "life":
            right.append(self._moves())
        elif kind == "counter":
            right.append(self._typing())
        if not self.anim.get("source_animated"):       # un GIF importado no se edita cuadro a cuadro
            right.append(self._drawing(kind))
        right.append(self._sharing(kind))
        right.append(self._delete_row())
        self._cols.append(right)

    # ── lado izquierdo: verla ───────────────────────────────────────────
    def _left(self):
        a = self.anim
        v = Gtk.Box(orientation=kit.V, spacing=12, valign=Gtk.Align.START)
        self._pic = Gtk.Picture(content_fit=Gtk.ContentFit.SCALE_DOWN)
        stage = kit.sized(self._pic, 300, 280)
        stage.add_css_class("sheet-stage")
        v.append(stage)
        self._show_pose("default")
        name = Gtk.Entry(text=a["name"], has_frame=False, xalign=0.5)
        name.add_css_class("sheet-name")
        name.set_tooltip_text(tr("Pulsa para cambiarle el nombre"))

        def save(*_a):             # `a` y no self.anim: al irse el foco puede haber ya otra ficha
            new = name.get_text().strip()
            if new and new != a["name"] and a["id"] in self.app.library.animations:
                self.app.library.update(a["id"], name=new)
                self.shell.refresh_others(self)
                self.shell.toast(tr("Ahora se llama «{name}».", name=new))
        name.connect("activate", save)
        foc = Gtk.EventControllerFocus()
        foc.connect("leave", save)
        name.add_controller(foc)
        v.append(name)
        kind = pet_bits.kind(a)
        chip = kit.label(tr(pet_bits.KINDS[kind]), "mbadge", f"mbadge-{kind}", wrap=False, center=True)
        chip.set_halign(Gtk.Align.CENTER)
        v.append(chip)
        sw = kit.switch_row(tr("Mostrarla en el escritorio"), None, a.get("on_desktop"),
                            lambda on: (turn(self.app, self.shell, self.aid, on), self.shell.refresh_others(self)))
        v.append(kit.group(None, sw))
        tip = {"life": tr("Pásale el cursor por encima, hazle clic o arrástrala y suéltala."),
               "counter": tr("Escribe o haz clic: lo hará contigo. Arrástrala para cambiarla de sitio."),
               "gif": tr("Arrástrala para ponerla donde quieras.")}[kind]
        v.append(kit.label(tip, "dim-label", center=True, chars=34))
        return v

    def _show_pose(self, pose):
        self.pose = pose
        self._previews.clear()
        pet_bits.show(self._pic, self._previews, self.app.library, self.anim, 300, pose)

    # ── tamaño y velocidad ──────────────────────────────────────────────
    def _slider(self, lo, hi, step, value, text, on_change):
        box = Gtk.Box(spacing=10)
        say = kit.label(text(value), "slider-value", wrap=False)
        say.set_width_chars(6)
        s = Gtk.Scale(adjustment=Gtk.Adjustment(value=value, lower=lo, upper=hi, step_increment=step,
                                                page_increment=step * 5), draw_value=False)
        s.set_size_request(210, -1)

        def moved(sc):
            v = round(sc.get_value() / step) * step
            say.set_text(text(v))
            on_change(v)
        s.connect("value-changed", moved)
        box.append(s)
        box.append(say)
        return box

    def _look(self):
        a = self.anim

        def size(v):
            v = round(v, 2)
            self.app.library.update(self.aid, scale=v)
            self.app.set_mascot_scale(self.aid, v)

        def speed(v):
            self.app.library.update(self.aid, fps=int(v))
            self.app.set_mascot_fps(self.aid, int(v))
            self._show_pose(self.pose)
        return kit.group(
            tr("Tamaño y velocidad"),
            kit.row(tr("Tamaño"), None, self._slider(0.2, 4.0, 0.05, a.get("scale", 1.0),
                                                     lambda v: f"{round(v * 100)} %", size)),
            kit.row(tr("Velocidad"), tr("Dibujos por segundo"),
                    self._slider(1, 60, 1, a.get("fps", 12), lambda v: str(int(v)), speed)))

    # ── movimientos (Con vida) ──────────────────────────────────────────
    def _moves(self):
        a = self.anim
        off = set(a.get("disabled_poses", []))
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=8, row_spacing=8,
                           max_children_per_line=6)
        have = [p for p in pet_bits.POSES if p in a.get("poses", ["default"])]
        have += [p for p in a.get("poses", []) if p not in have]
        self._when = kit.label("", "dim-label")

        def tell(pose):
            when = pet_bits.POSES.get(pose, ("", "", ""))[2]
            must = " " + tr("Este lo necesita siempre.") if pose in MANDATORY_POSES else ""
            self._when.set_text(f"{pet_bits.pose_name(pose)}: {tr(when) if when else ''}{must}")

        def pressed(b, pose):
            self._show_pose(pose)
            tell(pose)
            if pose in MANDATORY_POSES:
                if not b.get_active():
                    b.set_active(True)
                return
            gone = set(self.anim.get("disabled_poses", []))
            (gone.discard if b.get_active() else gone.add)(pose)
            self.app.library.update(self.aid, disabled_poses=sorted(gone))
            self.app.reload_mascot(self.aid)

        for pose in have:
            emoji = pet_bits.POSES.get(pose, ("✨",))[0]
            b = Gtk.ToggleButton(label=f"{emoji}  {pet_bits.pose_name(pose)}", active=pose not in off)
            b.add_css_class("pose-chip")
            b.connect("clicked", pressed, pose)
            flow.append(b)
        box = Gtk.Box(orientation=kit.V, spacing=12)
        box.add_css_class("kit-row")
        box.append(flow)
        box.append(self._when)
        self._when.set_text(tr("Los que están marcados los usa. Pulsa uno para verlo y para que lo use o no."))
        return kit.group(tr("Movimientos"), box)

    # ── teclado y mando (De teclado) ────────────────────────────────────
    def _typing(self):
        a, rows = self.anim, []

        def put(**kw):
            self.app.library.update(self.aid, **kw)
            self.app.reload_mascot(self.aid)
            if self.app.companion is not None:
                self.app.companion.apply_input()

        def menu(names, chosen, on_change):
            dd = Gtk.DropDown.new_from_strings(names)
            dd.set_selected(chosen)
            dd.connect("notify::selected", lambda d, _p: on_change(d.get_selected()))
            return dd
        comp = self.app.companion
        if comp is not None and a.get("on_desktop") and comp.input_status()[0] == "no_permission":
            rows.append(kit.row(tr("Le falta un permiso"), tr("Sin él no puede sentir las teclas."),
                                kit.button(tr("Darle permiso"), lambda: ask_input(self.app, self.shell, self.refresh),
                                           css=("pill", "suggested-action")), start="🔑"))
        devs = _counter.devices(a)
        if len(devs) > 1:          # sabe usar el mouse Y la tableta
            rows.append(kit.row(tr("Qué tiene en la mesa"), tr("Con la tableta dibuja lo que mueves con el mouse."),
                                menu([tr(_counter.DEVICE_LABELS[d]) for d in devs], devs.index(_counter.device(a)),
                                     lambda i: (put(device=devs[i]), self.shell.refresh()))))
        modes = list(_counter.COUNT_MODES)
        cur = a.get("counter", "auto")
        rows.append(kit.row(tr("Qué cuenta su cartel"), tr("Lo que llevas hoy."),
                            menu([tr(_counter.COUNT_LABELS[m]) for m in modes],
                                 modes.index(cur) if cur in modes else 0, lambda i: put(counter=modes[i]))))
        lit = bool(_counter.keyboard_quad(a) or a.get("key_images"))
        rows.append(kit.switch_row(tr("Enseñar la tecla que pulsas"),
                                   tr("Encima de la mascota. En su teclado ya se ilumina.") if lit
                                   else tr("Un instante, encima de la mascota."),
                                   a.get("show_key", not lit), lambda on: put(show_key=on)))
        if not _counter.only_pad(a) and cur != "clicks":
            rows.append(kit.switch_row(tr("También con el mando de juego"),
                                       tr("Si conectas uno, lo toma y pulsa los mismos botones que tú."),
                                       a.get("gamepad", True), lambda on: put(gamepad=on)))

        return kit.group(tr("Teclado, mouse y mando"), *rows)

    def _pick_keys(self):
        dlg = Gtk.FileDialog(title=tr("Carpeta con un dibujo por tecla"))

        def done(d, res):
            try:
                folder = d.select_folder_finish(res).get_path()
            except GLib.Error:
                return
            fd = self.app.library.frames_dir(self.aid)
            first, size = sorted(fd.glob("frame_*.png")), None
            if first:
                from PIL import Image
                with Image.open(first[0]) as im:
                    size = im.size
            n = _counter.import_key_folder(fd, folder, size)
            self.app.reload_mascot(self.aid)
            self._fill()
            self.shell.toast(tr("Teclas añadidas: {n}.", n=n) if n
                             else tr("No encontré dibujos con nombre de tecla (KeyQ.png, Space.png…)."))
        dlg.select_folder(self.shell.win, None, done)

    # ── dibujo ──────────────────────────────────────────────────────────
    def _drawing(self, kind):
        def both(pixel, paint):
            b = Gtk.Box(spacing=8)
            b.append(kit.button(tr("En píxeles"), pixel))
            b.append(kit.button(tr("A mano alzada"), paint))
            return b
        rows = [kit.row(tr("Cambiar sus dibujos"),
                        tr("Abre el movimiento que estás viendo.") if kind == "life" else None,
                        both(lambda: self.app.show_pixel_editor(anim_id=self.aid, pose=self.pose),
                             lambda: self.app.show_paint_editor(anim_id=self.aid, pose=self.pose)))]
        if kind != "gif":
            g = "counter" if kind == "counter" else True
            rows.append(kit.row(tr("Dibujarle algo nuevo"),
                                tr("Otra capa: la pata, el mouse, el mando…") if kind == "counter"
                                else tr("Otro movimiento, con consejos para cada uno."),
                                both(lambda: self.app.show_pixel_editor(anim_id=self.aid, guided=g),
                                     lambda: self.app.show_paint_editor(anim_id=self.aid, guided=g))))
        else:
            rows.append(kit.row(tr("Darle vida"), tr("Dibújale cómo camina y cómo salta, y empezará a moverse sola."),
                                both(lambda: self.app.show_pixel_editor(anim_id=self.aid, guided=True),
                                     lambda: self.app.show_paint_editor(anim_id=self.aid, guided=True))))
        if kind == "counter":
            rows += self._typing_art()
        return kit.group(tr("Dibujo"), *rows)

    def _typing_art(self):
        """Lo que necesita saber la app del dibujo para teclear sobre él."""
        a, rows = self.anim, []

        def keyboard():
            from .keyboard_dialog import KeyboardDialog
            KeyboardDialog(self.shell.win, self.app, self.anim).present()

        def tablet():
            from .tablet_dialog import TabletDialog
            TabletDialog(self.shell.win, self.app, self.anim).present()
        n = len(list((self.app.library.frames_dir(self.aid) / _counter.KEYS_DIR).glob("*.png")))
        quad = bool(_counter.keyboard_quad(a))
        if quad or not n:
            rows.append(kit.row(tr("Dónde está su teclado"),
                                tr("Marca sus cuatro esquinas y se iluminará la tecla que pulses."),
                                kit.button(tr("Cambiar…") if quad else tr("Marcar…"), keyboard)))
        from .tablet_dialog import needs_tablet
        if needs_tablet(a):
            rows.append(kit.row(tr("Dónde está su tableta"), tr("Marca la zona donde dibuja y la punta de la pluma."),
                                kit.button(tr("Cambiar…") if (a.get("rig") or {}).get("tablet") else tr("Marcar…"),
                                           tablet)))
        rows.append(kit.row(tr("Un dibujo para cada tecla"),
                            tr("Tiene {n}.", n=n) if n else
                            tr("Opcional: una carpeta con KeyQ.png, Space.png, Num1.png…"),
                            kit.button(tr("Elegir carpeta…"), self._pick_keys)))
        rows.append(kit.row(tr("¿Cómo se conecta con el teclado?"), None,
                            kit.button(tr("Ver el tutorial"), lambda: self.shell.go("learn", tutorial="keyboard"),
                                       icon="book")))
        return rows

    # ── compartir y borrar ──────────────────────────────────────────────
    def _sharing(self, kind):
        def upload():
            from .upload_dialog import UploadWindow
            UploadWindow(self.app, self.aid, parent=self.shell.win).present()
        return kit.group(
            tr("Compartir"),
            kit.row(tr("Subirla a la comunidad"), tr("Para que otras personas la usen."),
                    kit.button(tr("Subir…"), upload, icon="share")),
            kit.row(tr("Guardarla en un archivo"),
                    tr("Como GIF o vídeo.") if kind == "gif" else tr("Un .alpack con todo dentro, para pasarla a otro equipo."),
                    kit.button(tr("Guardar…"), lambda: self._save(kind))),
            kit.row(tr("Hacer un sticker"), tr("Para WhatsApp, Telegram o Discord."),
                    kit.button(tr("Crear…"), self._sticker)))

    def _sticker(self):
        from .. import stickers
        from .sticker_dialog import StickerDialog
        a, fd = self.anim, self.app.library.frames_dir(self.aid)
        poses = ["default"] + [p for p in a.get("poses", []) if p != "default"]
        StickerDialog(self.shell.win, a.get("name", "sticker"), a.get("fps", 12),
                      lambda pose: stickers.load_pose(fd, pose), poses).present()

    def _save(self, kind):
        dlg = Gtk.FileDialog(title=tr("Guardar la mascota"))
        ends = [(".gif", tr("GIF animado")), (".mp4", tr("Vídeo MP4"))] if kind == "gif" else [
            (".alpack", tr("Mascota de AnimaLinux"))]
        store = Gio.ListStore.new(Gtk.FileFilter)
        for end, text in ends:
            f = Gtk.FileFilter()
            f.set_name(f"{text} (*{end})")
            f.add_pattern("*" + end)
            store.append(f)
        dlg.set_filters(store)
        dlg.set_initial_name(self.anim.get("name", "mascota") + ends[0][0])

        def done(d, res):
            try:
                path = d.save_finish(res).get_path()
            except GLib.Error:
                return
            if not path.lower().endswith(tuple(e for e, _t in ends)):
                path += ends[0][0]
            try:
                out = (self.app.export_animation if kind == "gif" else self.app.export_pack)(self.aid, path)
                self.shell.toast(tr("Guardada en {path}", path=out))
            except Exception as e:  # noqa: BLE001
                self.shell.error(tr("No se pudo guardar"), str(e))
        dlg.save(self.shell.win, None, done)

    def _delete_row(self):
        b = kit.button(tr("Borrar esta mascota"), self._ask_delete, icon="trash", css=("pill", "danger-btn"),
                       color="#ff9aa8")
        b.set_halign(Gtk.Align.START)
        return b

    def _ask_delete(self):
        a = self.anim
        dlg = Gtk.AlertDialog(modal=True)
        dlg.set_message(tr("¿Borrar «{name}»?", name=a["name"]))
        dlg.set_detail(tr("Se borran sus dibujos de este equipo y no se puede deshacer. "
                          "Si quieres conservarla, guárdala antes en un archivo."))
        dlg.set_buttons([tr("Cancelar"), tr("Borrar")])
        dlg.set_cancel_button(0)
        dlg.set_default_button(0)

        def done(d, res):
            try:
                if d.choose_finish(res) != 1:
                    return
            except GLib.Error:
                return
            self.app.set_mascot_visible(self.aid, False)
            self.app.library.remove(self.aid)
            self.shell.go("pets")
            self.shell.refresh()
            self.shell.toast(tr("«{name}» se borró.", name=a["name"]))
        dlg.choose(self.shell.win, None, done)
