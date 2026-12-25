[← Volver al README](../../README.es.md) · [English](../animation-editor.md)

# Editor de animación — Guía rápida

Ábrelo con **Crear → Con vida → Dibujarla a mano alzada**, o desde la ficha de una mascota (**Mis mascotas** → la mascota → **Dibujo → A mano alzada**).
Está inspirado en **Toon Boom Harmony**: caja de herramientas, vista con pestañas
Dibujo/Cámara, paneles a la derecha y una línea de tiempo con hoja de exposición.

## Interfaz

```
┌─[Archivo Editar Vista Reproducir Insertar Escena Dibujo Animación Ayuda]─────────────┐
│ [barra de herramientas: archivo · edición · papel cebolla · mesa de luz · zoom]       │
├ herram. ┬──────── Dibujo | Cámara ────────────┬─ Propiedades de herramienta | Capa ─┤
│ ➤ ✎ ✏  │                                       │  (tamaño, dureza, suavizado,        │
│ ◌ ⌫ …  │      vista con papel cebolla,         │   presión de tableta…)              │
│         │      mesa de luz y guías              ├─ Color | Cámara ────────────────────┤
├─────────┴───────────────────────────────────────┴─────────────────────────────────────┤
│ ▶ Bucle Sonido · Fotograma · Inicio · Fin · FPS                                        │
│ Capas × fotogramas (hoja de exposición) con cabezal y rango de reproducción            │
└─[X/Y · mensajes · Nombre · Pose · Guardar pose]───────────────────────────────────────┘
```

## Funciones

| Área | Qué incluye |
|---|---|
| **Herramientas** | Seleccionar, editor de contorno, pincel (12 tipos), lápiz, borrador, dedo, pintar (bote con cierre de huecos), degradado, cuentagotas, línea, rectángulo, elipse, polilínea, lazo, mano, zoom y cámara |
| **Capas** | De dibujo (píxeles) y vectoriales (trazos editables); visibilidad, bloqueo, opacidad, 12 modos de mezcla, bloqueo de transparencia, papel cebolla por capa |
| **Exposición** | Cada capa tiene dibujos y una exposición (qué dibujo se ve en cada fotograma): extender, dibujo nuevo, duplicar, limpiar, insertar/borrar fotogramas |
| **Papel cebolla y mesa de luz** | Anteriores en rojo y siguientes en azul (1–6), y mesa de luz que atenúa las otras capas |
| **Cámara** | Claves de traslación, escala y rotación con interpolación; se aplica al exportar y al guardar la pose |
| **Reproducción** | Bucle, inicio/fin del rango, FPS, audio (con `mpv`) |
| **Dibujo asistido** | Suavizado, presión de tableta, simetría H/V, vista espejo, cuadrícula, zona segura |
| **Color** | Reemplazar un color, tono/saturación/brillo viendo el resultado, invertir; paleta con los colores del dibujo, abrir y guardar paletas (GIMP, Lospec, JASC, Paint.NET) |
| **Intercambio** | Importar y exportar hojas de sprites; copiar y pegar imágenes con otras aplicaciones |
| **Archivos** | Proyectos `.alproj` (abre los antiguos), GIF, MP4 (con audio si hay `ffmpeg`), secuencia PNG, guardar pose, importar imagen o secuencia |

No incluye la vista de nodos ni el rigging de recortes de Harmony.

## Atajos de teclado

| Tecla | Acción |
|---|---|
| `V` `A` | Seleccionar · editor de contorno |
| `B` `N` `E` `U` | Pincel · lápiz · borrador · dedo |
| `P` `G` `I` | Pintar · degradado · cuentagotas (o `Alt`+clic) |
| `L` `R` `O` `Y` `Q` | Línea · rectángulo · elipse · polilínea · lazo |
| `H` `Z` `C` | Mano · zoom · cámara |
| `X` · `[` `]` | Intercambiar colores · tamaño del pincel |
| `Rueda` · `Espacio`+arrastrar | Zoom · mover la vista |
| `,` `.` · `Enter` | Fotograma anterior/siguiente · reproducir |
| `F5` `F6` `F7` | Extender exposición · dibujo nuevo · duplicar dibujo |
| `F8` · `F9` | Insertar fotograma · crear clave de cámara |
| `Alt+O` · `Shift+L` | Papel cebolla · mesa de luz |
| `Ctrl+Z` / `Ctrl+Y` | Deshacer / rehacer |
| `Ctrl+S` · `Ctrl+Shift+S` | Guardar pose · guardar proyecto |
| `Ctrl+T` | **Transformar**: girar, escalar y mover con tiradores la selección o el dibujo (también en capas vectoriales); `Enter` aplica, `Esc` cancela |

**Editar → Insertar texto…** escribe con cualquier letra de tu equipo. Si la app se cierra de golpe, el editor te ofrece **recuperar** el dibujo la próxima vez.
