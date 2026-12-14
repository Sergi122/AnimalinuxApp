"""Detecta cuánto espacio ocupa un panel/barra anclado ABAJO en X11.

Los gestores de ventanas EWMH (Muffin, Mutter, KWin, xfwm4, Marco, Openbox,
i3, bspwm...) no coinciden en cómo exponen el área útil: _NET_WORKAREA es una
unión de todos los monitores (falla en multi-monitor) y algunos WM tiling ni
la rellenan. Lo que SÍ comparten todos los paneles/docks (Cinnamon, Xfce,
MATE, KDE, tint2, polybar, Plank, Dash to Dock...) es que reservan su borde
con _NET_WM_STRUT(_PARTIAL) en su propia ventana, así que se leen los struts
y se usa _NET_WORKAREA solo como respaldo.
"""

MAX_GAP = 120   # ninguna barra real mide más; mayor = medida disparatada


def _cardinals(win, atom, d, Xatom):
    try:
        prop = win.get_full_property(d.intern_atom(atom), Xatom.CARDINAL)
    except Exception:  # noqa: BLE001
        return None
    return [int(v) for v in prop.value] if prop is not None else None


def _candidate_windows(d, root, Xatom):
    seen, out = set(), []
    for atom in ("_NET_CLIENT_LIST", "_NET_CLIENT_LIST_STACKING"):
        try:
            prop = root.get_full_property(d.intern_atom(atom), Xatom.WINDOW)
        except Exception:  # noqa: BLE001
            prop = None
        for wid in (prop.value if prop is not None else []):
            if int(wid) not in seen:
                seen.add(int(wid))
                out.append(d.create_resource_object("window", int(wid)))
    # docks sin gestionar (tint2, polybar con override-redirect) no salen en
    # _NET_CLIENT_LIST: se miran también los hijos directos de la raíz
    try:
        for w in root.query_tree().children:
            if w.id not in seen:
                seen.add(w.id)
                out.append(w)
    except Exception:  # noqa: BLE001
        pass
    return out


def insets(mon_x, mon_y, mon_w, mon_h):
    """(izq, arriba, der, abajo) reservados por paneles en el monitor dado, o
    None si no se pudo medir. Struts de cada panel; si ninguno tiene,
    _NET_WORKAREA recortado al monitor (GNOME, i3 sin struts...)."""
    try:
        from Xlib import display, Xatom
    except Exception:  # noqa: BLE001
        return None
    try:
        d = display.Display()
    except Exception:  # noqa: BLE001
        return None
    try:
        screen = d.screen()
        root = screen.root
        rw, rh = screen.width_in_pixels, screen.height_in_pixels
        # distancia de cada borde del monitor al borde de la raíz
        out_l, out_t = mon_x, mon_y
        out_r, out_b = max(0, rw - (mon_x + mon_w)), max(0, rh - (mon_y + mon_h))
        l = t = r = b = 0
        found = False
        for win in _candidate_windows(d, root, Xatom):
            s = _cardinals(win, "_NET_WM_STRUT_PARTIAL", d, Xatom)
            if s is None or len(s) < 12:
                s4 = _cardinals(win, "_NET_WM_STRUT", d, Xatom)
                if s4 is None or len(s4) < 4:
                    continue
                big = 10 ** 9
                s = list(s4[:4]) + [0, big, 0, big, 0, big, 0, big]
            sl, sr, st, sb = s[0], s[1], s[2], s[3]
            if max(sl, sr, st, sb) <= 0:
                continue
            found = True
            # tramos: left y0..y1, right y0..y1, top x0..x1, bottom x0..x1
            if sl > 0 and s[4] < mon_y + mon_h and s[5] >= mon_y:
                l = max(l, sl - out_l)
            if sr > 0 and s[6] < mon_y + mon_h and s[7] >= mon_y:
                r = max(r, sr - out_r)
            if st > 0 and s[8] < mon_x + mon_w and s[9] >= mon_x:
                t = max(t, st - out_t)
            if sb > 0 and s[10] < mon_x + mon_w and s[11] >= mon_x:
                b = max(b, sb - out_b)
        if not found:
            wa = _cardinals(root, "_NET_WORKAREA", d, Xatom)
            if wa is None or len(wa) < 4:
                return None
            ax0, ay0, ax1, ay1 = wa[0], wa[1], wa[0] + wa[2], wa[1] + wa[3]
            # el área de trabajo es una unión: solo vale si corta este monitor
            if ax1 <= mon_x or ax0 >= mon_x + mon_w or ay1 <= mon_y or ay0 >= mon_y + mon_h:
                return None
            l = max(0, ax0 - mon_x)
            t = max(0, ay0 - mon_y)
            r = max(0, (mon_x + mon_w) - ax1)
            b = max(0, (mon_y + mon_h) - ay1)
        l, t, r, b = (max(0, v) for v in (l, t, r, b))
        if l + r > mon_w / 3 or t + b > mon_h / 3:
            return None
        return (l, t, r, b)
    except Exception:  # noqa: BLE001
        return None
    finally:
        try:
            d.close()
        except Exception:  # noqa: BLE001
            pass


def bottom_gap(mon_x, mon_y, mon_w, mon_h):
    """Solo el borde de abajo (compatibilidad)."""
    ins = insets(mon_x, mon_y, mon_w, mon_h)
    if ins is None:
        return None
    return ins[3] if 0 <= ins[3] <= MAX_GAP else None
