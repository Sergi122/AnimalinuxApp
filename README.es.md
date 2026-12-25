# AnimaLinux

**Mascotas pixel art que caminan por tu escritorio Linux, bailan con tu música y
juegan fútbol. Dibuja la tuya con el editor incluido. Gratis y de código abierto (MIT).**

![Un panda camina, saluda y patea una pelota; después tres mascotas asienten y bailan mientras escribes en una terminal](docs/media/demo.gif)

```bash
paru -S animalinux                                   # Arch, CachyOS, EndeavourOS (AUR)
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-ayatanaappindicator3-0.1 python3-pip git && pip install --user --break-system-packages git+https://github.com/Sergi122/AnimalinuxApp   # Debian, Ubuntu, Mint
animalinux --show
```

🌐 [animalinux.web.app](https://animalinux.web.app) · 🧩 [Catálogo de la comunidad](https://animalinux-community.web.app) · 🪟 [Versión para Windows (AnimaWin)](https://github.com/Sergi122/AnimalinuxApp/releases) · 🇬🇧 [Read in English](README.md)

---

## Por qué AnimaLinux

- **Funciona en Wayland**, incluido Hyprland y Sway, donde muchas apps de
  mascotas no funcionan. También en KDE Plasma, GNOME, Cinnamon, MATE, Xfce y en
  Windows: detecta sola tu escritorio, no hay nada que configurar.
- **Trae su propio editor de pixel art y de animación**, así que no hace falta
  Aseprite. O importa un GIF, un video o un pack Shimeji y quita el fondo.
- **Fácil desde el primer minuto**: una ventana clara y tutoriales con dibujos animados
  dentro de la app, para elegir una mascota, crear la tuya y compartirla.
- **Hace cosas**: fútbol, vóley, básquet, ping-pong y tenis contra ti, bailan con
  tu música, te acompañan mientras escribes y te recuerdan tomar agua.

## Características

| | |
|---|---|
| **Mascotas con vida** | Caminan, saltan, se suben a las ventanas, saludan, duermen, se dejan arrastrar y caen con física real. 15 poses dibujadas a mano por mascota ([guía de poses](docs/es/poses.md)) |
| **Mascotas GIF** | Cualquier GIF o video flotando en tu escritorio, con recorte de fondo por IA |
| **Editor de píxeles** | Estilo Aseprite: capas, línea de tiempo, 15 herramientas, tintas, pixel-perfect, simetría, modo mosaico ([guía](docs/es/editor-pixel.md)) |
| **Editor de animación** | Estilo Toon Boom Harmony: capas raster y vectoriales, hoja de exposición, papel cebolla, mesa de luz, cámara animada, 12 pinceles, GIF/MP4/PNG ([guía](docs/es/editor-animacion.md)) |
| **Deportes** | Fútbol, vóley, básquet, ping-pong y tenis: juegas con el ratón contra tus mascotas |
| **Compañía** | Bailan con la música, se cansan con la CPU al máximo, se sobresaltan con las notificaciones, se preocupan con la batería baja y duermen más de noche. Pomodoro y recordatorios de tomar agua y pararte |
| **Mascotas de teclado** | Un tercer tipo de mascota que pulsa con cada tecla o clic que haces (un gato que teclea tus teclas, un gato que da un zarpazo a un ratón con cada clic…) y lleva la cuenta del día en un cartelito. Dos animaciones a elegir: **teclado y mouse** (la tecla que pulsas se ilumina en su teclado) o **tableta de dibujo** (dibuja lo que mueves con el mouse). Crea la tuya en el editor, con un dibujo por tecla, o importa modelos de BongoCat. Si conectas un **mando de juego**, lo toma y pulsa los mismos botones que tú. La escucha del teclado y el mouse se enciende **solo mientras haya una de teclado en el escritorio**; las demás mascotas solo reaccionan cuando las tocas (ver abajo) |
| **Modo GNOME** | En GNOME, las mascotas Con vida se dibujan **dentro de GNOME Shell** con una pequeña extensión que la app instala sola: unas **3 veces menos CPU** y ~560 MB menos de RAM que la ventana transparente de antes, siempre sobre la barra superior y se esconden solas sobre juegos y videos a pantalla completa. Las de teclado y los GIF siguen igual. La primera vez hay que cerrar sesión y volver a entrar. Se apaga en Ajustes |
| **Tutoriales** | En **Aprender**, paso a paso y con dibujos animados: tu primera mascota, crearla desde un GIF, dibujarla, conectarla con el teclado, ordenar las carpetas y compartirla |
| **Ligera** | La ventana principal muestra en vivo cuánta CPU y memoria gasta la app, con todas tus mascotas |
| **Packs** | Comparte mascotas como `.alpack` y baja las de otros en **Descubrir**. También importa packs Shimeji |
| **7 idiomas** | Español, English, Português, Français, Deutsch, 日本語, 中文 |

## Instalación

### Arch Linux y derivadas (AUR)

```bash
paru -S animalinux        # o: yay -S animalinux
```

También con `makepkg -si` desde este repo, o con `./install.sh`.

### Debian, Ubuntu, Linux Mint

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-ayatanaappindicator3-0.1 python3-pip git
pip install --user --break-system-packages git+https://github.com/Sergi122/AnimalinuxApp
animalinux --show
```

Si no se encuentra `animalinux`, agrega `~/.local/bin` al `PATH`.

### Fedora y openSUSE

```bash
sudo dnf install python3-gobject gtk4 libappindicator-gtk3 python3-pip git   # Fedora
sudo zypper install python3-gobject gtk4 python3-pip git                      # openSUSE
pip install --user git+https://github.com/Sergi122/AnimalinuxApp
animalinux --show
```

### Hyprland, Sway y KDE Plasma (Wayland)

Instala también `gtk4-layer-shell` (`gir1.2-gtk4layershell-1.0` en Debian/Ubuntu; en
Arch el paquete del AUR ya lo trae). Cinnamon con Wayland también lo usa. En GNOME, MATE,
Xfce y Cinnamon con X11 no hace falta: ahí la app usa su propio backend X11.

### Windows

Descarga el instalador de **AnimaWin** desde la [página de versiones](https://github.com/Sergi122/AnimalinuxApp/releases).

### Extras opcionales

El recorte de fondo, la exportación a MP4 y el audio del editor necesitan
`onnxruntime`, `ffmpeg` y `mpv`. Si falta alguno, **Ajustes → Descargas
opcionales** lo instala con un clic.

## Uso

```bash
animalinux --show     # abrir la ventana principal
animalinux --daemon   # solo las mascotas, en segundo plano (para el autostart)
animalinux --quit     # cerrar todo
```

Para que arranque al iniciar sesión, activa **Ajustes → Abrir al encender el equipo**.
Funciona en Hyprland (también con la configuración nueva en Lua), Sway, KDE, GNOME
y los demás escritorios XDG.

> ⚠️ No lances la app con `ANIMALINUX_PRELOADED=1` por delante: la app necesita
> ponerse ella misma `LD_PRELOAD=libgtk4-layer-shell.so` y re-ejecutarse. Lanza
> siempre `animalinux --show` o `--daemon` tal cual.

## Tu teclado y tus clics: qué se detecta y qué no

Solo las mascotas **de teclado** usan tu teclado y tu mouse, y la escucha se
enciende **solo mientras haya una en el escritorio** (si la quitas, se apaga).

- La tecla que pulsas se muestra un instante sobre la mascota (se puede apagar
  en cada una) y se olvida ([`animalinux/core/inputfeel.py`](animalinux/core/inputfeel.py),
  [`animalinux/core/counter.py`](animalinux/core/counter.py)): las teclas **nunca**
  se escriben en un archivo ni salen de tu equipo. Solo se guardan los totales
  del día (dos números). De los clics solo se usa el botón.
- Con **No molestar** (o al compartir pantalla) la escucha se apaga.
- **Wayland** (Hyprland, Sway, GNOME, KDE): por seguridad, ningún programa
  siente el teclado sin permiso. La app lee `/dev/input`, para lo que tu usuario
  necesita estar en el grupo `input` (el mismo que usan ydotool o los atajos
  globales). Si no lo está, la app te lo dice en **Mis mascotas** con el botón **Darle permiso**,
  que pide tu contraseña con `pkexec`. Ten en cuenta que ese grupo deja leer el
  teclado a cualquier programa de tu usuario, no solo a AnimaLinux.
- **X11** (sesiones Xorg de GNOME, Cinnamon, MATE, Xfce): no hace falta nada.
- **Windows (AnimaWin)**: no mira qué tecla fue: el sistema solo le dice
  *cuándo* hubo actividad y, si el ratón no se movió, fue el teclado (no muestra la tecla).

## Documentación

- [Editor de píxeles](docs/es/editor-pixel.md) · [Editor de animación](docs/es/editor-animacion.md) · [Movimientos, teclado y carpetas](docs/es/poses.md)
- [Solución de problemas](#solución-de-problemas)
- [Cómo contribuir](CONTRIBUTING.md) · [Publicar versiones (mantenedor)](docs/dev/publicar.md)

## Contribuir

Lo que más se agradece son mascotas nuevas: dibuja una con el editor, expórtala
como `.alpack` y súbela al [catálogo de la comunidad](https://animalinux-community.web.app).
Busca las issues con la etiqueta
[good first issue](https://github.com/Sergi122/AnimalinuxApp/labels/good%20first%20issue)
y lee [CONTRIBUTING.md](CONTRIBUTING.md).

## Apoya el proyecto

💜 [GitHub Sponsors](https://github.com/sponsors/Sergi122) (tarjeta o PayPal, desde $1 USD) · [más opciones](https://animalinux.web.app/donaciones)

Hecho en Bolivia 🇧🇴.

## Solución de problemas

| Problema | Solución |
|---|---|
| `animalinux: command not found` | Añade `export PATH="$HOME/.local/bin:$PATH"` al `.bashrc` |
| No se ve la mascota o sale con marco (Hyprland/Sway) | Falta `gtk4-layer-shell`. La app se relanza sola con él; verifica que el paquete esté instalado |
| El recorte se comió partes del personaje | Elige **Quitarlo solo** (se descarga la primera vez) |
| `Gdk-WARNING Cannot get portal` | Normal en Hyprland sin xdg-desktop-portal, no afecta nada |
| La app no arranca (exit code 144) | Otra instancia ya corre: ejecuta `animalinux --quit` primero |
| No se exporta MP4 / no hay audio en el editor | Instala `ffmpeg` / `mpv` |
| En GNOME/Cinnamon/MATE/Xfce la mascota no queda siempre encima | Instala `python-xlib` (`python3-xlib` por apt/dnf) |
| En GNOME (sesión Wayland) no aparece la mascota | Cierra sesión y vuelve a entrar una vez tras instalar (GNOME carga la extensión de AnimaLinux al iniciar sesión). Con el modo GNOME apagado, comprueba que haya XWayland activo (`echo $DISPLAY`) |

## Licencia

[MIT](LICENSE). El fondo de Hyprland del GIF es el fondo por defecto de Hyprland (BSD-3-Clause).
