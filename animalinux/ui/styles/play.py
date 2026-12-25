"""Estilos de la página «Jugar»."""


def css(P):
    return """
button.game-card { padding: 9px 9px 14px 9px; }
button.game-card .dim-label { font-size: 13px; }
.game-card .scene, .kit-row .scene { border-radius: 12px; }
.game-rule { font-size: 15px; }
button.game-go { padding: 12px 26px; margin-top: 6px; }
button.game-go label { font-size: 19px; font-weight: 800; }
.game-info { color: %(TEXT2)s; font-size: 13.5px; }
.game-info.bad { color: %(RED)s; font-weight: 700; }
""" % P
