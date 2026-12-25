# AnimaLinux

**Pixel art pets that live on your Linux desktop. They walk around, dance to your
music and play sports, and you can draw your own with the built in editor.
Free and open source (MIT).**

![A panda walks, waves and kicks a ball; then three pets nod and dance while you type in a terminal](docs/media/demo.gif)

```bash
paru -S animalinux                                   # Arch, CachyOS, EndeavourOS (AUR)
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-ayatanaappindicator3-0.1 python3-pip git && pip install --user --break-system-packages git+https://github.com/Sergi122/AnimalinuxApp   # Debian, Ubuntu, Mint
animalinux --show
```

🌐 [animalinux.web.app](https://animalinux.web.app) · 🧩 [Community pet catalog](https://animalinux-community.web.app) · 🪟 [Windows version (AnimaWin)](https://github.com/Sergi122/AnimalinuxApp/releases) · 🇪🇸 [Leer en español](README.es.md)

---

## Why AnimaLinux

- **It works on Wayland**, including Hyprland and Sway, where many desktop pet
  apps don't. It also runs on KDE Plasma, GNOME, Cinnamon, MATE, Xfce and on
  Windows: it detects your desktop by itself, nothing to configure.
- **It has its own pixel art and animation editors**, so you don't need Aseprite
  to make a pet. Or import a GIF, a video or a Shimeji pack and it removes the background.
- **Easy from the first minute**: a clear window and animated tutorials inside the app
  to pick a pet, make your own and share it.
- **The pets do things**: football, volleyball, basketball, ping-pong and tennis
  against you, they dance when music plays, keep you company while you type and
  remind you to drink water.

## Features

| | |
|---|---|
| **Living pets** | Walk, jump, climb onto windows, wave, sleep, get dragged and fall with real physics. 15 hand-drawn poses per pet ([poses guide](docs/poses.md)) |
| **GIF pets** | Any GIF or video floating on your desktop, with AI background removal |
| **Pixel editor** | Aseprite-style: layers, timeline, 15 tools, inks, pixel-perfect, symmetry, tiled mode ([guide](docs/pixel-editor.md)) |
| **Animation editor** | Toon Boom Harmony-style: raster and vector layers, exposure sheet, onion skin, light table, animated camera, 12 brushes, GIF/MP4/PNG export ([guide](docs/animation-editor.md)) |
| **Sports** | Football, volleyball, basketball, ping-pong and tennis: you play with the mouse against your pets |
| **Company** | They dance to music, get tired when the CPU is maxed out, jump at notifications, worry about low battery, sleep more at night. Pomodoro and water/stand-up reminders |
| **Keyboard pets** | A third kind of pet that presses along with every key or click you make (a cat typing your keys, a cat swatting at a mouse on each click…) and keeps today's count on a little sign. Two animations to choose from: **keyboard and mouse** (the key you press lights up on its keyboard) or **drawing tablet** (it draws whatever you move with the mouse). Make your own in the editor, with one drawing per key, or import BongoCat models. Plug in a **gamepad** and it picks its own up and presses the same buttons as you. Keyboard/mouse listening is on **only while a keyboard pet is on the desktop**; other pets only react when you touch them (see below) |
| **GNOME mode** | On GNOME, living pets are drawn **inside GNOME Shell** by a small extension the app installs for you: about **3× less CPU** and ~560 MB less RAM than the old transparent window, always above the top bar and hidden by themselves over fullscreen games and videos. Keyboard and GIF pets keep working as before. The first time, log out and back in once. Turn it off in Settings |
| **Tutorials** | In **Learn**, step by step and animated: your first pet, making one from a GIF, drawing it, connecting it to the keyboard, organising the folders and sharing it |
| **Lightweight** | The main window shows live how much CPU and memory the app uses, with all your pets |
| **Packs** | Share pets as `.alpack` files and get other people's in **Discover**. Shimeji packs import too |
| **7 languages** | English, Español, Português, Français, Deutsch, 日本語, 中文 |

## Install

### Arch Linux and derivatives (AUR)

```bash
paru -S animalinux        # or: yay -S animalinux
```

### Debian, Ubuntu, Linux Mint

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-ayatanaappindicator3-0.1 python3-pip git
pip install --user --break-system-packages git+https://github.com/Sergi122/AnimalinuxApp
animalinux --show
```

If `animalinux` is not found, add `~/.local/bin` to your `PATH`.

### Fedora and openSUSE

```bash
sudo dnf install python3-gobject gtk4 libappindicator-gtk3 python3-pip git   # Fedora
sudo zypper install python3-gobject gtk4 python3-pip git                      # openSUSE
pip install --user git+https://github.com/Sergi122/AnimalinuxApp
animalinux --show
```

### Hyprland, Sway and KDE Plasma (Wayland)

Install `gtk4-layer-shell` too (`gir1.2-gtk4layershell-1.0` on Debian/Ubuntu; on Arch
the AUR package already pulls it in). Cinnamon on Wayland uses it too. On GNOME, MATE,
Xfce and Cinnamon on X11 it is not needed: there the app uses its own X11 backend.

### Windows

Download the **AnimaWin** installer from the [releases page](https://github.com/Sergi122/AnimalinuxApp/releases).

### Optional extras

Background removal, MP4 export and editor audio need `onnxruntime`, `ffmpeg` and
`mpv`. If one is missing, **Settings → Optional downloads** installs it with one click.

## Usage

```bash
animalinux --show     # open the main window
animalinux --daemon   # only the pets, in the background (for autostart)
animalinux --quit     # close everything
```

To start it when you log in, turn on **Settings → Open when the computer starts**. It works with
Hyprland (also with the new Lua config), Sway, KDE, GNOME and the other XDG desktops.

## Your keyboard and your clicks: what is detected and what isn't

Only **keyboard** pets use your keyboard and mouse, and listening is switched on **only
while one of them is on the desktop** (remove it and listening stops).

- The pressed key is shown on the pet for an instant (you can turn that off per pet) and
  then forgotten ([`animalinux/core/inputfeel.py`](animalinux/core/inputfeel.py),
  [`animalinux/core/counter.py`](animalinux/core/counter.py)): keys are **never** written
  to any file and never leave your computer. Only the day's totals are saved (two
  numbers). For clicks only the button (left, middle, right) is used.
- Turn on **Do not disturb** (or share your screen) and listening stops.
- **Wayland** (Hyprland, Sway, GNOME, KDE): for security, no program can feel the
  keyboard without permission. The app reads `/dev/input`, which needs your user in the
  `input` group (the same one ydotool or global hotkeys use). If it isn't, the app
  tells you in **My pets** with a **Give permission** button that asks for your password with `pkexec`.
  Keep in mind that this group lets any program of your user read the keyboard, not just AnimaLinux.
- **X11** (Xorg sessions of GNOME, Cinnamon, MATE, Xfce): nothing to set up.
- **Windows (AnimaWin)**: it doesn't look at which key: the system only tells it *when*
  there was activity and, if the mouse didn't move, it was the keyboard (so no key is shown).

## Documentation

- [Pixel editor](docs/pixel-editor.md) · [Animation editor](docs/animation-editor.md) · [Movements, keyboard and folders](docs/poses.md)
- [Troubleshooting](#troubleshooting)
- [Contributing](CONTRIBUTING.md)

## Contributing

New pets are the most welcome contribution: draw one with the editor, export it as
`.alpack` and upload it to the [community catalog](https://animalinux-community.web.app).
Look for issues labelled
[good first issue](https://github.com/Sergi122/AnimalinuxApp/labels/good%20first%20issue)
and read [CONTRIBUTING.md](CONTRIBUTING.md).

## Support the project

💜 [GitHub Sponsors](https://github.com/sponsors/Sergi122) (card or PayPal, from $1 USD) · [more options](https://animalinux.web.app/donaciones)

Made in Bolivia 🇧🇴.

## Troubleshooting

| Problem | Fix |
|---|---|
| `animalinux: command not found` | Add `export PATH="$HOME/.local/bin:$PATH"` to your `.bashrc` |
| The pet doesn't show or has a frame (Hyprland/Sway) | `gtk4-layer-shell` is missing. The app relaunches itself with it; check the package is installed |
| Background removal ate parts of the character | Choose **Remove it automatically** (it downloads what it needs the first time) |
| `Gdk-WARNING Cannot get portal` | Normal on Hyprland without xdg-desktop-portal, harmless |
| The app doesn't start (exit code 144) | Another instance is running: run `animalinux --quit` first |
| No MP4 export / no audio in the editor | Install `ffmpeg` / `mpv` |
| On GNOME/Cinnamon/MATE/Xfce the pet isn't always on top | Install `python-xlib` (`python3-xlib` with apt/dnf) |
| On GNOME (Wayland session) no pet appears | Log out and back in once after installing (GNOME loads the AnimaLinux extension at login). With GNOME mode off, check XWayland is running (`echo $DISPLAY`) |

## License

[MIT](LICENSE). The Hyprland wallpaper in the demo GIF is Hyprland's default
wallpaper (BSD-3-Clause).
