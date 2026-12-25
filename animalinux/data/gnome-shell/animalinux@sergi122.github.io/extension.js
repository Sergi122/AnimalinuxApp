// AnimaLinux pets for GNOME Shell.
//
// Instead of a fullscreen transparent window fighting Mutter (the X11 backend), the pets are
// drawn INSIDE the shell as "top chrome" actors:
//   * always on top of normal windows, hidden automatically over fullscreen apps;
//   * only the pet itself takes input, the rest of the screen stays click-through;
//   * they stand exactly on the work-area floor (no guessing panel sizes);
//   * movement is a compositor transition (actor.ease), so JS only runs at the pose fps;
//   * GNOME disables the extension on the lock screen, positions are saved and restored.
//
// The AnimaLinux app decides WHICH pets are on the desktop and writes them to
// ~/.config/animalinux/gnome-shell.json:
//   {"pets": [{"id": "<id>", "scale": 2.3, "fps": 8, "rev": 0}, ...], "hidden": false}
// The file is watched, so turning a pet on/off in the app shows up here at once. Frames come
// from the app's library (~/.local/share/animalinux/animations/<id>/<pose>/frame_*.png).
// Without the file (or with the app closed: it writes an empty list) no pets are drawn.

import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import Clutter from 'gi://Clutter';
import St from 'gi://St';
import Cogl from 'gi://Cogl';
import GdkPixbuf from 'gi://GdkPixbuf';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const CONFIG = `${GLib.get_user_config_dir()}/animalinux`;
const LIB_JSON = `${CONFIG}/library.json`;
const CFG_JSON = `${CONFIG}/gnome-shell.json`;
const ANIM_DIR = `${GLib.get_user_data_dir()}/animalinux/animations`;
const STATE_JSON = `${GLib.get_user_cache_dir()}/animalinux/gnome-shell-state.json`;

function readJson(path, fallback) {
    try {
        const [ok, bytes] = GLib.file_get_contents(path);
        if (ok)
            return JSON.parse(new TextDecoder().decode(bytes));
    } catch (e) {
        // missing or broken file: use the fallback
    }
    return fallback;
}

function writeJson(path, data) {
    try {
        GLib.mkdir_with_parents(GLib.path_get_dirname(path), 0o755);
        GLib.file_set_contents(path, JSON.stringify(data));
    } catch (e) {
        console.warn(`AnimaLinux: could not save ${path}: ${e}`);
    }
}

function libraryEntries() {
    const d = readJson(LIB_JSON, []);
    // {"config": {...}, "animations": {"<id>": {...}}}  (older files: a plain list)
    let items = Array.isArray(d) ? d : (d.animations ?? {});
    if (!Array.isArray(items))
        items = Object.entries(items).map(([id, a]) => ({id, ...a}));
    return items.filter(a => a && typeof a === 'object' && a.id);
}

function listFrames(dir) {
    const out = [];
    try {
        const en = Gio.File.new_for_path(dir).enumerate_children('standard::name', 0, null);
        let info;
        while ((info = en.next_file(null))) {
            const n = info.get_name();
            if (n.startsWith('frame_') && n.endsWith('.png'))
                out.push(`${dir}/${n}`);
        }
    } catch (e) {
        // no such pose
    }
    return out.sort();
}

function imageFromFile(path) {
    const pb = GdkPixbuf.Pixbuf.new_from_file(path);
    const w = pb.get_width(), h = pb.get_height();
    const content = St.ImageContent.new_with_preferred_size(w, h);
    const fmt = pb.get_has_alpha() ? Cogl.PixelFormat.RGBA_8888 : Cogl.PixelFormat.RGB_888;
    const ctx = global.stage.context.get_backend().get_cogl_context();
    content.set_data(ctx, pb.get_pixels(), fmt, w, h, pb.get_rowstride());
    return {content, w, h};
}

class Pet {
    constructor(entry, index, saved) {
        this.id = entry.id;
        this.dir = `${ANIM_DIR}/${entry.id}`;
        this.scale = Number(entry.scale ?? 1) || 1;
        this.fps = Math.max(1, Math.min(30, Number(entry.fps ?? 8) || 8));
        this._poses = new Map();       // lazy: name -> [{content,w,h}]
        this._pose = 'default';
        this._frame = 0;
        this.loopFrom = entry.loopFrom ?? {};    // pose -> frame where its loop starts
        this.walkPx = Number(entry.walkPx) || 0; // px the drawing moves in a full walk cycle
        this._walked = 0;
        this._walkX = 0;
        this._facingLeft = false;
        this._busy = false;            // dragging / falling / greeting
        this._timers = new Set();
        this._thinkId = 0;
        this._hiddenByApp = false;
        this._mood = null;
        this._dead = false;

        const first = this._frames('default')[0] ?? this._frames('idle')[0];
        if (!first)
            throw new Error(`pet ${this.id} has no frames`);
        this.w = Math.round(first.w * this.scale);
        this.h = Math.round(first.h * this.scale);

        this.actor = new Clutter.Actor({reactive: true, width: this.w, height: this.h});
        this.actor.set_content_scaling_filters(Clutter.ScalingFilter.NEAREST,
            Clutter.ScalingFilter.NEAREST);
        this.actor.set_pivot_point(0.5, 0.5);
        this.actor.set_content(first.content);
        // Only reactive actors take input (GNOME 45+ has no X input region on Wayland), so
        // clicks outside the pet keep reaching the windows below.
        Main.layoutManager.addTopChrome(this.actor, {trackFullscreen: true});

        const wa = this._workArea();
        const x = saved?.x ?? wa.x + 80 + index * (this.w + 40);
        this.actor.set_position(Math.min(x, wa.x + wa.width - this.w), this._floorY());

        this.actor.connect('button-press-event', (_a, ev) => this._onPress(ev));
        this.actor.connect('motion-event', (_a, ev) => this._onMotion(ev));
        this.actor.connect('button-release-event', () => this._onRelease());
        this.actor.connect('enter-event', () => this._greet());

        this._frameTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT,
            Math.round(1000 / this.fps), () => this._tick());
        this._think(1);
    }

    // ---------- poses ----------
    _frames(name) {
        if (!this._poses.has(name)) {
            const dir = name === 'default' ? this.dir : `${this.dir}/${name}`;
            let frames = [];
            try {
                frames = listFrames(dir).map(imageFromFile);
            } catch (e) {
                console.warn(`AnimaLinux: pose ${name} of ${this.id}: ${e}`);
            }
            this._poses.set(name, frames);
        }
        return this._poses.get(name);
    }

    _setPose(name) {
        if (!this._frames(name).length)
            name = this._frames('idle').length ? 'idle' : 'default';
        if (name !== this._pose) {
            this._pose = name;
            this._frame = 0;
            this._walkX = this.actor.x;
            this._show();
        }
    }

    _show() {
        const frames = this._frames(this._pose);
        if (frames.length)
            this.actor.set_content(frames[this._frame % frames.length].content);
    }

    // "Do not disturb" from the app. Not actor.visible: trackFullscreen owns that one.
    setHidden(hidden) {
        if (hidden === this._hiddenByApp)
            return;
        this._hiddenByApp = hidden;
        this.actor.opacity = hidden ? 0 : 255;
        this.actor.reactive = !hidden;
        if (hidden) {
            this._endGrab();             // hidden while being dragged: no release will come
            this.actor.remove_all_transitions();
        } else {
            this.refloor();              // it may have been hidden in mid-air
        }
    }

    // What the app notices: music playing (dance), late at night (sleep)...
    setMood(mood) {
        if (mood === this._mood)
            return;
        this._mood = mood;
        if (!this._busy && this._pose !== 'walk')
            this._think(0.2 + Math.random());
    }

    _tick() {
        // hidden (fullscreen game/video or "do not disturb"): don't touch textures, ~no CPU
        if (!this.actor.visible || this._hiddenByApp)
            return GLib.SOURCE_CONTINUE;
        const n = this._frames(this._pose).length;
        if (this._pose === 'walk' && n > 1) {
            // the frames are a whole cycle (two steps) and follow the distance: feet don't slide
            const step = this.walkPx ? this.walkPx * this.scale / 2 : this.w * 0.45;
            this._walked += Math.abs(this.actor.x - this._walkX) / Math.max(4, step);
            this._walkX = this.actor.x;
            this._frame = Math.floor(this._walked * n / 2) % n;
        } else if (++this._frame >= n) {
            const from = Number(this.loopFrom[this._pose]) || 0;   // the intro plays only once
            this._frame = from < n ? from : 0;
        }
        this._show();
        return GLib.SOURCE_CONTINUE;
    }

    _face(left) {
        this._facingLeft = left;
        this.actor.scale_x = left ? -1 : 1;
    }

    // ---------- geometry ----------
    _workArea() {
        const lm = Main.layoutManager;
        if (lm.primaryIndex >= 0 && lm.primaryIndex < lm.monitors.length)
            return lm.getWorkAreaForMonitor(lm.primaryIndex);
        return {x: 0, y: 0, width: global.stage.width, height: global.stage.height};
    }

    _floorY() {
        const wa = this._workArea();
        return wa.y + wa.height - this.h;
    }

    refloor() {
        if (this._busy)
            return;
        this.actor.remove_all_transitions();
        const wa = this._workArea();
        const x = Math.max(wa.x, Math.min(this.actor.x, wa.x + wa.width - this.w));
        this.actor.set_position(x, this._floorY());
    }

    // ---------- behaviour ----------
    _later(seconds, fn) {
        const id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, Math.round(seconds * 1000), () => {
            this._timers.delete(id);
            fn();
            return GLib.SOURCE_REMOVE;
        });
        this._timers.add(id);
        return id;
    }

    // One single chain of decisions: thinking again replaces the pending one. Whatever
    // cuts a walk short (a click, the panel changing size, "do not disturb") has to end
    // up here again; otherwise the pet would stand still until the next login.
    _think(delay) {
        if (this._dead)
            return;
        if (this._thinkId) {
            GLib.source_remove(this._thinkId);
            this._timers.delete(this._thinkId);
        }
        this._thinkId = this._later(delay, () => {
            this._thinkId = 0;
            if (this._busy || this._hiddenByApp || !this.actor.visible) {
                this._think(2);
                return;
            }
            const rest = {dance: 'dance', night: 'sleep'}[this._mood];
            if (rest && this._frames(rest).length && Math.random() < 0.8) {
                this._setPose(rest);
                this._think(4 + Math.random() * 6);
                return;
            }
            const wa = this._workArea();
            if (Math.random() < 0.55) {
                const target = wa.x + Math.random() * (wa.width - this.w);
                const dist = Math.abs(target - this.actor.x);
                const speed = 40 * Math.max(1, this.scale);    // px/s
                this._face(target < this.actor.x);
                this._setPose('walk');
                this.actor.ease({
                    x: target,
                    duration: Math.max(300, (dist / speed) * 1000),
                    mode: Clutter.AnimationMode.LINEAR,
                    // onStopped also runs when the walk is interrupted; onComplete doesn't
                    onStopped: () => {
                        if (this._dead)
                            return;
                        if (!this._busy)
                            this._setPose('idle');
                        this._think(2 + Math.random() * 4);
                    },
                });
            } else {
                const r = Math.random();
                this._setPose(r < 0.15 ? 'stretch' : r < 0.25 ? 'dance' : 'idle');
                this._think(3 + Math.random() * 5);
            }
        });
    }

    _greet() {
        if (this._busy || this._pose === 'walk')
            return;
        this._setPose('greet');
        this._later(1.5, () => {
            if (this._pose === 'greet')
                this._setPose('idle');
        });
    }

    // ---------- drag & fall ----------
    _onPress(ev) {
        if (this._grab)                  // another button while dragging: a second grab
            return Clutter.EVENT_STOP;   // would never be released and block the input
        const [sx, sy] = ev.get_coords();
        this.actor.remove_all_transitions();
        this._busy = true;
        this._dragOff = [sx - this.actor.x, sy - this.actor.y];
        this._grab = global.stage.grab(this.actor);
        this._setPose('grab');
        return Clutter.EVENT_STOP;
    }

    _onMotion(ev) {
        if (!this._grab)
            return Clutter.EVENT_PROPAGATE;
        const [sx, sy] = ev.get_coords();
        this.actor.set_position(sx - this._dragOff[0], sy - this._dragOff[1]);
        return Clutter.EVENT_STOP;
    }

    _endGrab() {
        this._grab?.dismiss();
        this._grab = null;
        this._busy = false;
    }

    _onRelease() {
        if (!this._grab)
            return Clutter.EVENT_PROPAGATE;
        this._endGrab();
        this._busy = true;               // until it lands
        const wa = this._workArea();
        const floor = this._floorY();
        const fall = Math.max(0, floor - this.actor.y);
        this._setPose('fall');
        this.actor.ease({
            x: Math.max(wa.x, Math.min(this.actor.x, wa.x + wa.width - this.w)),
            y: floor,
            duration: Math.max(120, Math.sqrt(fall) * 28),
            mode: Clutter.AnimationMode.EASE_IN_QUAD,
            onStopped: () => {
                if (this._dead)
                    return;
                this._busy = false;
                this._setPose('idle');
            },
        });
        return Clutter.EVENT_STOP;
    }

    destroy() {
        this._dead = true;
        GLib.source_remove(this._frameTimer);
        for (const id of this._timers)
            GLib.source_remove(id);
        this._timers.clear();
        this._grab?.dismiss();
        this.actor.remove_all_transitions();
        Main.layoutManager.removeChrome(this.actor);
        this.actor.destroy();
        this._poses.clear();
    }
}

function wantedPets() {
    const cfg = readJson(CFG_JSON, {});
    const pets = (Array.isArray(cfg.pets) ? cfg.pets : [])
        .map(p => (typeof p === 'string' ? {id: p} : p))
        .filter(p => p && typeof p.id === 'string' && /^[\w.-]+$/.test(p.id));
    return {pets, hidden: Boolean(cfg.hidden), mood: typeof cfg.mood === 'string' ? cfg.mood : null};
}

export default class AnimaLinuxExtension extends Extension {
    enable() {
        this._pets = new Map();        // id -> {pet, key}
        this._syncId = 0;
        // At login the extension is enabled before the monitors exist: wait for the shell.
        if (Main.layoutManager._startingUp) {
            this._startId = Main.layoutManager.connect('startup-complete', () => {
                Main.layoutManager.disconnect(this._startId);
                this._startId = 0;
                this._sync();
            });
        } else {
            this._sync();
        }
        GLib.mkdir_with_parents(CONFIG, 0o755);
        this._monitor = Gio.File.new_for_path(CFG_JSON).monitor_file(Gio.FileMonitorFlags.NONE, null);
        this._monitor.connect('changed', () => this._queueSync());
        this._waId = global.display.connect('workareas-changed', () => this._refloor());
        this._monId = Main.layoutManager.connect('monitors-changed', () => this._refloor());
    }

    _queueSync() {
        // the app writes the file atomically; several events arrive together
        if (this._syncId || this._startId)
            return;
        this._syncId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 150, () => {
            this._syncId = 0;
            this._sync();
            return GLib.SOURCE_REMOVE;
        });
    }

    _sync() {
        const {pets, hidden, mood} = wantedPets();
        const entries = libraryEntries();
        const saved = readJson(STATE_JSON, {});
        const keep = new Set();
        pets.forEach((p, i) => {
            const entry = {...(entries.find(e => e.id === p.id) ?? {id: p.id})};
            if (p.scale !== undefined)
                entry.scale = p.scale;
            if (p.fps !== undefined)
                entry.fps = p.fps;
            entry.loopFrom = p.loop_from ?? {};
            entry.walkPx = p.walk_px ?? 0;
            const key = `${entry.scale}|${entry.fps}|${p.rev ?? 0}`;
            keep.add(p.id);
            const cur = this._pets.get(p.id);
            if (cur && cur.key === key)
                return;
            let where = saved[p.id];
            if (cur) {                   // scale/fps/poses changed: recreate in place
                where = {x: Math.round(cur.pet.actor.x)};
                cur.pet.destroy();
                this._pets.delete(p.id);
            }
            try {
                this._pets.set(p.id, {pet: new Pet(entry, i, where), key});
            } catch (e) {
                console.warn(`AnimaLinux: ${e}`);
            }
        });
        for (const [id, cur] of this._pets) {
            if (!keep.has(id)) {
                saved[id] = {x: Math.round(cur.pet.actor.x)};
                cur.pet.destroy();
                this._pets.delete(id);
            }
        }
        for (const {pet} of this._pets.values()) {
            pet.setHidden(hidden);
            pet.setMood(mood);
        }
        writeJson(STATE_JSON, saved);
    }

    _refloor() {
        for (const {pet} of this._pets.values())
            pet.refloor();
    }

    disable() {
        if (this._startId) {
            Main.layoutManager.disconnect(this._startId);
            this._startId = 0;
        }
        if (this._syncId) {
            GLib.source_remove(this._syncId);
            this._syncId = 0;
        }
        this._monitor?.cancel();
        this._monitor = null;
        global.display.disconnect(this._waId);
        Main.layoutManager.disconnect(this._monId);
        const state = readJson(STATE_JSON, {});
        for (const [id, {pet}] of this._pets) {
            state[id] = {x: Math.round(pet.actor.x)};
            pet.destroy();
        }
        writeJson(STATE_JSON, state);
        this._pets.clear();
    }
}
