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

Si ya tienes los PNG, usa **Importar → Carpeta de mascota con vida…**:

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
- Una subcarpeta por pose, con el nombre de la tabla de arriba.

También puedes importar packs **Shimeji** (la carpeta con `shime1.png`, `shime2.png`…) y
packs `.alpack` del [catálogo de la comunidad](https://animalinux-community.web.app).
