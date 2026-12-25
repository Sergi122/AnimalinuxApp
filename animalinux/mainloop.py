"""
Volver al hilo de la ventana desde otro hilo o desde un evento.

`GLib.idle_add` a secas espera a que no quede nada por dibujar. En un equipo sin
tarjeta gráfica, con una mascota caminando o una ruedecita girando, ese momento
puede no llegar nunca: traer una foto se quedaba en «Preparando la mascota…» y
los juegos no devolvían a las mascotas. Aquí hay dos formas que siempre llegan.
"""
from gi.repository import GLib


def on_main(fn, *args):
    """Corre `fn(*args)` una vez, cuanto antes. Para entregar resultados."""
    def once():
        fn(*args)
        return False
    return GLib.idle_add(once, priority=GLib.PRIORITY_DEFAULT)


def when_free(fn, *args, at_most=400):
    """Corre `fn(*args)` una vez, cuando ya se haya dibujado lo pendiente y como
    mucho dentro de `at_most` ms. Para lo que necesita la ventana a la vista."""
    ids = []

    def once(other):
        GLib.source_remove(ids[other])
        fn(*args)
        return False
    ids.append(GLib.idle_add(once, 1))
    ids.append(GLib.timeout_add(at_most, once, 0))
