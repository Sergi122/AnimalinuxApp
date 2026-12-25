"""Estilos de la ventana principal: la barra de lugares, las páginas y sus piezas (ui/kit.py)."""


def css(P):
    return """
.side { background-color: rgba(0,0,0,0.24); border-right: 1px solid rgba(255,255,255,0.06); padding: 12px 12px 14px 12px; }
.side-head { padding: 4px 6px 16px 6px; }
.side-title { font-size: 18px; font-weight: 800; letter-spacing: -0.3px; }
.side-foot { color: %(TEXT2)s; font-size: 12px; margin-left: 10px; }
.side button.toggle { background: transparent; border: none; box-shadow: none; border-radius: 13px; padding: 9px 14px 9px 12px; min-height: 26px; }
.side button.toggle label { color: %(TEXT)s; font-size: 14.5px; font-weight: 650; }
.side button.toggle:hover { background-color: rgba(255,255,255,0.07); box-shadow: none; }
.side button.toggle:checked { background-image: linear-gradient(to right, rgba(%(G1_RGB)s,0.26), rgba(%(A_RGB)s,0.32)); box-shadow: inset 0 0 0 1px rgba(%(A_RGB)s,0.42); }
.side button.toggle:checked label { color: #ffffff; }
.side.narrow { padding: 12px 8px; }
.side.narrow .side-head { padding: 4px 4px 14px 4px; }
.side button.toggle:focus-visible, .opt-card:focus-visible, .mcard button:focus-visible { outline: 2px solid %(ACCENT2)s; outline-offset: 2px; }
.top-strip { padding: 8px 10px 0 18px; min-height: 36px; }
.page { padding: 6px 30px 36px 30px; }
.page-title { font-size: 28px; font-weight: 800; letter-spacing: -0.5px; }
.page-sub { color: %(TEXT2)s; font-size: 15px; }
.section-head { font-size: 17px; }
entry > text > placeholder { color: %(TEXT2)s; opacity: 1; }
.upd-banner { margin: 6px 30px 10px 30px; }
.notice { background-color: rgba(%(A_RGB)s,0.13); border: 1px solid rgba(%(A_RGB)s,0.36); border-radius: 16px; padding: 11px 16px; }
.kit-group { background-color: %(CARD)s; border: 1px solid rgba(255,255,255,0.07); border-radius: 18px; }
.kit-row { padding: 13px 18px; min-height: 30px; }
.kit-group > .kit-row:not(:first-child) { border-top: 1px solid rgba(255,255,255,0.06); }
.kit-row-title { font-size: 14.5px; font-weight: 650; }
.opt-card { padding: 22px 16px; }
.opt-title { font-size: 16px; }
.scene { border-radius: 18px; background-color: rgba(0,0,0,0.25); }
.toast { background-color: %(CARD2)s; border: 1px solid rgba(%(A_RGB)s,0.55); border-radius: 22px; padding: 11px 22px; margin: 22px; box-shadow: 0 14px 34px -12px rgba(0,0,0,0.9); }
button.mcard-stage { padding: 0; border: none; box-shadow: none; }
button.mcard-stage:hover { background-color: rgba(255,255,255,0.05); }
.mcard-info { padding: 4px 14px 14px 14px; }
.mcard-name { font-size: 15.5px; font-weight: 700; }
.mcard-info .mbadge, .sheet-left .mbadge { margin: 2px 0; font-size: 11.5px; }
.mcard-info button.pill { padding: 4px 13px; }
.sw-label { color: %(TEXT2)s; font-size: 13px; }
.mcard.on-desktop .sw-label { color: %(GREEN)s; font-weight: 650; }
.sheet-stage { border-radius: 20px; padding: 10px; background-image: radial-gradient(circle at 50%% 45%%, rgba(%(A_RGB)s,0.28), transparent 68%%); background-color: rgba(255,255,255,0.03); }
entry.sheet-name { font-size: 22px; font-weight: 800; background: transparent; border-color: transparent; box-shadow: none; }
entry.sheet-name:hover { background-color: rgba(255,255,255,0.06); }
entry.sheet-name:focus-within { background-color: rgba(255,255,255,0.08); border-color: %(ACCENT)s; }
.slider-value { font-weight: 700; }
button.pose-chip { border-radius: 999px; padding: 6px 13px; background-image: none; background-color: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.10); }
button.pose-chip label { color: %(TEXT2)s; font-weight: 600; }
button.pose-chip:checked { background-color: rgba(%(A_RGB)s,0.26); border-color: rgba(%(A_RGB)s,0.65); }
button.pose-chip:checked label { color: #ffffff; }
button.danger-btn { background-image: none; background-color: rgba(%(RED_RGB)s,0.12); border: 1px solid rgba(%(RED_RGB)s,0.4); }
button.danger-btn label { color: %(RED)s; }
button.danger-btn:hover { background-color: rgba(%(RED_RGB)s,0.24); }
checkbutton > .kit-row { padding: 9px 12px; }
.kit-group checkbutton { padding: 2px 12px; }
""" % P
