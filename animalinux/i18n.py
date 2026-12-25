"""
Sistema de internacionalización — AnimaLinux
Idiomas: es · en · pt · fr · de · ja · zh
Auto-detecta el idioma del sistema; configurable desde la app.
"""

# ── idiomas disponibles ────────────────────────────────────────────────────────
LANGUAGES = {
    "es": "Español",
    "en": "English",
    "pt": "Português",
    "fr": "Français",
    "de": "Deutsch",
    "ja": "日本語",
    "zh": "中文",
}

# ── cadenas traducidas ─────────────────────────────────────────────────────────
_T: dict[str, dict[str, str]] = {

    # ── ventana principal ──────────────────────────────────────────────────────
    "error":                {"es":"Error: ","en":"Error: ","pt":"Erro: ","fr":"Erreur : ","de":"Fehler: ","ja":"エラー: ","zh":"错误: "},

    # ── configuración / idioma ─────────────────────────────────────────────────
    "on_desktop":           {"es":"Escritorio","en":"Desktop","pt":"Área de trabalho","fr":"Bureau","de":"Desktop","ja":"デスクトップ","zh":"桌面"},
    "card_edit":            {"es":"Editar","en":"Edit","pt":"Editar","fr":"Modifier","de":"Bearbeiten","ja":"編集","zh":"编辑"},
    "card_more":            {"es":"Más opciones","en":"More options","pt":"Mais opções","fr":"Plus d'options","de":"Weitere Optionen","ja":"その他","zh":"更多选项"},
    "card_settings":        {"es":"Ajustes","en":"Settings","pt":"Ajustes","fr":"Réglages","de":"Einstellungen","ja":"設定","zh":"设置"},
    "card_export":          {"es":"Exportar","en":"Export","pt":"Exportar","fr":"Exporter","de":"Exportieren","ja":"エクスポート","zh":"导出"},
    "card_share":           {"es":"Compartir en la comunidad","en":"Share with the community","pt":"Compartilhar com a comunidade","fr":"Partager avec la communauté","de":"Mit der Community teilen","ja":"コミュニティで共有","zh":"分享到社区"},
    "card_delete":          {"es":"Borrar","en":"Delete","pt":"Apagar","fr":"Supprimer","de":"Löschen","ja":"削除","zh":"删除"},
    "empty_title":          {"es":"Aún no tienes mascotas","en":"No pets yet","pt":"Você ainda não tem mascotes","fr":"Pas encore de mascotte","de":"Noch keine Haustiere","ja":"まだペットがいません","zh":"还没有宠物"},
    "summary":              {"es":"{n} mascotas · {a} en el escritorio","en":"{n} pets · {a} on the desktop","pt":"{n} mascotes · {a} na área de trabalho","fr":"{n} mascottes · {a} au bureau","de":"{n} Haustiere · {a} auf dem Desktop","ja":"{n} 匹 · {a} 匹を表示中","zh":"{n} 只宠物 · {a} 只在桌面"},
    "upd_checking":         {"es":"Buscando…","en":"Checking…","pt":"Procurando…","fr":"Vérification…","de":"Prüfe…","ja":"確認中…","zh":"检查中…"},
    "upd_uptodate":         {"es":"Ya tienes la última versión","en":"You are up to date","pt":"Você está atualizado","fr":"Vous êtes à jour","de":"Du bist auf dem neuesten Stand","ja":"最新版です","zh":"已是最新版本"},
    "upd_nonet":            {"es":"No se pudo consultar (¿sin internet?)","en":"Could not check (offline?)","pt":"Não foi possível verificar (sem internet?)","fr":"Vérification impossible (hors ligne ?)","de":"Prüfung fehlgeschlagen (offline?)","ja":"確認できません(オフライン?)","zh":"无法检查(离线?)"},
    "upd_available":        {"es":"Nueva versión disponible: v{v}","en":"New version available: v{v}","pt":"Nova versão disponível: v{v}","fr":"Nouvelle version disponible : v{v}","de":"Neue Version verfügbar: v{v}","ja":"新バージョンあり: v{v}","zh":"有新版本: v{v}"},
    "upd_now":              {"es":"Actualizar ahora","en":"Update now","pt":"Atualizar agora","fr":"Mettre à jour","de":"Jetzt aktualisieren","ja":"今すぐ更新","zh":"立即更新"},
    "upd_done":             {"es":"Actualizado a v{v}. Reiniciando…","en":"Updated to v{v}. Restarting…","pt":"Atualizado para v{v}. Reiniciando…","fr":"Mis à jour vers v{v}. Redémarrage…","de":"Auf v{v} aktualisiert. Neustart…","ja":"v{v}に更新しました。再起動中…","zh":"已更新到 v{v}。正在重启…"},
    "upd_failed":           {"es":"Falló la actualización:","en":"Update failed:","pt":"A atualização falhou:","fr":"Échec de la mise à jour :","de":"Update fehlgeschlagen:","ja":"更新に失敗:","zh":"更新失败:"},
    "upd_notify_title":     {"es":"AnimaLinux: actualización disponible","en":"AnimaLinux: update available","pt":"AnimaLinux: atualização disponível","fr":"AnimaLinux : mise à jour disponible","de":"AnimaLinux: Update verfügbar","ja":"AnimaLinux: アップデートあり","zh":"AnimaLinux:有可用更新"},
    "ok":                   {"es":"Aceptar","en":"OK","pt":"OK","fr":"OK","de":"OK","ja":"OK","zh":"确定"},
}

# ── estado del idioma activo ───────────────────────────────────────────────────
from .backends import current as _backend  # noqa: E402
_APP_NAME = _backend.APP_NAME

_lang: str = "es"


def _detect_system_lang() -> str:
    """Detecta el idioma del sistema y lo mapea a uno soportado."""
    try:
        from .backends import current as backend
        code = backend.system_language()
        return code if code in LANGUAGES else "es"
    except Exception:
        return "es"


def init():
    """Inicializa el idioma desde settings o auto-detección."""
    global _lang
    from . import settings as _s
    stored = _s.get("language", None)
    if stored and stored in LANGUAGES:
        _lang = stored
    else:
        detected = _detect_system_lang()
        _lang = detected
        _s.set_val("language", detected)


def set_language(code: str):
    """Cambia el idioma activo y lo persiste."""
    global _lang
    if code in LANGUAGES:
        _lang = code
        from . import settings as _s
        _s.set_val("language", code)


def get_language() -> str:
    return _lang


def _brand(text: str) -> str:
    """El producto se llama distinto según el sistema (AnimaLinux / AnimaWin):
    todos los textos están escritos con «AnimaLinux» y se adaptan al mostrarse."""
    return text.replace("AnimaLinux", _APP_NAME) if _APP_NAME != "AnimaLinux" else text


def t(key: str, **kwargs) -> str:
    """Devuelve la cadena traducida al idioma activo."""
    entry = _T.get(key)
    if entry is None:
        return key
    text = _brand(entry.get(_lang) or entry.get("es") or key)
    return text.format(**kwargs) if kwargs else text

# ── textos «sueltos» (español como clave) ──────────────────────────────────────
# tr("texto en español") devuelve el texto en el idioma activo. Las traducciones
# viven en i18n_data.TR: {español: (en, pt, fr, de, ja, zh)}. Con marcadores
# {nombre} se pasan los valores por keyword: tr("Pose «{pose}» guardada.", pose=x).
# N_("texto") solo marca el texto (para tablas a nivel de módulo, que se
# construyen antes de saber el idioma); se traduce con tr() al mostrarlo.
_TR: dict = {}
_TR_LANGS = ("en", "pt", "fr", "de", "ja", "zh")


def _load_tr():
    global _TR
    if not _TR:
        from .i18n_data import TR
        _TR = TR


def N_(s: str) -> str:
    return s


def tr(s: str, **kw) -> str:
    text = s
    if _lang != "es":
        _load_tr()
        entry = _TR.get(s)
        if entry is not None:
            try:
                text = entry[_TR_LANGS.index(_lang)] or s
            except (ValueError, IndexError):
                text = s
    text = _brand(text)
    return text.format(**kw) if kw else text
