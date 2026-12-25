[← Back to README](../README.md) · [Español](es/editor-pixel.md)

# Pixel editor — quick guide

Open it with **Create → Living → Draw it in pixels**, or from a pet's own page (**My pets** → the pet → **Drawing → In pixels**).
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
| **Color** | Replace a color, hue/saturation/brightness with live preview, invert, reduce colors; palette from the drawing, open and save palettes (GIMP, Lospec, JASC, Paint.NET) |
| **Exchange** | Import and export sprite sheets; copy and paste images with other apps |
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
| `Ctrl+T` | **Transform**: rotate, scale and move the selection (or everything) with handles; `Shift` keeps proportions or turns in 15° steps; `Enter` applies, `Esc` cancels |
| `Alt+↑` / `Alt+↓` | Make this frame **last longer / less** (the timeline shows ×2, ×3…) |
| `Alt+N` · `Shift+N` | New frame · new layer |
| `←` `→` · `Enter` | Previous/next frame · play |
| `Ctrl+S` | Save pose |

**Edit → Insert text…** writes with any font on your computer, with hard pixel edges. If the app closes unexpectedly, the editor offers to **recover** your drawing next time.

## Saving

1. Type the pose name in the bottom field (e.g. `walk`; see [poses](poses.md)).
2. Press **Save pose** or `Ctrl+S`.
