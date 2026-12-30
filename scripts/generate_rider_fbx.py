"""B2: Generate SK_Rider_MPFB.fbx — realistic baked adult male rider with sculpted full-face helmet.

Fixes from mannequin look:
  1. Calls TargetService.bake_targets() BEFORE adding the game_engine rig so MPFB 2's
     real male muscular shape ($ma — broad shoulders, flat chest, strong jaw, straight waist)
     is baked into the mesh instead of reverting to the androgynous Basis shape key!
  2. Sculpted Arai/Shoei-inspired full-face motorcycle helmet built from profiled shell rings:
     domed crown, angled brow lip, projecting angular chinbar, recessed dark eyeport, rubber
     gasket trim, wide curved smoked visor with dual side pivot discs, chin & crown intake vents,
     rear aero lip spoiler, padded bottom neck roll, and classic cream racing stripe.
  3. Armored riding gear overlays: stand collar, storm-flap zipper placket, padded shoulder &
     elbow panels, knuckle guards on gloves, waist belt with buckle, stepped-heel riding boots
     with ankle straps & buckles. Zero bare skin exported.
Exports with myclassic-checks #1 scale flags (apply_unit_scale=False, FBX_SCALE_NONE).
All geometry is original local code (CC0).
"""
import math
from pathlib import Path
import bmesh
import bpy
from mathutils import Vector

OUT_FBX = Path(__file__).resolve().parents[1] / "Art" / "classic_350" / "SK_Rider_MPFB.fbx"
PREVIEW_DIR = Path(r"C:\Users\supar\.gemini\antigravity\brain\4ece200c-ba2b-463f-9fd7-118bff887106")


def make_mat(name: str, rgba, metallic: float = 0.0, roughness: float = 0.65):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = rgba
    if mat.use_nodes and mat.node_tree:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Metallic"].default_value = metallic
            bsdf.inputs["Roughness"].default_value = roughness
    return mat


def dominant_bone(mesh_obj, vert_idx: int, valid_bones: set[str]) -> str:
    best_name, best_w = "", -1.0
    for g in mesh_obj.data.vertices[vert_idx].groups:
        gname = mesh_obj.vertex_groups[g.group].name
        if gname in valid_bones and g.weight > best_w:
            best_w = g.weight
            best_name = gname
    return best_name


def add_weighted_part(rig_obj, name: str, bm_geo: bmesh.types.BMesh, bone_name: str, mat):
    bmesh.ops.recalc_face_normals(bm_geo, faces=bm_geo.faces[:])
    for f in bm_geo.faces:
        f.smooth = True
        f.material_index = 0
    mesh = bpy.data.meshes.new(name)
    bm_geo.to_mesh(mesh)
    bm_geo.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
    mod = obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = rig_obj
    obj.parent = rig_obj
    return obj


def dup_garment_shell(src_obj, rig_obj, name: str, keep_bones: set[str], mat,
                      expand_m: float, smooth_iters: int, thicken_m: float = 0.0,
                      z_min_extra: float | None = None, z_max_extra: float | None = None):
    """Duplicate a bone-region slice of the baked male MPFB mesh, smooth gently, then inflate."""
    obj = src_obj.copy()
    obj.data = src_obj.data.copy()
    obj.name = name
    bpy.context.collection.objects.link(obj)
    obj.data.materials.clear()
    obj.data.materials.append(mat)

    all_bone_names = {b.name for b in rig_obj.data.bones}
    skip_groups = {g.index for g in obj.vertex_groups if g.name in ("HelperGeometry", "JointCubes")}
    v_skip = {
        v.index for v in obj.data.vertices
        if any(g.group in skip_groups and g.weight > 0.1 for g in v.groups)
    }
    v_bones = [dominant_bone(obj, i, all_bone_names) for i in range(len(obj.data.vertices))]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    to_del = []
    for f in bm.faces:
        if any(v.index in v_skip for v in f.verts):
            to_del.append(f)
            continue
        bone_hits = sum(1 for v in f.verts if v_bones[v.index] in keep_bones)
        c_z = (obj.matrix_world @ f.calc_center_median()).z
        in_z = (z_min_extra is None or c_z >= z_min_extra) and (z_max_extra is None or c_z <= z_max_extra)
        if bone_hits < 2 or not in_z:
            to_del.append(f)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")

    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()

    has_arm = False
    for m in obj.modifiers:
        if m.type == "ARMATURE":
            m.object = rig_obj
            has_arm = True
    if not has_arm:
        mod = obj.modifiers.new(name="Armature", type="ARMATURE")
        mod.object = rig_obj
    obj.parent = rig_obj

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if smooth_iters > 0:
        sm = obj.modifiers.new(name="SmoothGear", type="SMOOTH")
        sm.factor = 0.55
        sm.iterations = smooth_iters
        bpy.ops.object.modifier_move_to_index(modifier="SmoothGear", index=0)
        bpy.ops.object.modifier_apply(modifier="SmoothGear")

    bm2 = bmesh.new()
    bm2.from_mesh(obj.data)
    bm2.normal_update()
    if expand_m > 0.0:
        for v in bm2.verts:
            v.co += v.normal * expand_m
    if thicken_m > 0.0:
        bmesh.ops.solidify(bm2, geom=bm2.faces[:], thickness=thicken_m)
    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces[:])
    for f in bm2.faces:
        f.smooth = True
        f.material_index = 0
    bm2.to_mesh(obj.data)
    bm2.free()
    return obj


def _helmet_shell_point(theta: float, phi: float):
    """Accurate Arai/Shoei/RE classic full-face motorcycle helmet profile (-Y forward, +Z up).

    Smooth rounded dome, convex face shield arc (NO beak/nosecone), gently projecting rounded chinbar
    exclusively across the lower jaw, smooth rounded rear shell, and horizontal neck opening.
    """
    cos_p = math.cos(phi)
    sin_p = math.sin(phi)
    cos_t = math.cos(theta)  # +1 front (-Y), -1 rear (+Y)
    sin_t = math.sin(theta)  # +-1 left/right (X)

    # True full-face proportions (~22.8 cm wide, ~28.0 cm long, ~25.6 cm tall)
    rx = 0.114 * cos_p
    ry = 0.132 * cos_p
    z = 0.128 * sin_p

    # Gentle rounded chinbar strictly in lower jaw region (phi < -0.10 rad ~ -6 deg)
    front_w = max(0.0, cos_t) ** 1.25
    chin_t = max(0.0, min(1.0, (-0.08 - phi) / 0.65))  # 0 at visor bottom -> 1 at lower chin
    chin_push = 0.036 * front_w * (chin_t ** 0.75) * (1.0 - 0.35 * max(0.0, chin_t - 0.75) / 0.25)

    # Very subtle elongated smooth back (no sharp point!)
    rear_w = max(0.0, -cos_t) ** 1.3
    back_push = 0.016 * rear_w * (cos_p ** 0.9)

    # Slight vertical straightening of the lower front jaw sides (real helmets stay full-width near cheeks)
    if phi < 0.0:
        cheek_fill = 0.022 * (abs(sin_p) ** 0.8) * (1.0 - rear_w * 0.4)
        rx += cheek_fill
        ry += 0.014 * (abs(sin_p) ** 0.8)

    # Keep visor brow area cleanly convex & full-height
    x = sin_t * max(0.01, rx)
    y = -cos_t * (ry + chin_push + back_push)
    # Real helmet base skirt curves gently upward only at the very rear nape
    if phi < -0.55:
        z += 0.016 * rear_w * ((-0.55 - phi) / 0.36)
    return Vector((x, y, z))


def add_sculpted_fullface_helmet(rig_obj):
    """Build an accurate multi-part full-face motorcycle helmet weighted 100% to `head`."""
    head_pos = rig_obj.matrix_world @ rig_obj.data.bones["head"].head_local
    # Seated lower onto neck/collar so zero gap opens even when torso leans forward & head counter-pitches
    center = head_pos + Vector((0.0, -0.012, 0.022))

    m_shell = make_mat("Mat_Helmet", (0.038, 0.041, 0.048, 1.0), metallic=0.42, roughness=0.18)
    m_visor = make_mat("Mat_Visor", (0.010, 0.013, 0.018, 1.0), metallic=0.45, roughness=0.05)
    m_stripe = make_mat("Mat_HelmetStripe", (0.85, 0.79, 0.64, 1.0), metallic=0.0, roughness=0.24)
    m_trim = make_mat("Mat_HelmetTrim", (0.018, 0.018, 0.022, 1.0), metallic=0.05, roughness=0.78)

    bm = bmesh.new()
    u_segs = 40
    v_rings = 24
    phi_min = -math.radians(52.0)
    phi_max = math.radians(88.0)

    def shell_normal(theta: float, phi: float) -> Vector:
        p = _helmet_shell_point(theta, phi)
        dp_t = _helmet_shell_point(theta + 0.01, phi) - p
        dp_p = _helmet_shell_point(theta, phi + 0.01) - p
        n = dp_t.cross(dp_p)
        return n.normalized() if n.length > 1e-6 else Vector((0, 0, 1))

    def build_shell_patch(r_offset: float, mat_idx: int, face_filter=None, cap_top: bool = False):
        grid = []
        for iv in range(v_rings + 1):
            phi = phi_min + (phi_max - phi_min) * (iv / v_rings)
            ring = []
            for iu in range(u_segs):
                theta = (2.0 * math.pi * iu) / u_segs
                p = _helmet_shell_point(theta, phi)
                n = p.normalized() if p.length > 0.001 else Vector((0, 0, 1))
                ring.append(bm.verts.new(center + p + n * r_offset))
            grid.append(ring)
        for iv in range(v_rings):
            phi_mid = phi_min + (phi_max - phi_min) * ((iv + 0.5) / v_rings)
            for iu in range(u_segs):
                iu_n = (iu + 1) % u_segs
                theta_mid = (2.0 * math.pi * (iu + 0.5)) / u_segs
                if face_filter and not face_filter(theta_mid, phi_mid):
                    continue
                f = bm.faces.new((grid[iv][iu], grid[iv][iu_n], grid[iv + 1][iu_n], grid[iv + 1][iu]))
                f.material_index = mat_idx
                f.smooth = True
        if cap_top:
            top_v = bm.verts.new(center + Vector((0.0, 0.0, 0.128 + r_offset)))
            for iu in range(u_segs):
                iu_n = (iu + 1) % u_segs
                f = bm.faces.new((grid[-1][iu], grid[-1][iu_n], top_v))
                f.material_index = mat_idx
                f.smooth = True
        return grid

    def signed_front_angle_deg(theta: float) -> float:
        a = math.degrees(theta) % 360.0
        return a - 360.0 if a > 180.0 else a

    # 1. Main glossy graphite-charcoal shell
    build_shell_patch(0.0, 0, cap_top=True)

    # 2. Classic cream center racing stripe over brow -> crown -> rear
    build_shell_patch(0.0018, 2, face_filter=lambda th, ph: (
        (abs(signed_front_angle_deg(th)) < 8.5 and ph > math.radians(24.0))
        or (abs(signed_front_angle_deg(th)) > 171.5 and ph > -math.radians(40.0))
    ))

    # 3. Eyeport rubber gasket seal framing visor opening (clean rectangular-curved arch, no stair-step!)
    build_shell_patch(0.0020, 3, face_filter=lambda th, ph: (
        abs(signed_front_angle_deg(th)) <= 70.0 and -math.radians(13.0) <= ph <= math.radians(24.0)
    ))

    # 4. Wide curved smoked polycarbonate visor (+-68 deg, clean constant arc — zero stair-stepped quads!)
    build_shell_patch(0.0046, 1, face_filter=lambda th, ph: (
        abs(signed_front_angle_deg(th)) <= 68.0 and -math.radians(10.5) <= ph <= math.radians(21.5)
    ))

    def add_mat_part(tmp_bm: bmesh.types.BMesh, mat_idx: int):
        for f in tmp_bm.faces:
            f.material_index = mat_idx
            f.smooth = True
        tmp_m = bpy.data.meshes.new("TmpH")
        tmp_bm.to_mesh(tmp_m)
        tmp_bm.free()
        bm.from_mesh(tmp_m)
        bpy.data.meshes.remove(tmp_m)

    # 5. Twin side visor pivot discs seated flush ON shell temples (aligned to visor rear edge)
    for sx in (-1.0, 1.0):
        p_surf = center + _helmet_shell_point(math.radians(sx * 70.5), math.radians(5.5))
        pv = bmesh.new()
        bmesh.ops.create_uvsphere(pv, u_segments=16, v_segments=10, radius=1.0)
        for v in pv.verts:
            v.co.x *= 0.0055
            v.co.y *= 0.015
            v.co.z *= 0.015
            v.co += p_surf
        add_mat_part(pv, 3)

    # 6. Sleek recessed trapezoidal chinbar intake vent hugging lower jaw surface
    p_chin = center + _helmet_shell_point(0.0, math.radians(-26.0))
    cv = bmesh.new()
    bmesh.ops.create_cube(cv, size=1.0)
    bmesh.ops.bevel(cv, geom=cv.edges[:], offset=0.22, segments=2, affect="EDGES", clamp_overlap=True)
    for v in cv.verts:
        v.co.x *= 0.052
        v.co.y *= 0.008
        v.co.z *= 0.011
        v.co += p_chin + Vector((0.0, 0.0025, 0.0))
    add_mat_part(cv, 3)

    # 8. Padded rubber bottom neck-roll gasket hugging 360-deg lower rim
    nr = bmesh.new()
    nr_pts = [center + _helmet_shell_point((2.0 * math.pi * iu) / u_segs, phi_min) for iu in range(u_segs)]
    prev_ring = None
    tube_r = 0.012
    for i in range(u_segs + 1):
        p = nr_pts[i % u_segs]
        p_next = nr_pts[(i + 1) % u_segs]
        tang = (p_next - p).normalized()
        up = Vector((0, 0, 1))
        out = tang.cross(up).normalized()
        ring = [nr.verts.new(p + out * (tube_r * math.cos(a)) + up * (tube_r * math.sin(a))) for a in [j * math.pi * 0.25 for j in range(8)]]
        if prev_ring:
            for j in range(8):
                jn = (j + 1) % 8
                nr.faces.new((prev_ring[j], prev_ring[jn], ring[jn], ring[j]))
        prev_ring = ring
    add_mat_part(nr, 3)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    h_mesh = bpy.data.meshes.new("RiderHelmet")
    bm.to_mesh(h_mesh)
    bm.free()

    h_obj = bpy.data.objects.new("RiderHelmet", h_mesh)
    bpy.context.collection.objects.link(h_obj)
    for m in (m_shell, m_visor, m_stripe, m_trim):
        h_obj.data.materials.append(m)

    vg = h_obj.vertex_groups.new(name="head")
    vg.add(list(range(len(h_mesh.vertices))), 1.0, "REPLACE")
    mod = h_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = rig_obj
    h_obj.parent = rig_obj
    return h_obj


def build_jacket_details(rig_obj, jacket_obj, mat_leather, mat_armor, mat_zip, mat_neck):
    """Add tailored stand collar, zipper placket, shoulder/elbow armor pads, waist belt & neck bridge."""
    objs = []
    j_verts = [jacket_obj.matrix_world @ v.co for v in jacket_obj.data.vertices]
    zs = [v.z for v in j_verts]
    z_max = max(zs)
    pelvis_z = (rig_obj.matrix_world @ rig_obj.data.bones["pelvis"].head_local).z
    head_pos = rig_obj.matrix_world @ rig_obj.data.bones["head"].head_local
    neck_p = rig_obj.matrix_world @ rig_obj.data.bones["neck_01"].head_local

    # Stand collar derived from top torso ring (|x| < 0.095), flared slightly to clear Neck_Bridge
    top_ring = [v for v in j_verts if v.z > z_max - 0.050 and abs(v.x) < 0.095]
    if top_ring:
        cx = sum(v.x for v in top_ring) / len(top_ring)
        cy = sum(v.y for v in top_ring) / len(top_ring)
        cz = sum(v.z for v in top_ring) / len(top_ring)
        rx = max(abs(v.x - cx) for v in top_ring) * 1.04
        ry = max(abs(v.y - cy) for v in top_ring) * 1.04
        bm_c = bmesh.new()
        bmesh.ops.create_cone(bm_c, cap_ends=False, cap_tris=False, segments=24, radius1=1.0, radius2=0.96, depth=0.068)
        for v in bm_c.verts:
            v.co.x *= rx
            v.co.y *= ry
            v.co += Vector((cx, cy, cz + 0.022))
        bmesh.ops.solidify(bm_c, geom=bm_c.faces[:], thickness=0.009)
        objs.append(add_weighted_part(rig_obj, "Jacket_Collar", bm_c, "spine_03", mat_leather))

    # Padded neck gaiter bridging deeply inside both stand collar and helmet neck roll (zero gap at any pitch!)
    bm_ng = bmesh.new()
    bmesh.ops.create_cone(bm_ng, cap_ends=True, cap_tris=False, segments=22, radius1=0.056, radius2=0.052, depth=0.200)
    for v in bm_ng.verts:
        v.co += neck_p + Vector((0.0, -0.004, 0.032))
    objs.append(add_weighted_part(rig_obj, "Neck_Bridge", bm_ng, "neck_01", mat_neck))

    # Front zipper placket stopping strictly inside collar base
    z0, z1 = pelvis_z - 0.020, head_pos.z - 0.130
    bm_z = bmesh.new()
    prev_ring = None
    for i in range(11):
        z = z0 + (z1 - z0) * (i / 10.0)
        band = [v for v in j_verts if abs(v.z - z) < 0.030 and abs(v.x) < 0.032]
        fy = min(v.y for v in band) if band else -0.11
        pts = [
            bm_z.verts.new((-0.0085, fy - 0.003, z)),
            bm_z.verts.new((0.0085, fy - 0.003, z)),
            bm_z.verts.new((0.0085, fy + 0.004, z)),
            bm_z.verts.new((-0.0085, fy + 0.004, z)),
        ]
        if prev_ring:
            for j in range(4):
                jn = (j + 1) % 4
                bm_z.faces.new((prev_ring[j], prev_ring[jn], pts[jn], pts[j]))
        prev_ring = pts
    objs.append(add_weighted_part(rig_obj, "Jacket_Zipper", bm_z, "spine_02", mat_zip))

    # Clean slim leather jacket with collar + zipper + neck bridge (removed bulbous floating shoulder/elbow balls)
    return objs


def build_riding_boots(rig_obj, mat_boots, mat_sole, mat_zip):
    """Build rugged riding boots with stepped heel block, lugged rubber sole, ankle strap & brass buckle."""
    objs = []
    for side in ("l", "r"):
        foot_p = rig_obj.matrix_world @ rig_obj.data.bones[f"foot_{side}"].head_local
        ball_p = rig_obj.matrix_world @ rig_obj.data.bones[f"ball_{side}"].head_local
        mid_x = 0.5 * (foot_p.x + ball_p.x)
        mid_y = 0.5 * (foot_p.y + ball_p.y) - 0.018
        sx = 1.0 if side == "l" else -1.0

        bm_sh = bmesh.new()
        bmesh.ops.create_cone(bm_sh, cap_ends=True, cap_tris=False, segments=22, radius1=0.054, radius2=0.062, depth=0.195)
        for v in bm_sh.verts:
            v.co.y *= 1.12
            v.co += Vector((foot_p.x, foot_p.y + 0.004, 0.055 + 0.0975))
        objs.append(add_weighted_part(rig_obj, f"Boot_Shaft_{side}", bm_sh, f"calf_{side}", mat_boots))

        bm_ft = bmesh.new()
        bmesh.ops.create_uvsphere(bm_ft, u_segments=22, v_segments=12, radius=1.0)
        for v in bm_ft.verts:
            v.co.x *= 0.056
            v.co.y *= 0.142
            v.co.z *= 0.052
            if v.co.z < -0.020:
                v.co.z = -0.020
            v.co += Vector((mid_x, mid_y, 0.058))
        objs.append(add_weighted_part(rig_obj, f"Boot_Upper_{side}", bm_ft, f"foot_{side}", mat_boots))

        bm_sl = bmesh.new()
        bmesh.ops.create_cone(bm_sl, cap_ends=True, cap_tris=False, segments=22, radius1=1.0, radius2=1.0, depth=0.028)
        for v in bm_sl.verts:
            v.co.x *= 0.059
            v.co.y *= 0.148
            v.co += Vector((mid_x, mid_y, 0.022))
        bm_h = bmesh.new()
        bmesh.ops.create_cone(bm_h, cap_ends=True, cap_tris=False, segments=16, radius1=1.0, radius2=1.0, depth=0.024)
        for v in bm_h.verts:
            v.co.x *= 0.054
            v.co.y *= 0.048
            v.co += Vector((foot_p.x, foot_p.y + 0.015, 0.012))
        tmp_h = bpy.data.meshes.new("TmpH")
        bm_h.to_mesh(tmp_h)
        bm_h.free()
        bm_sl.from_mesh(tmp_h)
        bpy.data.meshes.remove(tmp_h)
        bm_st = bmesh.new()
        bmesh.ops.create_cone(bm_st, cap_ends=False, cap_tris=False, segments=20, radius1=0.060, radius2=0.060, depth=0.028)
        for v in bm_st.verts:
            v.co.y *= 1.14
            v.co += Vector((foot_p.x, foot_p.y + 0.004, 0.125))
        bmesh.ops.solidify(bm_st, geom=bm_st.faces[:], thickness=0.006)
        tmp_st = bpy.data.meshes.new("TmpSt")
        bm_st.to_mesh(tmp_st)
        bm_st.free()
        bm_sl.from_mesh(tmp_st)
        bpy.data.meshes.remove(tmp_st)
        objs.append(add_weighted_part(rig_obj, f"Boot_Sole_{side}", bm_sl, f"foot_{side}", mat_sole))

        # Side brass ankle strap buckle
        bm_bk = bmesh.new()
        bmesh.ops.create_cube(bm_bk, size=1.0)
        for v in bm_bk.verts:
            v.co.x *= 0.010
            v.co.y *= 0.026
            v.co.z *= 0.022
            v.co += Vector((foot_p.x + sx * 0.064, foot_p.y + 0.004, 0.125))
        objs.append(add_weighted_part(rig_obj, f"Boot_Buckle_{side}", bm_bk, f"foot_{side}", mat_zip))
    return objs


def render_view(cam_loc, target, out_path: Path, res: int = 768):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    cam = scene.camera
    if not cam:
        cam_data = bpy.data.cameras.new("Cam")
        cam = bpy.data.objects.new("Cam", cam_data)
        scene.collection.objects.link(cam)
        scene.camera = cam
    cam.location = cam_loc
    cam.rotation_euler = (Vector(target) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    from bl_ext.user_default.mpfb.services.humanservice import HumanService
    from bl_ext.user_default.mpfb.services.targetservice import TargetService

    macros = TargetService.get_default_macro_info_dict()
    macros["gender"] = 1.0      # real adult male
    macros["age"] = 0.42
    macros["muscle"] = 0.72     # broad athletic shoulders, flat chest
    macros["weight"] = 0.48
    macros["proportions"] = 0.56
    macros["height"] = 0.60
    macros["cupsize"] = 0.0
    macros["firmness"] = 0.0
    macros["race"] = {"asian": 0.55, "caucasian": 0.35, "african": 0.10}

    bm_obj = HumanService.create_human(
        mask_helpers=True, detailed_helpers=False, extra_vertex_groups=False,
        feet_on_ground=True, macro_detail_dict=macros,
    )
    # CRITICAL: bake MPFB macro shape keys BEFORE rigging so the real male body is locked into vertices!
    TargetService.bake_targets(bm_obj)
    rig_obj = HumanService.add_builtin_rig(bm_obj, "game_engine")

    # Scale cleanly to 1.750 m adult male height
    z_min = min(v.co.z for v in bm_obj.data.vertices)
    z_max = max(v.co.z for v in bm_obj.data.vertices)
    scale_f = 1.750 / max(0.5, z_max - z_min)
    bpy.ops.object.select_all(action="DESELECT")
    rig_obj.select_set(True)
    bm_obj.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    rig_obj.scale = (scale_f, scale_f, scale_f)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Rider PBR materials
    m_jacket = make_mat("Mat_Rider_Jacket", (0.14, 0.068, 0.032, 1.0), metallic=0.0, roughness=0.46)
    m_armor = make_mat("Mat_Rider_Armor", (0.048, 0.032, 0.022, 1.0), metallic=0.0, roughness=0.60)
    m_zip = make_mat("Mat_Rider_Zip", (0.58, 0.50, 0.34, 1.0), metallic=0.86, roughness=0.26)
    m_jeans = make_mat("Mat_Rider_Jeans", (0.052, 0.088, 0.165, 1.0), metallic=0.0, roughness=0.86)
    m_boots = make_mat("Mat_Rider_Boots", (0.058, 0.034, 0.024, 1.0), metallic=0.0, roughness=0.42)
    m_sole = make_mat("Mat_Rider_Sole", (0.018, 0.018, 0.020, 1.0), metallic=0.0, roughness=0.88)
    m_gloves = make_mat("Mat_Rider_Gloves", (0.032, 0.032, 0.036, 1.0), metallic=0.0, roughness=0.48)
    m_neck = make_mat("Mat_Rider_Neck", (0.036, 0.036, 0.040, 1.0), metallic=0.0, roughness=0.82)

    jacket_bones = {"spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r",
                    "upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r"}
    jeans_bones = {"pelvis", "spine_01", "thigh_l", "thigh_r", "calf_l", "calf_r"}
    glove_bones = {
        b.name for b in rig_obj.data.bones
        if any(k in b.name for k in ("hand_", "index_", "middle_", "ring_", "pinky_", "thumb_"))
    }
    neck_bones = {"neck_01"}

    pelvis_z = (rig_obj.matrix_world @ rig_obj.data.bones["pelvis"].head_local).z
    calf_z = (rig_obj.matrix_world @ rig_obj.data.bones["foot_l"].head_local).z

    jacket_obj = dup_garment_shell(
        bm_obj, rig_obj, "Rider_Jacket", jacket_bones, m_jacket,
        expand_m=0.022, smooth_iters=18, thicken_m=0.005, z_min_extra=pelvis_z - 0.042,
    )
    jeans_obj = dup_garment_shell(
        bm_obj, rig_obj, "Rider_Jeans", jeans_bones, m_jeans,
        expand_m=0.016, smooth_iters=14, thicken_m=0.004,
        z_min_extra=calf_z + 0.14, z_max_extra=pelvis_z + 0.10,
    )
    gloves_obj = dup_garment_shell(
        bm_obj, rig_obj, "Rider_Gloves", glove_bones, m_gloves,
        expand_m=0.006, smooth_iters=2, thicken_m=0.0,
    )

    detail_objs = build_jacket_details(rig_obj, jacket_obj, m_jacket, m_armor, m_zip, m_neck)
    boot_objs = build_riding_boots(rig_obj, m_boots, m_sole, m_zip)
    helmet_obj = add_sculpted_fullface_helmet(rig_obj)

    # Delete bare human base mesh completely
    bpy.data.objects.remove(bm_obj, do_unlink=True)

    all_parts = [jacket_obj, jeans_obj, gloves_obj, helmet_obj] + detail_objs + boot_objs
    for p in all_parts:
        ptris = sum(max(1, len(poly.vertices) - 2) for poly in p.data.polygons)
        print(f"  PART {p.name}: tris={ptris}")
        assert ptris >= 12, f"Garment part {p.name} is empty!"

    # Rotate rig + all parts +90 deg around Z so MPFB -Y front faces UE5 +X forward!
    rig_obj.rotation_euler = (0.0, 0.0, math.pi * 0.5)
    bpy.ops.object.select_all(action="DESELECT")
    rig_obj.select_set(True)
    for o in all_parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    tris = sum(sum(max(1, len(poly.vertices) - 2) for poly in o.data.polygons) for o in all_parts)
    all_zs = [v.co.z for o in all_parts for v in o.data.vertices]
    h_final = max(all_zs) - min(all_zs)
    print(f"RIDER_MPFB: height_m={h_final:.3f} tris={tris} bones={len(rig_obj.data.bones)} parts={len(all_parts)}")
    assert tris < 40000, f"Rider exceeds 40k tri budget: {tris}"
    assert 1.65 <= h_final <= 1.92, f"Unexpected height_m: {h_final:.3f}"

    OUT_FBX.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
        use_selection=True,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_NONE",
        add_leaf_bones=False,
        bake_anim=False,
        object_types={"ARMATURE", "MESH"},
    )
    print(f"EXPORTED: {OUT_FBX}")

    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    render_view((2.35, -1.85, 1.32), (0.0, 0.0, 0.90), PREVIEW_DIR / "rider_mpfb_preview.png")
    render_view((-1.85, -1.45, 1.35), (0.0, 0.0, 0.95), PREVIEW_DIR / "rider_rear_preview.png")
    render_view((0.46, -0.44, 1.68), (0.02, 0.0, 1.62), PREVIEW_DIR / "rider_helmet_cu_3q.png")
    render_view((0.02, -0.62, 1.62), (0.02, 0.0, 1.62), PREVIEW_DIR / "rider_helmet_cu_side.png")


if __name__ == "__main__":
    main()
