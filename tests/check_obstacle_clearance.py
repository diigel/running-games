#!/usr/bin/env python3
"""Every obstacle must be beatable by at least one move.

Parses the real .tscn/.gd files so the check fails if anyone edits geometry
without re-checking clearance. Run: python tests/check_obstacle_clearance.py
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def const(source: str, name: str) -> float:
    m = re.search(rf"^const {name}: float = ([-\d.]+)", source, re.M)
    assert m, f"{name} not found"
    return float(m.group(1))


player = (ROOT / "player.gd").read_text(encoding="utf-8")
chunk_gd = (ROOT / "track_chunk.gd").read_text(encoding="utf-8")
main_gd = (ROOT / "main.gd").read_text(encoding="utf-8")

JUMP_FORCE = const(player, "JUMP_FORCE")
GRAVITY = const(player, "GRAVITY")
SLIDE_HEIGHT = const(player, "SLIDE_HEIGHT")
NORMAL_HEIGHT = const(player, "NORMAL_HEIGHT")
FLOOR_TOP_LOCAL = const(chunk_gd, "FLOOR_TOP_LOCAL")

# main.gd places the chunk root below the floor; the obstacle lift must cancel it.
chunk_y = float(
    re.search(r"chunk\.position = Vector3\(0\.0, ([-\d.]+),", main_gd).group(1)
)
assert abs(chunk_y + FLOOR_TOP_LOCAL) < 1e-6, (
    f"chunk root y={chunk_y} not cancelled by FLOOR_TOP_LOCAL={FLOOR_TOP_LOCAL}; "
    "obstacles would float or sink"
)

JUMP_APEX = JUMP_FORCE**2 / (2 * GRAVITY)
MARGIN = 0.15


def collision_box(path: Path) -> tuple[float, float]:
    """Return (y_bottom, y_top) of the obstacle's CollisionShape3D, in world space."""
    text = path.read_text(encoding="utf-8")
    height = float(
        re.search(
            r'\[sub_resource type="BoxShape3D".*?\nsize = Vector3\([-\d.]+, ([-\d.]+),',
            text,
            re.S,
        ).group(1)
    )
    node = text[text.index('[node name="CollisionShape3D"') :]
    node = node[: node.index("[node", 1)] if "[node" in node[1:] else node
    center_y = float(
        re.search(r"position = Vector3\([-\d.]+, ([-\d.]+),", node).group(1)
    )
    # chunk root offset + per-obstacle lift cancel out, so local == world here
    return center_y - height / 2, center_y + height / 2


failures = []
for path in sorted(ROOT.glob("obstacle_*.tscn")):
    bottom, top = collision_box(path)
    jumpable = JUMP_APEX >= top + MARGIN
    slideable = bottom >= SLIDE_HEIGHT + MARGIN
    verdict = "jump" if jumpable else ("slide" if slideable else "IMPOSSIBLE")
    print(f"{path.name:24} y {bottom:5.2f}..{top:5.2f}  -> {verdict}")

    if not (jumpable or slideable):
        failures.append(
            f"{path.name}: no move clears it (apex {JUMP_APEX:.2f}, slide top {SLIDE_HEIGHT})"
        )
    if jumpable and slideable:
        failures.append(
            f"{path.name}: ambiguous - both jump and slide work, obstacle reads as noise"
        )
    # A slide obstacle must actually punish standing, else sliding is pointless.
    if slideable and bottom >= NORMAL_HEIGHT:
        failures.append(
            f"{path.name}: standing player already clears it; not an obstacle"
        )

ROAD_EDGE = const(chunk_gd, "ROAD_EDGE")
FENCE_LINE = const(chunk_gd, "FENCE_LINE")
BUILDING_LINE = const(chunk_gd, "BUILDING_LINE")
if not ROAD_EDGE < FENCE_LINE < BUILDING_LINE:
    failures.append(
        f"road edge {ROAD_EDGE}, fence line {FENCE_LINE} and building line "
        f"{BUILDING_LINE} are out of order"
    )
assert re.search(
    r"ROAD_EDGE \+ Bounds\.radius\(prop\) \+ ROAD_CLEARANCE", chunk_gd
), "planted props are no longer pushed out by their own measured radius"
print(f"road edge {ROAD_EDGE} < fence {FENCE_LINE} < buildings {BUILDING_LINE}")


def collision_width(path: Path) -> float:
    return float(
        re.search(
            r'\[sub_resource type="BoxShape3D".*?\nsize = Vector3\(([-\d.]+),',
            path.read_text(encoding="utf-8"),
            re.S,
        ).group(1)
    )


lanes = [
    float(v)
    for v in re.search(r"const LANE_POSITIONS: Array\[float\] = \[([^\]]+)\]", chunk_gd)
    .group(1)
    .split(",")
]
player_lanes = [
    float(v)
    for v in re.search(r"const LANE_POSITIONS: Array\[float\] = \[([^\]]+)\]", player)
    .group(1)
    .split(",")
]
if lanes != player_lanes:
    failures.append(f"chunk lanes {lanes} differ from player lanes {player_lanes}")
lane_gap = lanes[1] - lanes[0]
player_radius = float(
    re.search(
        r"radius = ([\d.]+)", (ROOT / "player.tscn").read_text(encoding="utf-8")
    ).group(1)
)
floor_width = collision_width(ROOT / "track_chunk.tscn")
if lanes[-1] + player_radius > floor_width / 2:
    failures.append(f"outer lane {lanes[-1]} hangs off the {floor_width} wide floor")
for path in sorted(ROOT.glob("obstacle_*.tscn")):
    reach = collision_width(path) / 2 + player_radius
    if "wide" in path.name:
        if not lane_gap / 2 < reach < lane_gap * 1.5:
            failures.append(
                f"{path.name}: reach {reach:.2f} must block two lanes and free the third"
            )
    elif reach >= lane_gap:
        failures.append(f"{path.name}: reach {reach:.2f} spills into the next lane")
print(f"lanes {lanes}, gap {lane_gap}, player radius {player_radius}")

# Laundry is decorative, but a hem dangling below the collider would promise
# clearance the physics doesn't give.
jemuran = (ROOT / "jemuran.gd").read_text(encoding="utf-8")
HEM_FLOOR = const(jemuran, "HEM_FLOOR")
slide_bottom, slide_top = collision_box(ROOT / "obstacle_slide.tscn")
if HEM_FLOOR < slide_bottom:
    failures.append(
        f"laundry hem {HEM_FLOOR} hangs below collider bottom {slide_bottom}"
    )
if const(jemuran, "ROPE_Y") > slide_top:
    failures.append("washing line sits above the collider; garments float free")
print(f"laundry hem {HEM_FLOOR} inside collider {slide_bottom}..{slide_top}")

listed = set(re.findall(r'"(res://obstacle_\w+\.tscn)"', chunk_gd))
on_disk = {f"res://{p.name}" for p in ROOT.glob("obstacle_*.tscn")}
if listed != on_disk:
    failures.append(f"spawn table {sorted(listed)} != files on disk {sorted(on_disk)}")

print(
    f"\njump apex {JUMP_APEX:.2f} | slide top {SLIDE_HEIGHT} | stand top {NORMAL_HEIGHT}"
)
if failures:
    print("\nFAIL:")
    for f in failures:
        print("  -", f)
    sys.exit(1)
print("OK: every obstacle has exactly one correct response")
