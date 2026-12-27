"""Generate modular 3D Royal Enfield Classic 350 (J-series) base + aftermarket part FBX meshes.

Run headless via Blender:
  blender --background --python scripts/generate_classic350_fbx.py

Coordinates in Blender: meters, +X forward, +Y left, +Z up, ground Z=0.
Each part is generated in local space relative to its socket on SM_Classic350_Base.
"""

import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT_DIR = Path(__file__).resolve().parents[1] / "Art" / "classic_350"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_mat(name: str, rgba=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def _finish(obj, mat, smooth=True):
    obj.data.materials.append(mat)
    if smooth:
        obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    return obj


def add_tube(points, radii, mat, segs=16, name="Tube", cap=True):
    """Build a swept circular tube along 3D polyline points with per-point radii."""
    bm = bmesh.new()
    rings = []
    n = len(points)
    prev_normal = Vector((0, 0, 1))
    for i, (pt, r) in enumerate(zip(points, radii)):
        p = Vector(pt)
        if i == 0:
            tangent = (Vector(points[1]) - p).normalized()
        elif i == n - 1:
            tangent = (p - Vector(points[-2])).normalized()
        else:
            tangent = (Vector(points[i + 1]) - Vector(points[i - 1])).normalized()
        if abs(tangent.dot(prev_normal)) > 0.95:
            prev_normal = Vector((0, 1, 0)) if abs(tangent.y) < 0.9 else Vector((1, 0, 0))
        side = tangent.cross(prev_normal).normalized()
        up = side.cross(tangent).normalized()
        prev_normal = up
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            v = p + (side * math.cos(a) + up * math.sin(a)) * r
            ring.append(bm.verts.new(v))
        rings.append(ring)

    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
    if cap:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
    bm.normal_update()

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return _finish(obj, mat, smooth=True)


def add_box(center, size, mat, rot=(0.0, 0.0, 0.0), bevel=0.0, name="Box"):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return _finish(obj, mat, smooth=bevel > 0.0)


def add_cyl(p0, p1, radius, mat, segs=18, name="Cyl"):
    return add_tube([p0, p1], [radius, radius], mat, segs=segs, name=name)


def add_fender(cx, cz, radius, width, start_deg, end_deg, mat, name="Fender"):
    """Curved vintage valanced mudguard arc over a wheel (angles in degrees from +X toward +Z)."""
    bm = bmesh.new()
    steps = 22
    prof_segs = 11
    rings = []
    for i in range(steps + 1):
        a = math.radians(start_deg + (end_deg - start_deg) * (i / steps))
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(prof_segs + 1):
            t = (j / prof_segs) * 2.0 - 1.0  # -1..1 across fender width
            y = t * (width * 0.5)
            drop = (t * t) * 0.048  # deep vintage valance curve
            r = radius - drop
            ring.append(bm.verts.new((cx + ca * r, y, cz + sa * r)))
        rings.append(ring)
    for i in range(steps):
        for j in range(prof_segs):
            bm.faces.new((rings[i][j], rings[i + 1][j], rings[i + 1][j + 1], rings[i][j + 1]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.008)
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return _finish(obj, mat, smooth=True)


def add_sculpted_tank(mat):
    """Iconic Royal Enfield Classic 350 teardrop fuel tank (local to socket_tank)."""
    bm = bmesh.new()
    u_steps = 24
    v_steps = 22
    rings = []
    for i in range(u_steps + 1):
        t = i / u_steps  # 0 rear -> 1 front
        x = -0.26 + t * 0.52
        # Teardrop bulge wider & taller toward front, tapering neatly into seat at rear
        width = 0.075 + 0.105 * math.sin(math.pow(t, 0.72) * math.pi)
        top_z = 0.02 + 0.145 * math.sin(math.pow(t, 0.65) * math.pi * 0.96) + 0.04 * t
        bot_z = -0.095 + 0.025 * (1.0 - t)
        cz = 0.5 * (top_z + bot_z)
        hz = max(0.015, 0.5 * (top_z - bot_z))
        ring = []
        for j in range(v_steps):
            ang = 2.0 * math.pi * j / v_steps
            sy = math.sin(ang)
            cz_p = math.cos(ang)
            # Flatten bottom slightly and add knee-pad pinch near rear
            z_off = hz * cz_p if cz_p >= 0 else hz * cz_p * 0.72
            y_off = width * sy * (0.86 if (t < 0.45 and cz_p < 0.15) else 1.0)
            ring.append(bm.verts.new((x, y_off, cz + z_off)))
        rings.append(ring)
    for i in range(u_steps):
        for j in range(v_steps):
            nj = (j + 1) % v_steps
            bm.faces.new((rings[i][j], rings[i + 1][j], rings[i + 1][nj], rings[i][nj]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bm.normal_update()
    mesh = bpy.data.meshes.new("TeardropTank")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("TeardropTank", mesh)
    bpy.context.collection.objects.link(obj)
    return _finish(obj, mat, smooth=True)


def add_wheel(outer_r, rim_r, tire_w, spoke_style, mat_tire, mat_rim):
    """Build wheel centered at local (0,0,0), rolling along +X (axle along Y)."""
    # Tire torus (minor radius derived from outer_r - rim_r)
    minor_r = (outer_r - rim_r) * 0.52
    major_r = outer_r - minor_r
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_r,
        minor_radius=minor_r,
        major_segments=40,
        minor_segments=16,
        location=(0, 0, 0),
        rotation=(math.pi * 0.5, 0, 0),
    )
    tire = bpy.context.active_object
    tire.scale = (1.0, 1.0, (tire_w * 0.5) / minor_r)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    _finish(tire, mat_tire, smooth=True)

    # Outer rim barrel
    bpy.ops.mesh.primitive_torus_add(
        major_radius=rim_r,
        minor_radius=0.018,
        major_segments=36,
        minor_segments=12,
        location=(0, 0, 0),
        rotation=(math.pi * 0.5, 0, 0),
    )
    rim = bpy.context.active_object
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    _finish(rim, mat_rim, smooth=True)

    # Hub + brake disc
    add_cyl((0, -0.055, 0), (0, 0.055, 0), 0.068, mat_rim, segs=20, name="Hub")
    add_cyl((0, 0.055, 0), (0, 0.065, 0), 0.135, mat_rim, segs=28, name="BrakeDisc")

    if spoke_style == "spoke":
        for i in range(28):
            a = 2.0 * math.pi * i / 28.0
            y_hub = 0.04 if i % 2 == 0 else -0.04
            b = a + (0.28 if i % 2 == 0 else -0.28)
            add_cyl(
                (math.cos(a) * 0.055, y_hub, math.sin(a) * 0.055),
                (math.cos(b) * (rim_r - 0.008), 0.0, math.sin(b) * (rim_r - 0.008)),
                0.0038,
                mat_rim,
                segs=6,
                name=f"Spoke_{i}",
            )
    else:
        for i in range(6):
            a = 2.0 * math.pi * i / 6.0
            add_box(
                (math.cos(a) * rim_r * 0.52, 0.0, math.sin(a) * rim_r * 0.52),
                (rim_r * 0.92, 0.026, 0.032),
                mat_rim,
                rot=(0.0, -a, 0.0),
                bevel=0.004,
                name=f"AlloySpoke_{i}",
            )


def export_fbx(filename: str):
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    out_path = OUT_DIR / f"{filename}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        axis_forward="-Y",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_NONE",
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
    )
    print(f"Exported {out_path.name}")


def build_base_chassis():
    clear_scene()
    m_frame = get_mat("Mat_Frame", (0.04, 0.045, 0.05, 1.0), metallic=0.35, roughness=0.45)
    m_chrome = get_mat("Mat_Chrome", (0.88, 0.89, 0.92, 1.0), metallic=0.98, roughness=0.10)
    m_fender = get_mat("Mat_Fender", (0.03, 0.035, 0.045, 1.0), metallic=0.45, roughness=0.20)
    m_red = get_mat("Mat_TailRed", (0.85, 0.05, 0.05, 1.0), metallic=0.1, roughness=0.25)
    m_amber = get_mat("Mat_Amber", (0.95, 0.45, 0.03, 1.0), metallic=0.05, roughness=0.20)

    # Double-cradle frame + backbone + steering head
    add_cyl((0.42, 0.0, 0.86), (0.50, 0.0, 1.02), 0.032, m_frame, name="SteeringHead")
    add_cyl((0.46, 0.0, 0.94), (-0.18, 0.0, 0.78), 0.028, m_frame, name="Backbone")
    for sy in (-1.0, 1.0):
        add_tube(
            [(0.45, sy * 0.05, 0.90), (0.31, sy * 0.11, 0.44), (0.20, sy * 0.11, 0.25), (-0.16, sy * 0.11, 0.26), (-0.22, sy * 0.12, 0.44)],
            [0.019] * 5,
            m_frame,
            name=f"Cradle_{sy}",
        )
        # Rear subframe & grab rail
        add_tube(
            [(-0.18, sy * 0.11, 0.75), (-0.64, sy * 0.11, 0.72), (-0.78, sy * 0.10, 0.68)],
            [0.017] * 3,
            m_frame,
            name=f"Subframe_{sy}",
        )
        # Swingarm
        add_cyl((-0.18, sy * 0.11, 0.34), (-0.695, sy * 0.11, 0.335), 0.020, m_frame, name=f"Swingarm_{sy}")
        # Dual rear shocks (chrome upper + spring rings)
        add_cyl((-0.60, sy * 0.135, 0.68), (-0.68, sy * 0.135, 0.37), 0.021, m_chrome, name=f"ShockBody_{sy}")
        for k in range(7):
            t = 0.22 + k * 0.09
            z = 0.68 + (0.37 - 0.68) * t
            x = -0.60 + (-0.68 - -0.60) * t
            add_cyl((x - 0.005, sy * 0.135, z + 0.01), (x + 0.005, sy * 0.135, z - 0.01), 0.030, m_chrome, segs=12)
        # Thick telescopic front forks + classic RE upper shrouds
        add_cyl((0.46, sy * 0.105, 0.99), (0.695, sy * 0.105, 0.35), 0.024, m_chrome, name=f"ForkLeg_{sy}")
        add_cyl((0.46, sy * 0.105, 0.99), (0.555, sy * 0.105, 0.73), 0.036, m_fender, name=f"ForkShroud_{sy}")
        # Footpeg + rounded tucked side toolbox panel
        add_cyl((0.02, sy * 0.13, 0.30), (0.02, sy * 0.27, 0.30), 0.015, m_frame, name=f"Footpeg_{sy}")
        add_box((-0.20, sy * 0.112, 0.56), (0.24, 0.062, 0.155), m_fender, bevel=0.030, name=f"SideBox_{sy}")
        # Classic round amber turn indicators (front & rear)
        add_cyl((0.53, sy * 0.11, 0.86), (0.53, sy * 0.18, 0.86), 0.006, m_chrome, segs=8)
        add_cyl((0.51, sy * 0.18, 0.86), (0.55, sy * 0.18, 0.86), 0.022, m_amber, segs=14)
        add_cyl((-0.90, sy * 0.10, 0.64), (-0.90, sy * 0.17, 0.64), 0.006, m_chrome, segs=8)
        add_cyl((-0.92, sy * 0.17, 0.64), (-0.88, sy * 0.17, 0.64), 0.020, m_amber, segs=14)

    # Triple clamps
    add_box((0.46, 0.0, 0.99), (0.09, 0.26, 0.028), m_chrome, bevel=0.006, name="UpperClamp")
    add_box((0.50, 0.0, 0.82), (0.09, 0.26, 0.028), m_frame, bevel=0.006, name="LowerClamp")

    # Classic J-series air-cooled single-cylinder engine + crankcase + stacked fins
    add_box((0.06, 0.0, 0.38), (0.36, 0.24, 0.22), m_chrome, bevel=0.045, name="Crankcase")
    add_cyl((0.10, -0.155, 0.36), (0.10, 0.155, 0.36), 0.095, m_chrome, name="ClutchCover")
    add_cyl((-0.02, -0.14, 0.38), (-0.02, 0.14, 0.38), 0.078, m_chrome, name="GearboxCover")
    add_box((0.12, 0.0, 0.57), (0.19, 0.17, 0.22), m_frame, rot=(0.0, 0.16, 0.0), bevel=0.02, name="CylinderCore")
    for k in range(9):
        fz = 0.48 + k * 0.022
        fx = 0.105 + k * 0.0035
        add_box((fx, 0.0, fz), (0.24, 0.23, 0.007), m_chrome, rot=(0.0, 0.16, 0.0), name=f"Fin_{k}")
    add_box((0.14, 0.0, 0.70), (0.22, 0.18, 0.065), m_chrome, rot=(0.0, 0.16, 0.0), bevel=0.022, name="ValveCover")

    # Exhaust header pipe from cylinder front right down to socket_exhaust (-0.15, -0.18, 0.26)
    add_tube(
        [(0.22, -0.05, 0.62), (0.31, -0.12, 0.53), (0.28, -0.17, 0.34), (0.06, -0.18, 0.26), (-0.15, -0.18, 0.26)],
        [0.022] * 5,
        m_chrome,
        name="ExhaustHeader",
    )
    # Muffler clamp collar + right-side kickstart lever + folded side stand
    add_cyl((-0.13, -0.18, 0.26), (-0.17, -0.18, 0.26), 0.029, m_chrome, segs=18, name="ExhaustCollar")
    add_tube(
        [(0.00, -0.16, 0.34), (-0.06, -0.22, 0.33), (-0.16, -0.22, 0.45)],
        [0.009, 0.009, 0.011],
        m_chrome,
        segs=10,
        name="Kickstart",
    )
    add_cyl((-0.12, 0.14, 0.22), (-0.36, 0.17, 0.19), 0.009, m_frame, segs=8, name="SideStand")

    # Vintage deep valanced fenders
    add_fender(0.695, 0.35, 0.40, 0.145, 22.0, 165.0, m_fender, name="FrontFender")
    add_fender(-0.695, 0.335, 0.39, 0.165, 25.0, 168.0, m_fender, name="RearFender")

    # Brake calipers + analog speedometer pod + rear number plate
    add_box((0.61, 0.065, 0.43), (0.07, 0.04, 0.09), m_frame, bevel=0.008, name="FrontCaliper")
    add_box((-0.61, 0.065, 0.42), (0.06, 0.036, 0.075), m_frame, bevel=0.008, name="RearCaliper")
    add_cyl((0.50, 0.0, 1.02), (0.48, 0.0, 1.07), 0.046, m_chrome, segs=22, name="SpeedoPod")
    add_cyl((0.482, 0.0, 1.066), (0.478, 0.0, 1.073), 0.040, m_frame, segs=22, name="SpeedoDial")
    add_box((-1.01, 0.0, 0.51), (0.012, 0.19, 0.10), m_frame, rot=(0.0, 0.28, 0.0), bevel=0.004, name="NumberPlate")

    # Classic round tail lamp & rear grab loop
    add_cyl((-0.98, 0.0, 0.62), (-1.03, 0.0, 0.62), 0.042, m_red, name="TailLamp")
    add_tube(
        [(-0.74, -0.11, 0.71), (-0.92, -0.10, 0.72), (-0.95, 0.0, 0.72), (-0.92, 0.10, 0.72), (-0.74, 0.11, 0.71)],
        [0.012] * 5,
        m_chrome,
        name="GrabRail",
    )

    export_fbx("SM_Classic350_Base")


def build_tank():
    clear_scene()
    # Keep Mat_Tank as material slot 0 so BikePawn paint overrides leave pads & cap intact
    tank_obj = add_sculpted_tank(get_mat("Mat_Tank", (0.05, 0.05, 0.06, 1.0), metallic=0.4, roughness=0.18))
    m_pad = get_mat("Mat_Rubber", (0.035, 0.035, 0.038, 1.0), metallic=0.0, roughness=0.88)
    m_cap = get_mat("Mat_Chrome", (0.90, 0.91, 0.94, 1.0), metallic=0.98, roughness=0.08)
    for sy in (-1.0, 1.0):
        add_box((-0.07, sy * 0.145, 0.025), (0.16, 0.022, 0.078), m_pad, rot=(0.0, -0.12, sy * -0.18), bevel=0.010, name=f"KneePad_{sy}")
    add_cyl((0.08, 0.0, 0.155), (0.08, 0.0, 0.175), 0.036, m_cap, segs=20, name="FuelCap")
    bpy.context.view_layer.objects.active = tank_obj
    export_fbx("SM_Classic350_Tank")


def build_exhausts():
    for name, pts, rads, mat_args in [
        (
            "SM_Exh_StockPeashooter",
            [(0, 0, 0), (-0.28, 0, 0.01), (-0.56, 0, 0.02), (-0.78, 0, 0.028), (-0.90, 0, 0.030)],
            [0.023, 0.032, 0.044, 0.040, 0.024],
            ((0.88, 0.89, 0.92, 1.0), 0.98, 0.10),
        ),
        (
            "SM_Exh_RedRooster",
            [(0, 0, 0), (-0.22, 0, 0.02), (-0.70, 0, 0.06), (-0.76, 0, 0.066)],
            [0.025, 0.048, 0.052, 0.044],
            ((0.76, 0.78, 0.82, 1.0), 0.96, 0.18),
        ),
        (
            "SM_Exh_AEW",
            [(0, 0, 0), (-0.24, 0, 0.012), (-0.72, 0, 0.042)],
            [0.023, 0.036, 0.058],
            ((0.90, 0.90, 0.93, 1.0), 0.98, 0.11),
        ),
        (
            "SM_Exh_ShortBottle",
            [(0, 0, 0), (-0.18, 0, 0.012), (-0.42, 0, 0.026)],
            [0.024, 0.042, 0.044],
            ((0.10, 0.10, 0.12, 1.0), 0.65, 0.35),
        ),
    ]:
        clear_scene()
        m = get_mat("Mat_Exhaust", *mat_args)
        add_tube(pts, rads, m, segs=22, name=name)
        export_fbx(name)


def build_handlebars():
    for name, pts, mat_args in [
        (
            "SM_HB_StockTouring",
            [(-0.09, -0.39, 0.11), (-0.02, -0.24, 0.12), (0.02, -0.10, 0.05), (0.02, 0.10, 0.05), (-0.02, 0.24, 0.12), (-0.09, 0.39, 0.11)],
            ((0.88, 0.89, 0.92, 1.0), 0.98, 0.10),
        ),
        (
            "SM_HB_ApeHanger",
            [(-0.08, -0.38, 0.28), (0.00, -0.26, 0.27), (0.02, -0.11, 0.05), (0.02, 0.11, 0.05), (0.00, 0.26, 0.27), (-0.08, 0.38, 0.28)],
            ((0.88, 0.89, 0.92, 1.0), 0.98, 0.10),
        ),
        (
            "SM_HB_CafeClubman",
            [(-0.14, -0.32, -0.05), (-0.04, -0.22, -0.02), (0.02, -0.10, 0.02), (0.02, 0.10, 0.02), (-0.04, 0.22, -0.02), (-0.14, 0.32, -0.05)],
            ((0.06, 0.06, 0.07, 1.0), 0.65, 0.36),
        ),
    ]:
        clear_scene()
        m = get_mat("Mat_Bar", *mat_args)
        m_grip = get_mat("Mat_Grip", (0.05, 0.05, 0.05, 1.0), 0.0, 0.85)
        add_tube(pts, [0.013] * len(pts), m, name=name)
        add_cyl(pts[0], pts[1], 0.019, m_grip, name="GripR")
        add_cyl(pts[-1], pts[-2], 0.019, m_grip, name="GripL")
        export_fbx(name)


def build_seats():
    # Stock split seat with low rigid pan flush on frame rails
    clear_scene()
    m_blk = get_mat("Mat_Seat", (0.045, 0.045, 0.05, 1.0), 0.0, 0.72)
    m_pan = get_mat("Mat_Frame", (0.04, 0.045, 0.05, 1.0), 0.4, 0.45)
    add_box((0.02, 0.0, 0.005), (0.31, 0.25, 0.020), m_pan, bevel=0.005, name="RiderPan")
    add_box((0.02, 0.0, 0.032), (0.30, 0.26, 0.060), m_blk, bevel=0.026, name="Rider")
    add_box((-0.31, 0.0, 0.005), (0.27, 0.20, 0.018), m_pan, bevel=0.005, name="PillionPan")
    add_box((-0.31, 0.0, 0.030), (0.26, 0.21, 0.054), m_blk, bevel=0.022, name="Pillion")
    export_fbx("SM_Seat_StockSplit")

    # Brown tan touring seat (wider plush profile + pan)
    clear_scene()
    m_tan = get_mat("Mat_Seat", (0.34, 0.16, 0.06, 1.0), 0.0, 0.66)
    m_pan = get_mat("Mat_Frame", (0.04, 0.045, 0.05, 1.0), 0.4, 0.45)
    add_box((0.01, 0.0, 0.005), (0.36, 0.29, 0.020), m_pan, bevel=0.005, name="TourPanR")
    add_box((0.01, 0.0, 0.038), (0.35, 0.30, 0.075), m_tan, bevel=0.032, name="TourRider")
    add_box((-0.33, 0.0, 0.008), (0.31, 0.24, 0.018), m_pan, bevel=0.005, name="TourPanP")
    add_box((-0.33, 0.0, 0.040), (0.30, 0.25, 0.070), m_tan, bevel=0.028, name="TourPillion")
    export_fbx("SM_Seat_TouringTan")

    # Solo bobber saddle with twin chrome coil springs
    clear_scene()
    m_blk = get_mat("Mat_Seat", (0.045, 0.045, 0.05, 1.0), 0.0, 0.72)
    m_chr = get_mat("Mat_Spring", (0.85, 0.86, 0.90, 1.0), 0.95, 0.15)
    add_box((0.05, 0.0, 0.048), (0.29, 0.27, 0.048), m_blk, bevel=0.022, name="BobberPad")
    for sy in (-0.075, 0.075):
        add_cyl((-0.04, sy, -0.01), (-0.04, sy, 0.035), 0.020, m_chr, segs=12)
    export_fbx("SM_Seat_SingleBobber")


def build_wheels():
    for fname, outer_r, rim_r, tire_w, style, rim_args in [
        ("SM_FW_Spoke19", 0.350, 0.242, 0.105, "spoke", ((0.88, 0.89, 0.92, 1.0), 0.98, 0.11)),
        ("SM_FW_AlloyBlack19", 0.350, 0.242, 0.105, "alloy", ((0.07, 0.075, 0.085, 1.0), 0.72, 0.30)),
        ("SM_RW_Spoke18", 0.335, 0.228, 0.125, "spoke", ((0.88, 0.89, 0.92, 1.0), 0.98, 0.11)),
        ("SM_RW_AlloyBlack18", 0.335, 0.228, 0.125, "alloy", ((0.07, 0.075, 0.085, 1.0), 0.72, 0.30)),
    ]:
        clear_scene()
        m_tire = get_mat("Mat_Tire", (0.045, 0.045, 0.048, 1.0), 0.0, 0.86)
        m_rim = get_mat("Mat_WheelRim", *rim_args)
        add_wheel(outer_r, rim_r, tire_w, style, m_tire, m_rim)
        export_fbx(fname)


def build_guards_and_accessories():
    # Airfly butterfly chrome crash guard
    clear_scene()
    m_chrome = get_mat("Mat_Chrome", (0.88, 0.89, 0.92, 1.0), 0.98, 0.10)
    for sy in (-1.0, 1.0):
        add_tube(
            [(0.02, sy * 0.08, 0.14), (0.04, sy * 0.36, 0.13), (0.02, sy * 0.42, -0.02), (0.0, sy * 0.32, -0.14), (-0.02, sy * 0.08, -0.11)],
            [0.017] * 5,
            m_chrome,
        )
    export_fbx("SM_Guard_ButterflyChrome")

    # Heavy-duty Zana touring crash bar
    clear_scene()
    m_black = get_mat("Mat_BlackMetal", (0.06, 0.065, 0.075, 1.0), 0.60, 0.42)
    for sy in (-1.0, 1.0):
        add_tube(
            [(0.04, sy * 0.09, 0.20), (0.06, sy * 0.41, 0.20), (0.04, sy * 0.43, -0.04), (0.00, sy * 0.35, -0.16), (-0.02, sy * 0.09, -0.13)],
            [0.020] * 5,
            m_black,
        )
        add_cyl((0.06, sy * 0.43, 0.10), (0.06, sy * 0.47, 0.10), 0.024, m_black)
    export_fbx("SM_Guard_ZanaTouring")

    # Tall touring windshield
    clear_scene()
    m_chrome = get_mat("Mat_Chrome", (0.88, 0.89, 0.92, 1.0), 0.98, 0.10)
    m_glass = get_mat("Mat_Glass", (0.82, 0.90, 0.96, 0.32), 0.0, 0.06)
    bm = bmesh.new()
    rings = []
    for iz in range(9):
        tz = iz / 8.0
        z = -0.04 + tz * 0.48
        w = 0.21 * (1.0 - 0.12 * tz)
        xr = -0.10 * tz
        ring = []
        for ix in range(11):
            tx = (ix / 10.0) * 2.0 - 1.0
            y = tx * w
            x = xr - 0.07 * (tx * tx)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for iz in range(8):
        for ix in range(10):
            bm.faces.new((rings[iz][ix], rings[iz + 1][ix], rings[iz + 1][ix + 1], rings[iz][ix + 1]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.007)
    bm.normal_update()
    mesh = bpy.data.meshes.new("Windshield")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Windshield", mesh)
    bpy.context.collection.objects.link(obj)
    _finish(obj, m_glass, smooth=True)
    for sy in (-0.11, 0.11):
        add_cyl((-0.02, sy, -0.05), (-0.04, sy, 0.14), 0.007, m_chrome)
    export_fbx("SM_WS_TouringTall")

    # Stock round chrome mirrors
    clear_scene()
    m_chrome = get_mat("Mat_Chrome", (0.88, 0.89, 0.92, 1.0), 0.98, 0.10)
    for sy in (-1.0, 1.0):
        add_tube([(-0.02, sy * 0.26, -0.02), (-0.02, sy * 0.36, 0.11)], [0.006, 0.006], m_chrome)
        add_cyl((-0.025, sy * 0.36, 0.11), (-0.005, sy * 0.36, 0.11), 0.052, m_chrome)
    export_fbx("SM_Mir_StockChrome")

    # Bar-end black mirrors
    clear_scene()
    m_black = get_mat("Mat_BlackMetal", (0.06, 0.065, 0.075, 1.0), 0.60, 0.42)
    for sy in (-1.0, 1.0):
        add_tube([(-0.09, sy * 0.39, -0.11), (-0.09, sy * 0.45, -0.06)], [0.007, 0.007], m_black)
        add_cyl((-0.095, sy * 0.45, -0.05), (-0.075, sy * 0.45, -0.05), 0.048, m_black)
    export_fbx("SM_Mir_BarEndBlack")

    # Stock round halogen headlamp + visor
    clear_scene()
    m_chrome = get_mat("Mat_Chrome", (0.88, 0.89, 0.92, 1.0), 0.98, 0.10)
    m_warm = get_mat("Mat_Lens", (1.0, 0.92, 0.72, 1.0), 0.0, 0.12)
    add_cyl((-0.09, 0.0, 0.0), (0.05, 0.0, 0.0), 0.105, m_chrome, segs=28)
    add_cyl((0.045, 0.0, 0.0), (0.062, 0.0, 0.0), 0.088, m_warm, segs=28)
    add_fender(0.05, 0.0, 0.11, 0.14, 30.0, 150.0, m_chrome)
    export_fbx("SM_HL_StockHalogen")

    # Projector LED + X-grill headlamp
    clear_scene()
    m_black = get_mat("Mat_BlackMetal", (0.06, 0.065, 0.075, 1.0), 0.60, 0.42)
    m_led = get_mat("Mat_Lens", (0.92, 0.97, 1.0, 1.0), 0.0, 0.08)
    add_cyl((-0.08, 0.0, 0.0), (0.055, 0.0, 0.0), 0.105, m_black, segs=28)
    add_cyl((0.048, 0.0, 0.0), (0.064, 0.0, 0.0), 0.086, m_led, segs=28)
    add_box((0.070, 0.0, 0.0), (0.008, 0.19, 0.012), m_black, rot=(0.785, 0.0, 0.0))
    add_box((0.070, 0.0, 0.0), (0.008, 0.19, 0.012), m_black, rot=(-0.785, 0.0, 0.0))
    export_fbx("SM_HL_LedGrillBlack")

    # Twin aluminum Ladakh panniers + rack stays
    clear_scene()
    m_alu = get_mat("Mat_Aluminum", (0.72, 0.74, 0.77, 1.0), 0.88, 0.28)
    m_black = get_mat("Mat_BlackMetal", (0.06, 0.065, 0.075, 1.0), 0.60, 0.42)
    for sy in (-1.0, 1.0):
        add_box((0.0, sy * 0.29, -0.02), (0.42, 0.22, 0.34), m_alu, bevel=0.018)
        add_box((0.0, sy * 0.29, 0.155), (0.43, 0.23, 0.03), m_black, bevel=0.008)
        add_cyl((0.12, sy * 0.12, 0.04), (0.12, sy * 0.20, 0.04), 0.010, m_black)
        add_cyl((-0.12, sy * 0.12, 0.04), (-0.12, sy * 0.20, 0.04), 0.010, m_black)
    export_fbx("SM_Pan_LadakhAluminum")

    # Brushed aluminum bash plate / sump guard
    clear_scene()
    m_alu = get_mat("Mat_Aluminum", (0.72, 0.74, 0.77, 1.0), 0.88, 0.28)
    add_box((0.0, 0.0, 0.0), (0.34, 0.22, 0.018), m_alu, bevel=0.006)
    add_box((0.19, 0.0, 0.06), (0.16, 0.22, 0.018), m_alu, rot=(0.0, -0.78, 0.0), bevel=0.006)
    export_fbx("SM_Bash_Aluminum")


def build_garage_studio():
    """Open-front concrete Indian custom bike workshop backdrop (bike rests at 0,0,0 facing +X)."""
    clear_scene()
    m_wall = get_mat("Mat_Wall", (0.14, 0.145, 0.155, 1.0), 0.02, 0.88)
    m_steel = get_mat("Mat_Steel", (0.055, 0.06, 0.068, 1.0), 0.72, 0.44)
    m_wood = get_mat("Mat_Wood", (0.26, 0.15, 0.08, 1.0), 0.0, 0.76)
    m_red = get_mat("Mat_ToolRed", (0.58, 0.07, 0.06, 1.0), 0.25, 0.34)
    m_lamp = get_mat("Mat_ShopLamp", (1.0, 0.94, 0.82, 1.0), 0.0, 0.15)
    m_tire = get_mat("Mat_Tire", (0.04, 0.04, 0.045, 1.0), 0.0, 0.88)

    # Back wall (-X) + left wall (+Y in Blender -> -Y in UE5, opposite the front-right 3/4 camera)
    add_box((-4.60, 0.0, 1.95), (0.24, 9.6, 3.9), m_wall, name="BackWall")
    add_box((0.0, 4.70, 1.95), (9.4, 0.24, 3.9), m_wall, name="SideWall")
    # Dark steel I-beam pillars framing the bay
    for px, py in [(-4.44, -4.50), (-4.44, -1.50), (-4.44, 1.50), (-4.44, 4.50), (-1.50, 4.54), (1.50, 4.54), (4.45, 4.54)]:
        add_box((px, py, 1.95), (0.20, 0.20, 3.9), m_steel, name="Pillar")
    # Ceiling trusses & glowing overhead LED shop light bars
    for bx in (-3.0, -0.8, 1.4):
        add_box((bx, 0.0, 3.80), (0.18, 9.5, 0.18), m_steel, name="Truss")
    for ly in (-1.2, 1.2):
        add_box((-0.4, ly, 3.65), (2.2, 0.14, 0.06), m_lamp, name="LightBar")
    # Low workbench + red rolling tool chest against back wall
    add_box((-3.95, 1.4, 0.88), (0.85, 2.6, 0.08), m_wood, bevel=0.01, name="BenchTop")
    for lx, ly in [(-4.30, 0.2), (-4.30, 2.6), (-3.60, 0.2), (-3.60, 2.6)]:
        add_box((lx, ly, 0.42), (0.08, 0.08, 0.84), m_steel, name="BenchLeg")
    add_box((-3.95, -0.85, 0.48), (0.62, 1.15, 0.96), m_red, bevel=0.018, name="ToolChest")
    # Spare tires stacked neatly in back corner
    for iz in range(3):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.29, minor_radius=0.085, major_segments=28, minor_segments=12,
            location=(-3.85, 3.65, 0.085 + iz * 0.17),
        )
        _finish(bpy.context.active_object, m_tire, smooth=True)
    # Subtle floor parking mat under bike (1mm above floor so zero z-fighting with GarageFloor)
    add_box((0.0, 0.0, 0.004), (3.1, 1.65, 0.008), m_steel, bevel=0.003, name="BikeMat")

    export_fbx("SM_GarageStudio")


def main():
    build_base_chassis()
    build_tank()
    build_exhausts()
    build_handlebars()
    build_seats()
    build_wheels()
    build_guards_and_accessories()
    build_garage_studio()
    print(f"Done generating meshes into {OUT_DIR}")


if __name__ == "__main__":
    main()
