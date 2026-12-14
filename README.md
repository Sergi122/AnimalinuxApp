# AnimaLinux

Mascotas animadas en tu escritorio, con editor de **píxeles** estilo Aseprite y
editor de **animación** estilo Toon Boom Harmony. Importa un GIF/vídeo o dibuja
tus propias poses, quita el fondo y deja solo la mascota flotando sobre el
escritorio. Varias mascotas a la vez, física de rebote, saludos, emociones,
deportes, y te acompañan mientras escribes. Gratis y de código abierto (MIT).

Funciona en **Hyprland/Sway** (Wayland, vía wlr-layer-shell) y también en
**GNOME, Cinnamon, MATE y Xfce** (Ubuntu, Linux Mint, Fedora Workstation...):
la app detecta sola el entorno y usa el backend adecuado — no hace falta
configurar nada.

🌐 **Descarga y comparte animaciones en la comunidad:** [animalinux-community.web.app](https://animalinux-community.web.app)

💜 **Apoya el proyecto:** [GitHub Sponsors](https://github.com/sponsors/Sergi122) (tarjeta o PayPal, desde $1 USD) · [más opciones](https://animalinux.web.app/donaciones)

---

## Características

| Módulo | Qué hace |
|---|---|
| **Control** | Ventana principal — Normal (GIF) y Con vida (camina, salta, saluda) |
| **Editor de píxeles** | Estilo Aseprite: capas, línea de tiempo, 15 herramientas, tintas, pixel-perfect, simetría, modo mosaico, selección con máscara |
| **Editor de animación** | Estilo Toon Boom Harmony: capas raster y vectoriales, hoja de exposición, papel cebolla, mesa de luz, cámara animada, 12 pinceles, audio, GIF/MP4/PNG |
| **Overlay** | Ventana layer-shell transparente por mascota, 6 poses, física real |
| **Packs (.alpack)** | Importar/exportar personajes completos con todas sus poses |
| **Tu teclado y tus clics** | Mientras escribes, las mascotas dejan lo que hacen, te miran y asienten con cada tecla; si vas rápido y seguido, bailan, y tras un buen rato te animan. Al hacer clic miran hacia allí. **Solo detecta QUE escribes, nunca QUÉ escribes** (ver abajo) |
| **Ligera** | La cabecera muestra en vivo cuánto gasta la app (CPU y memoria, con todas las mascotas) |

---

## Instalación rápida (Arch Linux)

### Opción A — AUR (recomendada)

```bash
paru -S animalinux
# o
yay -S animalinux
```

### Opción B — paquete pacman con makepkg

```bash
git clone https://github.com/Sergi122/AnimalinuxApp.git
cd AnimalinuxApp
makepkg -si
```

### Opción C — script de instalación

```bash
git clone https://github.com/Sergi122/AnimalinuxApp.git
cd AnimalinuxApp
chmod +x install.sh
./install.sh
```

### Dependencias

```bash
# Obligatorias
sudo pacman -S python python-gobject gtk4 python-pillow python-numpy \
               gtk4-layer-shell libayatana-appindicator

# Para las funciones (con el paquete de AUR vienen solas; si falta algo,
# el botón «Complementos» de la app lo instala con un clic)
sudo pacman -S mpv ffmpeg python-onnxruntime-cpu   # audio, MP4 y recorte IA
```

### Tu teclado y tus clics: qué se detecta y qué no

Compañía → **⌨ Tu teclado y tus clics** (se puede apagar).

- **Solo se detecta QUE tocaste una tecla, nunca CUÁL.** El código de la tecla
  se descarta en el mismo instante en que se lee (`animalinux/core/inputfeel.py`):
  no se guarda, no se cuenta por tecla, no se escribe en ningún archivo y no
  sale de tu equipo. De los clics solo se usa el botón (izquierdo, medio o
  derecho) para que la mascota mire hacia el cursor.
- **Wayland** (Hyprland, Sway, GNOME, KDE): por seguridad, ningún programa
  siente el teclado sin permiso. La app lee `/dev/input`, para lo que tu usuario
  necesita estar en el grupo `input` (el mismo que usan ydotool o los atajos
  globales). Si no lo está, la ventana Compañía ofrece el botón **Dar permiso**,
  que pide tu contraseña con `pkexec`. Ten en cuenta que ese grupo deja leer el
  teclado a cualquier programa de tu usuario, no solo a AnimaLinux.
- **X11** (sesiones Xorg de GNOME, Cinnamon, MATE, Xfce): no hace falta nada.
- **Windows (AnimaWin)**: ni siquiera mira las teclas: el sistema solo le dice
  *cuándo* hubo actividad y, si el ratón no se movió, fue el teclado.

### Reinstalar después de editar el código

```bash
cd /home/maomao/Downloads/animalinux
pip install --user --break-system-packages .
animalinux --quit ; sleep 1
nohup animalinux --show > /tmp/animalinux.log 2>&1 &
```

> ⚠️ **No** lances con `ANIMALINUX_PRELOADED=1` por delante. La app necesita
> ponerse ella misma `LD_PRELOAD=libgtk4-layer-shell.so` y re-ejecutarse; esa
> variable se lo impide y entonces el overlay deja de ser una capa transparente
> (las mascotas salen como ventanas opacas que tapan la pantalla). Lanza siempre
> `animalinux --show` o `--daemon` tal cual.

---

## Instalación en Debian / Ubuntu / Linux Mint

No hay paquete `.deb` todavía: se instala como paquete de Python normal.
`gtk4-layer-shell` **no hace falta** aquí (es solo para Hyprland/Sway) — en
GNOME, Cinnamon, MATE y Xfce la app usa su propio backend X11/EWMH sin nada
extra que configurar.

```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 python3-pip python3-pil \
                  gir1.2-ayatanaappindicator3-0.1 gir1.2-wnck-3.0

git clone https://github.com/Sergi122/AnimalinuxApp.git
cd AnimalinuxApp
pip install --user --break-system-packages .
animalinux --show
```

`gir1.2-wnck-3.0` es opcional: sin él la app funciona igual, solo se pierde el
detalle de que la mascota camine/se suba por el borde de otras ventanas.

## Instalación en Fedora / openSUSE

```bash
# Fedora
sudo dnf install python3 python3-gobject gtk4 python3-pillow \
                  libappindicator-gtk3 libwnck3

# openSUSE
sudo zypper install python3 python3-gobject gtk4 python3-Pillow libwnck3

git clone https://github.com/Sergi122/AnimalinuxApp.git
cd AnimalinuxApp
pip install --user --break-system-packages .
animalinux --show
```

---

## Uso

```bash
animalinux --show     # abrir ventana de configuración
animalinux --daemon   # solo el servicio en segundo plano (autostart)
animalinux --quit     # cerrar todo
```

---

## Editor de píxeles — Guía rápida

Abre desde **Control → Nueva animación → Píxel art** o con el botón **🎨 Editar**.
Tiene la misma disposición, herramientas y atajos que **Aseprite**.

### Interfaz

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

### Funciones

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

### Atajos de teclado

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

### Guardar

1. Escribe el nombre de la pose en el campo inferior (ej: `walk`)
2. Pulsa **Guardar pose** o `Ctrl+S`

---

## Editor de animación — Guía rápida

Abre desde **Control → Nueva animación → Dibujo libre** o con **🖌️ Editar**.
Está inspirado en **Toon Boom Harmony**: caja de herramientas, vista con pestañas
Dibujo/Cámara, paneles a la derecha y una línea de tiempo con hoja de exposición.

### Interfaz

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

### Funciones

| Área | Qué incluye |
|---|---|
| **Herramientas** | Seleccionar, editor de contorno, pincel (12 tipos), lápiz, borrador, dedo, pintar (bote con cierre de huecos), degradado, cuentagotas, línea, rectángulo, elipse, polilínea, lazo, mano, zoom y cámara |
| **Capas** | De dibujo (píxeles) y vectoriales (trazos editables); visibilidad, bloqueo, opacidad, 12 modos de mezcla, bloqueo de transparencia, papel cebolla por capa |
| **Exposición** | Cada capa tiene dibujos y una exposición (qué dibujo se ve en cada fotograma): extender, dibujo nuevo, duplicar, limpiar, insertar/borrar fotogramas |
| **Papel cebolla y mesa de luz** | Anteriores en rojo y siguientes en azul (1–6), y mesa de luz que atenúa las otras capas |
| **Cámara** | Claves de traslación, escala y rotación con interpolación; se aplica al exportar y al guardar la pose |
| **Reproducción** | Bucle, inicio/fin del rango, FPS, audio (con `mpv`) |
| **Dibujo asistido** | Suavizado, presión de tableta, simetría H/V, vista espejo, cuadrícula, zona segura |
| **Archivos** | Proyectos `.alproj` (abre los antiguos), GIF, MP4 (con audio si hay `ffmpeg`), secuencia PNG, guardar pose, importar imagen o secuencia |

No incluye la vista de nodos ni el rigging de recortes de Harmony.

### Atajos de teclado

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

---

## Animaciones con vida — Poses y carpetas

Una mascota **con vida** necesita poses que la app reproduce según su estado.

### Poses disponibles

| Nombre | Cuadros recomendados | Cuándo se usa |
|---|---|---|
| `default` | 1–2 | Parada, sin acción (obligatoria) |
| `idle` | 4–6 | Quieta, respirando |
| `walk` | 6–8 | Caminando por la pantalla |
| `greet` | 6 | Al pasar el cursor encima |
| `jump` | 6 | Salto físico / rebote |
| `angry` | 6 | Al hacer clic varias veces |

Solo `default` es obligatoria. Si falta alguna otra, la app usa `default`.

### Crear poses en el editor

1. Abre el editor (píxeles o pintura)
2. Dibuja los frames de la acción
3. Escribe el nombre de la pose en el campo inferior (`walk`, `idle`…)
4. Pulsa **💾 Guardar pose** o `Ctrl+S`
5. El editor te sugiere automáticamente la siguiente pose faltante

### Importar desde carpeta

Si tienes los PNGs listos, usa **Con vida → Importar carpeta de mascota**:

```
mi_mascota/
├── default/
│   ├── frame_0000.png
│   └── frame_0001.png
├── idle/
│   ├── frame_0000.png
│   ├── frame_0001.png
│   ├── frame_0002.png
│   └── frame_0003.png
├── walk/
│   └── frame_0000.png … frame_0007.png
├── greet/
│   └── frame_0000.png … frame_0005.png
├── jump/
│   └── frame_0000.png … frame_0005.png
└── angry/
    └── frame_0000.png … frame_0005.png
```

**Requisitos:**
- Imágenes PNG con fondo transparente (modo RGBA)
- Todos los frames de una pose deben tener el mismo tamaño
- Los archivos se llaman `frame_0000.png`, `frame_0001.png`, etc.

### Generación automática de poses

Si solo tienes `default`, pulsa **⚙️ Generar poses** en la fila de la mascota.
La app deforma la imagen base para crear las demás poses. El resultado es básico;
edítalo luego para animaciones más expresivas.

---

## Subir a GitHub

```bash
# 1. Inicializar repositorio (primera vez)
cd /home/maomao/Downloads/animalinux
git init
git remote add origin https://github.com/Sergi122/AnimalinuxApp.git

# 2. Commit y push
git add .
git commit -m "descripción del cambio"
git push -u origin main

# 3. Cambios posteriores
git add .
git commit -m "descripción"
git push
```

### Crear release con tag de versión

```bash
git tag v0.2.0
git push origin v0.2.0
```

---

## Publicar en AUR

### Requisitos previos

```bash
# Instalar herramientas AUR
sudo pacman -S base-devel

# Generar clave SSH para AUR (si no tienes)
ssh-keygen -t ed25519 -C "tu@email.com"
# Sube la clave pública en: https://aur.archlinux.org/account/
```

### Subir el paquete

```bash
# 1. Clonar tu repositorio AUR (primera vez)
git clone ssh://aur@aur.archlinux.org/animalinux.git aur-animalinux
cd aur-animalinux

# 2. Copia el PKGBUILD del proyecto
cp /home/maomao/Downloads/animalinux/PKGBUILD .

# 3. Edita PKGBUILD: pon tu nombre, email y URL de GitHub correcta
#    Calcula el sha256sum cuando tengas el release en GitHub:
#    curl -L https://github.com/Sergi122/AnimalinuxApp/archive/v0.2.0.tar.gz | sha256sum

# 4. Genera el .SRCINFO (obligatorio para AUR)
makepkg --printsrcinfo > .SRCINFO

# 5. Prueba que compila correctamente
makepkg -si

# 6. Sube a AUR
git add PKGBUILD .SRCINFO
git commit -m "Initial release v0.2.0"
git push
```

### Actualizar el paquete en AUR

```bash
cd aur-animalinux
# Edita PKGBUILD: actualiza pkgver y pkgrel
# Recalcula sha256sum con la nueva URL del tarball
makepkg --printsrcinfo > .SRCINFO
makepkg -si   # prueba local
git add PKGBUILD .SRCINFO
git commit -m "Update to v0.X.Y"
git push
```

---

## Archivos del proyecto

| Archivo | Qué hace |
|---|---|
| `app.py` | GtkApplication principal: daemon, mascotas, bandeja |
| `control.py` | Ventana de configuración (pestañas Normal / Con vida) |
| `editors/pixel_editor.py` `pixel_canvas.py` `pixel_widgets.py` | Editor de píxeles estilo Aseprite |
| `editors/paint_editor.py` `anim_canvas.py` `anim_widgets.py` `anim_engine.py` | Editor de animación estilo Toon Boom Harmony |
| `overlay/normal_animation.py` | Ventana transparente layer-shell por mascota (Hyprland/Sway) |
| `overlay/x11_animation.py` | Misma ventana, backend X11/EWMH (GNOME, Cinnamon, MATE, Xfce) |
| `library.py` | Base de datos JSON de animaciones |
| `importer.py` | Importa gif/mp4, quita fondo |
| `settings.py` | Configuración persistente del usuario |
| `tips.py` | Guías de animación por pose |
| `theme.py` | Tema oscuro GTK4 (prioridad USER) |
| `pack.py` | Formato .alpack (zip de poses) |
| `procedural.py` | Genera poses deformando la imagen base |
| `PKGBUILD` | Receta para publicar en AUR |

---

## Solución de problemas

| Problema | Solución |
|---|---|
| `animalinux: command not found` | Añade `export PATH="$HOME/.local/bin:$PATH"` al `.bashrc` |
| No se ve la mascota / sale con marco | Falta precargar `gtk4-layer-shell`. La app se relanza sola; verifica que el paquete esté instalado |
| El recorte se comió partes del personaje | Usa el método **IA** (el modelo se descarga solo la primera vez) |
| `Gdk-WARNING Cannot get portal` | Normal en Hyprland sin xdg-desktop-portal — no afecta nada |
| La app no arranca (exit code 144) | Otra instancia ya corre — ejecuta `animalinux --quit` primero |
| Los tutoriales no aparecen | Borra `~/.config/animalinux/settings.json` para reiniciarlos |
| No se exporta MP4 | Instala `ffmpeg`: `sudo pacman -S ffmpeg` |
| No hay audio en el editor | Instala `mpv`: `sudo pacman -S mpv` |
| En GNOME/Cinnamon/MATE/Xfce la mascota no queda siempre encima | Instala `python-xlib` (`pip install python-xlib` o `python3-xlib` por apt/dnf); sin él, la ventana funciona pero pierde el hint EWMH de always-on-top |
| En GNOME (sesión Wayland) no aparece la mascota | Comprueba que haya XWayland activo (`echo $DISPLAY`); la app se relanza forzando `GDK_BACKEND=x11` para usar el backend X11, y sin XWayland no tiene dónde hacerlo |
