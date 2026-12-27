"""Generate modular 3D Royal Enfield Classic 350 (J-series) FBX meshes traced to side-profile proportions.

Run headless via Blender:
  blender --background --python scripts/generate_classic350_fbx.py

Coordinates in Blender: meters, +X forward, +Y left, +Z up, ground Z=0.
FBX export rule (D-020 / myclassic-checks #1): apply_unit_scale=False, FBX_SCALE_NONE.
"""

import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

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
            ring.append(bm.verts.new(p + (side * math.cos(a) + up * math.sin(a)) * r))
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


def add_cyl(p0, p1, radius, mat, segs=20, name="Cyl"):
    return add_tube([p0, p1], [radius, radius], mat, segs=segs, name=name)


def add_fender(cx, cz, radius, width, start_deg, end_deg, mat, valance=0.055, name="Fender"):
    """Tight-hugging vintage deep-valanced mudguard arc over a wheel."""
    bm = bmesh.new()
    steps = 28
    prof_segs = 12
    rings = []
    for i in range(steps + 1):
        a = math.radians(start_deg + (end_deg - start_deg) * (i / steps))
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(prof_segs + 1):
            t = (j / prof_segs) * 2.0 - 1.0
            y = t * (width * 0.5)
            drop = (t * t) * valance
            r = radius - drop
            ring.append(bm.verts.new((cx + ca * r, y, cz + sa * r)))
        rings.append(ring)
    for i in range(steps):
        for j in range(prof_segs):
            bm.faces.new((rings[i][j], rings[i + 1][j], rings[i + 1][j + 1], rings[i][j + 1]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.010)
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return _finish(obj, mat, smooth=True)


def add_tri_side_cover(sy, mat):
    """Iconic Classic 350 rounded-triangular toolbox cover filling the mid-frame behind the airbox."""
    bm = bmesh.new()
    pts_xz = [
        (-0.24, 0.67),
        (-0.46, 0.61),
        (-0.48, 0.51),
        (-0.37, 0.44),
        (-0.25, 0.49),
    ]
    y_in = sy * 0.085
    y_out = sy * 0.148
    verts_in = [bm.verts.new((x, y_in, z)) for x, z in pts_xz]
    verts_out = [bm.verts.new((x, y_out, z)) for x, z in pts_xz]
    n = len(pts_xz)
    if sy > 0:
        bm.faces.new(verts_in[::-1])
        bm.faces.new(verts_out)
    else:
        bm.faces.new(verts_in)
        bm.faces.new(verts_out[::-1])
    for i in range(n):
        ni = (i + 1) % n
        if sy > 0:
            bm.faces.new((verts_in[i], verts_in[ni], verts_out[ni], verts_out[i]))
        else:
            bm.faces.new((verts_out[i], verts_out[ni], verts_in[ni], verts_in[i]))
    bm.normal_update()
    mesh = bpy.data.meshes.new(f"SideCover_{sy}")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(f"SideCover_{sy}", mesh)
    bpy.context.collection.objects.link(obj)
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = 0.022
    mod.segments = 3
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return _finish(obj, mat, smooth=True)


def add_contoured_saddle(x_start, x_end, width, base_z, height, lip_h, mat, name="Saddle"):
    """Scooped motorcycle saddle profile (low front kissing tank, rising rear lumbar lip)."""
    bm = bmesh.new()
    u_steps = 16
    v_steps = 12
    rings = []
    for i in range(u_steps + 1):
        t = i / u_steps  # 0 rear -> 1 front
        x = x_start + t * (x_end - x_start)
        # Wider at rear, tapering smoothly into tank rear
        w = width * (0.48 + 0.52 * math.sin(min(1.0, (1.0 - t) * 1.15) * math.pi * 0.72 + 0.25))
        if t < 0.22:
            top = base_z + height + lip_h * (1.0 - t / 0.22)
        elif t > 0.72:
            top = base_z + height + lip_h * 0.38 * ((t - 0.72) / 0.28)
        else:
            top = base_z + height * (0.86 + 0.14 * math.cos((t - 0.48) * math.pi))
        bot = base_z
        ring = []
        for j in range(v_steps):
            a = 2.0 * math.pi * j / v_steps
            sy = math.sin(a)
            cz = math.cos(a)
            z = 0.5 * (top + bot) + 0.5 * (top - bot) * cz
            y = w * 0.5 * sy
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for i in range(u_steps):
        for j in range(v_steps):
            nj = (j + 1) % v_steps
            bm.faces.new((rings[i][j], rings[i + 1][j], rings[i + 1][nj], rings[i][nj]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return _finish(obj, mat, smooth=True)


def add_sculpted_tank(mat):
    """Low, wide, sweeping Classic 350 teardrop tank (local to socket_tank = (0.16, 0, 0.84))."""
    bm = bmesh.new()
    u_steps = 28
    v_steps = 24
    rings = []
    for i in range(u_steps + 1):
        t = i / u_steps  # 0 rear (kisses seat!) -> 1 front (hugs nacelle)
        x = -0.30 + t * 0.60
        width = 0.085 + 0.115 * math.sin(math.pow(t, 0.66) * math.pi)
        top_z = -0.02 + 0.145 * math.sin(math.pow(t, 0.62) * math.pi * 0.98) + 0.045 * t
        bot_z = -0.095 + 0.015 * (1.0 - t)
        cz = 0.5 * (top_z + bot_z)
        hz = max(0.016, 0.5 * (top_z - bot_z))
        ring = []
        for j in range(v_steps):
            ang = 2.0 * math.pi * j / v_steps
            sy = math.sin(ang)
            cz_p = math.cos(ang)
            z_off = hz * cz_p if cz_p >= 0 else hz * cz_p * 0.62
            y_off = width * sy * (0.85 if (t < 0.42 and cz_p < 0.2) else 1.0)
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
    """Build wheel with hollow drilled brake rotor ring (so spokes remain clearly visible!)."""
    minor_r = (outer_r - rim_r) * 0.52
    major_r = outer_r - minor_r
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_r, minor_radius=minor_r, major_segments=44, minor_segments=18,
        location=(0, 0, 0), rotation=(math.pi * 0.5, 0, 0),
    )
    tire = bpy.context.active_object
    tire.scale = (1.0, 1.0, (tire_w * 0.5) / minor_r)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    _finish(tire, mat_tire, smooth=True)

    # Outer rim barrel
    bpy.ops.mesh.primitive_torus_add(
        major_radius=rim_r, minor_radius=0.019, major_segments=40, minor_segments=12,
        location=(0, 0, 0), rotation=(math.pi * 0.5, 0, 0),
    )
    rim = bpy.context.active_object
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    _finish(rim, mat_rim, smooth=True)

    # Compact hub + hollow stainless brake rotor ring (never hides spokes!)
    m_rotor = get_mat("Mat_Rotor", (0.76, 0.78, 0.82, 1.0), metallic=0.95, roughness=0.22)
    add_cyl((0, -0.055, 0), (0, 0.055, 0), 0.056, mat_rim, segs=20, name="Hub")
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.130, minor_radius=0.022, major_segments=32, minor_segments=8,
        location=(0, 0.058, 0), rotation=(math.pi * 0.5, 0, 0),
    )
    rotor = bpy.context.active_object
    rotor.scale = (1.0, 0.14, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    _finish(rotor, m_rotor, smooth=True)
    for k in range(5):
        a = 2.0 * math.pi * k / 5.0
        add_cyl((math.cos(a) * 0.048, 0.058, math.sin(a) * 0.048), (math.cos(a + 0.25) * 0.118, 0.058, math.sin(a + 0.25) * 0.118), 0.008, mat_rim, segs=6)

    if spoke_style == "spoke":
        for i in range(32):
            a = 2.0 * math.pi * i / 32.0
            y_hub = 0.040 if i % 2 == 0 else -0.040
            b = a + (0.28 if i % 2 == 0 else -0.28)
            add_cyl(
                (math.cos(a) * 0.050, y_hub, math.sin(a) * 0.050),
                (math.cos(b) * (rim_r - 0.006), 0.0, math.sin(b) * (rim_r - 0.006)),
                0.0036, mat_rim, segs=6, name=f"Spoke_{i}",
            )
    else:
        # 10 muscular Classic 350 Stealth-Black alloy spokes
        for i in range(10):
            a = 2.0 * math.pi * i / 10.0
            add_box(
                (math.cos(a) * rim_r * 0.52, 0.0, math.sin(a) * rim_r * 0.52),
                (rim_r * 0.90, 0.024, 0.024),
                mat_rim, rot=(0.0, -a, 0.0), bevel=0.005, name=f"AlloySpoke_{i}",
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
    m_frame = get_mat("Mat_Frame", (0.04, 0.042, 0.048, 1.0), metallic=0.35, roughness=0.45)
    m_chrome = get_mat("Mat_Chrome", (0.88, 0.89, 0.92, 1.0), metallic=0.98, roughness=0.10)
    m_fender = get_mat("Mat_Fender", (0.032, 0.035, 0.042, 1.0), metallic=0.42, roughness=0.26)
    m_red = get_mat("Mat_TailRed", (0.85, 0.05, 0.05, 1.0), metallic=0.1, roughness=0.25)
    m_amber = get_mat("Mat_Amber", (0.95, 0.45, 0.03, 1.0), metallic=0.05, roughness=0.20)

    # Tight double-cradle frame + iconic hooded headlamp casquette/nacelle
    add_cyl((0.40, 0.0, 0.83), (0.49, 0.0, 0.98), 0.034, m_frame, name="SteeringHead")
    add_cyl((0.44, 0.0, 0.90), (-0.18, 0.0, 0.72), 0.030, m_frame, name="Backbone")
    # Hooded Royal Enfield nacelle wrapping upper triple clamps seamlessly into headlamp
    add_box((0.48, 0.0, 0.90), (0.21, 0.24, 0.22), m_fender, rot=(0.0, 0.36, 0.0), bevel=0.060, name="Nacelle")
    add_cyl((0.47, 0.0, 0.98), (0.45, 0.0, 1.03), 0.052, m_chrome, segs=22, name="SpeedoPod")
    add_cyl((0.452, 0.0, 1.028), (0.448, 0.0, 1.035), 0.045, m_frame, segs=22, name="SpeedoDial")

    for sy in (-1.0, 1.0):
        # Tight cradle wrapping close around J-series engine
        add_tube(
            [(0.43, sy * 0.05, 0.85), (0.31, sy * 0.11, 0.44), (0.20, sy * 0.11, 0.23), (-0.16, sy * 0.11, 0.24), (-0.22, sy * 0.11, 0.44)],
            [0.020] * 5, m_frame, name=f"Cradle_{sy}",
        )
        # Rear subframe tucked low beneath saddle & fender
        add_tube(
            [(-0.18, sy * 0.11, 0.70), (-0.54, sy * 0.115, 0.66), (-0.76, sy * 0.11, 0.61)],
            [0.019] * 3, m_frame, name=f"Subframe_{sy}",
        )
        # Swingarm + forward-angled dual coil-over shocks (iconic Classic stance!)
        add_cyl((-0.18, sy * 0.11, 0.34), (-0.695, sy * 0.11, 0.335), 0.022, m_frame, name=f"Swingarm_{sy}")
        add_cyl((-0.55, sy * 0.14, 0.65), (-0.67, sy * 0.14, 0.37), 0.022, m_frame, name=f"ShockBody_{sy}")
        for k in range(8):
            t = 0.16 + k * 0.09
            z = 0.65 + (0.37 - 0.65) * t
            x = -0.55 + (-0.67 - -0.55) * t
            add_cyl((x - 0.005, sy * 0.14, z + 0.01), (x + 0.005, sy * 0.14, z - 0.01), 0.032, m_chrome, segs=12)
        # Fat hooded telescopic front forks + lower black fork sliders + amber side reflector
        add_cyl((0.44, sy * 0.105, 0.96), (0.695, sy * 0.105, 0.35), 0.027, m_fender, name=f"ForkLower_{sy}")
        add_cyl((0.44, sy * 0.105, 0.96), (0.565, sy * 0.105, 0.66), 0.044, m_fender, name=f"ForkShroud_{sy}")
        add_box((0.62, sy * 0.133, 0.50), (0.024, 0.010, 0.068), m_amber, rot=(0.0, 0.39, 0.0), bevel=0.003, name=f"ForkReflector_{sy}")
        # Fender stays down to front axle
        add_cyl((0.695, sy * 0.11, 0.35), (0.60, sy * 0.088, 0.12), 0.007, m_frame)
        # Footpeg + rounded oval airbox fill + sculpted triangular side cover (NO hollow gap!)
        add_cyl((0.00, sy * 0.13, 0.28), (0.00, sy * 0.26, 0.28), 0.015, m_frame, name=f"Footpeg_{sy}")
        add_tri_side_cover(sy, m_fender)
        # Round amber turn indicators
        add_cyl((0.52, sy * 0.12, 0.82), (0.52, sy * 0.19, 0.82), 0.006, m_frame, segs=8)
        add_cyl((0.50, sy * 0.19, 0.82), (0.54, sy * 0.19, 0.82), 0.020, m_amber, segs=14)
        add_cyl((-0.90, sy * 0.10, 0.60), (-0.90, sy * 0.17, 0.60), 0.006, m_frame, segs=8)
        add_cyl((-0.92, sy * 0.17, 0.60), (-0.88, sy * 0.17, 0.60), 0.019, m_amber, segs=14)

    # Rounded central oval airbox housing right behind the upright engine cylinder
    add_cyl((-0.17, -0.135, 0.59), (-0.17, 0.135, 0.59), 0.118, m_frame, segs=24, name="Airbox")

    # Upright J-series single-cylinder engine + dense 11-fin barrel + sculpted crankcase
    add_box((0.08, 0.0, 0.35), (0.37, 0.24, 0.23), m_chrome, bevel=0.055, name="Crankcase")
    add_cyl((0.12, -0.150, 0.35), (0.12, 0.150, 0.35), 0.105, m_chrome, name="ClutchCover")
    add_cyl((-0.02, -0.135, 0.36), (-0.02, 0.135, 0.36), 0.084, m_chrome, name="GearboxCover")
    add_box((0.11, 0.0, 0.56), (0.19, 0.17, 0.25), m_frame, bevel=0.02, name="CylinderCore")
    for k in range(11):
        fz = 0.455 + k * 0.021
        add_box((0.11, 0.0, fz), (0.25, 0.24, 0.007), m_chrome, name=f"Fin_{k}")
    add_box((0.11, 0.0, 0.705), (0.22, 0.19, 0.068), m_chrome, bevel=0.028, name="ValveCover")

    # Tightly hugging sweeping exhaust header -> socket_exhaust (-0.18, -0.18, 0.24)
    add_tube(
        [(0.22, -0.04, 0.62), (0.31, -0.11, 0.52), (0.30, -0.16, 0.32), (0.12, -0.18, 0.24), (-0.18, -0.18, 0.24)],
        [0.023] * 5, m_chrome, name="ExhaustHeader",
    )
    add_cyl((-0.16, -0.18, 0.24), (-0.20, -0.18, 0.24), 0.030, m_chrome, segs=18, name="ExhaustCollar")
    add_tube(
        [(0.02, -0.155, 0.33), (-0.05, -0.21, 0.31), (-0.14, -0.21, 0.42)],
        [0.009, 0.009, 0.011], m_chrome, segs=10, name="Kickstart",
    )
    add_cyl((-0.12, 0.14, 0.22), (-0.36, 0.17, 0.19), 0.009, m_frame, segs=8, name="SideStand")

    # Tight-hugging deep valanced vintage fenders (~3cm tire clearance!)
    add_fender(0.695, 0.350, 0.382, 0.150, 12.0, 192.0, m_fender, valance=0.052, name="FrontFender")
    add_fender(-0.695, 0.335, 0.368, 0.172, 20.0, 194.0, m_fender, valance=0.058, name="RearFender")

    # Brake calipers, rear number plate, tail lamp & pillion grab rail
    add_box((0.61, 0.062, 0.43), (0.07, 0.04, 0.09), m_frame, bevel=0.008, name="FrontCaliper")
    add_box((-0.61, 0.062, 0.42), (0.06, 0.036, 0.075), m_frame, bevel=0.008, name="RearCaliper")
    add_box((-1.03, 0.0, 0.48), (0.012, 0.19, 0.10), m_frame, rot=(0.0, 0.30, 0.0), bevel=0.004, name="NumberPlate")
    add_cyl((-0.99, 0.0, 0.57), (-1.05, 0.0, 0.57), 0.044, m_red, name="TailLamp")
    add_cyl((-0.95, 0.0, 0.57), (-1.00, 0.0, 0.57), 0.050, m_fender, name="TailHousing")
    # Classic Indian side rear stay rails
    for sy in (-1.0, 1.0):
        add_tube(
            [(-0.56, sy * 0.13, 0.65), (-0.70, sy * 0.145, 0.54), (-0.82, sy * 0.135, 0.48)],
            [0.008] * 3, m_frame, segs=8,
        )

    export_fbx("SM_Classic350_Base")


def build_tank():
    clear_scene()
    # Keep Mat_Tank as slot 0 so BikePawn paint overrides leave ribbed rubber pads & cap intact
    tank_obj = add_sculpted_tank(get_mat("Mat_Tank", (0.04, 0.042, 0.048, 1.0), metallic=0.35, roughness=0.40))
    m_pad = get_mat("Mat_Rubber", (0.03, 0.03, 0.034, 1.0), metallic=0.0, roughness=0.88)
    m_cap = get_mat("Mat_Chrome", (0.90, 0.91, 0.94, 1.0), metallic=0.98, roughness=0.08)
    for sy in (-1.0, 1.0):
        add_box((-0.10, sy * 0.155, 0.015), (0.19, 0.022, 0.082), m_pad, rot=(0.0, -0.10, sy * -0.18), bevel=0.010, name=f"KneePad_{sy}")
        for r in range(4):
            rz = -0.012 + r * 0.018
            add_box((-0.10, sy * 0.168, rz), (0.17, 0.008, 0.008), m_pad, rot=(0.0, -0.10, sy * -0.18), bevel=0.002)
    add_cyl((0.06, 0.0, 0.148), (0.06, 0.0, 0.168), 0.038, m_cap, segs=20, name="FuelCap")
    bpy.context.view_layer.objects.active = tank_obj
    export_fbx("SM_Classic350_Tank")


def build_exhausts():
    for name, pts, rads, mat_args in [
        (
            "SM_Exh_StockPeashooter",
            [(0, 0, 0), (-0.26, 0, 0.008), (-0.54, 0, 0.018), (-0.78, 0, 0.024), (-0.90, 0, 0.024)],
            [0.024, 0.034, 0.046, 0.042, 0.024],
            ((0.88, 0.89, 0.92, 1.0), 0.98, 0.10),
        ),
        (
            "SM_Exh_RedRooster",
            [(0, 0, 0), (-0.22, 0, 0.018), (-0.70, 0, 0.055), (-0.76, 0, 0.060)],
            [0.025, 0.048, 0.052, 0.044],
            ((0.76, 0.78, 0.82, 1.0), 0.96, 0.18),
        ),
        (
            "SM_Exh_AEW",
            [(0, 0, 0), (-0.24, 0, 0.012), (-0.72, 0, 0.040)],
            [0.024, 0.036, 0.058],
            ((0.90, 0.90, 0.93, 1.0), 0.98, 0.11),
        ),
        (
            "SM_Exh_ShortBottle",
            [(0, 0, 0), (-0.18, 0, 0.012), (-0.42, 0, 0.024)],
            [0.024, 0.042, 0.044],
            ((0.10, 0.10, 0.12, 1.0), 0.65, 0.35),
        ),
    ]:
        clear_scene()
        m = get_mat("Mat_Exhaust", *mat_args)
        add_tube(pts, rads, m, segs=24, name=name)
        export_fbx(name)


def build_handlebars():
    for name, pts, mat_args in [
        (
            "SM_HB_StockTouring",
            [(-0.09, -0.39, 0.11), (-0.02, -0.24, 0.12), (0.02, -0.10, 0.04), (0.02, 0.10, 0.04), (-0.02, 0.24, 0.12), (-0.09, 0.39, 0.11)],
            ((0.88, 0.89, 0.92, 1.0), 0.98, 0.10),
        ),
        (
            "SM_HB_ApeHanger",
            [(-0.08, -0.38, 0.28), (0.00, -0.26, 0.27), (0.02, -0.11, 0.04), (0.02, 0.11, 0.04), (0.00, 0.26, 0.27), (-0.08, 0.38, 0.28)],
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
        m_grip = get_mat("Mat_Grip", (0.045, 0.045, 0.048, 1.0), 0.0, 0.85)
        add_tube(pts, [0.013] * len(pts), m, name=name)
        add_cyl(pts[0], pts[1], 0.019, m_grip, name="GripR")
        add_cyl(pts[-1], pts[-2], 0.019, m_grip, name="GripL")
        export_fbx(name)


def build_seats():
    # Stock split seat — contoured scooped rider saddle kissing tank + tucked pillion
    clear_scene()
    m_blk = get_mat("Mat_Seat", (0.045, 0.045, 0.05, 1.0), 0.0, 0.72)
    m_pan = get_mat("Mat_Frame", (0.04, 0.045, 0.05, 1.0), 0.4, 0.45)
    add_contoured_saddle(-0.20, 0.16, 0.29, -0.01, 0.068, 0.042, m_blk, name="RiderSaddle")
    add_contoured_saddle(-0.52, -0.23, 0.23, -0.02, 0.058, 0.018, m_blk, name="PillionSaddle")
    add_box((-0.02, 0.0, -0.02), (0.32, 0.23, 0.02), m_pan, bevel=0.005, name="Pan")
    export_fbx("SM_Seat_StockSplit")

    # Brown tan touring seat
    clear_scene()
    m_tan = get_mat("Mat_Seat", (0.34, 0.16, 0.06, 1.0), 0.0, 0.66)
    m_pan = get_mat("Mat_Frame", (0.04, 0.045, 0.05, 1.0), 0.4, 0.45)
    add_contoured_saddle(-0.21, 0.16, 0.33, -0.01, 0.082, 0.048, m_tan, name="TourRider")
    add_contoured_saddle(-0.54, -0.23, 0.27, -0.02, 0.072, 0.022, m_tan, name="TourPillion")
    add_box((-0.02, 0.0, -0.02), (0.34, 0.27, 0.02), m_pan, bevel=0.005, name="Pan")
    export_fbx("SM_Seat_TouringTan")

    # Stealth-Black style solo sprung saddle (matches reference photo!)
    clear_scene()
    m_blk = get_mat("Mat_Seat", (0.045, 0.045, 0.05, 1.0), 0.0, 0.72)
    m_chr = get_mat("Mat_Spring", (0.85, 0.86, 0.90, 1.0), 0.95, 0.15)
    add_contoured_saddle(-0.22, 0.16, 0.30, -0.01, 0.068, 0.052, m_blk, name="SoloSaddle")
    for sy in (-0.078, 0.078):
        add_cyl((-0.12, sy, -0.05), (-0.12, sy, 0.01), 0.020, m_chr, segs=12)
    export_fbx("SM_Seat_SingleBobber")


def build_wheels():
    for fname, outer_r, rim_r, tire_w, style, rim_args in [
        ("SM_FW_Spoke19", 0.350, 0.242, 0.105, "spoke", ((0.88, 0.89, 0.92, 1.0), 0.98, 0.11)),
        ("SM_FW_AlloyBlack19", 0.350, 0.242, 0.105, "alloy", ((0.055, 0.058, 0.066, 1.0), 0.72, 0.30)),
        ("SM_RW_Spoke18", 0.335, 0.228, 0.125, "spoke", ((0.88, 0.89, 0.92, 1.0), 0.98, 0.11)),
        ("SM_RW_AlloyBlack18", 0.335, 0.228, 0.125, "alloy", ((0.055, 0.058, 0.066, 1.0), 0.72, 0.30)),
    ]:
        clear_scene()
        m_tire = get_mat("Mat_Tire", (0.04, 0.04, 0.045, 1.0), 0.0, 0.86)
        m_rim = get_mat("Mat_WheelRim", *rim_args)
        add_wheel(outer_r, rim_r, tire_w, style, m_tire, m_rim)
        export_fbx(fname)


def build_guards_and_accessories():
    clear_scene()
    m_chrome = get_mat("Mat_Chrome", (0.88, 0.89, 0.92, 1.0), 0.98, 0.10)
    for sy in (-1.0, 1.0):
        add_tube(
            [(0.02, sy * 0.08, 0.14), (0.04, sy * 0.36, 0.13), (0.02, sy * 0.42, -0.02), (0.0, sy * 0.32, -0.14), (-0.02, sy * 0.08, -0.11)],
            [0.017] * 5, m_chrome,
        )
    export_fbx("SM_Guard_ButterflyChrome")

    clear_scene()
    m_black = get_mat("Mat_BlackMetal", (0.06, 0.065, 0.075, 1.0), 0.60, 0.42)
    for sy in (-1.0, 1.0):
        add_tube(
            [(0.04, sy * 0.09, 0.20), (0.06, sy * 0.41, 0.20), (0.04, sy * 0.43, -0.04), (0.00, sy * 0.35, -0.16), (-0.02, sy * 0.09, -0.13)],
            [0.020] * 5, m_black,
        )
        add_cyl((0.06, sy * 0.43, 0.10), (0.06, sy * 0.47, 0.10), 0.024, m_black)
    export_fbx("SM_Guard_ZanaTouring")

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
            ring.append(bm.verts.new((xr - 0.07 * (tx * tx), tx * w, z)))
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

    clear_scene()
    m_chrome = get_mat("Mat_Chrome", (0.88, 0.89, 0.92, 1.0), 0.98, 0.10)
    for sy in (-1.0, 1.0):
        add_tube([(-0.02, sy * 0.26, -0.02), (-0.02, sy * 0.36, 0.12)], [0.006, 0.006], m_chrome)
        add_cyl((-0.025, sy * 0.36, 0.12), (-0.005, sy * 0.36, 0.12), 0.052, m_chrome)
    export_fbx("SM_Mir_StockChrome")

    clear_scene()
    m_black = get_mat("Mat_BlackMetal", (0.06, 0.065, 0.075, 1.0), 0.60, 0.42)
    for sy in (-1.0, 1.0):
        add_tube([(-0.09, sy * 0.39, -0.10), (-0.09, sy * 0.45, -0.05)], [0.007, 0.007], m_black)
        add_cyl((-0.095, sy * 0.45, -0.04), (-0.075, sy * 0.45, -0.04), 0.048, m_black)
    export_fbx("SM_Mir_BarEndBlack")

    clear_scene()
    m_chrome = get_mat("Mat_Chrome", (0.88, 0.89, 0.92, 1.0), 0.98, 0.10)
    m_warm = get_mat("Mat_Lens", (1.0, 0.92, 0.72, 1.0), 0.0, 0.12)
    add_cyl((-0.08, 0.0, 0.0), (0.05, 0.0, 0.0), 0.108, m_chrome, segs=28)
    add_cyl((0.045, 0.0, 0.0), (0.062, 0.0, 0.0), 0.090, m_warm, segs=28)
    add_fender(0.05, 0.0, 0.114, 0.145, 25.0, 155.0, m_chrome, valance=0.025)
    export_fbx("SM_HL_StockHalogen")

    clear_scene()
    m_black = get_mat("Mat_BlackMetal", (0.06, 0.065, 0.075, 1.0), 0.60, 0.42)
    m_led = get_mat("Mat_Lens", (0.92, 0.97, 1.0, 1.0), 0.0, 0.08)
    add_cyl((-0.08, 0.0, 0.0), (0.055, 0.0, 0.0), 0.108, m_black, segs=28)
    add_cyl((0.048, 0.0, 0.0), (0.064, 0.0, 0.0), 0.088, m_led, segs=28)
    add_box((0.070, 0.0, 0.0), (0.008, 0.19, 0.012), m_black, rot=(0.785, 0.0, 0.0))
    add_box((0.070, 0.0, 0.0), (0.008, 0.19, 0.012), m_black, rot=(-0.785, 0.0, 0.0))
    export_fbx("SM_HL_LedGrillBlack")

    clear_scene()
    m_alu = get_mat("Mat_Aluminum", (0.72, 0.74, 0.77, 1.0), 0.88, 0.28)
    m_black = get_mat("Mat_BlackMetal", (0.06, 0.065, 0.075, 1.0), 0.60, 0.42)
    for sy in (-1.0, 1.0):
        add_box((0.0, sy * 0.29, -0.02), (0.42, 0.22, 0.34), m_alu, bevel=0.018)
        add_box((0.0, sy * 0.29, 0.155), (0.43, 0.23, 0.03), m_black, bevel=0.008)
        add_cyl((0.12, sy * 0.12, 0.04), (0.12, sy * 0.20, 0.04), 0.010, m_black)
        add_cyl((-0.12, sy * 0.12, 0.04), (-0.12, sy * 0.20, 0.04), 0.010, m_black)
    export_fbx("SM_Pan_LadakhAluminum")

    clear_scene()
    m_alu = get_mat("Mat_Aluminum", (0.72, 0.74, 0.77, 1.0), 0.88, 0.28)
    add_box((0.0, 0.0, 0.0), (0.34, 0.22, 0.018), m_alu, bevel=0.006)
    add_box((0.19, 0.0, 0.06), (0.16, 0.22, 0.018), m_alu, rot=(0.0, -0.78, 0.0), bevel=0.006)
    export_fbx("SM_Bash_Aluminum")


def build_garage_studio():
    """Open-front concrete Indian custom bike workshop backdrop."""
    clear_scene()
    m_wall = get_mat("Mat_Wall", (0.14, 0.145, 0.155, 1.0), 0.02, 0.88)
    m_steel = get_mat("Mat_Steel", (0.055, 0.06, 0.068, 1.0), 0.72, 0.44)
    m_wood = get_mat("Mat_Wood", (0.26, 0.15, 0.08, 1.0), 0.0, 0.76)
    m_red = get_mat("Mat_ToolRed", (0.58, 0.07, 0.06, 1.0), 0.25, 0.34)
    m_lamp = get_mat("Mat_ShopLamp", (1.0, 0.94, 0.82, 1.0), 0.0, 0.15)
    m_tire = get_mat("Mat_Tire", (0.04, 0.04, 0.045, 1.0), 0.0, 0.88)

    add_box((-4.60, 0.0, 1.95), (0.24, 9.6, 3.9), m_wall, name="BackWall")
    add_box((0.0, 4.70, 1.95), (9.4, 0.24, 3.9), m_wall, name="SideWall")
    for px, py in [(-4.44, -4.50), (-4.44, -1.50), (-4.44, 1.50), (-4.44, 4.50), (-1.50, 4.54), (1.50, 4.54), (4.45, 4.54)]:
        add_box((px, py, 1.95), (0.20, 0.20, 3.9), m_steel, name="Pillar")
    for bx in (-3.0, -0.8, 1.4):
        add_box((bx, 0.0, 3.80), (0.18, 9.5, 0.18), m_steel, name="Truss")
    for ly in (-1.2, 1.2):
        add_box((-0.4, ly, 3.65), (2.2, 0.14, 0.06), m_lamp, name="LightBar")
    add_box((-3.95, 1.4, 0.88), (0.85, 2.6, 0.08), m_wood, bevel=0.01, name="BenchTop")
    for lx, ly in [(-4.30, 0.2), (-4.30, 2.6), (-3.60, 0.2), (-3.60, 2.6)]:
        add_box((lx, ly, 0.42), (0.08, 0.08, 0.84), m_steel, name="BenchLeg")
    add_box((-3.95, -0.85, 0.48), (0.62, 1.15, 0.96), m_red, bevel=0.018, name="ToolChest")
    for iz in range(3):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.29, minor_radius=0.085, major_segments=28, minor_segments=12,
            location=(-3.85, 3.65, 0.085 + iz * 0.17),
        )
        _finish(bpy.context.active_object, m_tire, smooth=True)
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
    print(f"Done generating re-sculpted Classic 350 meshes into {OUT_DIR}")


if __name__ == "__main__":
    main()
