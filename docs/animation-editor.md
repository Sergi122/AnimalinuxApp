[← Back to README](../README.md) · [Español](es/editor-animacion.md)

# Animation editor — quick guide

Open it with **Create → Living → Draw it freehand**, or from a pet's own page (**My pets** → the pet → **Drawing → Freehand**).
It is inspired by **Toon Boom Harmony**: a toolbox, a Drawing/Camera tabbed view,
panels on the right and a timeline with an exposure sheet.

## Layout

```
┌─[File Edit View Play Insert Scene Drawing Animation Help]─────────────────────────────┐
│ [toolbar: file · edit · onion skin · light table · zoom]                               │
├ tools ──┬──────── Drawing | Camera ───────────┬─ Tool properties | Layer ────────────┤
│ ➤ ✎ ✏  │                                       │  (size, hardness, smoothing,         │
│ ◌ ⌫ …  │      view with onion skin,            │   tablet pressure…)                  │
│         │      light table and guides           ├─ Color | Camera ─────────────────────┤
├─────────┴───────────────────────────────────────┴──────────────────────────────────────┤
│ ▶ Loop Sound · Frame · Start · End · FPS                                                │
│ Layers × frames (exposure sheet) with playhead and playback range                       │
└─[X/Y · messages · Name · Pose · Save pose]─────────────────────────────────────────────┘
```

## Features

| Area | What it includes |
|---|---|
| **Tools** | Select, contour editor, brush (12 kinds), pencil, eraser, smudge, paint (bucket with gap closing), gradient, eyedropper, line, rectangle, ellipse, polyline, lasso, hand, zoom and camera |
| **Layers** | Drawing (pixel) layers and vector layers (editable strokes); visibility, lock, opacity, 12 blend modes, transparency lock, per-layer onion skin |
| **Exposure** | Each layer has drawings and an exposure (which drawing shows on each frame): extend, new drawing, duplicate, clear, insert/delete frames |
| **Onion skin and light table** | Previous frames in red and next in blue (1–6), and a light table that dims the other layers |
| **Camera** | Position, scale and rotation keys with interpolation; applied when exporting and saving the pose |
| **Playback** | Loop, range start/end, FPS, audio (with `mpv`) |
| **Drawing aids** | Smoothing, tablet pressure, H/V symmetry, mirror view, grid, safe area |
| **Color** | Replace a color, hue/saturation/brightness with live preview, invert; palette from the drawing, open and save palettes (GIMP, Lospec, JASC, Paint.NET) |
| **Exchange** | Import and export sprite sheets; copy and paste images with other apps |
| **Files** | `.alproj` projects (opens older ones too), GIF, MP4 (with audio if `ffmpeg` is installed), PNG sequence, save pose, import an image or a sequence |

It does not include Harmony's node view or cut-out rigging.

## Keyboard shortcuts

| Key | Action |
|---|---|
| `V` `A` | Select · contour editor |
| `B` `N` `E` `U` | Brush · pencil · eraser · smudge |
| `P` `G` `I` | Paint · gradient · eyedropper (or `Alt`+click) |
| `L` `R` `O` `Y` `Q` | Line · rectangle · ellipse · polyline · lasso |
| `H` `Z` `C` | Hand · zoom · camera |
| `X` · `[` `]` | Swap colors · brush size |
| `Wheel` · `Space`+drag | Zoom · pan the view |
| `,` `.` · `Enter` | Previous/next frame · play |
| `F5` `F6` `F7` | Extend exposure · new drawing · duplicate drawing |
| `F8` · `F9` | Insert frame · add camera key |
| `Alt+O` · `Shift+L` | Onion skin · light table |
| `Ctrl+Z` / `Ctrl+Y` | Undo / redo |
| `Ctrl+S` · `Ctrl+Shift+S` | Save pose · save project |
| `Ctrl+T` | **Transform**: rotate, scale and move the selection or the drawing with handles (vector layers too); `Enter` applies, `Esc` cancels |

**Edit → Insert text…** writes with any font on your computer. If the app closes unexpectedly, the editor offers to **recover** your drawing next time.
