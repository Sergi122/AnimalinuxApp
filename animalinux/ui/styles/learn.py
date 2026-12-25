"""Estilos de «Aprender»: la lista de tutoriales y sus pasos."""


def css(P):
    return """
.learn-card { padding: 12px 12px 14px 12px; }
.learn-card label { font-weight: 400; }
.learn-card label.opt-title { font-weight: 700; margin-top: 6px; }
.learn-card .scene { border-radius: 14px; }
.learn-big { padding: 16px 24px 16px 16px; background-image: linear-gradient(120deg, rgba(%(A_RGB)s,0.24), rgba(%(G2_RGB)s,0.16)); border-color: rgba(%(A_RGB)s,0.45); }
.learn-over { color: %(ACCENT2)s; font-size: 13.5px; }
.learn-card label.learn-over, .learn-card label.learn-ready { font-weight: 700; }
.learn-card label.learn-big-title { font-size: 23px; font-weight: 800; letter-spacing: -0.3px; }
.learn-promise { font-size: 15.5px; }
.learn-ready { color: %(GREEN)s; }
.learn-card label.learn-go { background-color: %(ACCENT)s; color: %(ON_ACCENT)s; font-weight: 700; font-size: 14.5px; border-radius: 999px; padding: 8px 22px; }
.learn-top { padding: 0 30px 8px 30px; }
.learn-name { font-size: 15px; font-weight: 700; }
.learn-count { color: %(TEXT2)s; font-size: 14px; font-weight: 650; }
button.learn-seg { background: transparent; border: none; box-shadow: none; padding: 9px 0; min-height: 6px; min-width: 8px; border-radius: 6px; }
button.learn-seg > box { min-height: 6px; border-radius: 3px; background-color: rgba(255,255,255,0.16); }
button.learn-seg.on > box { background-image: linear-gradient(to right, %(ACCENT)s, %(ACCENT2)s); }
button.learn-seg:hover > box { background-color: rgba(255,255,255,0.42); }
button.learn-seg:focus-visible { outline: 2px solid %(ACCENT2)s; }
.learn-step { padding: 0 30px 14px 30px; }
.learn-title { font-size: 23px; font-weight: 800; letter-spacing: -0.3px; margin-top: 4px; }
.learn-text { font-size: 16px; }
.learn-tip { background-color: rgba(%(A_RGB)s,0.13); border-radius: 14px; padding: 10px 14px; }
.learn-more > title { padding: 6px 4px; border-radius: 8px; }
.learn-more > title label { font-weight: 650; font-size: 14.5px; }
.learn-table { background-color: %(CARD)s; border-radius: 16px; padding: 14px 18px; margin-top: 6px; }
.learn-code { font-family: monospace; font-weight: 700; color: %(ACCENT2)s; }
.learn-foot { padding: 10px 30px 18px 30px; }
""" % P
