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
| **Tu teclado y tus clics** | Mientras escribes dejan lo que hacen, te miran y asienten con cada tecla; si vas rápido y seguido, bailan. Miran hacia donde haces clic. **Solo detecta QUE escribes, nunca QUÉ escribes** (ver abajo) |
| **Ligera** | La ventana principal muestra en vivo cuánta CPU y memoria gasta la app, con todas tus mascotas |
| **Packs** | Comparte mascotas como `.alpack` y baja las de otros desde el catálogo. También importa packs Shimeji |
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

`gir1.2-wnck-3.0` es opcional: con él, en sesiones X11 las mascotas también caminan
sobre otras ventanas. Si no se encuentra `animalinux`, agrega `~/.local/bin` al `PATH`.

### Fedora y openSUSE

```bash
sudo dnf install python3-gobject gtk4 libappindicator-gtk3 libwnck3 python3-pip git   # Fedora
sudo zypper install python3-gobject gtk4 libwnck3 python3-pip git                      # openSUSE
pip install --user git+https://github.com/Sergi122/AnimalinuxApp
animalinux --show
```

### Hyprland, Sway y KDE Plasma (Wayland)

Instala también `gtk4-layer-shell` (`gir1.2-gtk4layershell-1.0` en Debian/Ubuntu; en
Arch el paquete del AUR ya lo trae). En GNOME, Cinnamon, MATE y Xfce no hace falta:
ahí la app usa su propio backend X11.

### Windows

Descarga el instalador de **AnimaWin** desde la [página de versiones](https://github.com/Sergi122/AnimalinuxApp/releases).

### Extras opcionales

El recorte de fondo, la exportación a MP4 y el audio del editor necesitan
`onnxruntime`, `ffmpeg` y `mpv`. Si falta alguno, el botón **Complementos** de la
app lo instala con un clic.

## Uso

```bash
animalinux --show     # abrir la ventana principal
animalinux --daemon   # solo las mascotas, en segundo plano (para el autostart)
animalinux --quit     # cerrar todo
```

Para que arranque al iniciar sesión, activa **Ajustes → Iniciar al encender el sistema**.
Funciona en Hyprland (también con la configuración nueva en Lua), Sway, KDE, GNOME
y los demás escritorios XDG.

> ⚠️ No lances la app con `ANIMALINUX_PRELOADED=1` por delante: la app necesita
> ponerse ella misma `LD_PRELOAD=libgtk4-layer-shell.so` y re-ejecutarse. Lanza
> siempre `animalinux --show` o `--daemon` tal cual.

## Tu teclado y tus clics: qué se detecta y qué no

Se puede apagar en **Compañía → ⌨ Tu teclado y tus clics**.

- **Solo se detecta QUE tocaste una tecla, nunca CUÁL.** El código de la tecla
  se descarta en el mismo instante en que se lee ([`animalinux/core/inputfeel.py`](animalinux/core/inputfeel.py)):
  no se guarda, no se cuenta por tecla, no se escribe en ningún archivo y no
  sale de tu equipo. De los clics solo se usa el botón (izquierdo, medio o
  derecho) para que la mascota mire hacia el cursor.
- **Wayland** (Hyprland, Sway, GNOME, KDE): por seguridad, ningún programa
  siente el teclado sin permiso. La app lee `/dev/input`, para lo que tu usuario
  necesita estar en el grupo `input` (el mismo que usan ydotool o los atajos
  globales). Si no lo está, la ventana Compañía ofrece el botón **Dar permiso para sentir el teclado…**,
  que pide tu contraseña con `pkexec`. Ten en cuenta que ese grupo deja leer el
  teclado a cualquier programa de tu usuario, no solo a AnimaLinux.
- **X11** (sesiones Xorg de GNOME, Cinnamon, MATE, Xfce): no hace falta nada.
- **Windows (AnimaWin)**: ni siquiera mira las teclas: el sistema solo le dice
  *cuándo* hubo actividad y, si el ratón no se movió, fue el teclado.

## Documentación

- [Editor de píxeles](docs/es/editor-pixel.md) · [Editor de animación](docs/es/editor-animacion.md) · [Poses y carpetas de mascota](docs/es/poses.md)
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
| El recorte se comió partes del personaje | Usa el método **IA** (el modelo se descarga solo la primera vez) |
| `Gdk-WARNING Cannot get portal` | Normal en Hyprland sin xdg-desktop-portal, no afecta nada |
| La app no arranca (exit code 144) | Otra instancia ya corre: ejecuta `animalinux --quit` primero |
| No se exporta MP4 / no hay audio en el editor | Instala `ffmpeg` / `mpv` |
| En GNOME/Cinnamon/MATE/Xfce la mascota no queda siempre encima | Instala `python-xlib` (`python3-xlib` por apt/dnf) |
| En GNOME (sesión Wayland) no aparece la mascota | Comprueba que haya XWayland activo (`echo $DISPLAY`): ahí la app usa su backend X11 |
| Reiniciar los tutoriales | Borra `~/.config/animalinux/settings.json` |

## Licencia

[MIT](LICENSE). El fondo de Hyprland del GIF es el fondo por defecto de Hyprland (BSD-3-Clause).
