# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

**RunningGames** — Godot 4.7 3D game project, early prototype stage.

## Running & Building

This project has no custom build scripts — everything is managed by Godot.

```bash
# Open project in Godot editor
godot --path .

# Run the project headlessly (from CLI)
godot --path . --play

# Export (configure export presets in Godot editor first)
godot --path . --export-release "Windows Desktop" ./build/RunningGames.exe
```

## Project Configuration

- **Engine:** Godot 4.7, Forward Plus rendering
- **Display:** portrait-first, base 720x1280, stretch `canvas_items` + `expand`; landscape and other aspect ratios are supported and must keep working
- **Physics:** Jolt Physics 3D
- **Rendering driver (Windows):** DirectX 12 (D3D12)
- **C# assembly:** RunningGames (C# support is configured, but GDScript is the active language)

## Architecture

A three-lane endless runner. `main.tscn` is the registered main scene.

- `player.gd` / `player.tscn` — `CharacterBody3D` with a `CollisionShape3D` and a
  `Model` instance of `res://models/player.glb`. Lanes, jump, slide, and clip
  playback live here.
- `models/player.glb` — the animated character (peci, baju koko, sarung,
  sandal jepit). **Generated, not hand-modelled.** Clips: `Idle`, `Run`,
  `Jump`, `Slide`, `Hit`. The sarong hangs from four panel bones
  (`SarongFront_L/R`, `SarongBack_L/R`) that every pose solves from where
  each leg is, so a new pose cannot push a leg through the cloth.
- `blender/build_player.py` — the source of truth for that glb. Edit the
  constants there and re-export; never edit the glb directly.

- `main.gd` — speed, score, chunk spawning and the chase camera. The camera sits
  close behind the runner, follows lane changes only partly, and picks its FOV
  from the viewport aspect so portrait and landscape both frame the runner.
- `track_chunk.gd` / `track_chunk.tscn` — one 20 m piece of road. Each side is
  split into two 10 m lots, and a lot holds exactly one building or a garden.
  Buildings and plants are placed from their measured bounds (`bounds.gd`), so
  nothing can overlap a neighbour or reach the road.
- `models/kampung/*.glb` — Javanese kampung buildings and props (gable house,
  limasan, joglo, woven-bamboo house, warung, pos ronda, langgar, fences, banana
  plant, coconut palm). **Generated** by `blender/build_kampung.py`; edit the
  script and re-export, never the glb.
- Input: arrow keys and space, plus swipe (left/right lane, up jump, down
  slide). Mouse drags count as swipes on desktop.

### Rebuilding the kampung kit

```
blender --background --python-exit-code 1 --python blender/build_kampung.py
godot --path . --headless --import
```

Pass model names after `--` to rebuild only those, e.g. `-- shop guard_post`.

### Tests

```
python tests/check_obstacle_clearance.py
godot --path . --headless --script res://tests/test_player_anim.gd
godot --path . --headless --script res://tests/test_swipe.gd
godot --path . --headless --script res://tests/test_world_layout.gd
godot --path . --script res://tests/shot_kampung.gd -- <model> <out.png>
```

### Rebuilding the character

```
blender --background --python-exit-code 1 --python blender/build_player.py
godot --path . --headless --import
```

`models/player.glb.import` pins `loop_mode: 1` on `Idle` and `Run`; re-adding
the glb from scratch loses that and the run cycle will freeze mid-stride.

The rig is modelled facing -Y in Blender and yawed 180 deg before export, so the
glb faces -Z in Godot — away from the chase camera.

### Headless caveats

- Scene-tree scripts: nodes added in `_initialize()` do not get `_ready()` (and
  so no `@onready`) until the first idle frame; resolve children in `_process`.
- `--headless` uses the dummy renderer, which has no framebuffer, so
  `Viewport.get_texture().get_image()` returns null. `tests/shot_player.gd`
  therefore runs windowed.

When adding new nodes/scripts, follow Godot conventions:

- Scripts extending Node types go alongside their `.tscn` scene files
- Attach scripts via the Godot editor (not manually creating `.uid` files)
- Use `res://` paths for all in-project resource references
