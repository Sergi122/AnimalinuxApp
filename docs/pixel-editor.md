[← Back to README](../README.md) · [Español](es/editor-pixel.md)

# Pixel editor — quick guide

Open it with **New living animation → Pixel art**, or with **Edit** on a pet you already have.
It follows the layout, tools and shortcuts of **Aseprite**.

## Layout

```
┌─[File Edit Sprite Layer Frame View Help]─────────────────────────────────────┐
├─[Context bar: size · brush · pixel-perfect · ink · opacity · …]──────────────┤
│ [Palette]    │            CANVAS (zooms toward the cursor)    │ [Tools]       │
│ [FG / BG]    │            + preview window                    │  marquee lasso│
│ [Color       │                                                │  wand move    │
│  picker]     │                                                │  pencil eraser│
├──────────────┴─ Timeline: layers × frames ────────────────────┴───────────────┤
└─[Status: X/Y · color · size · Pose · Save pose · Frame · zoom]────────────────┘
```

## Features

| Area | What it includes |
|---|---|
| **Tools** | Marquee, lasso, magic wand, move, pencil, eraser, eyedropper, hand, zoom, bucket (tolerance, contiguous, 8 neighbours), gradient (linear/radial, Bayer dithering), line, rectangle, ellipse, freehand contour |
| **Drawing** | Square or round brush from 1 to 64 px, pixel-perfect, inks (simple, alpha compositing, lock alpha, dithering), opacity, H/V/H+V symmetry, X/Y tiled mode |
| **Selection** | Free mask, Shift adds and Alt subtracts, copy/cut/paste, invert, nudge with arrows |
| **Layers** | Several layers with eye, lock and opacity; duplicate, move up/down, merge down |
| **Animation** | Frames per layer, previous/next onion skin, playback, FPS, preview |
| **Sprite** | Canvas size, resize, crop, flip and rotate, automatic outline |
| **View** | Wheel zooms toward the cursor, Space or middle button pans, pixel grid and custom grid |

When you save the pose, layers are flattened into one image per frame.

## Keyboard shortcuts

| Key | Action |
|---|---|
| `B` `E` `I` | Pencil · Eraser · Eyedropper |
| `G` / `Shift+G` | Bucket / Gradient |
| `L` `U` `Shift+U` `D` | Line · Rectangle · Ellipse · Contour |
| `M` `Q` `W` `V` | Marquee · Lasso · Wand · Move |
| `H` `Z` | Hand · Zoom |
| `X` | Swap foreground and background colors |
| `[ ]` | Brush size |
| `Wheel` · `1`–`6` · `Ctrl+0` | Zoom · zoom 100–3200% · fit |
| `Space`+drag | Pan the view |
| Right click · `Alt`+click · `Shift`+click | Background color · eyedropper · straight line |
| `Ctrl+Z` / `Ctrl+Y` | Undo / Redo |
| `Ctrl+A` `Ctrl+D` `Ctrl+C/X/V` | Select all · deselect · copy/cut/paste |
| `Del` · `Ctrl+arrows` | Delete selection · move 1 px |
| `Alt+N` · `Shift+N` | New frame · new layer |
| `←` `→` · `Enter` | Previous/next frame · play |
| `Ctrl+S` | Save pose |

## Saving

1. Type the pose name in the bottom field (e.g. `walk`; see [poses](poses.md)).
2. Press **Save pose** or `Ctrl+S`.
