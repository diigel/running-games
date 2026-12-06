# ruff: noqa: E402
# pyright: reportMissingImports=false

import math
import os

import bmesh
import bpy
from mathutils import Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_GLB = os.path.join(ROOT, "models", "player.glb")
OUT_BLEND = os.path.join(HERE, ".out", "player.blend")

TAU = math.pi * 2.0
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
FRAME_RATE = 30

Z_ANKLE, Z_KNEE, Z_HIP = 0.09, 0.42, 0.78
Z_CHEST, Z_SHOULDER, Z_NECK = 1.00, 1.05, 1.09
Z_HEAD, HEAD_RADIUS = 1.275, 0.165
Z_CAP_BRIM, Z_CAP_TOP = 1.325, 1.46
EYE_HEIGHT = -0.022
X_SHOULDER, X_ELBOW, X_WRIST, X_FINGER = 0.16, 0.37, 0.53, 0.66
X_LEG = 0.095
Z_SARONG_TOP, Z_SARONG_HEM = 0.78, 0.21
Z_SHIRT_HEM = 0.61

THIGH_LENGTH = Z_HIP - Z_KNEE
SHIN_LENGTH = Z_KNEE - Z_ANKLE
HIP_PIVOT = Vector((0.0, 0.0, Z_HIP))
SOLE_POINTS = (Vector((0.0, 0.07, -Z_ANKLE)), Vector((0.0, -0.19, -Z_ANKLE)))
SEAT_POINT = Vector((0.0, 0.135, -0.15))
BACK_POINT = Vector((0.0, 0.125, 0.02))
CAP_POINT = Vector((0.0, 0.172, 0.26))

TORSO_GIRTH = 1.05
SLEEVE_GIRTH = 0.36
HEM_BAND_V = 0.143
CUFF_BAND_V = 0.24

PANEL_LENGTH = Z_SARONG_TOP - Z_SARONG_HEM
PANEL_HINGE_DEPTH = 0.13
PANEL_HINGE_SPREAD = 0.08
PANEL_FLARE = 0.05
CLOTH_GAP = 0.022
GROUND_GAP = 0.02

RUN_THIGH_CENTRE = -0.06
RUN_THIGH_SWING = 0.38
RUN_KNEE_FOLD = 0.80
RUN_FLIGHT_LIFT = 0.05


def mat(name, color, rough=0.65, image=None):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    if image is not None:
        tex = material.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        material.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return material


def make_plaid(size=256, repeats=4):
    img = bpy.data.images.new("SarongPlaid", size, size, alpha=False)
    base, dark, blue, white = (
        (0.185, 0.420, 0.105),
        (0.120, 0.300, 0.070),
        (0.045, 0.130, 0.420),
        (0.780, 0.840, 0.800),
    )
    cell = size / repeats
    px = [0.0] * (size * size * 4)
    for y in range(size):
        cy = (y % cell) / cell
        for x in range(size):
            cx = (x % cell) / cell
            c = base
            if cx < 0.06 or cy < 0.06:
                c = dark
            if abs(cx - 0.46) < 0.038 or abs(cy - 0.46) < 0.038:
                c = blue
            if abs(cx - 0.72) < 0.016 or abs(cy - 0.72) < 0.016:
                c = white
            i = (y * size + x) * 4
            px[i], px[i + 1], px[i + 2], px[i + 3] = c[0], c[1], c[2], 1.0
    img.pixels.foreach_set(px)
    img.pack()
    return img


def kawung(along, across):
    cell = 0.042
    a = (along / cell) % 1.0 - 0.5
    b = (across / cell) % 1.0 - 0.5
    diagonals = ((a - b) * 0.7071, (a + b) * 0.7071)
    for u, v in (diagonals, diagonals[::-1]):
        petal = ((abs(u) - 0.24) / 0.20) ** 2 + (v / 0.10) ** 2
        if petal < 0.12:
            return False
        if petal < 1.0:
            return True
    return False


def batik_band(along, across, depth, ink, ground):
    if min(across, depth - across) < 0.005 or kawung(along, across):
        return ink
    return ground


def make_batik(width=1024, height=512):
    img = bpy.data.images.new("ShirtBatik", width, height, alpha=False)
    white, ground, ink = (0.95, 0.95, 0.96), (0.80, 0.87, 0.94), (0.09, 0.16, 0.40)
    px = [1.0] * (width * height * 4)
    for y in range(height):
        v = (y + 0.5) / height
        for x in range(width):
            u = (x + 0.5) / width * 2.0
            color = white
            if u >= 1.0:
                if v < CUFF_BAND_V:
                    cuff = v / CUFF_BAND_V * 0.07
                    color = batik_band((u - 1.0) * SLEEVE_GIRTH, cuff, 0.07, ink, ground)
            elif v < HEM_BAND_V:
                hem = v / HEM_BAND_V * 0.09
                color = batik_band(u * TORSO_GIRTH, hem, 0.09, ink, ground)
            elif abs(u - 0.75) < 0.022:
                strip = (u - 0.728) * TORSO_GIRTH
                color = batik_band(v * 0.5, strip, 0.044 * TORSO_GIRTH, ink, ground)
            elif 0.03 < u < 0.47 and 0.571 < v < 0.80:
                yoke = (v - 0.571) * 0.33
                color = batik_band(u * TORSO_GIRTH, yoke, 0.229 * 0.33, ink, ground)
            i = (y * width + x) * 4
            px[i], px[i + 1], px[i + 2] = color
    img.pixels.foreach_set(px)
    img.pack()
    return img


PARTS = []


def _finish(obj, material, weights, scale=(1, 1, 1), rot=(0, 0, 0), smooth=True):
    obj.scale = scale
    obj.rotation_euler = rot
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = smooth
    PARTS.append((obj, weights))
    return obj


def sphere(name, loc, r, material, weights, scale=(1, 1, 1), segs=20, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segs, ring_count=rings, radius=r, location=loc
    )
    obj = bpy.context.object
    obj.name = name
    return _finish(obj, material, weights, scale)


def cyl(name, loc, r, depth, material, weights, scale=(1, 1, 1), verts=20):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=verts, radius=r, depth=depth, location=loc
    )
    obj = bpy.context.object
    obj.name = name
    return _finish(obj, material, weights, scale)


def box(name, loc, size, material, weights, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.object
    obj.name = name
    return _finish(obj, material, weights, size, rot, smooth=False)


def limb(name, p0, p1, r1, r2, material, weights, segs=10):
    a, b = Vector(p0), Vector(p1)
    d = b - a
    bpy.ops.mesh.primitive_cone_add(
        vertices=segs, radius1=r1, radius2=r2, depth=d.length, location=(a + b) / 2.0
    )
    obj = bpy.context.object
    obj.name = name
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Z.rotation_difference(d.normalized())
    return _finish(obj, material, weights)


def trim(obj, keep):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.delete(
        bm, geom=[v for v in bm.verts if not keep(v.co)], context="VERTS"
    )
    bm.to_mesh(obj.data)
    bm.free()


def ring(cx, cy, z, rx, ry, count=24, power=2.0):
    exponent = 2.0 / power
    points = []
    for i in range(count):
        cs, sn = math.cos(TAU * i / count), math.sin(TAU * i / count)
        points.append(
            (
                cx + rx * math.copysign(abs(cs) ** exponent, cs),
                cy + ry * math.copysign(abs(sn) ** exponent, sn),
                z,
            )
        )
    return points


def ring_x(x, cz, ry, rz, count=14):
    return [
        (x, ry * math.cos(TAU * i / count), cz + rz * math.sin(TAU * i / count))
        for i in range(count)
    ]


def loft(name, rings, material, weights, uv_span=(1.0, 1.0), uv_origin=(0.0, 0.0)):
    n, nr = len(rings[0]), len(rings)
    verts = [v for points in rings for v in points]
    us, vs = uv_span
    uo, vo = uv_origin
    faces, uvs = [], []
    for r in range(nr - 1):
        a, b = r * n, (r + 1) * n
        v0, v1 = vo + r / (nr - 1) * vs, vo + (r + 1) / (nr - 1) * vs
        for i in range(n):
            j = (i + 1) % n
            faces.append((a + i, a + j, b + j, b + i))
            u0, u1 = uo + i / n * us, uo + (i + 1) / n * us
            uvs += [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    faces.append(tuple(range(n - 1, -1, -1)))
    top = (nr - 1) * n
    faces.append(tuple(range(top, top + n)))
    uvs += [(0.0, 0.0)] * (2 * n)

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    layer = mesh.uv_layers.new(name="UVMap")
    for loop_index, uv in enumerate(uvs):
        layer.data[loop_index].uv = uv
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    PARTS.append((obj, weights))
    return obj


def clamp01(v):
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(a, b, v):
    t = clamp01((v - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def panel_weights(co, share=1.0):
    drop = share * smoothstep(Z_SARONG_TOP - 0.02, Z_SARONG_TOP - 0.16, co[2])
    front = smoothstep(0.10, -0.10, co[1])
    left = smoothstep(-0.07, 0.07, co[0])
    return {
        "Hips": share - drop,
        "SarongFront_L": drop * front * left,
        "SarongFront_R": drop * front * (1.0 - left),
        "SarongBack_L": drop * (1.0 - front) * left,
        "SarongBack_R": drop * (1.0 - front) * (1.0 - left),
    }


def face_depth(x, height, lift=0.0):
    inside = HEAD_RADIUS**2 - x * x - (height / 1.03) ** 2
    return -0.96 * math.sqrt(inside) - lift


def shirt_weights(co):
    z = co[2]
    chest = smoothstep(0.88, 1.00, z)
    hips = 1.0 - smoothstep(0.72, 0.88, z)
    weights = panel_weights(co, hips)
    weights["Chest"] = chest
    weights["Spine"] = max(0.0, 1.0 - chest - hips)
    return weights


def arm_weights(side, tag):
    def weights(co):
        x = co[0] * side
        elbow = smoothstep(X_ELBOW - 0.05, X_ELBOW + 0.05, x)
        return {"UpperArm_" + tag: 1.0 - elbow, "LowerArm_" + tag: elbow}

    return weights


def leg_weights(tag):
    def weights(co):
        knee = smoothstep(Z_KNEE + 0.05, Z_KNEE - 0.05, co[2])
        return {"UpperLeg_" + tag: 1.0 - knee, "LowerLeg_" + tag: knee}

    return weights


def apply_weights(obj, spec):
    if isinstance(spec, str):
        group = obj.vertex_groups.new(name=spec)
        group.add(range(len(obj.data.vertices)), 1.0, "REPLACE")
        return
    groups = {}
    for v in obj.data.vertices:
        for bone, w in spec(v.co).items():
            if w <= 0.0:
                continue
            if bone not in groups:
                groups[bone] = obj.vertex_groups.new(name=bone)
            groups[bone].add([v.index], w, "REPLACE")


def build_head(skin, black, hair_color, eye_white, iris, mouth):
    sphere(
        "Head",
        (0, 0, Z_HEAD),
        HEAD_RADIUS,
        skin,
        "Head",
        scale=(1.0, 0.96, 1.03),
        segs=28,
        rings=18,
    )
    hair = sphere(
        "Hair",
        (0, 0, Z_HEAD),
        HEAD_RADIUS + 0.004,
        hair_color,
        "Head",
        scale=(1.0, 0.96, 1.03),
        segs=28,
        rings=18,
    )
    trim(
        hair,
        lambda co: co.z > Z_HEAD + 0.03
        or (co.y > 0.03 and co.z > Z_HEAD - 0.015)
        or (abs(co.x) > 0.125 and co.y > -0.06 and co.z > Z_HEAD - 0.05),
    )
    nose = (0, face_depth(0.0, -0.06, 0.004), Z_HEAD - 0.06)
    sphere("Nose", nose, 0.030, skin, "Head", (1.0, 0.8, 0.75))
    cyl("Neck", (0, 0, 1.095), 0.055, 0.07, skin, "Neck")

    for side, tag in ((1, "L"), (-1, "R")):
        eye_x = 0.066 * side
        iris_z = Z_HEAD + EYE_HEIGHT - 0.004
        sphere(
            "Ear_" + tag,
            (0.160 * side, 0.01, Z_HEAD - 0.03),
            0.042,
            skin,
            "Head",
            (0.4, 0.8, 1.1),
        )
        sphere(
            "EyeWhite_" + tag,
            (eye_x, face_depth(eye_x, EYE_HEIGHT) + 0.016, Z_HEAD + EYE_HEIGHT),
            0.050,
            eye_white,
            "Head",
            (0.92, 0.42, 0.80),
        )
        sphere(
            "EyeIris_" + tag,
            (eye_x - 0.002 * side, face_depth(eye_x, EYE_HEIGHT, 0.002), iris_z),
            0.030,
            iris,
            "Head",
            (1.0, 0.25, 1.05),
        )
        sphere(
            "Pupil_" + tag,
            (eye_x - 0.002 * side, face_depth(eye_x, EYE_HEIGHT, 0.0075), iris_z),
            0.015,
            black,
            "Head",
            (1.0, 0.25, 1.0),
        )
        sphere(
            "EyeGlint_" + tag,
            (eye_x + 0.009, face_depth(eye_x, EYE_HEIGHT, 0.010), iris_z + 0.012),
            0.006,
            eye_white,
            "Head",
            (1.0, 0.4, 1.0),
        )
        box(
            "EyeLid_" + tag,
            (eye_x, face_depth(eye_x, EYE_HEIGHT + 0.038, 0.004), iris_z + 0.042),
            (0.086, 0.014, 0.009),
            black,
            "Head",
            rot=(0, math.radians(-6 * side), 0),
        )
        box(
            "Brow_" + tag,
            (eye_x + 0.004 * side, face_depth(eye_x, EYE_HEIGHT + 0.062, 0.002), iris_z + 0.066),
            (0.086, 0.022, 0.022),
            black,
            "Head",
            rot=(0, math.radians(-10 * side), 0),
        )

    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.05,
        minor_radius=0.007,
        major_segments=32,
        minor_segments=8,
        location=(0, face_depth(0.02, -0.113, 0.003), Z_HEAD - 0.07),
    )
    smile = bpy.context.object
    smile.name = "Mouth"
    _finish(smile, mouth, "Head", rot=(math.pi / 2, 0, 0))
    trim(smile, lambda co: co.z < Z_HEAD - 0.106)

    loft(
        "Cap",
        [
            ring(0, 0, Z_CAP_BRIM, 0.171, 0.174, 32),
            ring(0, 0, 1.40, 0.173, 0.176, 32),
            ring(0, 0, Z_CAP_TOP - 0.015, 0.168, 0.171, 32),
            ring(0, 0, Z_CAP_TOP, 0.154, 0.157, 32),
        ],
        black,
        "Head",
    )


def build_torso(shirt, batik):
    stations = (
        (Z_SHIRT_HEM, 0.178, 0.160),
        (0.70, 0.172, 0.154),
        (0.80, 0.162, 0.142),
        (0.92, 0.156, 0.128),
        (1.00, 0.158, 0.124),
        (1.05, 0.150, 0.112),
        (1.09, 0.105, 0.085),
        (1.115, 0.070, 0.065),
    )
    loft(
        "Shirt",
        [ring(0, 0, z, rx, ry, 28, 3.2) for z, rx, ry in stations],
        batik,
        shirt_weights,
        uv_span=(0.5, 1.0),
    )
    cyl("Collar", (0, 0, 1.105), 0.078, 0.05, shirt, "Neck", (1.0, 0.92, 1.0))


def build_arm(side, tag, batik, skin):
    stations = (
        (0.10, 0.030),
        (0.115, 0.058),
        (0.15, 0.070),
        (0.25, 0.064),
        (0.32, 0.060),
        (0.345, 0.059),
        (X_ELBOW, 0.058),
        (0.395, 0.056),
        (0.42, 0.055),
        (0.50, 0.050),
        (0.505, 0.055),
        (X_WRIST, 0.055),
    )
    loft(
        "Sleeve_" + tag,
        [ring_x(x * side, Z_SHOULDER, r * 0.95, r) for x, r in reversed(stations)],
        batik,
        arm_weights(side, tag),
        uv_span=(0.5, 1.0),
        uv_origin=(0.5, 0.0),
    )
    sphere(
        "Palm_" + tag,
        ((X_WRIST + 0.055) * side, 0, Z_SHOULDER),
        1.0,
        skin,
        "Hand_" + tag,
        (0.068, 0.046, 0.026),
    )
    sphere(
        "Thumb_" + tag,
        ((X_WRIST + 0.035) * side, -0.046, Z_SHOULDER - 0.004),
        1.0,
        skin,
        "Hand_" + tag,
        (0.030, 0.018, 0.015),
    )


def build_sarong(cloth):
    segs, ring_count = 40, 11
    fold_centre = TAU * 0.75 + 0.26
    rings = []
    for ri in range(ring_count):
        t = ri / (ring_count - 1)
        z = lerp(Z_SARONG_HEM, Z_SARONG_TOP, t)
        tuck = 1.0 - 0.03 * (1.0 - smoothstep(0.0, 0.05, t))
        half_x = (0.172 - 0.014 * smoothstep(0.35, 1.0, t)) * tuck
        half_y = (0.160 - 0.025 * smoothstep(0.30, 1.0, t)) * tuck
        exposed = 1.0 - smoothstep(0.55, 0.68, t)
        points = []
        for x, y, _ in ring(0, 0, z, half_x, half_y, segs, 3.6):
            angle = math.atan2(y, x) % TAU
            ripple = 1.0 + 0.012 * exposed * math.cos(5.0 * angle)
            d = (angle - fold_centre + math.pi) % TAU - math.pi
            fold = 0.020 * exposed * math.exp(-((d / 0.52) ** 2))
            points.append((x * ripple, y * ripple - fold, z))
        rings.append(points)
    loft("Sarong", rings, cloth, panel_weights, uv_span=(2.0, 0.95))


def build_leg(side, tag, skin, strap, sole):
    x = X_LEG * side
    stations = (
        (0.80, 0.056),
        (0.70, 0.060),
        (0.55, 0.056),
        (0.47, 0.051),
        (Z_KNEE, 0.050),
        (0.37, 0.048),
        (0.30, 0.051),
        (0.18, 0.042),
        (0.10, 0.036),
        (0.07, 0.036),
    )
    loft(
        "Leg_" + tag,
        [ring(x, 0, z, r, r, 14) for z, r in stations],
        skin,
        leg_weights(tag),
    )
    foot = "Foot_" + tag
    sphere("FootMesh_" + tag, (x, -0.05, 0.062), 1.0, skin, foot, (0.045, 0.095, 0.034))
    cyl("SandalSole_" + tag, (x, -0.055, 0.016), 0.058, 0.028, strap, foot, (1, 2.15, 1))
    cyl("SandalBed_" + tag, (x, -0.055, 0.032), 0.052, 0.008, sole, foot, (1, 2.15, 1))
    post_top = (x, -0.135, 0.078)
    limb("ToePost_" + tag, (x, -0.135, 0.03), post_top, 0.010, 0.010, strap, foot)
    for anchor in (1, -1):
        limb(
            f"Strap_{tag}{anchor}",
            post_top,
            (x + 0.052 * anchor, -0.03, 0.04),
            0.011,
            0.011,
            strap,
            foot,
        )


def build_mesh():
    skin = mat("Skin", (0.80, 0.34, 0.11), 0.70)
    shirt = mat("ShirtWhite", (0.88, 0.89, 0.92), 0.70)
    batik = mat("ShirtBatik", (0.88, 0.89, 0.92), 0.70, image=make_batik())
    black = mat("Black", (0.012, 0.012, 0.016), 0.90)
    hair_color = mat("Hair", (0.035, 0.022, 0.016), 0.40)
    cloth = mat("Sarong", (0.20, 0.45, 0.13), 0.80, image=make_plaid())
    eye_white = mat("EyeWhite", (0.90, 0.90, 0.90), 0.35)
    iris = mat("EyeIris", (0.21, 0.095, 0.035), 0.30)
    mouth = mat("Mouth", (0.28, 0.07, 0.06), 0.55)
    strap = mat("SandalBlue", (0.025, 0.110, 0.480), 0.50)
    sole = mat("SandalSole", (0.52, 0.19, 0.045), 0.65)

    build_head(skin, black, hair_color, eye_white, iris, mouth)
    build_torso(shirt, batik)
    build_sarong(cloth)
    for side, tag in ((1, "L"), (-1, "R")):
        build_arm(side, tag, batik, skin)
        build_leg(side, tag, skin, strap, sole)

    for obj, spec in PARTS:
        apply_weights(obj, spec)
    bpy.ops.object.select_all(action="DESELECT")
    for obj, _ in PARTS:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0][0]
    bpy.ops.object.join()
    body = bpy.context.object
    body.name = "PlayerBody"
    body.data.set_sharp_from_angle(angle=math.radians(40))
    return body


BONES = [
    ("Hips", (0, 0, Z_HIP), (0, 0, 0.90), None),
    ("Spine", (0, 0, 0.90), (0, 0, Z_CHEST), "Hips"),
    ("Chest", (0, 0, Z_CHEST), (0, 0, Z_NECK), "Spine"),
    ("Neck", (0, 0, Z_NECK), (0, 0, 1.13), "Chest"),
    ("Head", (0, 0, 1.13), (0, 0, Z_CAP_TOP), "Neck"),
]
for _side, _tag in ((1, "L"), (-1, "R")):
    _hinge_x = PANEL_HINGE_SPREAD * _side
    BONES += [
        (
            "SarongFront_" + _tag,
            (_hinge_x, -PANEL_HINGE_DEPTH, Z_SARONG_TOP),
            (_hinge_x, -PANEL_HINGE_DEPTH, Z_SARONG_HEM),
            "Hips",
        ),
        (
            "SarongBack_" + _tag,
            (_hinge_x, PANEL_HINGE_DEPTH, Z_SARONG_TOP),
            (_hinge_x, PANEL_HINGE_DEPTH, Z_SARONG_HEM),
            "Hips",
        ),
        (
            "UpperArm_" + _tag,
            (X_SHOULDER * _side, 0, Z_SHOULDER),
            (X_ELBOW * _side, 0, Z_SHOULDER),
            "Chest",
        ),
        (
            "LowerArm_" + _tag,
            (X_ELBOW * _side, 0, Z_SHOULDER),
            (X_WRIST * _side, 0, Z_SHOULDER),
            "UpperArm_" + _tag,
        ),
        (
            "Hand_" + _tag,
            (X_WRIST * _side, 0, Z_SHOULDER),
            (X_FINGER * _side, 0, Z_SHOULDER),
            "LowerArm_" + _tag,
        ),
        (
            "UpperLeg_" + _tag,
            (X_LEG * _side, 0, Z_HIP),
            (X_LEG * _side, 0, Z_KNEE),
            "Hips",
        ),
        (
            "LowerLeg_" + _tag,
            (X_LEG * _side, 0, Z_KNEE),
            (X_LEG * _side, 0, Z_ANKLE),
            "UpperLeg_" + _tag,
        ),
        (
            "Foot_" + _tag,
            (X_LEG * _side, 0, Z_ANKLE),
            (X_LEG * _side, -0.16, 0.012),
            "LowerLeg_" + _tag,
        ),
    ]
PARENT = {bone[0]: bone[3] for bone in BONES}


def build_armature():
    bpy.ops.object.armature_add(location=(0, 0, 0))
    arm = bpy.context.object
    arm.name = "PlayerRig"
    arm.data.name = "PlayerRig"
    bpy.ops.object.mode_set(mode="EDIT")
    edit_bones = arm.data.edit_bones
    for bone in list(edit_bones):
        edit_bones.remove(bone)
    for name, head, tail, _ in BONES:
        bone = edit_bones.new(name)
        bone.head, bone.tail, bone.roll = Vector(head), Vector(tail), 0.0
    for name, _, _, parent in BONES:
        if parent:
            edit_bones[name].parent = edit_bones[parent]
            edit_bones[name].use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    for pose_bone in arm.pose.bones:
        pose_bone.rotation_mode = "QUATERNION"
    return arm


def qx(a):
    return Quaternion(X, a)


def qy(a):
    return Quaternion(Y, a)


def qz(a):
    return Quaternion(Z, a)


IDENT = Quaternion()


def apply_pose(arm, D, hips_offset):
    for name in PARENT:
        pose_bone = arm.pose.bones[name]
        delta = D.get(name, IDENT)
        parent_delta = D.get(PARENT[name], IDENT) if PARENT[name] else IDENT
        rest = pose_bone.bone.matrix_local.to_3x3().to_quaternion()
        pose_bone.rotation_quaternion = (
            rest.inverted() @ (parent_delta.inverted() @ delta) @ rest
        )
    hips = arm.pose.bones["Hips"]
    hips.location = hips.bone.matrix_local.to_3x3().inverted() @ hips_offset


def key(arm, frame):
    for pose_bone in arm.pose.bones:
        pose_bone.keyframe_insert("rotation_quaternion", frame=frame)
    arm.pose.bones["Hips"].keyframe_insert("location", frame=frame)


def pulse(p, centre, half):
    d = (p - centre + 0.5) % 1.0 - 0.5
    return math.cos(math.pi / 2.0 * d / half) ** 2 if abs(d) < half else 0.0


def set_arm(D, tag, swing, elbow, out=0.22, inward=0.0):
    side = 1.0 if tag == "L" else -1.0
    hang = qy(side * (math.pi / 2.0 - out))
    D["UpperArm_" + tag] = qx(swing) @ hang
    D["LowerArm_" + tag] = qz(-side * inward) @ qx(swing + elbow) @ hang
    D["Hand_" + tag] = D["LowerArm_" + tag]


def set_leg(D, tag, thigh, flex, foot):
    D["UpperLeg_" + tag] = qx(thigh)
    D["LowerLeg_" + tag] = qx(thigh + flex)
    D["Foot_" + tag] = qx(foot)


def leg_chain(D, side, tag):
    hip = HIP_PIVOT + D["Hips"] @ Vector((X_LEG * side, 0.0, 0.0))
    knee = hip + D["UpperLeg_" + tag] @ Vector((0.0, 0.0, -THIGH_LENGTH))
    ankle = knee + D["LowerLeg_" + tag] @ Vector((0.0, 0.0, -SHIN_LENGTH))
    soles = [ankle + D["Foot_" + tag] @ point for point in SOLE_POINTS]
    return hip, knee, ankle, soles


def leg_samples(D):
    legs, soles = {}, []
    for side, tag in ((1.0, "L"), (-1.0, "R")):
        hip, knee, ankle, leg_soles = leg_chain(D, side, tag)
        soles += leg_soles
        legs[tag] = [
            (hip.lerp(knee, t), lerp(0.060, 0.050, t)) for t in (0.35, 0.6, 0.8, 1.0)
        ] + [
            (knee.lerp(ankle, t), lerp(0.050, 0.038, t))
            for t in (0.2, 0.4, 0.6, 0.8, 1.0)
        ]
    return legs, soles


def body_contacts(D):
    spine = HIP_PIVOT + D["Hips"] @ Vector((0.0, 0.0, 0.90 - Z_HIP))
    chest = spine + D["Spine"] @ Vector((0.0, 0.0, Z_CHEST - 0.90))
    neck = chest + D["Chest"] @ Vector((0.0, 0.0, Z_NECK - Z_CHEST))
    head = neck + D["Neck"] @ Vector((0.0, 0.0, 0.04))
    return [
        HIP_PIVOT + D["Hips"] @ SEAT_POINT,
        chest + D["Chest"] @ BACK_POINT,
        head + D["Head"] @ CAP_POINT,
    ]


def panel_needs(samples, to_hips):
    front, back = -math.pi, -math.pi
    for point, radius in samples:
        local = to_hips @ (point - HIP_PIVOT)
        depth = -local.z
        if depth < 0.04:
            continue
        reach = radius + CLOTH_GAP
        ahead = -(local.y - reach) - PANEL_HINGE_DEPTH
        behind = (local.y + reach) - PANEL_HINGE_DEPTH
        if math.hypot(ahead, depth) < PANEL_LENGTH + 0.04:
            front = max(front, math.atan2(ahead, depth) - PANEL_FLARE)
        if math.hypot(behind, depth) < PANEL_LENGTH + 0.04:
            back = max(back, math.atan2(behind, depth) - PANEL_FLARE)
    return front, back


def drape(D, legs, hips_height):
    hips = D["Hips"]
    to_hips = hips.inverted()
    down = hips @ Vector((0.0, 0.0, -1.0))
    pitch = math.atan2(down.y, -down.z)
    hinge = HIP_PIVOT + hips @ Vector((0.0, PANEL_HINGE_DEPTH, 0.0))
    room = (hinge.z + hips_height - GROUND_GAP) / PANEL_LENGTH
    peak_front, peak_back = 0.0, 0.0
    for tag, samples in legs.items():
        need_front, need_back = panel_needs(samples, to_hips)
        front = max(need_front, min(0.0, -need_back))
        back = max(need_back, min(0.0, -need_front))
        if room < 1.0:
            back = max(back, min(0.0, -math.acos(max(-1.0, room)) - pitch))
        D["SarongFront_" + tag] = hips @ qx(-front)
        D["SarongBack_" + tag] = hips @ qx(back)
        peak_front, peak_back = max(peak_front, front), max(peak_back, back)
    return peak_front, peak_back


PANEL_PEAKS = {}


def settle(D, clip, resting=False, airborne=False, lift=0.0):
    legs, soles = leg_samples(D)
    height = lift
    if not airborne:
        lows = [point.z for point in soles]
        if resting:
            lows += [point.z for point in body_contacts(D)]
        height -= min(lows)
    front, back = drape(D, legs, height)
    peak = PANEL_PEAKS.setdefault(clip, [0.0, 0.0])
    peak[0], peak[1] = max(peak[0], front), max(peak[1], back)
    return D, Vector((0.0, 0.0, height))


def run_leg(p):
    fold = pulse(p, -0.05, 0.27)
    thigh = RUN_THIGH_CENTRE - RUN_THIGH_SWING * math.sin(TAU * p)
    flex = 0.20 + RUN_KNEE_FOLD * fold + 0.14 * pulse(p, 0.5, 0.2)
    foot = 0.55 * pulse(p, 0.80, 0.16) + 0.45 * fold - 0.22 * pulse(p, 0.27, 0.10)
    return thigh, flex, foot


def pose_run(p):
    s = math.sin(TAU * p)
    D = {
        "Hips": qz(-0.12 * s) @ qx(0.10),
        "Spine": qx(0.17),
        "Chest": qz(0.20 * s) @ qx(0.22),
        "Neck": qx(0.12),
        "Head": qx(0.03),
    }
    set_leg(D, "L", *run_leg(p))
    set_leg(D, "R", *run_leg(p + 0.5))
    set_arm(D, "L", 0.10 + 0.75 * s, -1.40 + 0.30 * s, inward=0.25)
    set_arm(D, "R", 0.10 - 0.75 * s, -1.40 - 0.30 * s, inward=0.25)
    lift = RUN_FLIGHT_LIFT * smoothstep(0.55, 1.0, abs(s))
    return settle(D, "Run", lift=lift)


def pose_idle(p):
    breath = math.sin(TAU * p)
    D = {
        "Hips": qx(0.02),
        "Spine": qx(0.04 + 0.015 * breath),
        "Chest": qx(0.05 + 0.02 * breath),
        "Neck": qx(0.0),
        "Head": qx(-0.02 + 0.02 * breath),
    }
    set_leg(D, "L", -0.03, 0.08, 0.0)
    set_leg(D, "R", 0.03, 0.08, 0.0)
    set_arm(D, "L", 0.05 + 0.03 * breath, -0.25, out=0.20)
    set_arm(D, "R", 0.05 + 0.03 * breath, -0.25, out=0.20)
    return settle(D, "Idle")


def pose_jump(t):
    launch = 1.0 - smoothstep(0.0, 0.25, t)
    reach = smoothstep(0.62, 0.95, t)
    tuck = smoothstep(0.05, 0.40, t) * (1.0 - reach)
    D = {
        "Hips": qx(0.10 + 0.10 * tuck),
        "Spine": qx(0.16 + 0.10 * tuck),
        "Chest": qx(0.18 + 0.12 * tuck),
        "Neck": qx(0.08),
        "Head": qx(0.0),
    }
    set_leg(
        D,
        "L",
        0.20 * launch - 0.60 * tuck - 0.25 * reach,
        0.15 + 1.15 * tuck + 0.25 * reach,
        0.50 * launch + 0.30 * tuck,
    )
    set_leg(
        D,
        "R",
        0.35 * launch - 0.30 * tuck - 0.12 * reach,
        0.20 + 1.10 * tuck + 0.20 * reach,
        0.60 * launch + 0.30 * tuck,
    )
    for tag in ("L", "R"):
        set_arm(
            D,
            tag,
            -0.40 - 2.00 * tuck,
            -0.90 + 0.55 * tuck,
            out=0.30 + 0.55 * tuck,
        )
    return settle(D, "Jump", airborne=True)


def pose_slide(t):
    k = smoothstep(0.0, 1.0, t)
    D = {
        "Hips": qx(-0.75 * k),
        "Spine": qx(-0.72 * k),
        "Chest": qx(-0.58 * k),
        "Neck": qx(-0.28 * k),
        "Head": qx(-0.05 * k),
    }
    set_leg(D, "L", -1.47 * k, 0.08 * k, -1.00 * k)
    set_leg(D, "R", -2.00 * k, 1.50 * k, -0.20 * k)
    set_arm(D, "L", 1.15 * k, -0.15 * k, out=0.22 + 0.18 * k)
    set_arm(D, "R", -0.35 * k, -0.25 - 0.95 * k, out=0.22 + 0.25 * k)
    return settle(D, "Slide", resting=True)


def pose_hit(t):
    recoil = math.sin(math.pi * clamp01(t / 0.3))
    fall = smoothstep(0.12, 0.70, t)
    D = {
        "Hips": qx(-0.25 * recoil - 1.50 * fall),
        "Spine": qx(-0.40 * recoil - 1.52 * fall),
        "Chest": qx(-0.50 * recoil - 1.50 * fall),
        "Neck": qx(-0.45 * recoil - 1.45 * fall),
        "Head": qx(-0.50 * recoil - 1.38 * fall),
    }
    set_leg(D, "L", -1.90 * fall, 0.90 * fall, -0.30 * fall)
    set_leg(D, "R", -1.55 * fall, 0.10 * fall, -1.20 * fall)
    for side, tag in ((1.0, "L"), (-1.0, "R")):
        set_arm(
            D, tag, -1.60 * recoil, -0.20 - 0.50 * recoil, out=0.22 + 0.90 * recoil
        )
        sprawl = D["Chest"] @ qz(side * 0.22) @ qy(side * 0.45)
        fold = D["Chest"] @ qz(side * 0.22) @ qy(side * 0.95)
        D["UpperArm_" + tag] = D["UpperArm_" + tag].slerp(sprawl, fall)
        D["LowerArm_" + tag] = D["LowerArm_" + tag].slerp(fold, fall)
        D["Hand_" + tag] = D["LowerArm_" + tag]
    return settle(D, "Hit", resting=True)


def action_fcurves(action):
    if hasattr(action, "fcurves"):
        return list(action.fcurves)
    curves = []
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                curves.extend(bag.fcurves)
    return curves


def bake(arm, name, pose, frames, loops=False):
    arm.animation_data_create()
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    arm.animation_data.action = action
    if (
        hasattr(arm.animation_data, "action_slot")
        and arm.animation_data.action_slot is None
    ):
        arm.animation_data.action_slot = (
            action.slots[0]
            if len(action.slots)
            else action.slots.new(id_type="OBJECT", name=name)
        )
    span = float(frames) if loops else float(frames - 1)
    for frame in range(1, frames + 1):
        D, offset = pose((frame - 1) / span)
        apply_pose(arm, D, offset)
        key(arm, frame)
    for curve in action_fcurves(action):
        for point in curve.keyframe_points:
            point.interpolation = "LINEAR"
    arm.animation_data.action = None
    return action


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FRAME_RATE
    body = build_mesh()
    arm = build_armature()

    body.parent = arm
    modifier = body.modifiers.new("Armature", "ARMATURE")
    modifier.object = arm
    arm.rotation_euler = (0.0, 0.0, math.pi)

    bpy.context.view_layer.objects.active = arm
    actions = [
        bake(arm, "Idle", pose_idle, 60, loops=True),
        bake(arm, "Run", pose_run, 16, loops=True),
        bake(arm, "Jump", pose_jump, 24),
        bake(arm, "Slide", pose_slide, 8),
        bake(arm, "Hit", pose_hit, 24),
    ]
    for action in actions:
        track = arm.animation_data.nla_tracks.new()
        track.name = action.name
        strip = track.strips.new(action.name, 1, action)
        strip.name = action.name

    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        export_apply=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_bake_animation=True,
        export_optimize_animation_size=False,
        export_yup=True,
    )
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    for clip, (front, back) in PANEL_PEAKS.items():
        print(f"sarong {clip:6s} front {front:.2f} rad  back {back:.2f} rad")
    names = [action.name for action in actions]
    print(f"OK verts={len(body.data.vertices)} actions={names} -> {OUT_GLB}")


if __name__ == "__main__":
    main()
