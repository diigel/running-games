import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(ROOT, "models", "kampung")

TAU = math.pi * 2.0
UP = Vector((0.0, 0.0, 1.0))
QUAD = ((-1, -1), (1, -1), (1, 1), (-1, 1))
SHARP_ANGLE = math.radians(40.0)
SRGB_GAMMA = 2.2

ROOF_ROW_LENGTH = 0.36
ROOF_LOW_EDGE = 0.10
ROOF_HIGH_EDGE = 0.035
ROOF_CAP_LIFT = Vector((0.0, 0.0, 0.08))

WEAVE_TEXTURE_SIZE = 128
WEAVE_CELLS = 8
WEAVE_LIGHT = (0.76, 0.66, 0.42)
WEAVE_SHADE = (0.60, 0.50, 0.30)

PALETTE = {
    "roof_tile": ((0.60, 0.24, 0.14), 0.85),
    "roof_tile_old": ((0.45, 0.21, 0.14), 0.90),
    "roof_ridge": ((0.38, 0.15, 0.10), 0.85),
    "wall_lime": ((0.86, 0.82, 0.71), 0.90),
    "wall_ivory": ((0.83, 0.72, 0.46), 0.90),
    "dado": ((0.56, 0.54, 0.48), 0.95),
    "stone": ((0.47, 0.45, 0.42), 0.95),
    "floor_tile": ((0.47, 0.23, 0.17), 0.70),
    "wood": ((0.37, 0.23, 0.13), 0.80),
    "wood_dark": ((0.23, 0.14, 0.08), 0.80),
    "bamboo": ((0.74, 0.64, 0.36), 0.75),
    "weave": ((0.70, 0.60, 0.38), 0.90),
    "teal": ((0.10, 0.46, 0.42), 0.70),
    "teal_dark": ((0.07, 0.33, 0.31), 0.70),
    "pane": ((0.09, 0.10, 0.11), 0.40),
    "leaf": ((0.24, 0.50, 0.16), 0.80),
    "leaf_light": ((0.44, 0.63, 0.20), 0.80),
    "stem": ((0.56, 0.62, 0.30), 0.80),
    "trunk": ((0.50, 0.44, 0.36), 0.90),
    "goods_red": ((0.80, 0.16, 0.12), 0.60),
    "goods_yellow": ((0.93, 0.75, 0.20), 0.60),
    "goods_white": ((0.93, 0.93, 0.90), 0.60),
    "gas_green": ((0.45, 0.72, 0.18), 0.50),
    "metal": ((0.74, 0.75, 0.77), 0.40),
}
DARKER = {"teal": "teal_dark", "wood": "wood_dark"}


def make_weave_image():
    size = WEAVE_TEXTURE_SIZE
    cell = size // WEAVE_CELLS
    image = bpy.data.images.new("KampungWeave", size, size, alpha=False)
    pixels = [0.0] * (size * size * 4)
    for y in range(size):
        for x in range(size):
            column, row = x // cell, y // cell
            horizontal = (column + row) % 2 == 0
            across = ((y if horizontal else x) % cell) / cell
            tone = WEAVE_LIGHT if horizontal else WEAVE_SHADE
            edge = 0.72 + 0.28 * math.sin(across * math.pi)
            index = (y * size + x) * 4
            for channel in range(3):
                pixels[index + channel] = (tone[channel] * edge) ** SRGB_GAMMA
            pixels[index + 3] = 1.0
    image.pixels.foreach_set(pixels)
    image.pack()
    return image


def make_material(name):
    color, roughness = PALETTE[name]
    linear = tuple(channel**SRGB_GAMMA for channel in color)
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*linear, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    if name == "weave":
        texture = material.node_tree.nodes.new("ShaderNodeTexImage")
        texture.image = make_weave_image()
        material.node_tree.links.new(
            texture.outputs["Color"], shader.inputs["Base Color"]
        )
    material.diffuse_color = (*linear, 1.0)
    return material


def frame_for(axis):
    side = axis.cross(UP)
    if side.length < 1e-4:
        side = Vector((1.0, 0.0, 0.0))
    side.normalize()
    return side, side.cross(axis).normalized()


def ring_around(centre, radius, segments, side, up):
    return [
        centre
        + side * (math.cos(TAU * i / segments) * radius)
        + up * (math.sin(TAU * i / segments) * radius)
        for i in range(segments)
    ]


def square_ring(x, y, z, half):
    return [Vector((x + sx * half, y + sy * half, z)) for sx, sy in QUAD]


class Builder:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.face_slots = []
        self.material_names = []

    def _slot(self, material):
        if material not in self.material_names:
            self.material_names.append(material)
        return self.material_names.index(material)

    def tube(self, rings, material):
        slot = self._slot(material)
        count = len(rings[0])
        base = len(self.verts)
        for ring in rings:
            self.verts.extend(tuple(point) for point in ring)
        for row in range(len(rings) - 1):
            low = base + row * count
            high = low + count
            for i in range(count):
                j = (i + 1) % count
                self.faces.append((low + i, low + j, high + j, high + i))
                self.face_slots.append(slot)
        last = base + (len(rings) - 1) * count
        for start in (base, last):
            self.faces.append(tuple(range(start, start + count)))
            self.face_slots.append(slot)

    def extrude(self, points, offset, material):
        bottom = [Vector(point) for point in points]
        shift = Vector(offset)
        self.tube([bottom, [point + shift for point in bottom]], material)

    def box(self, centre, size, material, yaw=0.0):
        cx, cy, cz = centre
        hx, hy = size[0] / 2.0, size[1] / 2.0
        cos_yaw, sin_yaw = math.cos(yaw), math.sin(yaw)
        ring = [
            Vector(
                (
                    cx + sx * hx * cos_yaw - sy * hy * sin_yaw,
                    cy + sx * hx * sin_yaw + sy * hy * cos_yaw,
                    cz - size[2] / 2.0,
                )
            )
            for sx, sy in QUAD
        ]
        self.extrude(ring, UP * size[2], material)

    def beam(self, start, end, width, height, material):
        a, b = Vector(start), Vector(end)
        side, up = frame_for((b - a).normalized())
        ring = [
            a + side * (sx * width / 2.0) + up * (sz * height / 2.0) for sx, sz in QUAD
        ]
        self.extrude(ring, b - a, material)

    def pole(self, start, end, radius, material, segments=8, end_radius=None):
        a, b = Vector(start), Vector(end)
        side, up = frame_for((b - a).normalized())
        tip = radius if end_radius is None else end_radius
        self.tube(
            [
                ring_around(a, radius, segments, side, up),
                ring_around(b, tip, segments, side, up),
            ],
            material,
        )

    def lathe(self, base, profile, material, segments=10):
        origin = Vector(base)
        rings = [
            ring_around(
                origin + UP * height,
                radius,
                segments,
                Vector((1.0, 0.0, 0.0)),
                Vector((0.0, 1.0, 0.0)),
            )
            for height, radius in profile
        ]
        self.tube(rings, material)

    def ball(self, centre, radius, material, segments=8, rings=5):
        profile = [
            (
                radius - radius * math.cos(math.pi * i / (rings + 1)),
                max(0.004, radius * math.sin(math.pi * i / (rings + 1))),
            )
            for i in range(rings + 2)
        ]
        self.lathe(Vector(centre) - UP * radius, profile, material, segments)

    def curved_tube(self, path, radii, material, segments=10):
        rings = []
        for i, point in enumerate(path):
            before = path[max(i - 1, 0)]
            after = path[min(i + 1, len(path) - 1)]
            side, up = frame_for((after - before).normalized())
            rings.append(ring_around(point, radii[i], segments, side, up))
        self.tube(rings, material)

    def ribbon(self, path, widths, thickness, material):
        rings = []
        for i, point in enumerate(path):
            before = path[max(i - 1, 0)]
            after = path[min(i + 1, len(path) - 1)]
            side, up = frame_for((after - before).normalized())
            half = widths[i] / 2.0
            rings.append(
                [
                    point + side * (sx * half) + up * (sz * thickness / 2.0)
                    for sx, sz in QUAD
                ]
            )
        self.tube(rings, material)

    def roof_slope(self, eave_a, eave_b, ridge_b, ridge_a, material):
        ea, eb, rb, ra = Vector(eave_a), Vector(eave_b), Vector(ridge_b), Vector(ridge_a)
        normal = (eb - ea).cross(ra - ea).normalized()
        if normal.z < 0.0:
            normal = -normal
        length = ((ra + rb) / 2.0 - (ea + eb) / 2.0).length
        rows = max(1, round(length / ROOF_ROW_LENGTH))
        low_lift, high_lift = normal * ROOF_LOW_EDGE, normal * ROOF_HIGH_EDGE
        for row in range(rows):
            start, stop = row / rows, (row + 1) / rows
            low_a, low_b = ea.lerp(ra, start), eb.lerp(rb, start)
            high_a, high_b = ea.lerp(ra, stop), eb.lerp(rb, stop)
            if (high_b - high_a).length < 0.02:
                apex = (high_a + high_b) / 2.0
                self.tube(
                    [
                        [low_a, low_b, apex],
                        [low_a + low_lift, low_b + low_lift, apex + high_lift],
                    ],
                    material,
                )
                continue
            self.tube(
                [
                    [low_a, low_b, high_b, high_a],
                    [
                        low_a + low_lift,
                        low_b + low_lift,
                        high_b + high_lift,
                        high_a + high_lift,
                    ],
                ],
                material,
            )

    def roof_ring(self, centre, outer, z_outer, inner, z_inner, material):
        cx, cy = centre
        low = [
            Vector((cx + sx * outer[0] / 2.0, cy + sy * outer[1] / 2.0, z_outer))
            for sx, sy in QUAD
        ]
        high = [
            Vector((cx + sx * inner[0] / 2.0, cy + sy * inner[1] / 2.0, z_inner))
            for sx, sy in QUAD
        ]
        for corner in range(4):
            following = (corner + 1) % 4
            self.roof_slope(
                low[corner], low[following], high[following], high[corner], material
            )
            self.beam(
                low[corner] + ROOF_CAP_LIFT,
                high[corner] + ROOF_CAP_LIFT,
                0.17,
                0.12,
                "roof_ridge",
            )
        if inner[0] > 0.05 and inner[1] < 0.05:
            self.beam(
                high[0] + ROOF_CAP_LIFT - Vector((0.1, 0.0, 0.0)),
                high[1] + ROOF_CAP_LIFT + Vector((0.1, 0.0, 0.0)),
                0.22,
                0.16,
                "roof_ridge",
            )

    def gable_roof(
        self,
        centre,
        length,
        span,
        z_wall_top,
        rise,
        eave_overhang,
        gable_overhang,
        material,
        ridge_along_x=True,
    ):
        ridge = Vector((1.0, 0.0, 0.0)) if ridge_along_x else Vector((0.0, 1.0, 0.0))
        across = Vector((0.0, 1.0, 0.0)) if ridge_along_x else Vector((1.0, 0.0, 0.0))
        middle = Vector((centre[0], centre[1], 0.0))
        half_length = length / 2.0 + gable_overhang
        half_span = span / 2.0
        pitch = rise / half_span
        z_eave = z_wall_top - eave_overhang * pitch
        z_ridge = z_wall_top + rise
        for sign in (-1.0, 1.0):
            reach = across * (sign * (half_span + eave_overhang))
            eave_a = middle - ridge * half_length + reach + UP * z_eave
            eave_b = middle + ridge * half_length + reach + UP * z_eave
            ridge_a = middle - ridge * half_length + UP * z_ridge
            ridge_b = middle + ridge * half_length + UP * z_ridge
            self.roof_slope(eave_a, eave_b, ridge_b, ridge_a, material)
            for end, top in ((eave_a, ridge_a), (eave_b, ridge_b)):
                self.beam(
                    end - UP * 0.05, top - UP * 0.05, 0.05, 0.17, "wood_dark"
                )
        self.beam(
            middle - ridge * (half_length + 0.04) + UP * (z_ridge + 0.08),
            middle + ridge * (half_length + 0.04) + UP * (z_ridge + 0.08),
            0.24,
            0.16,
            "roof_ridge",
        )

    def gable_body(
        self, centre, length, span, z_floor, z_wall_top, rise, material, ridge_along_x=True
    ):
        ridge = Vector((1.0, 0.0, 0.0)) if ridge_along_x else Vector((0.0, 1.0, 0.0))
        across = Vector((0.0, 1.0, 0.0)) if ridge_along_x else Vector((1.0, 0.0, 0.0))
        start = Vector((centre[0], centre[1], 0.0)) - ridge * (length / 2.0)
        half = span / 2.0
        outline = [
            start - across * half + UP * z_floor,
            start + across * half + UP * z_floor,
            start + across * half + UP * z_wall_top,
            start + UP * (z_wall_top + rise),
            start - across * half + UP * z_wall_top,
        ]
        self.extrude(outline, ridge * length, material)


class Face:
    def __init__(self, builder, origin, along, outward):
        self.builder = builder
        self.origin = Vector(origin)
        self.along = Vector(along)
        self.outward = Vector(outward)

    def point(self, u, v):
        return self.origin + self.along * u + UP * v

    def box(self, u, v, size_u, size_v, depth, material):
        ring = [
            self.point(u + su * size_u / 2.0, v + sv * size_v / 2.0) for su, sv in QUAD
        ]
        self.builder.extrude(ring, self.outward * depth, material)

    def peak(self, u, v, width, height, depth, material):
        ring = [
            self.point(u - width / 2.0, v),
            self.point(u + width / 2.0, v),
            self.point(u, v + height),
        ]
        self.builder.extrude(ring, self.outward * depth, material)


def window(face, u, v, width, height, trim="teal", shutters=True, arched=False):
    rail = 0.08
    face.box(u, v, width, height, 0.03, "pane")
    for sign in (-1, 1):
        face.box(u, v + sign * (height - rail) / 2.0, width, rail, 0.07, trim)
        face.box(
            u + sign * (width - rail) / 2.0, v, rail, height - 2.0 * rail, 0.07, trim
        )
    face.box(u, v, 0.05, height - 2.0 * rail, 0.05, trim)
    face.box(u, v + height * 0.14, width - 2.0 * rail, 0.05, 0.05, trim)
    face.box(u, v - height / 2.0 - 0.05, width + 0.2, 0.07, 0.13, trim)
    if arched:
        face.peak(u, v + height / 2.0, width + 0.16, width * 0.5 + 0.1, 0.05, trim)
        face.peak(u, v + height / 2.0, width - 0.1, width * 0.5 - 0.08, 0.07, "pane")
    if not shutters:
        return
    leaf = width / 2.0
    slats = 5
    for sign in (-1, 1):
        centre = u + sign * (width / 2.0 + leaf / 2.0 + 0.03)
        face.box(centre, v, leaf, height, 0.04, DARKER[trim])
        for slat in range(slats):
            slat_v = v - height / 2.0 + (slat + 0.5) * height / slats
            face.box(centre, slat_v, leaf - 0.1, 0.05, 0.06, trim)


def door(face, u, v_bottom, width, height, trim="teal", leaves=1):
    frame = 0.1
    centre_v = v_bottom + height / 2.0
    face.box(u, centre_v, width, height, 0.04, trim)
    face.box(
        u, v_bottom + height + frame / 2.0, width + 2.0 * frame, frame, 0.08, "wood_dark"
    )
    for sign in (-1, 1):
        face.box(
            u + sign * (width + frame) / 2.0, centre_v, frame, height, 0.08, "wood_dark"
        )
    leaf_width = width / leaves
    for leaf in range(leaves):
        leaf_u = u - width / 2.0 + leaf_width * (leaf + 0.5)
        for share in (0.27, 0.73):
            face.box(
                leaf_u,
                v_bottom + height * share,
                leaf_width - 0.16,
                height * 0.36,
                0.06,
                DARKER[trim],
            )
    knob_u = u + 0.06 if leaves == 2 else u + width / 2.0 - 0.1
    face.box(knob_u, centre_v, 0.05, 0.05, 0.09, "wood_dark")
    transom_v = v_bottom + height + frame + 0.16
    face.box(u, transom_v, width, 0.24, 0.03, "pane")
    for bar in (-0.3, 0.0, 0.3):
        face.box(u + bar * width, transom_v, 0.05, 0.24, 0.05, trim)


def post(builder, x, y, z_base, z_top, size=0.14, material="wood"):
    footing = 0.2
    builder.tube(
        [square_ring(x, y, z_base, 0.17), square_ring(x, y, z_base + footing, 0.11)],
        "stone",
    )
    builder.box(
        (x, y, (z_base + footing + z_top) / 2.0),
        (size, size, z_top - z_base - footing),
        material,
    )


def bench(builder, x, y, z, length, along_x=True, material="bamboo"):
    seat = (length, 0.45, 0.05) if along_x else (0.45, length, 0.05)
    builder.box((x, y, z + 0.42), seat, material)
    reach_x = (length / 2.0 - 0.1) if along_x else 0.16
    reach_y = 0.16 if along_x else (length / 2.0 - 0.1)
    for sx, sy in QUAD:
        builder.box(
            (x + sx * reach_x, y + sy * reach_y, z + 0.2), (0.06, 0.06, 0.4), material
        )


def pot_plant(builder, x, y, z, spread=1.0):
    builder.lathe((x, y, z), [(0.0, 0.15), (0.28, 0.21), (0.3, 0.21)], "roof_tile_old", 8)
    top = Vector((x, y, z + 0.28))
    for blade in range(5):
        angle = TAU * blade / 5.0 + 0.4
        out = Vector((math.cos(angle), math.sin(angle), 0.0)) * spread
        path = [
            top,
            top + out * 0.16 + UP * 0.34,
            top + out * 0.36 + UP * 0.46,
            top + out * 0.56 + UP * 0.3,
        ]
        builder.ribbon(path, [0.05, 0.16, 0.14, 0.02], 0.012, "leaf")


def water_jar(builder, x, y, z):
    profile = [(0.0, 0.2), (0.16, 0.31), (0.4, 0.36), (0.6, 0.3), (0.72, 0.2), (0.76, 0.22)]
    builder.lathe((x, y, z), profile, "roof_tile_old", 10)
    builder.lathe((x, y, z + 0.76), [(0.0, 0.24), (0.04, 0.24)], "wood", 10)


def firewood(builder, x, y, z):
    for layer in range(3):
        for log in range(4 - layer):
            offset = (log - (3 - layer) / 2.0) * 0.13
            height = z + 0.07 + layer * 0.12
            builder.pole(
                (x + offset, y - 0.35, height), (x + offset, y + 0.35, height), 0.06, "wood", 6
            )


def lean_to(builder, x_half, y_low, z_low, y_high, z_high, material):
    builder.roof_slope(
        (-x_half, y_low, z_low),
        (x_half, y_low, z_low),
        (x_half, y_high, z_high),
        (-x_half, y_high, z_high),
        material,
    )


def build_house_gable(b):
    floor, wall_top = 0.3, 3.0
    b.box((0.0, 0.9, floor / 2.0), (6.4, 4.8, floor), "stone")
    b.box((0.0, -2.3, 0.14), (6.4, 1.8, 0.28), "floor_tile")
    b.box((0.0, -3.36, 0.07), (1.6, 0.36, 0.14), "stone")
    b.gable_body((0.0, 0.9), 6.2, 4.6, floor, wall_top, 1.5, "wall_lime")
    b.box((0.0, 0.9, floor + 0.45), (6.24, 4.64, 0.9), "dado")
    b.gable_roof((0.0, 0.9), 6.2, 4.6, wall_top, 1.5, 0.45, 0.4, "roof_tile")

    lean_to(b, 3.3, -3.4, 2.12, -1.5, 2.62, "roof_tile")
    b.beam((-3.15, -3.15, 2.02), (3.15, -3.15, 2.02), 0.12, 0.14, "wood")
    for x in (-2.9, -1.0, 1.0, 2.9):
        post(b, x, -3.15, 0.28, 1.96)

    front = Face(b, (0.0, -1.4, 0.0), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0))
    door(front, 0.0, floor, 0.9, 2.0)
    for u in (-1.95, 1.95):
        window(front, u, 1.8, 0.9, 1.1)
    right = Face(b, (3.1, 0.9, 0.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0))
    left = Face(b, (-3.1, 0.9, 0.0), (0.0, -1.0, 0.0), (-1.0, 0.0, 0.0))
    for side in (right, left):
        window(side, 0.0, 1.8, 0.9, 1.1)
        side.box(0.0, 3.5, 0.5, 0.36, 0.04, "teal_dark")
        for slat in (-0.1, 0.0, 0.1):
            side.box(0.0, 3.5 + slat, 0.4, 0.04, 0.06, "teal")

    bench(b, 2.0, -2.0, 0.28, 1.5)
    pot_plant(b, -2.5, -2.9, 0.28)
    pot_plant(b, -1.5, -1.75, 0.28, 0.8)
    water_jar(b, -3.75, -0.9, 0.0)


def build_house_wood(b):
    floor, wall_top = 0.2, 2.5
    b.box((0.0, 0.4, floor / 2.0), (4.7, 4.3, floor), "stone")
    b.gable_body((0.0, 0.4), 4.0, 4.4, floor, wall_top, 1.3, "weave", False)
    b.gable_roof((0.0, 0.4), 4.0, 4.4, wall_top, 1.3, 0.4, 0.55, "roof_tile_old", False)
    for sx in (-2.2, 2.2):
        for y in (-1.6, 0.4, 2.4):
            b.box((sx, y, (floor + wall_top) / 2.0), (0.14, 0.14, wall_top - floor), "wood")
        b.box((sx, 0.4, 1.35), (0.06, 4.0, 0.1), "wood")
    for y in (-1.6, 2.4):
        b.box((0.0, y, 1.35), (4.4, 0.06, 0.1), "wood")
        b.box((0.0, y, wall_top), (4.5, 0.1, 0.12), "wood")
        b.box((0.0, y, (floor + wall_top) / 2.0), (0.12, 0.1, wall_top - floor), "wood")

    lean_to(b, 1.35, -2.75, 1.98, -1.62, 2.34, "roof_tile_old")
    for x in (-1.2, 1.2):
        b.beam((x, -1.64, 1.5), (x, -2.6, 1.96), 0.07, 0.07, "wood")

    front = Face(b, (0.0, -1.6, 0.0), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0))
    door(front, -0.75, floor, 0.8, 1.85)
    front.box(1.1, 1.55, 0.8, 0.8, 0.03, "pane")
    for sign in (-1, 1):
        front.box(1.1, 1.55 + sign * 0.44, 0.96, 0.08, 0.08, "wood")
        front.box(1.1 + sign * 0.44, 1.55, 0.08, 0.8, 0.08, "wood")
    for bar in (-0.2, 0.0, 0.2):
        front.box(1.1 + bar, 1.55, 0.04, 0.8, 0.06, "bamboo")

    bench(b, 1.1, -2.15, 0.0, 1.3)
    water_jar(b, -1.7, -2.05, 0.0)
    firewood(b, 2.75, 0.2, 0.0)
    pot_plant(b, 2.0, -2.2, 0.0, 0.8)


def build_house_hipped(b):
    floor, wall_top, rise = 0.35, 3.15, 1.9
    b.box((0.0, 1.0, floor / 2.0), (7.6, 5.2, floor), "stone")
    b.box((0.0, -2.5, 0.165), (7.6, 2.0, 0.33), "floor_tile")
    b.box((0.0, -3.7, 0.085), (2.0, 0.4, 0.17), "stone")
    b.box((0.0, 1.0, (floor + wall_top) / 2.0), (7.4, 5.0, wall_top - floor), "wall_ivory")
    b.box((0.0, 1.0, floor + 0.475), (7.44, 5.04, 0.95), "dado")
    pitch = rise / 2.5
    b.roof_ring(
        (0.0, 1.0), (8.6, 6.2), wall_top - 0.6 * pitch, (2.4, 0.0), wall_top + rise, "roof_tile"
    )

    lean_to(b, 3.9, -3.7, 2.15, -1.6, 2.62, "roof_tile")
    b.beam((-3.7, -3.4, 2.05), (3.7, -3.4, 2.05), 0.13, 0.15, "wood")
    for x in (-3.5, -1.2, 1.2, 3.5):
        post(b, x, -3.4, 0.33, 1.98, 0.16)
    for sign in (-1, 1):
        b.box((sign * 2.35, -3.4, 0.63), (2.1, 0.14, 0.6), "wall_lime")
        b.box((sign * 2.35, -3.4, 0.96), (2.16, 0.2, 0.06), "teal")

    front = Face(b, (0.0, -1.5, 0.0), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0))
    door(front, 0.0, floor, 1.4, 2.1, "teal", 2)
    for u in (-2.45, 2.45):
        window(front, u, 1.95, 1.0, 1.4)
    right = Face(b, (3.7, 1.0, 0.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0))
    left = Face(b, (-3.7, 1.0, 0.0), (0.0, -1.0, 0.0), (-1.0, 0.0, 0.0))
    for side in (right, left):
        for u in (-1.2, 1.2):
            window(side, u, 1.95, 0.9, 1.4, "teal", False)

    pot_plant(b, -0.95, -3.0, 0.33)
    pot_plant(b, 0.95, -3.0, 0.33)
    pot_plant(b, 3.0, -2.1, 0.33, 0.8)
    bench(b, -2.4, -2.0, 0.33, 1.6, True, "wood")

    cage_x, cage_y = -3.3, -4.3
    b.pole((cage_x, cage_y, 0.0), (cage_x, cage_y, 4.3), 0.04, "bamboo", 6)
    b.beam((cage_x, cage_y, 4.25), (cage_x + 0.5, cage_y, 4.25), 0.04, 0.04, "bamboo")
    b.lathe(
        (cage_x + 0.45, cage_y, 3.72),
        [(0.0, 0.2), (0.04, 0.21), (0.32, 0.21), (0.44, 0.12), (0.5, 0.02)],
        "bamboo",
        8,
    )
    b.lathe((cage_x + 0.45, cage_y, 3.68), [(0.0, 0.23), (0.04, 0.23)], "wood_dark", 8)


def build_house_joglo(b):
    floor = 0.45
    b.box((0.0, 0.0, floor / 2.0), (8.4, 7.6, floor), "stone")
    b.box((0.0, 0.0, floor + 0.02), (8.2, 7.4, 0.04), "floor_tile")
    b.box((0.0, -4.05, 0.15), (2.4, 0.5, 0.3), "stone")
    b.box((0.0, -4.45, 0.075), (2.4, 0.4, 0.15), "stone")

    b.box((0.0, 1.5, floor + 1.25), (8.0, 4.2, 2.5), "wood")
    front = Face(b, (0.0, -0.6, 0.0), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0))
    for batten in range(11):
        front.box(-4.0 + batten * 0.8, floor + 1.25, 0.1, 2.5, 0.04, "wood_dark")
    front.box(0.0, floor + 2.38, 8.0, 0.24, 0.06, "wood_dark")
    front.box(0.0, floor + 0.14, 8.0, 0.28, 0.06, "wood_dark")
    door(front, 0.0, floor, 1.5, 2.0, "teal", 2)
    for u in (-2.6, 2.6):
        window(front, u, floor + 1.35, 0.9, 1.2)
    right = Face(b, (4.0, 1.5, 0.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0))
    left = Face(b, (-4.0, 1.5, 0.0), (0.0, -1.0, 0.0), (-1.0, 0.0, 0.0))
    for side in (right, left):
        window(side, 0.0, floor + 1.35, 0.9, 1.2, "teal", False)

    for x in (-3.8, -1.3, 1.3, 3.8):
        post(b, x, -3.4, floor, 2.9, 0.16)
    for x in (-3.8, 3.8):
        post(b, x, -2.0, floor, 2.98, 0.16)
    b.beam((-3.95, -3.4, 2.96), (3.95, -3.4, 2.96), 0.14, 0.16, "wood")
    for x in (-1.4, 1.4):
        post(b, x, -1.1, floor, 3.95, 0.24, "wood_dark")
    for tier in range(3):
        reach = 1.55 + tier * 0.12
        b.beam(
            (-reach, -1.1, 3.62 + tier * 0.13),
            (reach, -1.1, 3.62 + tier * 0.13),
            0.2 + tier * 0.06,
            0.12,
            "wood_dark",
        )

    b.roof_ring((0.0, 0.0), (9.2, 8.4), 2.7, (3.4, 2.8), 4.15, "roof_tile")
    b.box((0.0, 0.0, 4.14), (3.3, 2.7, 0.3), "wood_dark")
    b.roof_ring((0.0, 0.0), (3.9, 3.3), 4.1, (1.5, 0.0), 5.9, "roof_tile")
    for sign in (-1, 1):
        b.box((sign * 0.85, 0.0, 6.14), (0.12, 0.12, 0.34), "roof_ridge")

    b.pole((0.0, -2.2, 3.3), (0.0, -2.2, 2.75), 0.012, "wood_dark", 5)
    b.lathe((0.0, -2.2, 2.45), [(0.0, 0.05), (0.1, 0.13), (0.26, 0.13), (0.3, 0.04)], "bamboo", 8)
    pot_plant(b, -1.55, -3.95, 0.3)
    pot_plant(b, 1.55, -3.95, 0.3)
    bench(b, -2.6, -2.3, floor + 0.04, 1.6, True, "wood")


def build_shop(b):
    floor, top = 0.15, 2.55
    b.box((0.0, 0.0, floor / 2.0), (4.4, 3.2, floor), "stone")
    b.box((0.0, 1.45, 1.35), (4.2, 0.1, 2.4), "wood")
    for sign in (-1, 1):
        b.box((sign * 2.05, 0.0, 1.35), (0.1, 3.0, 2.4), "wood")
        b.box((sign * 1.85, -1.45, 1.8), (0.5, 0.1, 1.5), "wood")
    b.box((0.0, 0.0, 2.5), (4.2, 3.0, 0.1), "wood_dark")
    b.box((0.0, -1.45, 0.6), (4.2, 0.1, 0.9), "teal_dark")
    b.box((0.0, -1.45, 2.35), (3.2, 0.1, 0.4), "wood")
    b.box((0.0, -1.6, 1.07), (3.4, 0.45, 0.05), "wood_dark")
    b.box((0.0, 1.38, 1.6), (4.0, 0.02, 1.9), "wall_lime")

    goods = ("goods_red", "goods_yellow", "goods_white", "teal")
    for shelf, z in enumerate((1.3, 1.82)):
        b.box((0.0, 1.22, z), (3.7, 0.32, 0.04), "wood_dark")
        for item in range(10):
            x = -1.62 + item * 0.36
            colour = goods[(item + shelf) % len(goods)]
            if (item + shelf) % 3 == 0:
                b.lathe((x, 1.22, z + 0.02), [(0.0, 0.09), (0.22, 0.09), (0.26, 0.05)], colour, 8)
            else:
                b.box((x, 1.22, z + 0.15), (0.22, 0.2, 0.26), colour)
    for jar_x in (-1.1, -0.75, 1.15):
        b.lathe((jar_x, -1.6, 1.095), [(0.0, 0.11), (0.24, 0.11)], "goods_white", 8)
        b.lathe((jar_x, -1.6, 1.335), [(0.0, 0.12), (0.04, 0.12)], "goods_red", 8)
    for strip, strip_x in enumerate((-1.3, -0.65, 0.0, 0.65, 1.3)):
        for sachet in range(4):
            b.box(
                (strip_x, -1.53, 2.07 - sachet * 0.15),
                (0.13, 0.02, 0.13),
                goods[(strip + sachet) % 3],
            )

    b.gable_body((0.0, 0.0), 4.2, 3.0, top - 0.04, top, 0.9, "wood")
    b.gable_roof((0.0, 0.0), 4.2, 3.0, top, 0.9, 0.35, 0.35, "roof_tile_old")
    lean_to(b, 1.95, -2.85, 2.1, -1.5, 2.46, "roof_tile_old")
    for sign in (-1, 1):
        b.pole((sign * 1.8, -2.7, 0.0), (sign * 1.8, -2.7, 2.12), 0.04, "bamboo", 6)

    bench(b, -0.5, -2.3, 0.0, 2.0, True, "wood")
    for tank, tank_x in enumerate((2.45, 2.8)):
        tank_y = -1.75 - tank * 0.1
        b.lathe(
            (tank_x, tank_y, 0.0),
            [(0.0, 0.13), (0.05, 0.16), (0.26, 0.16), (0.33, 0.09)],
            "gas_green",
            10,
        )
        b.lathe((tank_x, tank_y, 0.33), [(0.0, 0.07), (0.07, 0.07)], "metal", 8)


def build_guard_post(b):
    deck, top = 0.6, 2.5
    for sx, sy in QUAD:
        post(b, sx * 1.2, sy * 1.0, 0.0, top, 0.12)
    b.box((0.0, 0.0, deck - 0.04), (2.6, 2.2, 0.08), "wood")
    for joist in (-0.9, 0.9):
        b.box((0.0, joist, deck - 0.14), (2.5, 0.08, 0.12), "wood_dark")
    for board_z in (deck + 0.2, deck + 0.5):
        b.box((0.0, 1.0, board_z), (2.4, 0.04, 0.2), "wood")
        for sign in (-1, 1):
            b.box((sign * 1.2, 0.0, board_z), (0.04, 2.0, 0.2), "wood")
    for sign in (-1, 1):
        b.box((sign * 0.85, -1.0, deck + 0.35), (0.7, 0.04, 0.5), "wood")
    b.box((0.0, -1.35, 0.3), (0.9, 0.34, 0.06), "wood")
    for sign in (-1, 1):
        b.box((sign * 0.38, -1.35, 0.15), (0.06, 0.3, 0.3), "wood_dark")

    for y in (-1.0, 1.0):
        b.box((0.0, y, top - 0.05), (2.6, 0.1, 0.12), "wood_dark")
    b.gable_body((0.0, 0.0), 2.5, 2.1, top, top + 0.02, 0.73, "wood")
    b.gable_roof((0.0, 0.0), 2.6, 2.2, top, 0.75, 0.45, 0.4, "roof_tile")

    b.pole((0.55, -1.02, top - 0.1), (0.55, -1.02, 2.0), 0.012, "wood_dark", 5)
    b.pole((0.55, -1.02, 2.0), (0.55, -1.02, 1.45), 0.09, "wood_dark", 8)
    b.box((0.55, -1.115, 1.72), (0.03, 0.02, 0.36), "pane")

    flag_x, flag_y = -1.95, -1.65
    b.pole((flag_x, flag_y, 0.0), (flag_x, flag_y, 3.9), 0.028, "bamboo", 6)
    b.box((flag_x + 0.4, flag_y, 3.72), (0.74, 0.02, 0.24), "goods_red")
    b.box((flag_x + 0.4, flag_y, 3.48), (0.74, 0.02, 0.24), "goods_white")


def build_prayer_hall(b):
    floor, wall_top = 0.5, 3.2
    b.box((0.0, 1.0, floor / 2.0), (5.3, 5.3, floor), "stone")
    b.box((0.0, -2.4, 0.24), (5.3, 1.8, 0.48), "floor_tile")
    b.box((0.0, -3.5, 0.16), (2.0, 0.4, 0.32), "stone")
    b.box((0.0, -3.86, 0.08), (2.0, 0.34, 0.16), "stone")
    b.box((0.0, 1.0, (floor + wall_top) / 2.0), (5.0, 5.0, wall_top - floor), "wall_lime")
    b.box((0.0, 1.0, floor + 0.45), (5.04, 5.04, 0.9), "dado")

    pitch = 1.3 / 1.8
    z_outer = wall_top - 0.6 * pitch
    b.roof_ring((0.0, 1.0), (6.2, 6.2), z_outer, (2.6, 2.6), z_outer + 1.3, "roof_tile")
    b.box((0.0, 1.0, 4.3), (2.5, 2.5, 0.62), "wood_dark")
    for sx, sy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        size = (1.5, 0.04, 0.3) if sx == 0 else (0.04, 1.5, 0.3)
        b.box((sx * 1.26, 1.0 + sy * 1.26, 4.34), size, "teal")
    b.roof_ring((0.0, 1.0), (3.3, 3.3), 4.5, (0.0, 0.0), 6.05, "roof_tile")
    b.lathe(
        (0.0, 1.0, 5.98),
        [(0.0, 0.17), (0.12, 0.23), (0.3, 0.1), (0.42, 0.15), (0.64, 0.02)],
        "roof_ridge",
        8,
    )

    lean_to(b, 2.9, -3.5, 2.2, -1.6, 2.7, "roof_tile")
    b.beam((-2.6, -3.2, 2.1), (2.6, -3.2, 2.1), 0.13, 0.15, "wood")
    for x in (-2.4, -0.9, 0.9, 2.4):
        post(b, x, -3.2, 0.48, 2.03, 0.16)

    front = Face(b, (0.0, -1.5, 0.0), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0))
    door(front, 0.0, floor, 1.2, 2.1, "teal", 2)
    for u in (-1.75, 1.75):
        window(front, u, 1.75, 0.7, 1.2, "teal", False, True)
    right = Face(b, (2.5, 1.0, 0.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0))
    left = Face(b, (-2.5, 1.0, 0.0), (0.0, -1.0, 0.0), (-1.0, 0.0, 0.0))
    for side in (right, left):
        for u in (-1.2, 1.2):
            window(side, u, 1.75, 0.7, 1.2, "teal", False, True)

    drum_x, drum_y, drum_z = -1.75, -2.5, 1.2
    b.pole((drum_x - 0.4, drum_y, drum_z), (drum_x + 0.4, drum_y, drum_z), 0.33, "wood", 12)
    for sign in (-1, 1):
        b.pole(
            (drum_x + sign * 0.4, drum_y, drum_z),
            (drum_x + sign * 0.43, drum_y, drum_z),
            0.3,
            "wall_lime",
            12,
        )
        for lean in (-1, 1):
            b.beam(
                (drum_x + sign * 0.3, drum_y + lean * 0.34, 0.48),
                (drum_x + sign * 0.3, drum_y + lean * 0.05, 0.9),
                0.06,
                0.06,
                "wood_dark",
            )

    horn_x, horn_y = 2.75, -1.15
    b.pole((horn_x, horn_y, 0.0), (horn_x, horn_y, 5.2), 0.045, "metal", 6)
    for sign in (-1, 1):
        b.pole(
            (horn_x, horn_y + sign * 0.05, 5.05),
            (horn_x, horn_y + sign * 0.5, 5.12),
            0.05,
            "metal",
            8,
            0.2,
        )


def build_fence_bamboo(b):
    for x in (-0.93, 0.93):
        b.pole((x, 0.0, 0.0), (x, 0.0, 1.02), 0.05, "bamboo", 6)
    for z in (0.34, 0.8):
        b.pole((-1.0, -0.04, z), (1.0, -0.04, z), 0.032, "bamboo", 6)
    heights = (0.94, 1.0, 0.9, 0.98, 0.92, 1.0, 0.95)
    for slat, height in enumerate(heights):
        x = -0.72 + slat * 0.24
        b.pole((x, -0.08, 0.04), (x, -0.08, height), 0.026, "bamboo", 5, 0.012)


def build_wall_low(b):
    b.box((0.0, 0.0, 0.33), (2.0, 0.2, 0.66), "wall_lime")
    b.box((0.0, 0.0, 0.69), (2.0, 0.28, 0.07), "dado")
    b.box((-0.86, 0.0, 0.45), (0.3, 0.3, 0.9), "wall_lime")
    b.tube([square_ring(-0.86, 0.0, 0.9, 0.19), square_ring(-0.86, 0.0, 1.02, 0.07)], "dado")


def banana_stalk(b, rng, x, y, scale):
    height = 1.75 * scale
    base = Vector((x, y, 0.0))
    b.pole(base, base + UP * height, 0.15 * scale, "stem", 8, 0.085 * scale)
    crown = base + UP * (height - 0.05)
    leaves = 7
    for leaf in range(leaves):
        angle = TAU * leaf / leaves + rng.uniform(-0.3, 0.3)
        out = Vector((math.cos(angle), math.sin(angle), 0.0))
        length = rng.uniform(1.5, 2.0) * scale
        lift = rng.uniform(0.7, 1.3) * scale
        droop = rng.uniform(1.1, 1.7) * scale
        path = [
            crown + out * (length * t) + UP * (lift * t - droop * t * t)
            for t in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
        ]
        widths = [w * scale for w in (0.09, 0.4, 0.5, 0.46, 0.32, 0.04)]
        b.ribbon(path, widths, 0.018, "leaf" if leaf % 2 else "leaf_light")
    spear = [crown, crown + UP * (0.7 * scale), crown + UP * (1.25 * scale)]
    b.ribbon(spear, [0.08 * scale, 0.22 * scale, 0.03 * scale], 0.018, "leaf_light")


def build_banana_plant(b):
    rng = random.Random(7)
    banana_stalk(b, rng, 0.0, 0.0, 1.0)
    banana_stalk(b, rng, 0.75, 0.35, 0.72)
    banana_stalk(b, rng, -0.45, 0.7, 0.55)


def build_coconut_palm(b):
    rng = random.Random(11)
    height, lean = 7.4, 1.0
    steps = 9
    path = [
        Vector((lean * (i / steps) ** 2, 0.0, height * i / steps)) for i in range(steps + 1)
    ]
    radii = [0.3] + [0.22 - 0.08 * i / steps for i in range(1, steps + 1)]
    b.curved_tube(path, radii, "trunk", 10)
    crown = path[-1]
    fronds = 12
    for frond in range(fronds):
        angle = TAU * frond / fronds + rng.uniform(-0.2, 0.2)
        out = Vector((math.cos(angle), math.sin(angle), 0.0))
        length = rng.uniform(2.6, 3.3)
        lift = rng.uniform(0.6, 2.0)
        droop = rng.uniform(1.6, 3.0)
        frond_path = [
            crown + out * (length * t) + UP * (lift * t - droop * t * t)
            for t in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
        ]
        b.ribbon(
            frond_path,
            [0.12, 0.5, 0.62, 0.52, 0.32, 0.03],
            0.02,
            "leaf" if frond % 3 else "leaf_light",
        )
    for nut in range(4):
        angle = TAU * nut / 4.0 + 0.5
        b.ball(
            crown + Vector((math.cos(angle) * 0.24, math.sin(angle) * 0.24, -0.22)),
            0.15,
            "stem",
        )


MODELS = {
    "house_gable": build_house_gable,
    "house_wood": build_house_wood,
    "house_hipped": build_house_hipped,
    "house_joglo": build_house_joglo,
    "shop": build_shop,
    "guard_post": build_guard_post,
    "prayer_hall": build_prayer_hall,
    "fence_bamboo": build_fence_bamboo,
    "wall_low": build_wall_low,
    "banana_plant": build_banana_plant,
    "coconut_palm": build_coconut_palm,
}


def project_uvs(mesh):
    layer = mesh.uv_layers.new(name="UVMap")
    for polygon in mesh.polygons:
        normal = polygon.normal
        dominant = max(range(3), key=lambda axis: abs(normal[axis]))
        u_axis, v_axis = [axis for axis in range(3) if axis != dominant]
        for loop_index in polygon.loop_indices:
            position = mesh.vertices[mesh.loops[loop_index].vertex_index].co
            layer.data[loop_index].uv = (position[u_axis], position[v_axis])


def export_model(name, build):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    builder = Builder()
    build(builder)

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(builder.verts, [], builder.faces)
    for material in builder.material_names:
        mesh.materials.append(make_material(material))
    for polygon, slot in zip(mesh.polygons, builder.face_slots):
        polygon.material_index = slot

    shell = bmesh.new()
    shell.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(shell, faces=shell.faces[:])
    shell.to_mesh(mesh)
    shell.free()

    project_uvs(mesh)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    mesh.set_sharp_from_angle(angle=SHARP_ANGLE)

    model = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(model)
    path = os.path.join(OUT_DIR, name + ".glb")
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        export_apply=True,
        export_animations=False,
        export_yup=True,
    )
    print(f"OK {name}: verts={len(mesh.vertices)} faces={len(mesh.polygons)} -> {path}")


def main():
    requested = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    os.makedirs(OUT_DIR, exist_ok=True)
    for name in requested or MODELS:
        export_model(name, MODELS[name])


if __name__ == "__main__":
    main()
