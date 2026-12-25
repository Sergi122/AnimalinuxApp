"""Los tutoriales de «Aprender», en el orden en que se enseñan."""
from . import animate, bring, first, folders, keyboard, life, share

TUTORIALS = (first.TUTORIAL, bring.TUTORIAL, life.TUTORIAL, animate.TUTORIAL, keyboard.TUTORIAL,
             folders.TUTORIAL, share.OTHERS, share.SHARE)
BY_ID = {t.id: t for t in TUTORIALS}
