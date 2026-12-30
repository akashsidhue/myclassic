"""Generate modular 3D Royal Enfield Classic 350 (J-series) FBX meshes matching factory silhouette.

Run headless via Blender:
  blender --background --python scripts/generate_classic350_fbx.py

Set MYCLASSIC_RENDER_PREVIEW=1 to render assembled side / 3/4 / front + photo-overlay comparison PNGs.
Coordinates in Blender: meters, +X forward, +Y left, +Z up, ground Z=0, wheelbase ±0.695 m.
FBX export rule (D-020 / myclassic-checks #1): apply_unit_scale=False, FBX_SCALE_NONE.
"""

import math
import os
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

OUT_DIR = Path(__file__).resolve().parents[1] / "Art" / "classic_350"
OUT_DIR.mkdir(parents=True, exist_ok=True)
REF_PHOTO = Path(r"C:\Users\supar\.gemini\antigravity\brain\4ece200c-ba2b-463f-9fd7-118bff887106\.user_uploaded\media_1798397241298_66965667.png")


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


def add_tube(points, radii, mat, segs=18, name="Tube", cap=True):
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
            # Outward winding for (side, up, tangent) right-handed frame.
            bm.faces.new((r0[s], r1[s], r1[ns], r0[ns]))
    if cap:
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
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
        mod.segments = 3
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return _finish(obj, mat, smooth=bevel > 0.0)


def add_sphere(center, scale, mat, rot=(0.0, 0.0, 0.0), segs=24, rings=16, name="Sphere"):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=1.0, location=center, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _finish(obj, mat, smooth=True)


def add_cyl(p0, p1, radius, mat, segs=22, name="Cyl"):
    return add_tube([p0, p1], [radius, radius], mat, segs=segs, name=name)


def add_fender(cx, cz, radius, width, start_deg, end_deg, mat, valance=0.052, name="Fender"):
    """Crisp slim steel mudguard matching exact factory wheel clearance & reveal."""
    bm = bmesh.new()
    steps = 40
    prof_segs = 14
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
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.008)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return _finish(obj, mat, smooth=True)


def add_tri_side_cover(sy, mat):
    """Iconic Classic 350 sculpted rounded-triangular toolbox cover bridging airbox to rear shock."""
    bm = bmesh.new()
    pts_xz = [
        (-0.26, 0.72),
        (-0.44, 0.69),
        (-0.56, 0.60),
        (-0.52, 0.45),
        (-0.37, 0.40),
        (-0.24, 0.48),
    ]
    y_in = sy * 0.064
    y_out = sy * 0.150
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
    mod.width = 0.028
    mod.segments = 4
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return _finish(obj, mat, smooth=True)


def add_coil_shock(p_top, p_bot, mat_body, mat_coil, turns=10, name="Shock"):
    """Real helical coil spring wrapped tightly around emulsion shock damper."""
    p0, p1 = Vector(p_top), Vector(p_bot)
    add_cyl(p0, p1, 0.016, mat_body, segs=14, name=f"{name}_Damper")
    add_cyl(p0, p0.lerp(p1, 0.16), 0.025, mat_body, segs=14, name=f"{name}_Cap")
    axis = (p1 - p0).normalized()
    side = axis.cross(Vector((0, 1, 0))).normalized()
    up = side.cross(axis).normalized()
    pts = []
    steps = turns * 10
    for i in range(steps + 1):
        t = 0.16 + 0.72 * (i / steps)
        ang = 2.0 * math.pi * turns * (i / steps)
        center = p0.lerp(p1, t)
        pts.append(center + (side * math.cos(ang) + up * math.sin(ang)) * 0.026)
    add_tube(pts, [0.0052] * len(pts), mat_coil, segs=6, name=f"{name}_Coil")


def add_contoured_saddle(x_start, x_end, width, base_z, height, lip_h, mat, name="Saddle", stitch_mat=None):
    """Low, wide, deeply dished Classic 350 saddle perched flush over the frame rail (local to socket_seat)."""
    bm = bmesh.new()
    u_steps = 24
    v_steps = 16
    rings = []
    for i in range(u_steps + 1):
        t = i / u_steps  # 0 rear -> 1 front
        x = x_start + t * (x_end - x_start)
        w = width * (0.44 + 0.56 * math.sin(min(1.0, (1.0 - t) * 1.10) * math.pi * 0.68 + 0.28))
        top = base_z + height * (0.78 + 0.22 * math.cos((t - 0.50) * math.pi))
        if t < 0.30:
            top += lip_h * ((1.0 - t / 0.30) ** 1.4)
        elif t > 0.76:
            top += lip_h * 0.22 * ((t - 0.76) / 0.24)
        bot = base_z - 0.018 * math.sin(t * math.pi)
        ring = []
        for j in range(v_steps):
            a = 2.0 * math.pi * j / v_steps
            sy = math.sin(a)
            cz = math.cos(a)
            z = 0.5 * (top + bot) + 0.5 * (top - bot) * (cz if cz > 0 else cz * 0.85)
            y = w * 0.5 * sy
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for i in range(u_steps):
        for j in range(v_steps):
            nj = (j + 1) % v_steps
            bm.faces.new((rings[i][j], rings[i + 1][j], rings[i + 1][nj], rings[i][nj]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    _finish(obj, mat, smooth=True)
    if stitch_mat:
        pts_l, pts_r = [], []
        sy = 0.78
        cz = math.sqrt(1.0 - sy * sy)
        for i in range(2, u_steps - 1):
            t = i / u_steps
            x = x_start + t * (x_end - x_start)
            w = width * (0.44 + 0.56 * math.sin(min(1.0, (1.0 - t) * 1.10) * math.pi * 0.68 + 0.28))
            top = base_z + height * (0.78 + 0.22 * math.cos((t - 0.50) * math.pi))
            if t < 0.30:
                top += lip_h * ((1.0 - t / 0.30) ** 1.4)
            elif t > 0.76:
                top += lip_h * 0.22 * ((t - 0.76) / 0.24)
            bot = base_z - 0.018 * math.sin(t * math.pi)
            hy = 0.5 * w
            hz = 0.5 * (top - bot)
            # Seat bead on exact saddle ellipse surface so piping never buries or floats at rear corner.
            ny, nz = sy / hy, cz / hz
            nlen = math.hypot(ny, nz)
            off = 0.0014
            py = hy * sy + (ny / nlen) * off
            pz = 0.5 * (top + bot) + hz * cz + (nz / nlen) * off
            pts_l.append((x, py, pz))
            pts_r.append((x, -py, pz))
        add_tube(pts_l, [0.0032] * len(pts_l), stitch_mat, segs=6, name=f"{name}_PipingL")
        add_tube(pts_r, [0.0032] * len(pts_r), stitch_mat, segs=6, name=f"{name}_PipingR")
    return obj


def _tank_smoothstep(e0: float, e1: float, x: float) -> float:
    t = 0.0 if e1 == e0 else max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def tank_surface_y(x_local: float, z_local: float) -> float:
    """Exact shared surface half-width of add_sculpted_tank() (smoothstep tuck, zero cliff!)."""
    t = max(0.02, min(0.98, (x_local + 0.34) / 0.66))
    width = 0.075 + 0.145 * math.sin(math.pow(t, 0.72) * math.pi)
    top_z = -0.045 + 0.185 * math.sin(math.pow(t, 0.66) * math.pi * 0.96) + 0.015 * t
    bot_z = -0.118 - 0.042 * math.sin(math.pow(t, 0.75) * math.pi)
    cz = 0.5 * (top_z + bot_z)
    hz = max(0.022, 0.5 * (top_z - bot_z))
    rel_z = max(-0.92, min(1.0, (z_local - cz) / hz))
    ratio = abs(rel_z) / (1.0 if rel_z >= 0.0 else 0.92)
    cz_p = math.copysign(math.pow(min(1.0, ratio), 1.0 / 0.78), rel_z)
    sy = math.sqrt(max(0.0, 1.0 - cz_p * cz_p))
    tuck_t = 1.0 - _tank_smoothstep(0.34, 0.50, t)
    tuck_z = 1.0 - _tank_smoothstep(-0.10, 0.25, cz_p)
    tuck = 1.0 - 0.14 * tuck_t * tuck_z
    return width * sy * tuck


def add_sculpted_tank(mat):
    """Deep, bulbous, rounded Classic 350 teardrop tank hugging the engine head (local to socket_tank=(0.16,0,0.84))."""
    bm = bmesh.new()
    u_steps = 36
    v_steps = 28
    rings = []
    for i in range(u_steps + 1):
        t = i / u_steps  # 0 rear (kisses seat waist) -> 1 front (hugs tall casquette)
        x = -0.34 + t * 0.66
        # Fat muscular shoulders in front, tapers cleanly toward seat
        width = 0.075 + 0.145 * math.sin(math.pow(t, 0.72) * math.pi)
        top_z = -0.045 + 0.185 * math.sin(math.pow(t, 0.66) * math.pi * 0.96) + 0.015 * t
        bot_z = -0.118 - 0.042 * math.sin(math.pow(t, 0.75) * math.pi)
        cz = 0.5 * (top_z + bot_z)
        hz = max(0.022, 0.5 * (top_z - bot_z))
        tuck_t = 1.0 - _tank_smoothstep(0.34, 0.50, t)
        ring = []
        for j in range(v_steps):
            ang = 2.0 * math.pi * j / v_steps
            sy = math.sin(ang)
            cz_p = math.cos(ang)
            # Round full crown + smoothstep-tucked bottom wrapping engine backbone (no 30 mm step cliff!)
            z_off = hz * (math.pow(abs(cz_p), 0.78) * (1.0 if cz_p >= 0 else -0.92))
            tuck_z = 1.0 - _tank_smoothstep(-0.10, 0.25, cz_p)
            tuck = 1.0 - 0.14 * tuck_t * tuck_z
            y_off = width * sy * tuck
            ring.append(bm.verts.new((x, y_off, cz + z_off)))
        rings.append(ring)
    for i in range(u_steps):
        for j in range(v_steps):
            nj = (j + 1) % v_steps
            bm.faces.new((rings[i][j], rings[i + 1][j], rings[i + 1][nj], rings[i][nj]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    mesh = bpy.data.meshes.new("TeardropTank")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("TeardropTank", mesh)
    bpy.context.collection.objects.link(obj)
    return _finish(obj, mat, smooth=True)


def add_disc_ring(r_outer, r_inner, thickness, y_off, mat, segs=44, name="DiscRing", cx=0.0, cz=0.0):
    """Exact vertical XZ-plane flat machined brake rotor/sprocket ring."""
    bm = bmesh.new()
    y0, y1 = y_off - thickness * 0.5, y_off + thickness * 0.5
    o0, i0, o1, i1 = [], [], [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        o0.append(bm.verts.new((cx + ca * r_outer, y0, cz + sa * r_outer)))
        i0.append(bm.verts.new((cx + ca * r_inner, y0, cz + sa * r_inner)))
        o1.append(bm.verts.new((cx + ca * r_outer, y1, cz + sa * r_outer)))
        i1.append(bm.verts.new((cx + ca * r_inner, y1, cz + sa * r_inner)))
    for k in range(segs):
        nk = (k + 1) % segs
        bm.faces.new((i0[k], o0[k], o0[nk], i0[nk]))
        bm.faces.new((o1[k], i1[k], i1[nk], o1[nk]))
        bm.faces.new((o0[k], o1[k], o1[nk], o0[nk]))
        bm.faces.new((i1[k], i0[k], i0[nk], i1[nk]))
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    # Sharp flat faces prevent pillow-shaded "donut" appearance on thin sprockets & brake rotors.
    return _finish(obj, mat, smooth=False)


def add_wheel(outer_r, rim_r, tire_w, spoke_style, mat_tire, mat_rim):
    """Slimmer factory 100/90-19 & 120/80-18 tire proportions with crisp 300/270mm rotors."""
    # Exact low-profile road tire aspect ratio (fixes puffy tractor donut look!)
    minor_r = (outer_r - rim_r) * 0.50
    major_r = outer_r - minor_r
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_r, minor_radius=minor_r, major_segments=56, minor_segments=22,
        location=(0, 0, 0), rotation=(math.pi * 0.5, 0, 0),
    )
    tire = bpy.context.active_object
    tire.scale = (1.0, 1.0, (tire_w * 0.5) / minor_r)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    _finish(tire, mat_tire, smooth=True)

    # Crisp rim barrel
    bpy.ops.mesh.primitive_torus_add(
        major_radius=rim_r, minor_radius=0.015, major_segments=52, minor_segments=14,
        location=(0, 0, 0), rotation=(math.pi * 0.5, 0, 0),
    )
    rim = bpy.context.active_object
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    _finish(rim, mat_rim, smooth=True)

    m_rotor = get_mat("Mat_Rotor", (0.78, 0.80, 0.84, 1.0), metallic=0.96, roughness=0.22)
    m_abs = get_mat("Mat_AbsCarrier", (0.04, 0.042, 0.048, 1.0), metallic=0.65, roughness=0.38)
    add_cyl((0, -0.056, 0), (0, 0.056, 0), 0.048, mat_rim, segs=22, name="Hub")
    disc_r = 0.150 if outer_r >= 0.340 else 0.135  # Factory 300mm front / 270mm rear
    add_disc_ring(disc_r, disc_r - 0.032, 0.006, -0.058, m_rotor, segs=44, name="BrakeRotor")
    add_disc_ring(disc_r * 0.64, disc_r * 0.54, 0.008, -0.058, m_abs, segs=36, name="AbsToneRing")
    for k in range(6):
        a = 2.0 * math.pi * k / 6.0
        add_cyl(
            (math.cos(a) * 0.044, -0.058, math.sin(a) * 0.044),
            (math.cos(a + 0.22) * (disc_r - 0.030), -0.058, math.sin(a + 0.22) * (disc_r - 0.030)),
            0.008, m_abs, segs=6,
        )

    if spoke_style == "spoke":
        for i in range(36):
            a = 2.0 * math.pi * i / 36.0
            y_hub = 0.038 if i % 2 == 0 else -0.038
            b = a + (0.28 if i % 2 == 0 else -0.28)
            add_cyl(
                (math.cos(a) * 0.046, y_hub, math.sin(a) * 0.046),
                (math.cos(b) * (rim_r - 0.004), 0.0, math.sin(b) * (rim_r - 0.004)),
                0.0030, mat_rim, segs=6, name=f"Spoke_{i}",
            )
    else:
        for i in range(10):
            a = 2.0 * math.pi * i / 10.0
            add_tube(
                [
                    (math.cos(a) * 0.044, 0.0, math.sin(a) * 0.044),
                    (math.cos(a) * (rim_r * 0.56), 0.0, math.sin(a) * (rim_r * 0.56)),
                    (math.cos(a) * (rim_r - 0.004), 0.0, math.sin(a) * (rim_r - 0.004)),
                ],
                [0.015, 0.011, 0.015], mat_rim, segs=8, name=f"AlloySpoke_{i}",
            )


def export_fbx(filename: str, keep_world_origin: bool = False):
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=keep_world_origin, rotation=False, scale=True)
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
    m_frame = get_mat("Mat_Frame", (0.030, 0.032, 0.036, 1.0), metallic=0.40, roughness=0.44)
    m_engine = get_mat("Mat_EngineBlack", (0.042, 0.044, 0.048, 1.0), metallic=0.48, roughness=0.48)
    m_pipe = get_mat("Mat_ExhaustPipe", (0.038, 0.040, 0.044, 1.0), metallic=0.52, roughness=0.42)
    m_fender = get_mat("Mat_Fender", (0.032, 0.034, 0.038, 1.0), metallic=0.38, roughness=0.34)
    m_chrome = get_mat("Mat_Chrome", (0.86, 0.87, 0.90, 1.0), metallic=0.98, roughness=0.14)
    m_red = get_mat("Mat_TailRed", (0.82, 0.04, 0.04, 1.0), metallic=0.10, roughness=0.22)
    m_amber = get_mat("Mat_Amber", (0.95, 0.44, 0.03, 1.0), metallic=0.05, roughness=0.20)

    # Steering head + spine backbone pulled -0.07m to match photo overlay exactly
    add_cyl((0.36, 0.0, 0.80), (0.42, 0.0, 1.00), 0.038, m_frame, name="SteeringHead")
    add_cyl((0.40, 0.0, 0.92), (-0.22, 0.0, 0.72), 0.036, m_frame, name="Backbone")

    for sy in (-1.0, 1.0):
        # Twin downtube cradle hugging closely behind front wheel & under flat belly
        add_tube(
            [
                (0.38, sy * 0.055, 0.86),
                (0.24, sy * 0.102, 0.49),
                (0.15, sy * 0.105, 0.225),
                (-0.20, sy * 0.105, 0.220),
                (-0.24, sy * 0.105, 0.48),
            ],
            [0.021] * 5, m_frame, name=f"Cradle_{sy}",
        )
        # Smooth sloped rear subframe triangle (kills sharp boxy shelf under seats!)
        add_tube(
            [(-0.22, sy * 0.102, 0.72), (-0.42, sy * 0.108, 0.705), (-0.58, sy * 0.112, 0.68), (-0.78, sy * 0.110, 0.64)],
            [0.019] * 4, m_frame, name=f"Subframe_{sy}",
        )
        add_cyl((-0.24, sy * 0.105, 0.44), (-0.56, sy * 0.112, 0.68), 0.016, m_frame, name=f"SubframeBrace_{sy}")
        # Swingarm (slimmed & outboard on left so chain/sprocket are clearly visible without hitting Shock_L at y=0.145).
        sw_y = 0.125 if sy > 0 else -0.112
        sw_r = 0.015 if sy > 0 else 0.022
        add_cyl((-0.20, sw_y, 0.345), (-0.695, sw_y, 0.335), sw_r, m_frame, name=f"Swingarm_{sy}")
        add_coil_shock((-0.535, sy * 0.145, 0.68), (-0.665, sy * 0.145, 0.365), m_frame, m_frame, turns=10, name=f"Shock_{sy}")
        # Footpeg + sculpted teardrop side toolbox + rear fender guard hoop
        add_cyl((0.02, sy * 0.14, 0.280), (0.02, sy * 0.26, 0.280), 0.015, m_frame, name=f"Footpeg_{sy}")
        add_tri_side_cover(sy, m_fender)
        add_tube(
            [(-0.56, sy * 0.135, 0.70), (-0.78, sy * 0.145, 0.72), (-0.94, sy * 0.138, 0.57), (-0.72, sy * 0.138, 0.44), (-0.54, sy * 0.132, 0.39)],
            [0.008] * 5, m_frame, segs=10,
        )
        # Rear dark indicator housing with inset amber lens (front indicators live on SM_Classic350_FrontFork).
        add_cyl((-0.98, sy * 0.10, 0.625), (-0.98, sy * 0.170, 0.625), 0.006, m_frame, segs=8)
        add_cyl((-0.960, sy * 0.170, 0.625), (-0.996, sy * 0.170, 0.625), 0.021, m_fender, segs=16)
        add_cyl((-0.994, sy * 0.170, 0.625), (-1.006, sy * 0.170, 0.625), 0.016, m_amber, segs=16)

    # Left-side mechanical detail: oiled steel 36-tooth sprocket & gunmetal chain inboard at y=0.096.
    m_sprocket = get_mat("Mat_Sprocket", (0.20, 0.20, 0.22, 1.0), metallic=0.88, roughness=0.42)
    m_chain = get_mat("Mat_Chain", (0.10, 0.10, 0.11, 1.0), metallic=0.80, roughness=0.48)
    add_disc_ring(0.098, 0.042, 0.007, 0.096, m_sprocket, segs=36, name="RearSprocket", cx=-0.695, cz=0.335)
    for ti in range(36):
        ta = 2.0 * math.pi * ti / 36.0
        tx = -0.695 + math.cos(ta) * 0.1025
        tz = 0.335 + math.sin(ta) * 0.1025
        add_box((tx, 0.096, tz), (0.009, 0.007, 0.008), m_sprocket, rot=(0.0, -ta, 0.0), name=f"SprocketTooth_{ti}")
    for b in range(6):
        ba = 2.0 * math.pi * b / 6.0
        add_cyl(
            (-0.695 + math.cos(ba) * 0.062, 0.089, 0.335 + math.sin(ba) * 0.062),
            (-0.695 + math.cos(ba) * 0.062, 0.103, 0.335 + math.sin(ba) * 0.062),
            0.006, m_frame, segs=6,
        )
    # Curved chain guard raised to clear 36-tooth r_tip=0.107 (z_top=0.442 -> guard z=0.470/0.452).
    add_tube(
        [(-0.18, 0.098, 0.390), (-0.42, 0.098, 0.432), (-0.64, 0.098, 0.470), (-0.75, 0.098, 0.452), (-0.79, 0.098, 0.382)],
        [0.018, 0.020, 0.022, 0.018, 0.016], m_fender, segs=10, name="ChainGuardCurved",
    )
    add_cyl((-0.18, 0.096, 0.255), (-0.695, 0.096, 0.232), 0.009, m_chain, segs=8, name="LowerChain")
    add_cyl((-0.18, 0.096, 0.365), (-0.695, 0.096, 0.438), 0.008, m_chain, segs=8, name="UpperChain")
    # Gear shifter lever (left, clears lifted boot toe) & rear brake pedal (right)
    add_tube([(-0.02, 0.145, 0.295), (0.11, 0.205, 0.275), (0.175, 0.235, 0.278)], [0.007, 0.007, 0.011], m_frame, segs=8, name="GearShifter")
    add_tube([(0.02, -0.145, 0.290), (0.13, -0.20, 0.270), (0.19, -0.21, 0.278)], [0.007, 0.007, 0.012], m_frame, segs=8, name="RearBrakePedal")

    # Tall vertical oval black air-filter housing + frame infill bridging engine straight into toolbox!
    add_sphere((-0.17, 0.0, 0.60), (0.110, 0.142, 0.155), m_fender, name="AirboxOval")
    add_cyl((-0.12, 0.0, 0.62), (0.04, 0.0, 0.62), 0.050, m_frame, segs=18, name="IntakeBoot")
    # Dark inner frame gusset plate behind airbox/under tank so zero sky shows through bike core
    add_box((-0.08, 0.0, 0.64), (0.36, 0.105, 0.20), m_frame, bevel=0.02, name="CoreGusset")

    # Sculpted rounded Stealth-Black J-series 349cc single-cylinder engine (taller cylinder kissing tank!)
    add_sphere((0.06, 0.0, 0.345), (0.205, 0.145, 0.135), m_engine, name="CrankcaseCore")
    add_cyl((0.10, -0.158, 0.350), (0.10, 0.158, 0.350), 0.120, m_engine, segs=28, name="ClutchCover")
    add_cyl((-0.06, -0.140, 0.355), (-0.06, 0.140, 0.355), 0.090, m_engine, segs=24, name="GearboxCover")
    # Tapered classic J-series cooling fins (wider near head, narrower near base!) + spark plug wire
    add_cyl((0.095, 0.0, 0.44), (0.095, 0.0, 0.72), 0.084, m_engine, segs=24, name="CylinderBarrel")
    for k in range(13):
        t_f = k / 12.0
        fz = 0.455 + k * 0.020
        fw = 0.195 + 0.055 * t_f
        add_box((0.095, 0.0, fz), (fw, fw * 0.96, 0.0068), m_engine, bevel=0.026, name=f"Fin_{k}")
    # Spark plug cap + braided lead arcing up under the fuel tank
    add_tube(
        [(0.11, 0.105, 0.675), (0.13, 0.125, 0.695), (0.14, 0.090, 0.760), (0.18, 0.035, 0.805)],
        [0.010, 0.007, 0.0045, 0.0045], m_frame, segs=8, name="SparkLead",
    )
    # Sculpted tall rounded J-series rocker/valve head cover touching bottom of tank skirt!
    add_sphere((0.095, 0.0, 0.725), (0.125, 0.112, 0.058), m_engine, name="ValveCover")
    for bx, bz in [(0.16, 0.385), (0.14, 0.275), (0.02, 0.265), (-0.01, 0.395)]:
        add_cyl((bx, -0.162, bz), (bx, 0.162, bz), 0.009, m_chrome, segs=8)

    # Sweeping matte-black exhaust header hugging tight down to socket_exhaust (-0.18, -0.21, 0.24)
    add_tube(
        [
            (0.20, -0.02, 0.645),
            (0.32, -0.09, 0.585),
            (0.33, -0.16, 0.420),
            (0.25, -0.195, 0.252),
            (0.08, -0.208, 0.228),
            (-0.18, -0.210, 0.240),
        ],
        [0.024] * 6, m_pipe, segs=20, name="ExhaustHeader",
    )
    add_cyl((-0.16, -0.21, 0.24), (-0.20, -0.21, 0.24), 0.031, m_pipe, segs=18, name="ExhaustCollar")
    # Angled side stand & center stand tucked higher for realistic cornering clearance.
    add_cyl((-0.14, 0.125, 0.228), (-0.34, 0.160, 0.255), 0.0095, m_frame, segs=8, name="SideStand")
    add_box((-0.34, 0.164, 0.255), (0.028, 0.024, 0.008), m_frame, name="SideStandFoot")
    add_tube(
        [(-0.08, -0.095, 0.224), (-0.24, -0.105, 0.215), (-0.24, 0.105, 0.215), (-0.08, 0.095, 0.224)],
        [0.009] * 4, m_frame, segs=8, name="CenterStand",
    )

    # Rear fender stays on static base; front fender, caliper & hose live on SM_Classic350_FrontFork (#33).
    add_fender(-0.695, 0.330, 0.432, 0.160, 26.0, 178.0, m_fender, valance=0.064, name="RearFender")
    # Rear mudguard skirt + number plate bracket arms + dark tail housing w/ smaller inset red lens
    add_cyl((-1.03, 0.0, 0.545), (-1.085, 0.0, 0.505), 0.012, m_frame, segs=10, name="PlateBracket")
    add_box((-1.09, 0.0, 0.50), (0.014, 0.182, 0.13), m_fender, rot=(0.0, 0.30, 0.0), bevel=0.004, name="RearPlateFlap")
    add_cyl((-1.00, 0.0, 0.615), (-1.105, 0.0, 0.615), 0.048, m_fender, segs=24, name="TailHousing")
    add_cyl((-1.102, 0.0, 0.615), (-1.124, 0.0, 0.615), 0.036, m_red, segs=24, name="TailLens")

    # Rear brake caliper
    add_box((-0.60, -0.062, 0.43), (0.060, 0.036, 0.074), m_frame, bevel=0.008, name="RearCaliper")

    # Bowden cables & main steering-head wiring harness anchored to chassis
    # 2. Clutch Bowden cable: left switch cube -> front of steering neck -> inner downtube -> clutch cover
    add_tube(
        [(0.27, 0.23, 1.115), (0.38, 0.16, 0.98), (0.39, 0.105, 0.80), (0.30, 0.105, 0.58), (0.16, 0.125, 0.40)],
        [0.0038] * 5, m_frame, segs=8, name="ClutchCable",
    )
    # 3. Throttle cable: right switch cube -> front of steering neck -> tucked below tank into intake
    add_tube(
        [(0.27, -0.21, 1.115), (0.37, -0.13, 0.98), (0.35, -0.085, 0.80), (0.18, -0.075, 0.69), (-0.04, -0.060, 0.63)],
        [0.0034] * 5, m_frame, segs=8, name="ThrottleCable",
    )
    # 4. Main braided steering-head wiring loom behind nacelle
    add_tube(
        [(0.40, 0.0, 0.92), (0.36, 0.045, 0.85), (0.28, 0.052, 0.78), (0.10, 0.050, 0.72)],
        [0.0085, 0.0080, 0.0075, 0.0070], m_frame, segs=10, name="WiringHarness",
    )
    # 5. Rear brake hydraulic line along top of right swingarm to rear caliper
    add_tube(
        [(0.02, -0.135, 0.29), (-0.18, -0.130, 0.34), (-0.42, -0.125, 0.375), (-0.58, -0.090, 0.42)],
        [0.0038] * 4, m_frame, segs=8, name="RearBrakeHose",
    )

    export_fbx("SM_Classic350_Base")


def build_front_fork():
    """Steerable front fork assembly pivoting cleanly around socket_steer=(0.39, 0.0, 0.90) (#33)."""
    clear_scene()
    m_frame = get_mat("Mat_Frame", (0.030, 0.032, 0.036, 1.0), metallic=0.40, roughness=0.44)
    m_fender = get_mat("Mat_Fender", (0.032, 0.034, 0.038, 1.0), metallic=0.38, roughness=0.34)
    m_chrome = get_mat("Mat_Chrome", (0.86, 0.87, 0.90, 1.0), metallic=0.98, roughness=0.14)
    m_amber = get_mat("Mat_Amber", (0.95, 0.44, 0.03, 1.0), metallic=0.05, roughness=0.20)
    m_refl = get_mat("Mat_ReflectorAmber", (0.85, 0.36, 0.02, 1.0), metallic=0.10, roughness=0.22)

    # Compact sculpted casquette + triple-tree yokes + speedo pod
    add_sphere((0.43, 0.0, 0.935), (0.105, 0.122, 0.112), m_fender, rot=(0.0, 0.34, 0.0), name="NacelleCore")
    add_box((0.42, 0.0, 0.935), (0.125, 0.225, 0.175), m_fender, rot=(0.0, 0.34, 0.0), bevel=0.050, name="NacelleBridge")
    add_box((0.365, 0.0, 0.990), (0.095, 0.255, 0.022), m_frame, rot=(0.0, 0.34, 0.0), bevel=0.008, name="UpperYoke")
    add_box((0.435, 0.0, 0.805), (0.090, 0.255, 0.024), m_frame, rot=(0.0, 0.34, 0.0), bevel=0.008, name="LowerYoke")
    add_cyl((0.40, 0.0, 1.00), (0.38, 0.0, 1.055), 0.050, m_frame, segs=24, name="SpeedoPod")
    add_cyl((0.382, 0.0, 1.052), (0.378, 0.0, 1.060), 0.042, m_chrome, segs=24, name="SpeedoBezel")

    for sy in (-1.0, 1.0):
        add_cyl((0.40, sy * 0.108, 0.98), (0.665, sy * 0.108, 0.340), 0.026, m_frame, name=f"ForkLower_{sy}")
        add_cyl((0.39, sy * 0.108, 1.00), (0.525, sy * 0.108, 0.665), 0.045, m_fender, name=f"ForkShroud_{sy}")
        for g in range(3):
            gt = g * 0.026
            gx = 0.525 + gt * 0.38
            gz = 0.665 - gt * 0.92
            add_cyl((gx - 0.004, sy * 0.108, gz + 0.009), (gx + 0.004, sy * 0.108, gz - 0.009), 0.038 - g * 0.003, m_frame, segs=18)
        add_box((0.595, sy * 0.136, 0.495), (0.024, 0.010, 0.072), m_refl, rot=(0.0, 0.38, 0.0), bevel=0.003, name=f"ForkReflector_{sy}")
        add_cyl((0.665, sy * 0.094, 0.340), (0.358, sy * 0.072, 0.292), 0.007, m_frame)
        # Front indicators pivot with forks
        add_cyl((0.46, sy * 0.115, 0.865), (0.46, sy * 0.180, 0.865), 0.006, m_frame, segs=8)
        add_cyl((0.435, sy * 0.180, 0.865), (0.472, sy * 0.180, 0.865), 0.023, m_fender, segs=16)
        add_cyl((0.470, sy * 0.180, 0.865), (0.482, sy * 0.180, 0.865), 0.017, m_amber, segs=16)

    add_fender(0.695, 0.340, 0.354, 0.128, 36.0, 190.0, m_fender, valance=0.040, name="FrontFender")
    add_box((0.60, -0.062, 0.44), (0.070, 0.042, 0.090), m_frame, bevel=0.010, name="FrontCaliper")
    add_tube(
        [(0.27, -0.23, 1.115), (0.37, -0.17, 1.00), (0.45, -0.14, 0.84), (0.54, -0.125, 0.64), (0.60, -0.090, 0.47)],
        [0.0040] * 5, m_frame, segs=8, name="FrontBrakeHose",
    )

    # Shift all objects so origin sits exactly on SteeringHead pivot (0.39, 0.0, 0.90).
    pivot = Vector((0.39, 0.0, 0.90))
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            o.location = o.location - pivot
    export_fbx("SM_Classic350_FrontFork", keep_world_origin=True)


def _add_embossed_badge(text_str, loc, rot_euler, size, extrude, mat):
    """Create crisp extruded 3D tank script mesh (converted from font curve)."""
    bpy.ops.object.text_add(location=loc, rotation=rot_euler)
    txt = bpy.context.active_object
    txt.data.body = text_str
    txt.data.align_x = "CENTER"
    txt.data.align_y = "CENTER"
    txt.data.size = size
    txt.data.extrude = extrude
    txt.data.bevel_depth = extrude * 0.18
    txt.data.bevel_resolution = 1
    bpy.context.view_layer.objects.active = txt
    bpy.ops.object.convert(target="MESH")
    return _finish(txt, mat, smooth=True)


def _tank_surface_y_and_top(x_local: float, z_local: float = 0.0):
    """Exact surface half-width and top Z from shared tank_surface_y() for flush badge/pad/cap seating."""
    t = max(0.02, min(0.98, (x_local + 0.34) / 0.66))
    top_z = -0.045 + 0.185 * math.sin(math.pow(t, 0.66) * math.pi * 0.96) + 0.015 * t
    return tank_surface_y(x_local, z_local), top_z


def build_tank():
    clear_scene()
    # Mat_Tank stays slot 0 so BikePawn paint overrides leave ribbed rubber pads, collar & script intact
    tank_obj = add_sculpted_tank(get_mat("Mat_Tank", (0.034, 0.036, 0.040, 1.0), metallic=0.35, roughness=0.40))
    m_pad = get_mat("Mat_Rubber", (0.026, 0.026, 0.030, 1.0), metallic=0.0, roughness=0.88)
    m_badge = get_mat("Mat_AbsCarrier", (0.08, 0.082, 0.090, 1.0), metallic=0.65, roughness=0.42)
    m_cap = get_mat("Mat_Chrome", (0.86, 0.87, 0.90, 1.0), metallic=0.98, roughness=0.14)
    kw_r, _ = _tank_surface_y_and_top(-0.18, -0.022)
    kw_f, _ = _tank_surface_y_and_top(-0.02, -0.022)
    kw_m, _ = _tank_surface_y_and_top(-0.10, -0.022)
    pad_yaw = math.atan2(kw_f - kw_r, 0.16)
    cw_r, _ = _tank_surface_y_and_top(0.02, 0.016)
    cw_f, _ = _tank_surface_y_and_top(0.14, 0.016)
    cw_m, _ = _tank_surface_y_and_top(0.08, 0.016)
    crest_yaw = math.atan2(cw_f - cw_r, 0.12)
    for sy in (-1.0, 1.0):
        # Compute knee pad and crest tangent flush against exact tank_surface_y() curve.
        add_box((-0.10, sy * (kw_m + 0.002), -0.022), (0.165, 0.014, 0.068), m_pad, rot=(0.0, -0.08, sy * pad_yaw), bevel=0.006, name=f"KneePad_{sy}")
        for r in range(5):
            rz = -0.046 + r * 0.012
            ry, _ = _tank_surface_y_and_top(-0.10, rz)
            add_box((-0.10, sy * (ry + 0.010), rz), (0.148, 0.007, 0.005), m_pad, rot=(0.0, -0.08, sy * pad_yaw), bevel=0.002)
        add_sphere((0.08, sy * (cw_m + 0.001), 0.016), (0.064, 0.005, 0.024), m_badge, rot=(0.0, -0.06, sy * crest_yaw), name=f"Crest_{sy}")
        rot_z = -crest_yaw if sy < 0 else math.pi + crest_yaw
        _add_embossed_badge("MYCLASSIC", (0.08, sy * (cw_m + 0.006), 0.022), (math.pi * 0.5, 0.0, rot_z), 0.019, 0.0026, m_cap)
        _add_embossed_badge("350", (0.08, sy * (cw_m + 0.006), 0.004), (math.pi * 0.5, 0.0, rot_z), 0.015, 0.0024, m_cap)
    # Fuel cap seated squarely near tank crown peak (x_local=-0.04) with collar proud all around.
    _, cap_top = _tank_surface_y_and_top(-0.04)
    add_cyl((-0.04, 0.0, cap_top - 0.020), (-0.04, 0.0, cap_top + 0.008), 0.044, m_pad, segs=22, name="FuelCollar")
    add_cyl((-0.04, 0.0, cap_top + 0.004), (-0.04, 0.0, cap_top + 0.020), 0.036, m_cap, segs=22, name="FuelCap")
    bpy.context.view_layer.objects.active = tank_obj
    export_fbx("SM_Classic350_Tank")


def build_exhausts():
    for name, pts, rads, mat_args in [
        (
            "SM_Exh_StockPeashooter",
            [(0, 0, 0), (-0.24, 0, 0.006), (-0.52, 0, 0.014), (-0.78, 0, 0.022), (-0.92, 0, 0.022)],
            [0.024, 0.034, 0.048, 0.044, 0.025],
            ((0.036, 0.038, 0.042, 1.0), 0.45, 0.38),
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
            ((0.06, 0.06, 0.07, 1.0), 0.65, 0.35),
        ),
    ]:
        clear_scene()
        m = get_mat("Mat_Exhaust", *mat_args)
        m_bore = get_mat("Mat_DarkBore", (0.005, 0.005, 0.006, 1.0), 0.0, 0.95)
        # Open-end muffler shell + recessed dark inner bore (no solid closed cone!)
        add_tube(pts, rads, m, segs=26, name=name, cap=False)
        tip = Vector(pts[-1])
        add_cyl(tip + Vector((0.015, 0.0, 0.0)), tip + Vector((-0.002, 0.0, 0.0)), rads[-1] * 0.72, m_bore, segs=22, name=f"{name}_Bore")
        export_fbx(name)


def build_handlebars():
    for name, pts, mat_args in [
        (
            "SM_HB_StockTouring",
            [(-0.08, -0.39, 0.12), (-0.01, -0.24, 0.13), (0.02, -0.10, 0.04), (0.02, 0.10, 0.04), (-0.01, 0.24, 0.13), (-0.08, 0.39, 0.12)],
            ((0.04, 0.042, 0.048, 1.0), 0.68, 0.32),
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
        m_grip = get_mat("Mat_Grip", (0.026, 0.026, 0.030, 1.0), 0.0, 0.88)
        m_frame = get_mat("Mat_Frame", (0.030, 0.032, 0.036, 1.0), 0.40, 0.44)
        m_chr = get_mat("Mat_Chrome", (0.86, 0.87, 0.90, 1.0), 0.98, 0.14)
        add_tube(pts, [0.013] * len(pts), m, name=name)
        add_cyl(pts[0], pts[1], 0.019, m_grip, name="GripR")
        add_cyl(pts[-1], pts[-2], 0.019, m_grip, name="GripL")
        # Billet risers + stem clamping bar straight onto triple-tree yoke (no floating handlebar!)
        for sy in (-0.052, 0.052):
            add_cyl((0.02, sy, 0.04), (0.095, sy, -0.035), 0.014, m_frame, segs=12, name=f"Riser_{sy}")
            add_box((0.02, sy, 0.042), (0.034, 0.028, 0.036), m_frame, bevel=0.006)
        add_box((0.085, 0.0, -0.025), (0.060, 0.155, 0.020), m_frame, bevel=0.006, name="RiserBridge")
        # Left/right switch cubes + brake/clutch levers + master-cylinder reservoir
        for side_pt, next_pt, sy in [(pts[0], pts[1], -1.0), (pts[-1], pts[-2], 1.0)]:
            p_sw = Vector(next_pt)
            add_box(p_sw, (0.038, 0.044, 0.044), m_frame, bevel=0.006, name=f"SwitchCube_{sy}")
            add_cyl(p_sw + Vector((0.045, 0.0, -0.004)), Vector(side_pt) + Vector((0.055, -sy * 0.02, -0.004)), 0.0055, m_chr, segs=8, name=f"Lever_{sy}")
        add_box(Vector(pts[1]) + Vector((0.015, -0.025, 0.026)), (0.034, 0.044, 0.026), m_frame, bevel=0.004, name="MasterCyl")
        export_fbx(name)


def build_seats():
    m_stitch_rgb = (0.78, 0.78, 0.80, 1.0)
    # Stock split seat — thicker flush rider saddle + sleek pillion tucked onto rear fender arch
    clear_scene()
    m_blk = get_mat("Mat_Seat", (0.018, 0.018, 0.022, 1.0), 0.0, 0.86)
    m_st = get_mat("Mat_Stitch", m_stitch_rgb, 0.0, 0.78)
    m_pan = get_mat("Mat_Frame", (0.030, 0.032, 0.036, 1.0), 0.4, 0.45)
    add_contoured_saddle(-0.24, 0.16, 0.30, 0.005, 0.104, 0.044, m_blk, name="RiderSaddle", stitch_mat=m_st)
    add_contoured_saddle(-0.56, -0.22, 0.24, -0.005, 0.076, 0.022, m_blk, name="PillionSaddle")
    add_box((-0.02, 0.0, -0.012), (0.35, 0.24, 0.026), m_pan, bevel=0.005, name="Pan")
    # Solid under-seat mounting brackets connecting rider & pillion pans to subframe
    for sy in (-0.095, 0.095):
        add_cyl((-0.14, sy, -0.01), (-0.14, sy, -0.065), 0.012, m_pan, segs=10)
        add_cyl((-0.44, sy, -0.01), (-0.44, sy, -0.065), 0.012, m_pan, segs=10)
    export_fbx("SM_Seat_StockSplit")

    # Brown tan touring seat
    clear_scene()
    m_tan = get_mat("Mat_Seat", (0.28, 0.12, 0.045, 1.0), 0.0, 0.78)
    m_pan = get_mat("Mat_Frame", (0.030, 0.032, 0.036, 1.0), 0.4, 0.45)
    add_contoured_saddle(-0.24, 0.16, 0.33, 0.005, 0.108, 0.046, m_tan, name="TourRider")
    add_contoured_saddle(-0.56, -0.22, 0.27, -0.005, 0.084, 0.024, m_tan, name="TourPillion")
    add_box((-0.02, 0.0, -0.012), (0.35, 0.27, 0.026), m_pan, bevel=0.005, name="Pan")
    for sy in (-0.095, 0.095):
        add_cyl((-0.14, sy, -0.01), (-0.14, sy, -0.065), 0.012, m_pan, segs=10)
        add_cyl((-0.44, sy, -0.01), (-0.44, sy, -0.065), 0.012, m_pan, segs=10)
    export_fbx("SM_Seat_TouringTan")

    # Iconic solo Stealth-Black sprung saddle matching reference photo
    clear_scene()
    m_blk = get_mat("Mat_Seat", (0.018, 0.018, 0.022, 1.0), 0.0, 0.86)
    m_st = get_mat("Mat_Stitch", m_stitch_rgb, 0.0, 0.78)
    m_chr = get_mat("Mat_Spring", (0.08, 0.082, 0.09, 1.0), 0.70, 0.35)
    m_pan = get_mat("Mat_Frame", (0.030, 0.032, 0.036, 1.0), 0.4, 0.45)
    add_contoured_saddle(-0.24, 0.16, 0.31, 0.005, 0.106, 0.060, m_blk, name="SoloSaddle", stitch_mat=m_st)
    add_box((-0.04, 0.0, -0.010), (0.34, 0.23, 0.020), m_pan, bevel=0.005, name="Pan")
    for sy in (-0.085, 0.085):
        add_cyl((-0.14, sy, -0.065), (-0.14, sy, 0.015), 0.020, m_chr, segs=12)
    export_fbx("SM_Seat_SingleBobber")


def build_wheels():
    # Realistic low-profile road tire radii matching 100/90-19 (33.1cm) & 120/80-18 (32.5cm)
    for fname, outer_r, rim_r, tire_w, style, rim_args in [
        ("SM_FW_Spoke19", 0.340, 0.242, 0.100, "spoke", ((0.88, 0.89, 0.92, 1.0), 0.98, 0.11)),
        ("SM_FW_AlloyBlack19", 0.340, 0.242, 0.100, "alloy", ((0.036, 0.038, 0.044, 1.0), 0.68, 0.30)),
        ("SM_RW_Spoke18", 0.330, 0.230, 0.120, "spoke", ((0.88, 0.89, 0.92, 1.0), 0.98, 0.11)),
        ("SM_RW_AlloyBlack18", 0.330, 0.230, 0.120, "alloy", ((0.036, 0.038, 0.044, 1.0), 0.68, 0.30)),
    ]:
        clear_scene()
        m_tire = get_mat("Mat_Tire", (0.036, 0.036, 0.040, 1.0), 0.0, 0.86)
        m_rim = get_mat("Mat_WheelRim", *rim_args)
        add_wheel(outer_r, rim_r, tire_w, style, m_tire, m_rim)
        export_fbx(fname)


def _smooth_polyline(pts, iters=2):
    out = [Vector(p) for p in pts]
    for _ in range(iters):
        nxt = [out[0]]
        for i in range(len(out) - 1):
            a, b = out[i], out[i + 1]
            nxt.append(a.lerp(b, 0.25))
            nxt.append(a.lerp(b, 0.75))
        nxt.append(out[-1])
        out = nxt
    return [tuple(p) for p in out]


def build_guards_and_accessories():
    clear_scene()
    m_chrome = get_mat("Mat_Chrome", (0.88, 0.89, 0.92, 1.0), 0.98, 0.10)
    for sy in (-1.0, 1.0):
        pts = _smooth_polyline(
            [(0.02, sy * 0.08, 0.14), (0.04, sy * 0.36, 0.13), (0.02, sy * 0.42, -0.02), (0.0, sy * 0.32, -0.14), (-0.02, sy * 0.08, -0.11)],
            iters=2,
        )
        add_tube(pts, [0.017] * len(pts), m_chrome, segs=18)
    export_fbx("SM_Guard_ButterflyChrome")

    clear_scene()
    m_black = get_mat("Mat_BlackMetal", (0.045, 0.048, 0.055, 1.0), 0.60, 0.42)
    for sy in (-1.0, 1.0):
        pts = _smooth_polyline(
            [(0.04, sy * 0.09, 0.20), (0.06, sy * 0.41, 0.20), (0.04, sy * 0.43, -0.04), (0.00, sy * 0.35, -0.16), (-0.02, sy * 0.09, -0.13)],
            iters=2,
        )
        add_tube(pts, [0.020] * len(pts), m_black, segs=18)
        add_cyl((0.06, sy * 0.43, 0.10), (0.06, sy * 0.47, 0.10), 0.024, m_black)
    export_fbx("SM_Guard_ZanaTouring")

    clear_scene()
    m_chrome = get_mat("Mat_Chrome", (0.88, 0.89, 0.92, 1.0), 0.98, 0.10)
    m_black = get_mat("Mat_BlackMetal", (0.036, 0.038, 0.044, 1.0), 0.65, 0.38)
    m_glass = get_mat("Mat_Glass", (0.82, 0.90, 0.96, 0.18), 0.0, 0.04)
    bm = bmesh.new()
    rings = []
    for iz in range(11):
        tz = iz / 10.0
        # Soft crown taper at top edge for classic rounded touring screen silhouette
        crown = 1.0 - 0.16 * tz - (0.34 * ((tz - 0.72) / 0.28) ** 2 if tz > 0.72 else 0.0)
        z = -0.03 + tz * 0.46
        w = 0.215 * max(0.35, crown)
        xr = -0.10 * tz
        ring = []
        for ix in range(13):
            tx = (ix / 12.0) * 2.0 - 1.0
            z_arch = z + (0.032 * (1.0 - tx * tx) * tz)
            ring.append(bm.verts.new((xr - 0.075 * (tx * tx), tx * w, z_arch)))
        rings.append(ring)
    for iz in range(10):
        for ix in range(12):
            bm.faces.new((rings[iz][ix], rings[iz + 1][ix], rings[iz + 1][ix + 1], rings[iz][ix + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.006)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    left_edge = [rings[iz][0] for iz in range(11)]
    top_edge = [rings[10][ix] for ix in range(1, 13)]
    right_edge = [rings[iz][12] for iz in range(9, -1, -1)]
    bot_edge = [rings[0][ix] for ix in range(11, -1, -1)]
    perim_pts = [(v.co.x, v.co.y, v.co.z) for v in (left_edge + top_edge + right_edge + bot_edge)]
    mesh = bpy.data.meshes.new("Windshield")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Windshield", mesh)
    bpy.context.collection.objects.link(obj)
    _finish(obj, m_glass, smooth=True)
    # #9: Thin dark rubber edge beading tracing entire windshield perimeter so glass reads cleanly against sky
    m_trim = get_mat("Mat_Chrome", (0.030, 0.032, 0.036, 1.0), 0.25, 0.65)
    add_tube(perim_pts, [0.0055] * len(perim_pts), m_trim, segs=8, name="WindshieldTrim", cap=False)
    # Sturdy fork-clamp mounting brackets tying screen cleanly onto headlamp nacelle/forks
    for sy in (-0.115, 0.115):
        add_tube([(-0.085, sy * 0.85, -0.08), (-0.035, sy, 0.02), (-0.042, sy, 0.15)], [0.009, 0.009, 0.008], m_chrome, segs=12)
        add_cyl((-0.095, sy * 0.85, -0.08), (-0.072, sy * 0.85, -0.08), 0.018, m_black, segs=14)
        add_cyl((-0.042, sy, 0.145), (-0.030, sy, 0.145), 0.017, m_black, segs=12)
        add_cyl((-0.034, sy, 0.020), (-0.020, sy, 0.020), 0.017, m_black, segs=12)
    export_fbx("SM_WS_TouringTall")

    # Mirrors mounted INBOARD on switch-cube bosses (never through grips!) with bright mirror glass faces
    clear_scene()
    m_black = get_mat("Mat_BlackMetal", (0.036, 0.038, 0.044, 1.0), 0.70, 0.32)
    m_glass = get_mat("Mat_MirrorGlass", (0.82, 0.86, 0.90, 1.0), 1.0, 0.04)
    for sy in (-1.0, 1.0):
        # Hex boss seated cleanly onto switch cube inboard of rubber grip
        add_cyl((-0.02, sy * 0.215, 0.042), (-0.02, sy * 0.215, 0.072), 0.011, m_black, segs=6)
        add_tube([(-0.02, sy * 0.215, 0.068), (-0.04, sy * 0.31, 0.145), (-0.05, sy * 0.365, 0.215)], [0.006] * 3, m_black)
        add_cyl((-0.046, sy * 0.365, 0.220), (-0.060, sy * 0.365, 0.220), 0.048, m_black, segs=24)
        add_cyl((-0.059, sy * 0.365, 0.220), (-0.063, sy * 0.365, 0.220), 0.041, m_glass, segs=24)
    export_fbx("SM_Mir_StockChrome")

    clear_scene()
    m_black = get_mat("Mat_BlackMetal", (0.040, 0.042, 0.048, 1.0), 0.60, 0.42)
    m_glass = get_mat("Mat_MirrorGlass", (0.82, 0.86, 0.90, 1.0), 1.0, 0.04)
    for sy in (-1.0, 1.0):
        # Match StockTouring grip end height (socket_mirrors=1.06 + 0.05 = world z=1.11m).
        add_tube([(-0.08, sy * 0.35, 0.05), (-0.08, sy * 0.42, 0.10)], [0.007, 0.007], m_black)
        add_cyl((-0.078, sy * 0.42, 0.105), (-0.092, sy * 0.42, 0.105), 0.046, m_black, segs=22)
        add_cyl((-0.091, sy * 0.42, 0.105), (-0.095, sy * 0.42, 0.105), 0.039, m_glass, segs=22)
    export_fbx("SM_Mir_BarEndBlack")

    # Recessed Classic 350 headlamp with chrome/black bezel ring + dark reflector bowl + bulb & DRL ring
    clear_scene()
    m_black = get_mat("Mat_BlackMetal", (0.032, 0.034, 0.038, 1.0), 0.42, 0.32)
    m_chrome = get_mat("Mat_Chrome", (0.86, 0.87, 0.90, 1.0), 0.98, 0.14)
    m_dark = get_mat("Mat_DarkBore", (0.015, 0.016, 0.020, 1.0), 0.85, 0.20)
    m_warm = get_mat("Mat_Lens", (1.0, 0.92, 0.74, 1.0), 0.0, 0.12)
    add_cyl((-0.08, 0.0, 0.0), (0.044, 0.0, 0.0), 0.106, m_black, segs=32)
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.098, minor_radius=0.013, major_segments=36, minor_segments=12,
        location=(0.046, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0),
    )
    _finish(bpy.context.active_object, m_chrome, smooth=True)
    # Dark interior reflector dish + smaller bright central emitter (not a flat white paper disc!)
    add_cyl((0.032, 0.0, 0.0), (0.045, 0.0, 0.0), 0.086, m_dark, segs=30)
    add_sphere((0.044, 0.0, 0.0), (0.018, 0.036, 0.036), m_warm, segs=20, rings=12)
    # Thin glowing DRL halo ring around reflector rim
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.072, minor_radius=0.0055, major_segments=32, minor_segments=8,
        location=(0.047, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0),
    )
    _finish(bpy.context.active_object, m_warm, smooth=True)
    # Short subtle pilot hood above/behind DRL halo (never slices across DRL ring like a power-button symbol).
    add_fender(0.004, 0.0, 0.110, 0.046, 70.0, 110.0, m_black, valance=0.010)
    export_fbx("SM_HL_StockHalogen")

    clear_scene()
    m_black = get_mat("Mat_BlackMetal", (0.045, 0.048, 0.055, 1.0), 0.60, 0.42)
    m_dark = get_mat("Mat_DarkBore", (0.015, 0.016, 0.020, 1.0), 0.85, 0.20)
    m_led = get_mat("Mat_Lens", (0.92, 0.97, 1.0, 1.0), 0.0, 0.08)
    add_cyl((-0.08, 0.0, 0.0), (0.048, 0.0, 0.0), 0.106, m_black, segs=32)
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.098, minor_radius=0.012, major_segments=36, minor_segments=12,
        location=(0.050, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0),
    )
    _finish(bpy.context.active_object, m_black, smooth=True)
    add_cyl((0.036, 0.0, 0.0), (0.050, 0.0, 0.0), 0.086, m_dark, segs=30)
    add_sphere((0.050, 0.0, 0.0), (0.016, 0.032, 0.032), m_led, segs=20, rings=12)
    add_box((0.068, 0.0, 0.0), (0.008, 0.19, 0.012), m_black, rot=(0.785, 0.0, 0.0))
    add_box((0.068, 0.0, 0.0), (0.008, 0.19, 0.012), m_black, rot=(-0.785, 0.0, 0.0))
    export_fbx("SM_HL_LedGrillBlack")

    clear_scene()
    m_alu = get_mat("Mat_Aluminum", (0.72, 0.74, 0.77, 1.0), 0.88, 0.28)
    m_black = get_mat("Mat_BlackMetal", (0.045, 0.048, 0.055, 1.0), 0.60, 0.42)
    m_chrome = get_mat("Mat_Chrome", (0.86, 0.87, 0.90, 1.0), 0.98, 0.14)
    for sy in (-1.0, 1.0):
        yc = sy * 0.30
        add_box((0.0, yc, -0.01), (0.42, 0.21, 0.31), m_alu, bevel=0.018)
        add_box((0.0, yc, 0.150), (0.43, 0.22, 0.032), m_black, bevel=0.008)
        # Black nylon corner bumper protectors on top lid
        for cx in (-0.195, 0.195):
            for cy in (-0.095, 0.095):
                add_box((cx, yc + cy, 0.152), (0.050, 0.045, 0.040), m_black, bevel=0.006)
        # Lid latches + grab rail + side tie-down loops
        for lx in (-0.11, 0.11):
            add_box((lx, yc + sy * 0.109, 0.120), (0.036, 0.016, 0.064), m_chrome, bevel=0.003)
        for rx in (-0.12, 0.12):
            add_cyl((rx, yc, 0.168), (rx, yc, 0.196), 0.0065, m_black, segs=8)
        add_cyl((-0.12, yc, 0.196), (0.12, yc, 0.196), 0.0065, m_black, segs=8)
        # Heavy visible tubular black steel luggage rack cradle + diagonal struts bolted onto rear subframe!
        rack_pts = [(0.21, sy * 0.185, 0.11), (0.21, sy * 0.185, -0.175), (-0.21, sy * 0.185, -0.175), (-0.21, sy * 0.185, 0.11), (0.21, sy * 0.185, 0.11)]
        add_tube(rack_pts, [0.012] * len(rack_pts), m_black, segs=12, cap=False)
        # Bottom cradle bars cradling under the box (clearly visible from rear/side!)
        add_cyl((-0.20, sy * 0.185, -0.170), (-0.20, yc + sy * 0.095, -0.170), 0.011, m_black, segs=10)
        add_cyl((0.20, sy * 0.185, -0.170), (0.20, yc + sy * 0.095, -0.170), 0.011, m_black, segs=10)
        add_cyl((-0.20, yc + sy * 0.095, -0.170), (0.20, yc + sy * 0.095, -0.170), 0.011, m_black, segs=10)
        # Subframe mounting arms tying rack cleanly to bike rear frame rails (socket z=67 -> subframe z=64..68 -> local z=-3..+1)
        add_cyl((0.18, sy * 0.110, 0.04), (0.18, sy * 0.190, 0.04), 0.012, m_black, segs=10)
        add_cyl((-0.12, sy * 0.110, 0.01), (-0.12, sy * 0.190, 0.01), 0.012, m_black, segs=10)
        # Lower diagonal brace down toward passenger footpeg/shock mount
        add_cyl((0.20, sy * 0.185, -0.165), (0.04, sy * 0.135, -0.305), 0.010, m_black, segs=10)
    # Rear cross-bridge tying left and right racks together behind tail fender
    add_cyl((-0.21, -0.185, 0.08), (-0.21, 0.185, 0.08), 0.011, m_black, segs=10)
    export_fbx("SM_Pan_LadakhAluminum")

    clear_scene()
    m_alu = get_mat("Mat_Aluminum", (0.72, 0.74, 0.77, 1.0), 0.88, 0.28)
    add_box((0.0, 0.0, 0.0), (0.34, 0.22, 0.018), m_alu, bevel=0.006)
    add_box((0.19, 0.0, 0.06), (0.16, 0.22, 0.018), m_alu, rot=(0.0, -0.78, 0.0), bevel=0.006)
    for sy in (-0.098, 0.098):
        add_cyl((-0.02, sy, 0.005), (-0.02, sy, 0.038), 0.009, m_alu, segs=8)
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
    # Dedicated BikeMat slot so steel pillars/trusses stay metallic while floor mat is matte rubber.
    m_bmat = get_mat("Mat_BikeMat", (0.022, 0.024, 0.028, 1.0), 0.0, 0.90)
    add_box((0.0, 0.0, 0.004), (3.1, 1.65, 0.008), m_bmat, bevel=0.003, name="BikeMat")
    export_fbx("SM_GarageStudio")


def build_rider(
    hand_target=(0.235, 0.315, 1.115),
    elbow_target=(-0.001, 0.277, 1.041),
    lean_deg: float = 0.0,
    stem: str = "SM_Rider_Classic",
):
    """Relaxed Classic 350 rider with closed manifold Torso/Arms tuned per handlebar grip target."""
    clear_scene()
    m_jacket = get_mat("Mat_Jacket", (0.042, 0.026, 0.018, 1.0), metallic=0.0, roughness=0.78)
    m_jeans = get_mat("Mat_Jeans", (0.032, 0.045, 0.075, 1.0), metallic=0.0, roughness=0.90)
    m_boots = get_mat("Mat_Boots", (0.032, 0.028, 0.026, 1.0), metallic=0.05, roughness=0.58)
    m_gloves = get_mat("Mat_Gloves", (0.028, 0.026, 0.028, 1.0), metallic=0.0, roughness=0.68)
    m_helmet = get_mat("Mat_Helmet", (0.042, 0.044, 0.048, 1.0), metallic=0.35, roughness=0.22)
    m_stripe = get_mat("Mat_HelmetStripe", (0.88, 0.78, 0.56, 1.0), metallic=0.0, roughness=0.35)
    m_visor = get_mat("Mat_Visor", (0.020, 0.024, 0.030, 1.0), metallic=0.85, roughness=0.08)

    lean_rad = math.radians(lean_deg)
    hip = Vector((-0.265, 0.0, 0.89))

    def torso_pt(local_dx: float, local_dz: float):
        return (
            hip.x + local_dx * math.cos(lean_rad) + local_dz * math.sin(lean_rad),
            0.0,
            hip.z - local_dx * math.sin(lean_rad) + local_dz * math.cos(lean_rad),
        )

    # Pelvis seated cleanly above RiderSaddle dip without intersecting rear lip or tank tail.
    add_sphere((-0.26, 0.0, 0.858), (0.138, 0.148, 0.088), m_jeans, name="Pelvis")
    # Closed manifold Torso (cap=True) tapered cleanly inside Shoulders so zero dark fin pokes out.
    t0 = torso_pt(-0.008, 0.00)
    t1 = torso_pt(0.036, 0.175)
    t2 = torso_pt(0.078, 0.340)
    torso_pitch = math.atan2(t2[0] - t0[0], t2[2] - t0[2])
    add_tube([t0, t1, t2], [0.128, 0.138, 0.118], m_jacket, segs=22, name="Torso", cap=True)
    sh = torso_pt(0.082, 0.356)
    add_sphere(sh, (0.136, 0.198, 0.098), m_jacket, rot=(0.0, torso_pitch * 0.4, 0.0), name="Shoulders")
    col0 = torso_pt(0.088, 0.415)
    col1 = torso_pt(0.096, 0.455)
    add_cyl(col0, col1, 0.072, m_jacket, segs=18, name="Collar")
    zip_c = torso_pt(0.168, 0.190)
    add_box(zip_c, (0.014, 0.016, 0.28), m_boots, rot=(0.0, torso_pitch, 0.0), bevel=0.004, name="Zipper")
    b0 = torso_pt(-0.002, 0.018)
    b1 = torso_pt(0.005, 0.048)
    add_cyl(b0, b1, 0.136, m_boots, segs=22, name="Belt")
    # Natural matte neck + retro full-face helmet + slim tapered stripe + curved flush visor w/ pivot discs
    nk0 = torso_pt(0.092, 0.430)
    nk1 = torso_pt(0.112, 0.545)
    add_cyl(nk0, nk1, 0.058, m_boots, segs=18, name="Neck")
    hc = torso_pt(0.122, 0.625)
    add_sphere(hc, (0.132, 0.118, 0.134), m_helmet, segs=28, rings=20, name="Helmet")
    add_sphere((hc[0] + 0.022, 0.0, hc[2] - 0.043), (0.112, 0.094, 0.064), m_helmet, segs=22, rings=12, name="ChinBar")
    # Tapered helmet stripe embedded at rear end (no blunt notch step).
    add_fender(hc[0], hc[2], 0.1335, 0.026, 26.0, 182.0, m_stripe, valance=0.0, name="HelmetStripe")

    # Curved visor shell conforming to helmet front face (no protruding flat box corners).
    bm_v = bmesh.new()
    v_rows, v_cols = 5, 13
    v_rings = []
    for ir in range(v_rows):
        tv = (ir / (v_rows - 1)) * 2.0 - 1.0
        z = hc[2] + 0.014 + tv * 0.032
        z_scale = math.sqrt(max(0.25, 1.0 - ((z - hc[2]) / 0.138) ** 2))
        row = []
        for ic in range(v_cols):
            ang = math.radians(((ic / (v_cols - 1)) * 2.0 - 1.0) * 52.0)
            vx = hc[0] + math.cos(ang) * 0.135 * z_scale
            vy = math.sin(ang) * 0.121 * z_scale
            row.append(bm_v.verts.new((vx, vy, z)))
        v_rings.append(row)
    for ir in range(v_rows - 1):
        for ic in range(v_cols - 1):
            bm_v.faces.new((v_rings[ir][ic], v_rings[ir][ic + 1], v_rings[ir + 1][ic + 1], v_rings[ir + 1][ic]))
    bmesh.ops.recalc_face_normals(bm_v, faces=bm_v.faces[:])
    bmesh.ops.solidify(bm_v, geom=bm_v.faces[:], thickness=0.004)
    bmesh.ops.recalc_face_normals(bm_v, faces=bm_v.faces[:])
    bm_v.normal_update()
    mv = bpy.data.meshes.new("Visor")
    bm_v.to_mesh(mv)
    bm_v.free()
    ov = bpy.data.objects.new("Visor", mv)
    bpy.context.collection.objects.link(ov)
    _finish(ov, m_visor, smooth=True)
    for sy in (-1.0, 1.0):
        add_cyl((hc[0] + 0.072, sy * 0.098, hc[2] + 0.014), (hc[0] + 0.072, sy * 0.112, hc[2] + 0.014), 0.012, m_boots, segs=12, name=f"VisorPivot_{sy}")

    hx, hy, hz = hand_target
    ex, ey, ez = elbow_target
    for sy in (-1.0, 1.0):
        # Thigh hugging tank knee pad, smooth knee cap, shin down into tapered boot cuff, boot on TOP of peg
        add_tube(
            [(-0.27, sy * 0.115, 0.835), (-0.08, sy * 0.195, 0.755), (0.045, sy * 0.215, 0.680)],
            [0.088, 0.078, 0.068], m_jeans, segs=16, name=f"Thigh_{sy}",
        )
        add_sphere((0.045, sy * 0.215, 0.680), (0.070, 0.070, 0.070), m_jeans, segs=16, rings=12, name=f"Knee_{sy}")
        add_tube(
            [(0.045, sy * 0.215, 0.680), (0.025, sy * 0.222, 0.500), (0.015, sy * 0.222, 0.365)],
            [0.068, 0.056, 0.048], m_jeans, segs=16, name=f"Shin_{sy}",
        )
        # Lifted +20 mm together so sole sits cleanly on top of Footpeg (z_top=0.295); tapered cuff avoids shelf.
        add_box((0.045, sy * 0.225, 0.332), (0.215, 0.092, 0.072), m_boots, bevel=0.022, name=f"Boot_{sy}")
        add_tube(
            [(0.015, sy * 0.222, 0.352), (0.015, sy * 0.222, 0.435)],
            [0.064, 0.052], m_boots, segs=16, name=f"BootCuff_{sy}", cap=True,
        )
        # Blended deltoid + closed manifold Arm_R/Arm_L (cap=True) meeting handlebar grip exactly.
        add_sphere((sh[0], sy * 0.180, sh[2] - 0.008), (0.060, 0.056, 0.060), m_jacket, segs=16, rings=12, name=f"Deltoid_{sy}")
        add_tube(
            [(sh[0], sy * 0.165, sh[2] - 0.010), (ex, sy * ey, ez), (hx - 0.018, sy * (hy - 0.004), hz)],
            [0.056, 0.049, 0.042], m_jacket, segs=16, name=f"Arm_{sy}", cap=True,
        )
        add_sphere((ex, sy * ey, ez), (0.052, 0.052, 0.052), m_jacket, segs=14, rings=10, name=f"Elbow_{sy}")
        add_sphere((hx, sy * hy, hz), (0.048, 0.042, 0.036), m_gloves, segs=14, name=f"Glove_{sy}")

    export_fbx(stem, keep_world_origin=True)


def render_assembled_preview():
    """Render orthographic side + 3/4 + silhouette overlay directly on top of the real reference photo."""
    import numpy as np

    clear_scene()
    parts = [
        ("SM_Classic350_Base", (0.0, 0.0, 0.0)),
        ("SM_Classic350_Tank", (0.16, 0.0, 0.84)),
        ("SM_Seat_StockSplit", (-0.28, 0.0, 0.72)),
        ("SM_Exh_StockPeashooter", (-0.18, -0.21, 0.240)),
        ("SM_HB_StockTouring", (0.28, 0.0, 0.99)),
        ("SM_Mir_StockChrome", (0.29, 0.0, 1.06)),
        ("SM_HL_StockHalogen", (0.50, 0.0, 0.93)),
        ("SM_FW_Spoke19", (0.695, 0.0, 0.340)),
        ("SM_RW_Spoke18", (-0.695, 0.0, 0.330)),
    ]
    if os.environ.get("MYCLASSIC_SHOW_RIDER", "0") == "1":
        parts.append(("SM_Rider_Classic", (0.0, 0.0, 0.0)))
    for stem, loc in parts:
        bpy.ops.import_scene.fbx(filepath=str(OUT_DIR / f"{stem}.fbx"))
        for o in bpy.context.selected_objects:
            o.location = loc

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    cam_data = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Exact orthographic side view matching photo scale for overlay check
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.65
    cam.location = (0.0, -4.0, 0.68)
    cam.rotation_euler = (Vector((0.0, 0.0, 0.68)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    side_path = OUT_DIR / "preview_rebuilt_side.png"
    scene.render.filepath = str(side_path)
    bpy.ops.render.render(write_still=True)

    # Also render left-side + 3/4 perspective
    cam_data.type = "PERSP"
    cam_data.lens = 45.0
    for name, loc, tgt in [
        ("preview_fix_left", (0.0, 3.8, 0.66), (0.0, 0.0, 0.62)),
        ("preview_fix_rear3q", (-2.1, -1.7, 1.05), (-0.15, 0.0, 0.56)),
        ("preview_fix_front_cu", (1.25, 1.15, 1.28), (0.25, 0.0, 0.88)),
    ]:
        cam.location = loc
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(OUT_DIR / f"{name}.png")
        bpy.ops.render.render(write_still=True)

    # Pixel-accurate silhouette overlay vs user's real Classic 350 photo
    if REF_PHOTO.exists():
        ref = bpy.data.images.load(str(REF_PHOTO))
        ren = bpy.data.images.load(str(side_path))
        rw, rh = ref.size
        sw, sh = ren.size
        rpx = np.array(ref.pixels[:]).reshape(rh, rw, 4)
        spx = np.array(ren.pixels[:]).reshape(sh, sw, 4)
        # Align photo axle midpoint to render center & scale photo to same pixels/meter (sw / 2.65)
        ys, xs = np.where(rpx[:, :, 3] > 0.45)
        p_xmin, p_xmax, p_ymin = int(xs.min()), int(xs.max()), int(ys.min())
        ppm_ref = (p_xmax - p_xmin) / 2.145
        ppm_ren = sw / 2.65
        out = np.ones((sh, sw, 4), dtype=np.float32)  # white bg
        # Map every render pixel back into ref photo coordinates (shifting ref +0.08m onto ±0.695 axles)
        gy, gx = np.mgrid[0:sh, 0:sw]
        xm = (gx - sw * 0.5) / ppm_ren
        zm = (gy - sh * 0.5) / ppm_ren + 0.68
        ref_x = np.round((xm + 0.08) * ppm_ref + 0.5 * (p_xmin + p_xmax)).astype(int)
        ref_y = np.round(zm * ppm_ref + p_ymin).astype(int)
        valid = (ref_x >= 0) & (ref_x < rw) & (ref_y >= 0) & (ref_y < rh)
        ref_mask = np.zeros((sh, sw), dtype=bool)
        ref_mask[valid] = rpx[ref_y[valid], ref_x[valid], 3] > 0.45
        ren_mask = spx[:, :, 3] > 0.45
        # Grey = BOTH match | RED = real bike only (missing!) | BLUE = our bike only (too big!)
        out[ref_mask & ren_mask, :3] = [0.22, 0.25, 0.28]
        out[ref_mask & ~ren_mask, :3] = [0.92, 0.20, 0.18]
        out[~ref_mask & ren_mask, :3] = [0.15, 0.52, 0.95]
        ov = bpy.data.images.new("Overlay", width=sw, height=sh, alpha=True)
        ov.pixels[:] = out.ravel().tolist()
        ov.filepath_raw = str(OUT_DIR / "preview_overlay.png")
        ov.file_format = "PNG"
        ov.save()
        match_pct = 100.0 * (ref_mask & ren_mask).sum() / max(1, (ref_mask | ren_mask).sum())
        print(f"OVERLAY_IOU {match_pct:.1f}%")


def main():
    build_base_chassis()
    build_front_fork()
    build_tank()
    build_exhausts()
    build_handlebars()
    build_seats()
    build_wheels()
    build_guards_and_accessories()
    build_garage_studio()
    build_rider((0.235, 0.315, 1.115), (-0.001, 0.277, 1.041), 0.0, "SM_Rider_Classic")
    build_rider((0.240, 0.320, 1.265), (0.002, 0.279, 1.113), 0.0, "SM_Rider_Ape")
    build_rider((0.190, 0.270, 0.955), (-0.022, 0.255, 1.014), 4.0, "SM_Rider_Cafe")
    if os.environ.get("MYCLASSIC_RENDER_PREVIEW", "0") == "1":
        render_assembled_preview()
    print(f"Done generating photo-matched Classic 350 meshes into {OUT_DIR}")


if __name__ == "__main__":
    main()
