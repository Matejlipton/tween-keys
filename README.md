# Tween Keys

One-shot **tweener hotkeys** for Blender's Pose Mode. Press a key to drop the
selected bones into a breakdown between the surrounding keyframes, or nudge the
current pose a few percent toward the previous or next key, without dragging
sliders or opening menus.

Inspired by owenferny's video
[**My Weird Feature Animation Workflow - Tweener Hotkeys**](https://youtu.be/NSE0g_iu94o?list=PLBHkKEhpnQ9D6cKbAxlJLiuK5HFkNO6on),
which shows tweening and blending as single keystrokes. This add-on gives you the same
idea in Blender.

- **Version:** 1.0.0
- **Blender:** 4.0 or newer (also installs as an extension on 4.2+)
- **License:** GPL-3.0-or-later

---

## What it does

Tween Keys looks at the keyframe just **before** the current frame (**pose A**) and the
keyframe just **after** it (**pose B**), across the whole action, and sets the
selected bones' location, rotation and scale from them.

| Operator | What it does |
|---|---|
| **Breakdown −100% (Fully A)** | Copies pose A (previous key) onto the current frame |
| **Breakdown 1/3 (A→B)** | Pose one third of the way from A to B |
| **Breakdown 50% (A→B)** | Pose exactly halfway between A and B |
| **Breakdown 2/3 (A→B)** | Pose two thirds of the way from A to B |
| **Breakdown +100% (Fully B)** | Copies pose B (next key) onto the current frame |
| **Blend to Neighbor −%** | Moves the *current* pose X% toward pose A |
| **Blend to Neighbor +%** | Moves the *current* pose X% toward pose B |

### Breakdown vs. Blend

- **Breakdown** ignores the current pose. It always gives the same result for the same
  A and B: a fixed point on the line from A to B. Use it to block in breakdowns
  quickly.
- **Blend to Neighbor** starts from the pose you have *now* and moves it a small step
  (15% by default) toward a neighbor. Press it several times to keep easing toward that
  key. Use it to favor one side, soften a pose, or add ease-in/ease-out by hand.

You can change the blend step in **Edit → Preferences → Add-ons → Tween Keys →
Blend to Neighbor %** (1–99%).

### Details

- Quaternion rotations are blended with slerp, so they take the shortest smooth path.
  Euler rotations are blended per axis and keep the bone's rotation order.
- Only channels that already have animation are changed. A bone with no scale keys
  keeps its scale.
- **Auto Keying:** with Auto Keying (the record button in the Timeline) **on**, a key
  is set on the current frame, but only on channels that are already animated. No
  extra keys appear on unanimated axes. With Auto Keying **off**, only the pose
  changes, and you key it yourself (`I`).
- Each press is a single undo step (`Ctrl+Z`).

---

## Installation

1. Download `tween_keys.zip` from the
   [Releases](https://github.com/Matejlipton/blenderanimbotesque/releases) page.
   Don't unzip it.
2. In Blender:
   - **Blender 4.2 and newer:** *Edit → Preferences → Get Extensions → ▾ (top-right
     menu) → Install from Disk…* and pick the zip.
   - **Blender 4.0 / 4.1:** *Edit → Preferences → Add-ons → Install…*, pick the
     zip, then tick the checkbox next to **Animation: Tween Keys**.

The add-on has no panel or menu. It works **entirely through hotkeys**, which you assign
next.

---

## Setting up the hotkeys

Hotkeys start out **unassigned**, so the add-on never overrides your existing keys.

1. Open **Edit → Preferences → Keymap**.
2. In the search field, type **`tweenkeys`**. Use the default *Name* search mode.
3. Expand **Pose** (*3D View → Pose*). You'll see the seven Tween Keys entries, each
   showing *None*.
4. For each entry, click the key field (it says *Press a key*) and press the shortcut
   you want, including modifiers such as `Alt` or `Shift`.
5. Make sure the checkbox at the left of each entry is ticked (enabled).
6. If your preferences don't auto-save, click **Save Preferences** (bottom-left ☰
   menu).

### Suggested layout

A row of keys laid out like a slider from pose A on the left to pose B on the right:

| Key | Operator |
|---|---|
| `Alt + 1` | Breakdown −100% (Fully A) |
| `Alt + 2` | Blend to Neighbor −% |
| `Alt + 3` | Breakdown 1/3 |
| `Alt + 4` | Breakdown 50% |
| `Alt + 5` | Breakdown 2/3 |
| `Alt + 6` | Blend to Neighbor +% |
| `Alt + 7` | Breakdown +100% (Fully B) |

Use whatever fits your hands. If Blender, your OS or another add-on already uses a
key, pick another. The Keymap editor marks conflicts. Mouse buttons and graphics-tablet
express keys work too.

---

## How to use it

1. Select the armature and enter **Pose Mode**. The armature needs an action with
   keyframes.
2. Select the bones you want to affect.
3. Move to a frame **between** two keys (for Breakdown 1/3, 50% and 2/3 you need a key
   on both sides).
4. Press a Tween Keys hotkey.
5. With Auto Keying on, the result is keyed right away. Otherwise press `I` to key it.

A message in the status bar tells you if there's no previous or next key to work from.

---

## Building from source

```
python build.py
```

This writes `release/tween_keys.zip`, which installs both as an extension (4.2+) and
as a legacy add-on (4.0–4.1).

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
