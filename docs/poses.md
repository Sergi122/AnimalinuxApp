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

If you already have the PNGs, drag the folder onto the app's window or pick it in **Create → I already have the drawings**
(all of this is also inside the app, step by step and with pictures: **Learn**):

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
- One subfolder per pose, named as in the table above. The name shown in the app works too
  (`Walk`, `Jump`…); if a name isn't known, the app tells you.

You can also import **Shimeji** packs (the folder with `shime1.png`, `shime2.png`…) and
`.alpack` packs from the [community catalog](https://animalinux-community.web.app).

## Keyboard pets (keyboard, mouse and gamepad)

A third kind of pet, next to *living* and *GIF*. It stays in place and presses
along with every key or click you make, with a small sign showing today's count
(`⌨ 1 234 · 🖱 56`).

| Pose | When | Tip |
|---|---|---|
| `default` | always (required) | idle loop; draw the keyboard/desk here too |
| `key` | each key you press | every key advances **one frame**; 2 frames (left paw / right paw) already look like typing |
| `key_left` / `key_right` | optional: key on the left / right half of the keyboard | 1–2 frames, the matching paw comes down |
| `click` | each mouse click | every click advances one frame; with no more clicks the pose plays to the end and returns to `default` |

What it counts follows its poses (`key*` → keyboard, `click` → mouse) or the
choice on its page (**What its sign counts**). Keyboard/mouse listening is
turned on only while a keyboard pet is on the desktop; other pets never react
to your keyboard. Keys are shown for an instant and forgotten: only the day's
total is saved.

Create one in **Create → Keyboard** (with the pixel or the animation editor), or
import a folder with `default/`, `key/` and/or `click/`: without `walk/` it is
detected by itself. Example: `python tools/pets/catmouse.py --pack cat.alpack`.

### With a keyboard: the key shows in its place

To make your pet press **the same key** you press on a drawn keyboard (and
move its hand when you move the mouse), draw on the **same canvas**:

| Pose | What to draw |
|---|---|
| `default` | the body **without hands** and the keyboard, with as many keys as you like |
| `paw` | only the typing paw, in its resting place (frame 1 up, frame 2 pressing); the rest transparent |
| `mouse` | the hand holding the mouse (frame 1 normal, frame 2 pressing, frame 3 the mouse alone) |
| `paw_left` | (optional) that same hand typing: it lets go of the mouse for the left half of the keyboard, so no arm crosses the whole keyboard |

Then, on its page: **Drawing → Where its keyboard is → Mark…** and click the 4
corners of the keyboard. The app works out where each key is (full 5-row
keyboard or letters only); type in that window to check it. In use, the key you
press lights up on the drawing and the paw goes to it. Optional in the pack
(`rig.arm / mouse_arm / arm_left`): a shoulder, and the app stretches the arm to
the paw. If your drawing isn't pixel art, add `"smooth": true` to that arm (clean
edges), `"line_width"` (outline thickness, 0–12) and `"shade"` (shadow colour,
`[r, g, b]`). Full example: `python tools/pets/keycat.py --pack cat.alpack`.

### One drawing per key, mouse, tablet or gamepad

- **One drawing per key** (`keys/`): on the same canvas, the pet with its paw
  pressing that key (and the key already painted). The names are BongoCat's:
  `KeyQ`, `Num1`, `Space`, `Enter`, `UpArrow`… While it shows, the resting
  paw (`paw`) is hidden. Keys with no drawing use the closest one. `keylit/`
  (optional) is just the lit key, so several light up at once when you type
  fast. Three ways to make them:
  - in the editor, saving the pose as **`keys/KeyQ`** (or `keys/q`,
    `keys/space`, `keys/7`; `keylit/KeyQ` for the lit key);
  - on its page, **Drawing → One drawing for each key → Choose folder…**, with
    `KeyQ.png`, `Space.png`… (plus an optional `keylit/` subfolder);
  - in the pet's folder, using `keys/` and `keylit/` subfolders next to the poses.
- **Two animations to choose from.** If the pet has both, pick **Keyboard and
  mouse** or **Drawing tablet** on its page (**What it has on its desk**); if it
  has one, that one.
  - *Keyboard and mouse*: `keyboard` (the keyboard, optional: drawn apart, it
    hides in the other animation), `paw` and `keys/`, `mouse` (normal / left
    click / right click) and `mousepad` (optional).
  - *Drawing tablet* (no keyboard): `tablet`, `pen` (the hand holding the pen
    at the center of the area: normal / pressing) and `paw_tablet` (the other
    hand on the buttons: resting / pressing, optional). Then, on its page,
    **Where its tablet is → Mark…**: mark the 4 corners of the drawing area, the
    pen tip and (optional) the left/right click buttons and the ones the other
    hand presses when you type. Whatever you move with the mouse is drawn on the
    tablet and fades away; each key lights one of those buttons.
- **Gamepad** (optional): plug one in and touch it, and the pet puts the keyboard
  away and picks up its own. Layers: `gamepad` (the gamepad, no hands), `stick`
  (frame 1 the left stick, frame 2 the right one), `pad_left` and `pad_right` (the
  hand on each side: frame 1 resting, frame 2 pressing). Without those layers the
  buttons press keys. Turn it off on its page.
- In the editor, the **▾** button next to «Pose» lists all these layers with
  their tips.
- Resize it on its page like any pet; everything scales together.

### BongoCat models

Import a [BongoCat](https://github.com/ayangweb/BongoCat) model folder (the one
with `resources/cover.png` and `resources/left-keys/`) by dragging it onto the window
or with **Create → Keyboard → A BongoCat model**, or the whole `models` folder (one pet per model). Its drawing and keys are
used; the body is Live2D and stays still.
