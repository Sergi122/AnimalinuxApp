[← Volver al README](../../README.es.md) · [English](../pixel-editor.md)

# Editor de píxeles — Guía rápida

Ábrelo con **Nueva animación con vida → Píxel art**, o con **Editar** en una mascota que ya tengas.
Tiene la misma disposición, herramientas y atajos que **Aseprite**.

## Interfaz

```
┌─[Archivo Editar Sprite Capa Fotograma Vista Ayuda]───────────────────────────┐
├─[Barra de contexto: tamaño · pincel · pixel-perfect · tinta · opacidad · …]──┤
│ [Paleta]     │            LIENZO (zoom hacia el cursor)       │ [Herramientas]│
│ [FG / BG]    │            + ventana de vista previa           │  marco lazo   │
│ [Selector    │                                                │  varita mover │
│  de color]   │                                                │  lápiz goma … │
├──────────────┴─ Línea de tiempo: capas × fotogramas ──────────┴───────────────┤
└─[Estado: X/Y · color · tamaño · Pose · Guardar pose · Fotograma · zoom]───────┘
```

## Funciones

| Área | Qué incluye |
|---|---|
| **Herramientas** | Marco, lazo, varita, mover, lápiz, borrador, cuentagotas, mano, zoom, bote (tolerancia, contiguo, 8 vecinos), degradado (lineal/radial, tramado Bayer), línea, rectángulo, elipse, contorno libre |
| **Dibujo** | Pincel cuadrado o redondo de 1–64 px, pixel-perfect, tintas (simple, composición alfa, bloquear alfa, tramado), opacidad, simetría H/V/H+V, modo mosaico X/Y |
| **Selección** | Máscara libre, Shift añade y Alt resta, copiar/cortar/pegar, invertir, mover con flechas |
| **Capas** | Varias capas con ojo, candado y opacidad; duplicar, subir/bajar, unir con la de abajo |
| **Animación** | Fotogramas por capa, papel cebolla anterior/siguiente, reproducción, FPS, vista previa |
| **Sprite** | Tamaño del lienzo, redimensionar, recortar, voltear y rotar, contorno automático |
| **Vista** | Rueda = zoom hacia el cursor, Espacio o botón medio = mover, cuadrícula de píxeles y personalizada |

Al guardar la pose las capas se combinan en una imagen por fotograma.

## Atajos de teclado

| Tecla | Acción |
|---|---|
| `B` `E` `I` | Lápiz · Borrador · Cuentagotas |
| `G` / `Shift+G` | Bote / Degradado |
| `L` `U` `Shift+U` `D` | Línea · Rectángulo · Elipse · Contorno |
| `M` `Q` `W` `V` | Marco · Lazo · Varita · Mover |
| `H` `Z` | Mano · Zoom |
| `X` | Intercambiar color principal y de fondo |
| `[ ]` | Tamaño del pincel |
| `Rueda` · `1`–`6` · `Ctrl+0` | Zoom · zoom 100–3200% · ajustar |
| `Espacio`+arrastrar | Mover la vista |
| Clic derecho · `Alt`+clic · `Shift`+clic | Color de fondo · cuentagotas · línea recta |
| `Ctrl+Z` / `Ctrl+Y` | Deshacer / Rehacer |
| `Ctrl+A` `Ctrl+D` `Ctrl+C/X/V` | Seleccionar todo · quitar · copiar/cortar/pegar |
| `Supr` · `Ctrl+flechas` | Borrar selección · mover 1 px |
| `Alt+N` · `Shift+N` | Nuevo fotograma · nueva capa |
| `←` `→` · `Enter` | Fotograma anterior/siguiente · reproducir |
| `Ctrl+S` | Guardar pose |

## Guardar

1. Escribe el nombre de la pose en el campo inferior (ej: `walk`)
2. Pulsa **Guardar pose** o `Ctrl+S`
