[← Back to README](../README.md) · [Español](es/poses.md)

# Living pets — poses and folders

A **living** pet walks, jumps and reacts. It needs poses for that: the app
picks which one to show depending on what the pet is doing.

## The 15 poses

| Name | Suggested frames | When it is used |
|---|---|---|
| `default` | 1–2 | Standing still, no action (**the only required one**) |
| `idle` | 4–6 | Resting, breathing; also while you type |
| `walk` | 6–8 | Walking across the screen |
| `greet` | 6 | Waves: cursor on top, another pet nearby, after kicking the ball |
| `kiss` | 6 | Sometimes blows you a kiss instead of waving |
| `jump` | 6 | Jumps and bounces |
| `angry` | 6 | Many clicks on it in a row |
| `grab` | 2–4 | While you drag it with the mouse |
| `fall` | 2–4 | Falling after you let go |
| `sleep` | 4–8 | Sleeping (after being still for a while, or at night) |
| `dance` | 6–8 | When music plays, and when you type fast and steadily |
| `tired` | 4–6 | When the CPU is maxed out |
| `worried` | 4–6 | When the battery is low |
| `surprised` | 4–6 | When a notification arrives |
| `stretch` | 6 | When it wakes up, or when you come back after a while away |

If a pose is missing, the app uses a similar one or `default`: you can start
with `default` and `walk` and add the rest over time.

## Making poses in the editor

1. Open an editor ([pixel](pixel-editor.md) or [animation](animation-editor.md)).
2. Draw the frames of the action.
3. Type the pose name in the bottom field (`walk`, `idle`…).
4. Press **💾 Save pose** or `Ctrl+S`.
5. The editor suggests the next missing pose.

## Importing a folder

If you already have the PNGs, use **Import → Living pet folder…**:

```
my_pet/
├── default/
│   └── frame_0000.png
├── idle/
│   └── frame_0000.png … frame_0003.png
├── walk/
│   └── frame_0000.png … frame_0007.png
└── greet/
    └── frame_0000.png … frame_0005.png
```

- PNG with a transparent background (RGBA). WebP, GIF and APNG work too.
- Every frame of a pose has the same size.
- One subfolder per pose, named as in the table above.

You can also import **Shimeji** packs (the folder with `shime1.png`, `shime2.png`…) and
`.alpack` packs from the [community catalog](https://animalinux-community.web.app).
