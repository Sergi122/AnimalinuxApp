"""
Guía de animación: tips por acción para el modo "Crear animación con vida".

No es IA: son consejos prácticos de animación para que el usuario arme cada
acción en el editor frame por frame. La app muestra estos tips y sugiere cuántos
cuadros y qué hacer en cada pose.
"""

# orden sugerido en que la app pide crear las acciones
from .i18n import N_, tr

GUIDED_ORDER = ["default", "idle", "walk", "greet", "jump", "angry", "grab"]
# mascota «Contador» (ver core/counter.py): quieta + pulsar tecla + clic
COUNTER_ORDER = ["default", "paw", "mouse"]     # las demás capas son opcionales

# Consejos generales que aplican a cualquier pose (se muestran al principio)
GENERAL_TIPS = [
    N_("Dibuja siempre sobre la MISMA silueta base para que la mascota no «salte» entre poses."),
    N_("Mantén los pies a la misma altura (la línea del suelo) salvo en el salto."),
    N_("Para un bucle suave, el último cuadro debe enlazar con el primero."),
    N_("Guarda cada pose antes de cerrar; podrás volver y añadir más después."),
]

TIPS = {
    "default": {
        "titulo": N_("Pose base (quieta)"),
        "frames": 1,
        "tips": [
            N_("Es la pose neutral, mirando al frente o de costado."),
            N_("Asegúrate de que los pies queden apoyados en la parte de abajo del lienzo."),
            N_("Con 1 solo cuadro basta; será la base de TODAS las demás acciones."),
            N_("Céntrala horizontalmente y deja poco margen vacío alrededor."),
            N_("Consejo: duplica esta pose como punto de partida para las otras."),
        ],
    },
    "idle": {
        "titulo": N_("Reposo (respira)"),
        "frames": 4,
        "tips": [
            N_("4-6 cuadros con un movimiento mínimo: que parezca que respira."),
            N_("Sube/baja el cuerpo 1-2 px o escálalo un 2-3 % (pecho que se infla)."),
            N_("El primer y el último cuadro casi iguales → bucle sin saltos."),
            N_("Mueve solo el torso/cabeza; los pies quedan fijos en el suelo."),
            N_("Hazlo lento (FPS bajo, 6-8) para que se vea relajado."),
        ],
    },
    "walk": {
        "titulo": N_("Caminar"),
        "frames": 8,
        "tips": [
            N_("6-8 cuadros alternando pierna adelante / pierna atrás."),
            N_("Pies SIEMPRE a la misma altura del suelo (si no, parece que patina)."),
            N_("Sube el cuerpo 2-3 px a mitad del paso (rebote) y bájalo al apoyar."),
            N_("Los brazos se balancean al revés que las piernas (brazo izq. con pierna der.)."),
            N_("El pie de apoyo se desplaza hacia atrás; el otro avanza por el aire."),
            N_("Empieza por las poses clave (contacto y paso) y rellena el resto."),
        ],
    },
    "greet": {
        "titulo": N_("Saludar"),
        "frames": 6,
        "tips": [
            N_("Levanta un brazo y agítalo 2-3 veces (sube/baja la mano)."),
            N_("Inclina un poco la cabeza o el cuerpo para dar energía."),
            N_("6 cuadros bastan; mantén las piernas quietas."),
            N_("Una sonrisa o los ojos cerrados ayudan a que se vea amistoso."),
            N_("Vuelve a la pose base en el último cuadro para enlazar."),
        ],
    },
    "jump": {
        "titulo": N_("Saltar"),
        "frames": 6,
        "tips": [
            N_("Anticipación: agáchate (squash) aplastando un poco el cuerpo."),
            N_("En el aire estíralo (stretch) hacia arriba."),
            N_("Sube el cuerpo bastante (40-80 px) en el cuadro más alto."),
            N_("Al caer vuelve a aplastar (squash) y recupera la pose base."),
            N_("Brazos hacia arriba en el impulso dan más sensación de salto."),
        ],
    },
    "angry": {
        "titulo": N_("Enojo"),
        "frames": 6,
        "tips": [
            N_("Temblor rápido: pequeños movimientos de lado a lado (2-3 px)."),
            N_("Inclina el cuerpo hacia adelante, con los brazos tensos."),
            N_("Cuadros cortos y rápidos (FPS alto) dan sensación de enfado."),
            N_("Ceño fruncido, boca apretada o vapor saliendo refuerzan el gesto."),
        ],
    },
    "grab": {
        "titulo": N_("Agarra el ratón"),
        "frames": 6,
        "tips": [
            N_("Se activa cuando le das 4 clicks seguidos a la mascota."),
            N_("Brazos extendidos hacia adelante, como sujetando algo."),
            N_("Alterna 2 cuadros (brazo extendido / ligeramente doblado) en bucle."),
            N_("Expresión furiosa o traviesa — que se note que tiene el control."),
        ],
    },
    "key": {
        "titulo": N_("Pulsar una tecla"),
        "frames": 2,
        "tips": [
            N_("Cada tecla que tocas avanza UN cuadro de esta pose; si paras, termina sola y vuelve a «default»."),
            N_("2 cuadros alternando pata izquierda / pata derecha ya se ven como si tecleara a tu ritmo."),
            N_("Dibuja el teclado o el escritorio en TODOS los cuadros (también en «default») para que no salte."),
            N_("Opcional: «key_left» y «key_right» para la pata que pulsa según la mitad del teclado."),
        ],
    },
    "key_left": {
        "titulo": N_("Tecla con la pata izquierda"),
        "frames": 1,
        "tips": [
            N_("Se usa con las teclas de la mitad izquierda del teclado (Q, A, Z, 1–5…)."),
            N_("1–2 cuadros: la pata baja sobre el teclado."),
        ],
    },
    "key_right": {
        "titulo": N_("Tecla con la pata derecha"),
        "frames": 1,
        "tips": [
            N_("Se usa con las teclas de la mitad derecha del teclado (P, L, Enter…)."),
            N_("1–2 cuadros: la pata baja sobre el teclado."),
        ],
    },
    "click": {
        "titulo": N_("Clic del mouse"),
        "frames": 4,
        "tips": [
            N_("Cada clic avanza un cuadro y, si no haces más, la pose se ve entera y vuelve a «default»."),
            N_("Cuenta una pequeña historia: la pata baja, algo reacciona (un ratón que huye…), y vuelve."),
            N_("El primer cuadro es el golpe: que se note aunque hagas un solo clic."),
        ],
    },
    "paw": {
        "titulo": N_("La pata que teclea (capa)"),
        "frames": 2,
        "tips": [
            N_("Dibuja SOLO la pata (y su brazo), en el mismo lienzo y en su sitio de descanso sobre el teclado; lo demás, transparente."),
            N_("Cuadro 1: la pata levantada. Cuadro 2: la misma pata un poco más abajo, pulsando."),
            N_("La app la lleva sola hasta cada tecla que pulses: la punta de abajo es la que toca la tecla."),
            N_("En «default» dibuja el cuerpo SIN esta pata, y el teclado con todas las teclas que quieras."),
        ],
    },
    "paw_left": {
        "titulo": N_("La otra mano tecleando (capa, opcional)"),
        "frames": 2,
        "tips": [
            N_("Es la mano del mouse cuando lo suelta para las teclas de la mitad izquierda: así ningún brazo cruza todo el teclado."),
            N_("Dibújala sobre el teclado (cuadro 1 arriba, cuadro 2 pulsando) y añade a «mouse» un 3.er cuadro con el mouse solo."),
        ],
    },
    "mouse": {
        "titulo": N_("La mano con el mouse (capa)"),
        "frames": 2,
        "tips": [
            N_("Dibuja la mano agarrando el mouse, en el mismo lienzo y en su sitio; lo demás, transparente."),
            N_("Cuadro 1: normal. Cuadro 2: apretando el botón (se ve mientras mantienes el clic)."),
            N_("La app la mueve cuando mueves tu mouse; deja algo de espacio libre alrededor."),
            N_("Cuadro 3 (opcional): apretando el botón derecho."),
        ],
    },
    "mousepad": {
        "titulo": N_("La alfombrilla del mouse (capa, opcional)"),
        "frames": 1,
        "tips": [N_("Solo la alfombrilla, sobre la mesa y en su sitio: se ve cuando eliges «Teclado y mouse».")],
    },
    "pen": {
        "titulo": N_("La mano con la pluma (capa, para la tableta)"),
        "frames": 2,
        "tips": [
            N_("Dibuja la mano con la pluma; la punta, en el centro de la tableta."),
            N_("Cuadro 1: normal. Cuadro 2: apretando (cuando haces clic)."),
            N_("Lo que mueves con el mouse, la app lo dibuja en la tableta (rig «tablet» y «pen_tip»)."),
        ],
    },
    "tablet": {
        "titulo": N_("La tableta de dibujo (capa, opcional)"),
        "frames": 1,
        "tips": [N_("Solo la tableta, sobre la mesa y en su sitio: se ve cuando eliges «Tableta de dibujo».")],
    },
    "keys/KeyQ": {
        "titulo": N_("Un dibujo por tecla (opcional)"),
        "frames": 1,
        "tips": [
            N_("Escribe como pose «keys/» y el nombre de la tecla: keys/KeyQ, keys/Space, keys/Num1, keys/Enter…"),
            N_("Dibuja la mascota entera con la pata sobre esa tecla: se ve mientras la pulsas."),
            N_("«keylit/KeyQ» es solo la tecla encendida: así se iluminan varias a la vez al teclear rápido."),
        ],
    },
    "paw_tablet": {
        "titulo": N_("La otra mano en la tableta (capa, opcional)"),
        "frames": 2,
        "tips": [
            N_("Con «Tableta de dibujo» no hay teclado: esta mano descansa sobre los botones de la tableta."),
            N_("Cuadro 1: apoyada. Cuadro 2: pulsando (cuando tecleas)."),
        ],
    },
    "keyboard": {
        "titulo": N_("El teclado (capa, opcional)"),
        "frames": 1,
        "tips": [N_("Dibuja el teclado aparte (no en «default») y se esconderá cuando elijas «Tableta de dibujo».")],
    },
    "gamepad": {
        "titulo": N_("El mando (capa, opcional)"),
        "frames": 1,
        "tips": [N_("El mando de juego."), N_("Solo se ve cuando tocas el tuyo: entonces suelta el teclado y lo toma.")],
    },
    "stick": {
        "titulo": N_("Las palancas del mando (capa, opcional)"),
        "frames": 2,
        "tips": [N_("Las palancas: la izquierda en un dibujo y la derecha en otro.")],
    },
    "pad_left": {
        "titulo": N_("La mano izquierda en el mando (capa, opcional)"),
        "frames": 2,
        "tips": [N_("La mano izquierda en el mando: suelta y pulsando.")],
    },
    "pad_right": {
        "titulo": N_("La mano derecha en el mando (capa, opcional)"),
        "frames": 2,
        "tips": [N_("La mano derecha en el mando: suelta y pulsando.")],
    },
}


def tip_for(pose):
    raw = TIPS.get(pose, {
        "titulo": pose, "frames": 4,
        "tips": [
            N_("Crea varios cuadros con cambios pequeños entre ellos."),
            N_("Mantén la silueta y la línea del suelo coherentes con la pose base."),
            N_("Guárdala antes de cerrar para poder seguir editándola luego."),
        ],
    })
    return {"titulo": tr(raw["titulo"]), "frames": raw["frames"],
            "tips": [tr(x) for x in raw["tips"]]}


def next_missing(poses_done, mode=None):
    N_("""Sugiere la siguiente acción a crear, en orden recomendado.""")
    for p in (COUNTER_ORDER if mode == "counter" else GUIDED_ORDER):
        if p not in poses_done:
            return p
    return None
