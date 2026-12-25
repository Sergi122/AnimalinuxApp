[← Volver al README](../../README.es.md) · [English](../poses.md)

# Mascotas con vida — poses y carpetas

Una mascota **con vida** camina, salta y reacciona. Para eso necesita poses:
la app elige cuál mostrar según lo que esté haciendo.

## Las 15 poses

| Nombre | Cuadros recomendados | Cuándo se usa |
|---|---|---|
| `default` | 1–2 | Parada, sin acción (**la única obligatoria**) |
| `idle` | 4–6 | Quieta, respirando; también mientras escribes |
| `walk` | 6–8 | Caminando por la pantalla |
| `greet` | 6 | Saluda: cursor encima, otra mascota cerca, después de patear la pelota |
| `kiss` | 6 | A veces, en vez de saludar, te manda un beso |
| `jump` | 6 | Salto y rebote |
| `angry` | 6 | Muchos clics seguidos encima de ella |
| `grab` | 2–4 | Mientras la arrastras con el ratón |
| `fall` | 2–4 | Cayendo después de soltarla |
| `sleep` | 4–8 | Durmiendo (tras un rato quieta, o de noche) |
| `dance` | 6–8 | Cuando suena música, y cuando escribes rápido y seguido |
| `tired` | 4–6 | Con la CPU al máximo |
| `worried` | 4–6 | Con la batería baja |
| `surprised` | 4–6 | Cuando llega una notificación |
| `stretch` | 6 | Al despertar, o cuando vuelves después de un rato lejos |

Si falta una pose, la app usa otra parecida o `default`: puedes empezar con
`default` y `walk` e ir agregando.

## Crear poses en el editor

1. Abre el editor (píxeles o animación).
2. Dibuja los cuadros de la acción.
3. Escribe el nombre de la pose en el campo inferior (`walk`, `idle`…).
4. Pulsa **💾 Guardar pose** o `Ctrl+S`.
5. El editor te sugiere la siguiente pose que falta.

## Importar desde una carpeta

Si ya tienes los PNG, arrastra la carpeta a la ventana de la app o elígela en **Crear → Ya tengo los dibujos**
(todo esto está también dentro de la app, paso a paso y con dibujos: **Aprender**):

```
mi_mascota/
├── default/
│   └── frame_0000.png
├── idle/
│   └── frame_0000.png … frame_0003.png
├── walk/
│   └── frame_0000.png … frame_0007.png
└── greet/
    └── frame_0000.png … frame_0005.png
```

- PNG con fondo transparente (RGBA). También acepta WebP, GIF y APNG.
- Todos los cuadros de una pose del mismo tamaño.
- Una subcarpeta por pose, con el nombre de la tabla de arriba. También se entiende el nombre
  que tiene en la app (`Caminar`, `Saltar`…); si no se conoce, la app te avisa.

También puedes importar packs **Shimeji** (la carpeta con `shime1.png`, `shime2.png`…) y
packs `.alpack` del [catálogo de la comunidad](https://animalinux-community.web.app).

## Mascotas de teclado (teclado, mouse y mando)

Un tercer tipo, junto a *con vida* y *GIF*. Se queda en su sitio y pulsa con
cada tecla o clic que haces, con un cartelito que cuenta los de hoy
(`⌨ 1 234 · 🖱 56`).

| Pose | Cuándo | Consejo |
|---|---|---|
| `default` | siempre (obligatoria) | bucle quieta; dibuja aquí también el teclado o la mesa |
| `key` | cada tecla que pulsas | cada tecla avanza **un cuadro**; con 2 cuadros (pata izquierda / derecha) ya parece que teclea |
| `key_left` / `key_right` | opcional: tecla de la mitad izquierda / derecha del teclado | 1–2 cuadros, baja la pata de ese lado |
| `click` | cada clic del mouse | cada clic avanza un cuadro; si no haces más, la pose termina sola y vuelve a `default` |

Lo que cuenta depende de sus poses (`key*` → teclado, `click` → mouse) o de lo
que elijas en su ficha (**Qué cuenta su cartel**). La escucha del teclado y el
mouse solo se enciende mientras haya una de teclado en el escritorio; las demás
mascotas nunca reaccionan a tu teclado. Las teclas se muestran un instante y se
olvidan: solo se guarda el total del día.

Créala en **Crear → De teclado** (con el editor de píxeles o el de animación) o
importa una carpeta con `default/`, `key/` y/o `click/`: si no tiene `walk/`, se
reconoce sola. Ejemplo: `python tools/pets/catmouse.py --pack gato.alpack`.

### Con teclado: la tecla se ve en su sitio

Para que tu mascota pulse **la misma tecla** que tú en un teclado dibujado
(y mueva la mano cuando mueves el mouse), dibuja en el **mismo lienzo**:

| Pose | Qué dibujar |
|---|---|
| `default` | el cuerpo **sin las manos** y el teclado, con todas las teclas que quieras |
| `paw` | solo la pata que teclea, en su sitio (cuadro 1 arriba, cuadro 2 pulsando); lo demás transparente |
| `mouse` | la mano con el mouse (cuadro 1 normal, cuadro 2 apretando, cuadro 3 el mouse solo) |
| `paw_left` | (opcional) esa misma mano tecleando: suelta el mouse para la mitad izquierda del teclado, así ningún brazo cruza todo el teclado |

Luego, en su ficha: **Dibujo → Dónde está su teclado → Marcar…** y haz clic
en las 4 esquinas del teclado. La app calcula dónde está cada tecla (teclado
completo de 5 filas o solo letras); teclea en esa ventana para comprobarlo.
Al usarla, la tecla que pulsas se ilumina en el dibujo y la pata va hasta ella.
Opcional en el pack (`rig.arm / mouse_arm / arm_left`): un hombro, y la app estira el
brazo hasta la pata. Si tu dibujo no es pixel art, añade a ese brazo `"smooth": true`
(bordes limpios), `"line_width"` (grosor del contorno, 0–12) y `"shade"` (color de la
sombra, `[r, g, b]`). Ejemplo completo: `python tools/pets/keycat.py --pack gato.alpack`.

### Un dibujo por tecla, mouse, tableta o mando

- **Un dibujo por tecla** (`keys/`): en el mismo lienzo, la mascota con la
  pata pulsando esa tecla (y la tecla ya pintada). Los nombres son los de
  BongoCat: `KeyQ`, `Num1`, `Space`, `Enter`, `UpArrow`… Mientras se ve, se
  oculta la pata en reposo (`paw`). Las teclas sin dibujo usan el de la más
  parecida. `keylit/` (opcional) es solo la tecla encendida: así se iluminan
  varias a la vez cuando tecleas rápido. Tres formas de crearlos:
  - en el editor, guardando la pose como **`keys/KeyQ`** (o `keys/q`,
    `keys/space`, `keys/7`; `keylit/KeyQ` para la tecla encendida);
  - en su ficha, **Dibujo → Un dibujo para cada tecla → Elegir carpeta…**, con
    `KeyQ.png`, `Space.png`… (y si quieres una subcarpeta `keylit/`);
  - en la carpeta de la mascota, con subcarpetas `keys/` y `keylit/` junto a las poses.
- **Dos animaciones a elegir.** Si la mascota trae las dos, en su ficha
  (**Qué tiene en la mesa**) eliges **Teclado y mouse** o **Tableta de dibujo**; si
  trae una sola, esa.
  - *Teclado y mouse*: `keyboard` (el teclado, opcional: si lo dibujas aparte
    se esconde en la otra animación), `paw` y `keys/`, `mouse` (normal / clic
    izquierdo / clic derecho) y `mousepad` (la alfombrilla, opcional).
  - *Tableta de dibujo* (sin teclado): `tablet` (la tableta), `pen` (la mano
    con la pluma en el centro de la zona: normal / apretando) y `paw_tablet`
    (la otra mano sobre los botones: apoyada / pulsando, opcional). Luego, en
    su ficha, **Dónde está su tableta → Marcar…**: marcas las 4 esquinas de la
    zona donde se dibuja, la punta de la pluma y (opcional) los botones del clic
    izquierdo/derecho y los que pulsa la otra mano al teclear. Lo que mueves con
    el mouse se dibuja en la tableta y se va borrando solo; cada tecla enciende
    uno de esos botones.
- **Mando de juego** (opcional): si conectas uno y lo tocas, suelta el teclado y
  toma el suyo. Capas: `gamepad` (el mando, sin manos), `stick` (cuadro 1 la
  palanca izquierda, cuadro 2 la derecha), `pad_left` y `pad_right` (la mano de
  cada lado: cuadro 1 apoyada, cuadro 2 apretando). Sin esas capas, los botones
  pulsan teclas. Se apaga en su ficha.
- En el editor, el botón **▾** junto a «Pose» lista todas estas capas con su
  consejo.
- El tamaño se cambia en su ficha, como en cualquier mascota; todo crece junto.

### Modelos de BongoCat

Importa la carpeta de un modelo de [BongoCat](https://github.com/ayangweb/BongoCat)
(la que tiene `resources/cover.png` y `resources/left-keys/`) arrastrándola a
la ventana o con **Crear → De teclado → Un modelo de BongoCat**, o la carpeta `models` entera (uno por modelo). Se usan su dibujo y
sus teclas; el cuerpo es Live2D y queda quieto.

## Si la molestas mucho, se va

Varios clics seguidos la enojan (y con 4 te agarra el mouse). Con muchísimos
clics (10 en 6 segundos) se enoja de verdad: lo dice, se va y queda apagada
hasta que la vuelvas a encender en **Mis mascotas**. Se desactiva en **Compañía**.
