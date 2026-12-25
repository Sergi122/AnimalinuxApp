"""«Compañía»: cómo se portan las mascotas con lo que pasa en tu equipo, el
Pomodoro y los recordatorios, y cuándo esconderse. Cada cambio se guarda y se
aplica al momento (ver core/companion.py)."""
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from .. import settings  # noqa: E402
from ..core import companion as comp_mod  # noqa: E402
from ..core import counter as _counter  # noqa: E402
from ..i18n import tr  # noqa: E402
from . import kit  # noqa: E402
from .pets_page import ask_input  # noqa: E402


class CompanyPage(kit.Page):
    def __init__(self, app, shell):
        super().__init__(app, shell, tr("Compañía"), tr("Cómo se portan contigo y con lo que pasa en tu equipo."), width=820)
        self._tick = 0
        seg = Gtk.Box(spacing=2, halign=Gtk.Align.START)
        seg.add_css_class("seg")
        self._stack = Gtk.Stack(vhomogeneous=False, transition_type=Gtk.StackTransitionType.CROSSFADE,
                                transition_duration=160)
        first = None
        self._tabs = {}
        for key, name, build in (("mood", tr("Cómo se portan"), self._mood),
                                 ("focus", tr("Pomodoro y recordatorios"), self._focus),
                                 ("quiet", tr("No molestar"), self._quiet)):
            b = Gtk.ToggleButton(label=name, group=first)
            first = first or b
            b.connect("toggled", lambda b, k=key: b.get_active() and self._stack.set_visible_child_name(k))
            seg.append(b)
            self._tabs[key] = b
            page = Gtk.Box(orientation=kit.V, spacing=22)
            for g in build():
                page.append(g)
            self._stack.add_named(page, key)
        self.box.append(seg)
        self.box.append(self._stack)
        first.set_active(True)

    @property
    def comp(self):
        return self.app.companion

    def opened(self, tab=None):
        if tab in self._tabs:
            self._tabs[tab].set_active(True)
        self._fill_pets()
        self._dnd.switch.set_active(bool(self.comp and self.comp.dnd_manual))
        self._now()
        if not self._tick:
            self._tick = GLib.timeout_add(1000, self._now)

    def closed(self):
        if self._tick:
            GLib.source_remove(self._tick)
            self._tick = 0

    # ── piezas ──────────────────────────────────────────────────────────
    def _set(self, key, value):
        settings.set_val(key, value)
        c = self.comp
        if c is not None:
            c.apply_moods()
            c._update_dnd()
            c.apply_input()

    def _sw(self, key, icon, title, text=None):
        return kit.switch_row(title, text, comp_mod.cfg(key), lambda on: self._set(key, on), start=icon)

    def _spin(self, key, lo, hi, step=1):
        s = Gtk.SpinButton(adjustment=Gtk.Adjustment(value=int(comp_mod.cfg(key) or 0), lower=lo, upper=hi,
                                                     step_increment=step, page_increment=step * 5), numeric=True)
        s.connect("value-changed", lambda s: self._set(key, int(s.get_value())))
        return s

    def _with_unit(self, *parts):
        b = Gtk.Box(spacing=8)
        for p in parts:
            b.append(p if isinstance(p, Gtk.Widget) else kit.label(p, "dim-label", wrap=False))
        return b

    # ── cómo se portan ──────────────────────────────────────────────────
    def _mood(self):
        self._state = kit.label("", "dim-label")
        yield kit.group(
            tr("Reaccionan a tu equipo"),
            self._sw("react_music", "🎵", tr("Bailan cuando suena música"),
                     tr("Con Spotify, el navegador o cualquier reproductor.")),
            self._sw("react_notify", "❗", tr("Se sobresaltan con las notificaciones")),
            self._sw("react_cpu", "🥵", tr("Se cansan si el equipo va al máximo")),
            self._sw("react_battery", "🔋", tr("Se preocupan si queda poca batería")),
            self._sw("react_night", "🌙", tr("De noche duermen más")),
            kit.row(tr("La noche va"), None,
                    self._with_unit(tr("de"), self._spin("night_start", 0, 23), tr("a"),
                                    self._spin("night_end", 0, 23), tr("h"))))
        yield self._state
        yield kit.group(
            tr("Juegan"),
            self._sw("cursor_play", "🖱", tr("Contigo, con tu cursor"),
                     tr("Si lo dejas quieto se acercan a mirarlo; si lo mueves rápido, lo persiguen.")),
            self._sw("pet_games", "🏃", tr("Entre ellas"),
                     tr("De vez en cuando se persiguen o juegan a las escondidas detrás de una ventana.")),
            kit.row(tr("Pelotas, partidos y más juegos"), None,
                    kit.button(tr("Ir a Jugar"), lambda: self.shell.go("play"), icon="gamepad")))
        yield kit.group(
            tr("Se enojan"),
            self._sw("annoy_leave", "😤", tr("Si la molestas mucho, se va"),
                     tr("Con muchísimos clics seguidos se marcha. La vuelves a encender en «Mis mascotas».")))
        self._feel = kit.row(tr("Hoy"), " ", start="keyboard")
        self._feel_text = self._feel.get_last_child().get_last_child()
        self._feel_btn = kit.button(tr("Darle permiso"), lambda: ask_input(self.app, self.shell, self._now),
                                    css=("pill", "suggested-action"))
        self._feel_btn.set_valign(Gtk.Align.CENTER)
        self._feel.append(self._feel_btn)
        yield kit.group(
            tr("Mascotas de teclado"), self._feel,
            text=tr("Son las únicas que sienten tus teclas, y solo mientras están encendidas. Las teclas se "
                    "muestran un instante y se olvidan: se guarda cuántas fueron hoy y nada sale de tu equipo."))

    # ── pomodoro y recordatorios ────────────────────────────────────────
    def _focus(self):
        self._pomo = kit.button("", lambda: (self.comp.pomodoro.toggle(), self._now()), css=("pill", "suggested-action"))
        self._pomo_row = kit.row(tr("Pomodoro"), tr("Trabajas un rato y descansas otro. Una mascota sostiene un cartel "
                                                   "con el tiempo que queda y te avisa."), self._pomo, start="🍅")
        self._pomo_text = self._pomo_row.get_first_child().get_next_sibling().get_last_child()
        self._holder = Gtk.DropDown.new_from_strings([""])
        self._holder.connect("notify::selected", self._held)
        yield kit.group(
            None, self._pomo_row,
            kit.row(tr("Trabajo"), None, self._with_unit(self._spin("pomodoro_work", 1, 120), tr("min"))),
            kit.row(tr("Descanso"), None, self._with_unit(self._spin("pomodoro_break", 1, 60), tr("min"))),
            kit.row(tr("Descanso largo"), tr("Cada cuatro ratos de trabajo."),
                    self._with_unit(self._spin("pomodoro_long", 1, 90), tr("min"))),
            kit.row(tr("Quién sostiene el cartel"), None, self._holder))
        yield kit.group(
            tr("Recordatorios"),
            kit.row(tr("Tomar agua"), None, self._with_unit(tr("cada"), self._spin("remind_water", 0, 240, 5), tr("min")), start="💧"),
            kit.row(tr("Levantarte un poco"), None, self._with_unit(tr("cada"), self._spin("remind_stand", 0, 240, 5), tr("min")), start="🧍"),
            kit.row(tr("Ver cómo avisan"), tr("Con 0 minutos no avisan nunca."),
                    kit.button(tr("Probar"), lambda: self.comp.remind(tr("💧 ¡Toma un poco de agua!")))))

    def _fill_pets(self):
        self._pets = [("", tr("La que quiera"))] + [
            (a["id"], a.get("name", a["id"])) for a in self.app.library.animations.values() if a.get("on_desktop")]
        ids, cur = [i for i, _n in self._pets], comp_mod.cfg("pomodoro_pet")
        self._filling = True
        self._holder.set_model(Gtk.StringList.new([n for _i, n in self._pets]))
        self._holder.set_selected(ids.index(cur) if cur in ids else 0)
        self._filling = False

    def _held(self, dd, _p):
        if not getattr(self, "_filling", True):
            settings.set_val("pomodoro_pet", self._pets[dd.get_selected()][0])

    # ── no molestar ─────────────────────────────────────────────────────
    def _quiet(self):
        self._dnd = kit.switch_row(tr("Esconderlas ahora"), tr("Se van todas hasta que lo apagues."), False,
                                   lambda on: self.comp is not None and self.comp.set_dnd_manual(on), start="🔕")
        yield kit.group(
            None, self._dnd,
            self._sw("dnd_auto", "📺", tr("Esconderlas si compartes la pantalla o grabas"),
                     tr("Con Meet, Discord, Zoom, OBS… Vuelven solas al terminar.")))

    # ── lo que pasa ahora mismo ─────────────────────────────────────────
    def _now(self):
        c = self.comp
        if c is None:
            return True
        st, bits = c.sys_state, []
        if st.get("music"):
            bits.append(tr("suena música"))
        bits.append(tr("procesador al {n} %", n=int(st.get("cpu") or 0)))
        if st.get("battery") is not None:
            bits.append(tr("batería al {n} %", n=st["battery"]))
        if st.get("night"):
            bits.append(tr("es de noche"))
        if st.get("sharing"):
            bits.append(tr("compartes la pantalla"))
        self._state.set_text(tr("Ahora mismo: {estado}.", estado=", ".join(bits)))
        p = c.pomodoro
        self._pomo.get_child().get_last_child().set_text(tr("Detener") if p.running else tr("Empezar"))
        if p.running:
            self._pomo_text.set_text(f"{tr('Trabajando') if p.phase == 'work' else tr('Descansando')} · "
                                     f"{comp_mod._fmt(p.remaining())}")
        else:
            self._pomo_text.set_text(tr("Trabajas un rato y descansas otro. Una mascota sostiene un cartel "
                                        "con el tiempo que queda y te avisa."))
        self._typed(c)
        return True

    def _typed(self, c):
        state, on = c.input_status()[0], bool(c.counter_needs())
        if not on:
            text = tr("Ahora no hay ninguna encendida.")
        elif state == "ok":
            text = _counter.sign_text({"keys", "clicks", "pad"}, c.counts.keys, c.counts.clicks, c.counts.pad)
        elif state == "no_permission":
            text = tr("Todavía no siente las teclas: le falta un permiso.")
        else:
            text = tr("No encuentro ningún teclado en este equipo.")
        if "pad" in c.counter_needs() and c.pad.pads:
            text += "  ·  " + tr("mando conectado")
        self._feel_text.set_text(text)
        self._feel_btn.set_visible(on and state == "no_permission")
