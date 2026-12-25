"""
Hints EWMH para el backend X11 (GNOME, Cinnamon, MATE, Xfce...).

GTK4 quitó los setters cómodos que existían en GTK3 (set_keep_above,
set_type_hint, stick). Para lograr "siempre encima, fuera de la barra de
tareas, en todos los escritorios" hay que escribir las propiedades EWMH
directamente sobre el XID de la ventana, vía python-xlib. Todo va envuelto
en try/except: si algo falla (WM no EWMH, falta python-xlib...) la ventana
sigue funcionando, solo pierde el barniz de "siempre encima".
"""
try:
    import gi

    gi.require_version("GdkX11", "4.0")
    from gi.repository import GdkX11, GLib
except Exception:  # noqa: BLE001
    GdkX11 = None  # muy improbable (viene con gtk4), pero no debe crashear

_STATE_NAMES = (
    "_NET_WM_STATE_ABOVE",
    "_NET_WM_STATE_SKIP_TASKBAR",
    "_NET_WM_STATE_SKIP_PAGER",
    "_NET_WM_STATE_STICKY",
)


def _drop_take_focus(win):
    """Quita WM_TAKE_FOCUS de WM_PROTOCOLS. GTK lo anuncia siempre y, con él,
    un gestor como Mutter (GNOME) considera que la ventana SÍ quiere el foco
    aunque WM_HINTS.input sea False: al aparecer una mascota, la ventana en la
    que estabas escribiendo se quedaba sin teclado."""
    try:
        dpy = win.display
        prot, take = dpy.get_atom("WM_PROTOCOLS"), dpy.get_atom("WM_TAKE_FOCUS")
        cur = win.get_full_property(prot, 4)            # 4 = XA_ATOM
        if cur is not None and take in cur.value:
            win.change_property(prot, 4, 32, [a for a in cur.value if a != take])
    except Exception:  # noqa: BLE001
        pass


def _set_input_false(win):
    """WM_HINTS.input = False (ICCCM): la mascota es un overlay decorativo,
    click-through, sin barra de título; nunca debe robar el foco de teclado.
    GTK4 no expone un setter para esto y por defecto deja input=True. Se
    preservan flags/campos ya puestos por GTK (p.ej. window_group) y solo se
    apaga el input."""
    try:
        from Xlib import Xutil

        hints = win.get_wm_hints()
        hints.input = 0
        hints.flags |= Xutil.InputHint
        win.set_wm_hints(hints)
    except Exception:  # noqa: BLE001
        pass


def _x11_window(gtk_window):
    """Resuelve (dpy, win) para la superficie X11 de gtk_window, o None si no
    aplica (Wayland, sin python-xlib, superficie no realizada aún...)."""
    if GdkX11 is None:
        return None
    surface = gtk_window.get_surface()
    if surface is None or not isinstance(surface, GdkX11.X11Surface):
        return None
    try:
        xid = surface.get_xid()
    except Exception:  # noqa: BLE001
        return None
    try:
        from Xlib import display as xlib_display
    except Exception:  # noqa: BLE001
        return None  # python-xlib no instalado: la ventana sigue igual, sin hints
    try:
        dpy = xlib_display.Display()
        win = dpy.create_resource_object("window", xid)
        return dpy, win
    except Exception:  # noqa: BLE001
        return None


def apply_ewmh_hints_early(gtk_window, keyboard=False):
    """(keyboard=True: la cancha de los deportes, que sí usa teclas.) Pone el TIPO de ventana y otras propiedades que los gestores de
    ventanas solo leen UNA VEZ, al gestionar la ventana por primera vez.

    Se llama en 'realize' (superficie X11 ya creada, pero TODAVÍA no
    mapeada/gestionada por el WM): a diferencia de _NET_WM_STATE, que exige
    ClientMessage tras el mapeo (ver apply_ewmh_hints_late más abajo),
    _NET_WM_WINDOW_TYPE es una propiedad normal que la spec EWMH dice que
    debe escribirse ANTES de mapear. Comprobado en Xfce/xfwm4: si se escribe
    después de mapear (como hacía antes esta función, en 'map'), xfwm4 la
    ignora por completo y dibuja la ventana como NORMAL decorada de tamaño
    fijo — la mascota queda encerrada en esa ventana pequeña en vez de
    ocupar la pantalla completa. Escrita aquí, en 'realize', xfwm4 sí la
    respeta (misma prueba confirma que además dejar de decorar pasa a
    funcionar solo, sin tocar Motif hints a mano). No se ha visto que este
    cambio de timing rompa nada en GNOME/Cinnamon/MATE: son propiedades
    EWMH estándar, honradas por cualquier WM compatible ya sea que se
    escriban antes o después del primer mapeo."""
    resolved = _x11_window(gtk_window)
    if resolved is None:
        return
    dpy, win = resolved
    try:
        from Xlib import Xatom

        # _NET_WM_BYPASS_COMPOSITOR: algunos compositores (Muffin en
        # Cinnamon) "unredirigen" automáticamente las ventanas sin decoración
        # que coinciden exactamente con la geometría del monitor, tratándolas
        # como si fueran un juego/vídeo a pantalla completa. Esto rompe el
        # compositing alpha y deja "fantasmas" de lo que hubiera debajo.
        # 2 = never bypass, según la spec EWMH.
        bypass_atom = dpy.intern_atom("_NET_WM_BYPASS_COMPOSITOR")
        win.change_property(bypass_atom, Xatom.CARDINAL, 32, [2])

        # _NET_WM_WINDOW_TYPE_UTILITY: por convención EWMH los gestores de
        # ventanas NO dan foco automático a este tipo (paletas de
        # herramientas), a diferencia de _NET_WM_WINDOW_TYPE_NORMAL (el que
        # pone GTK4 por defecto), que Muffin/Cinnamon SÍ enfoca al mapearla
        # aunque WM_HINTS.input sea False. Sin esto la mascota se lleva el
        # foco de teclado nada más aparecer.
        type_atom = dpy.intern_atom("_NET_WM_WINDOW_TYPE")
        utility_atom = dpy.intern_atom("_NET_WM_WINDOW_TYPE_UTILITY")
        win.change_property(type_atom, Xatom.ATOM, 32, [utility_atom])

        # _NET_WM_STATE antes de mapear: propiedad normal (no ClientMessage),
        # válida según la spec para ventanas todavía "withdrawn". Es un
        # refuerzo temprano; apply_ewmh_hints_late la reafirma tras el mapeo
        # por si el WM la ignora en esta fase (ocurre en algunos gestores).
        state_atom = dpy.intern_atom("_NET_WM_STATE")
        state_atoms = [dpy.intern_atom(name) for name in _STATE_NAMES]
        win.change_property(state_atom, Xatom.ATOM, 32, state_atoms)

        # WM_HINTS.input = False: ver _set_input_false. Si el gestor de
        # ventanas le da foco al mapearla de todos modos (Muffin, Marco...),
        # _FocusGuard se lo devuelve a quien lo tenía.
        if not keyboard:
            _set_input_false(win)
            _drop_take_focus(win)
        dpy.flush()
        if not keyboard and _focus_guard() is not None:
            _focus_guard().watch(win.id)
    except Exception:  # noqa: BLE001
        pass


def apply_ewmh_hints_late(gtk_window, keyboard=False):
    """Refuerza always-on-top / skip-taskbar / skip-pager / sticky tras
    'map' (la ventana ya visible/gestionada por el WM): el protocolo EWMH
    exige mandar un ClientMessage _NET_WM_STATE a la raíz para cambiar el
    estado de una ventana YA mapeada; escribir la propiedad directamente en
    este punto no basta, la mayoría de gestores (xfwm4 incluido) la ignoran
    o la sobrescriben al tomar la ventana bajo su gestión. El tipo de
    ventana y demás hints "de una sola vez" van en apply_ewmh_hints_early."""
    resolved = _x11_window(gtk_window)
    if resolved is None:
        return
    dpy, win = resolved
    try:
        from Xlib import X
        from Xlib.protocol import event as xlib_event

        root = dpy.screen().root
        state_atom = dpy.intern_atom("_NET_WM_STATE")
        add = 1  # _NET_WM_STATE_ADD
        source_app = 1  # source indication: aplicación normal
        mask = X.SubstructureRedirectMask | X.SubstructureNotifyMask
        for name in _STATE_NAMES:
            atom = dpy.intern_atom(name)
            ev = xlib_event.ClientMessage(
                window=win, client_type=state_atom,
                data=(32, (add, atom, 0, source_app, 0)),
            )
            root.send_event(ev, event_mask=mask)

        dpy.flush()
        if not keyboard:
            _keep_off_keyboard(win.id)
    except Exception:  # noqa: BLE001
        pass


class _FocusGuard:
    """Un único vigilante del teclado para todas las mascotas.

    Ninguna mascota debe tener nunca el teclado, y con input=False + tipo
    UTILITY + sin WM_TAKE_FOCUS casi ningún gestor se lo da. Los que insisten
    (Muffin y Marco se lo daban al aparecer o al hacerles clic) se corrigen
    aquí al momento, con el FocusIn, y devolviéndoselo a la ventana que lo
    tenía. Antes se ponía el foco en «la ventana que esté bajo el ratón» seis
    veces cada vez que salía una mascota, LO TUVIERA ELLA O NO: era la propia
    app la que te quitaba el teclado mientras escribías."""

    def __init__(self):
        from Xlib import X, display, error
        self.X = X
        self.d = display.Display()
        self.ignore = error.CatchError()                    # una ventana puede cerrarse mientras la miramos
        self.root = self.d.screen().root
        self.active = self.d.intern_atom("_NET_ACTIVE_WINDOW")
        self.user = self.d.intern_atom("_NET_WM_USER_TIME_WINDOW")
        self.own = {}                                       # mascota → sus ventanas X (ella y las internas de GDK)
        self.last, self.noting, self.times = 0, False, []
        self.root.change_attributes(event_mask=X.PropertyChangeMask)
        self.note()
        self.channel = GLib.IOChannel.unix_new(self.d.fileno())
        GLib.io_add_watch(self.channel, GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN, self._read)

    def _focus(self):
        f = self.d.get_input_focus().focus
        return f if isinstance(f, int) else f.id

    def mine(self, xid):
        return any(xid in ids for ids in self.own.values())

    def note(self):
        """Apunta qué ventana (que no sea una mascota) tiene el teclado."""
        self.noting = False
        try:
            f = self._focus()
            if f > 1 and not self.mine(f):
                self.last = f
        except Exception:  # noqa: BLE001
            pass
        return False

    def watch(self, xid):
        """Vigila la ventana y las que GDK usa por dentro para el foco."""
        X, ids = self.X, {xid}
        win = self.d.create_resource_object("window", xid)
        try:
            p = win.get_full_property(self.user, 0)
            ids.update(p.value[:1] if p else [])
            ids.update(w.id for w in win.query_tree().children)
        except Exception:  # noqa: BLE001
            pass
        for i in ids - self.own.get(xid, set()):
            self.d.create_resource_object("window", i).change_attributes(
                event_mask=X.FocusChangeMask | X.StructureNotifyMask, onerror=self.ignore)
        self.own[xid] = self.own.get(xid, set()) | ids
        self.d.flush()
        self._read()

    def give_back(self):
        """Si el teclado lo tiene una mascota, se lo devuelve a su dueña."""
        X = self.X
        if not self.mine(self._focus()):
            return False
        now = GLib.get_monotonic_time() / 1e6
        self.times = [t for t in self.times if now - t < 1] + [now]
        if len(self.times) > 25:                            # un gestor cabezota: mejor ceder que pelearse sin fin
            return False
        target = X.PointerRoot
        if self.last > 1:
            w = self.d.create_resource_object("window", self.last)
            try:
                if w.get_attributes().map_state == X.IsViewable:
                    target = w
            except Exception:  # noqa: BLE001
                self.last = 0
        self.d.set_input_focus(target, X.RevertToParent if target != X.PointerRoot else X.RevertToPointerRoot,
                               X.CurrentTime, onerror=self.ignore)
        for xid in self.own:
            w = self.d.create_resource_object("window", xid)
            _set_input_false(w)
            _drop_take_focus(w)
        self.d.flush()
        return True

    def _read(self, *_):
        X = self.X
        try:
            while self.d.pending_events():
                ev = self.d.next_event()
                if ev.type == X.PropertyNotify and ev.atom == self.active:
                    p = self.root.get_full_property(self.active, 0)
                    w = p.value[0] if p and len(p.value) else 0
                    if w and not self.mine(w):
                        self.last = w
                        if not self.noting:                 # y un poco después, la ventana exacta
                            self.noting = True
                            GLib.timeout_add(120, self.note)
                elif ev.type == X.FocusIn and ev.detail != X.NotifyPointer:
                    self.give_back()
                elif ev.type == X.DestroyNotify:
                    self.own.pop(ev.window.id, None)
        except Exception:  # noqa: BLE001
            pass
        return True


_guard = None


def _focus_guard():
    global _guard
    if _guard is None:
        try:
            _guard = _FocusGuard()
        except Exception:  # noqa: BLE001
            _guard = False                                  # sin python-xlib o sin X11: no hay nada que vigilar
    return _guard or None


def _keep_off_keyboard(xid):
    """Vigila esta mascota y repasa sus avisos en el primer medio segundo:
    GTK vuelve a escribir los suyos al mostrarla en algunos escritorios."""
    g = _focus_guard()
    if g is None:
        return

    def go():
        try:
            w = g.d.create_resource_object("window", xid)
            _set_input_false(w)
            _drop_take_focus(w)
            g.watch(xid)
            g.give_back()
        except Exception:  # noqa: BLE001
            pass
        return False
    go()
    for ms in (30, 80, 150, 300, 600):
        GLib.timeout_add(ms, go)


def set_below(gtk_window, below):
    """Manda la mascota por detrás de las ventanas (escondidas) o la devuelve
    a «siempre encima»: quitar ABOVE y poner BELOW, o al revés."""
    resolved = _x11_window(gtk_window)
    if resolved is None:
        return
    dpy, win = resolved
    try:
        from Xlib import X
        from Xlib.protocol import event as xlib_event
        root = dpy.screen().root
        state_atom = dpy.intern_atom("_NET_WM_STATE")
        mask = X.SubstructureRedirectMask | X.SubstructureNotifyMask
        above = dpy.intern_atom("_NET_WM_STATE_ABOVE")
        below_a = dpy.intern_atom("_NET_WM_STATE_BELOW")
        for action, atom in ((0, above if below else below_a),
                             (1, below_a if below else above)):
            ev = xlib_event.ClientMessage(
                window=win, client_type=state_atom,
                data=(32, (action, atom, 0, 1, 0)))
            root.send_event(ev, event_mask=mask)
        dpy.flush()
    except Exception:  # noqa: BLE001
        pass
