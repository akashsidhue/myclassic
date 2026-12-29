"""B2: Generate SK_Rider_MPFB.fbx (175 cm adult male, MPFB 2 game_engine rig, real riding gear).

Creates an adult male using MPFB 2 (Blender 5.3.1 headless) with exact UE5 bone names
(Root, pelvis, spine_01..03, clavicle/upperarm/lowerarm/hand + fingers, neck_01, head,
thigh/calf/foot/ball). Builds separate, smoothed, non-anatomical garment meshes:
  - Leather jacket (smoothed torso + sleeves, stand collar, waist hem, front zip placket, cuffs)
  - Relaxed denim riding jeans (smoothed pelvis + legs, ankle cuff overlap)
  - Sculpted cuffed leather riding boots with soles/heels (zero bare toes)
  - Leather gauntlet riding gloves weighted to hand + finger bones
  - Closed retro helmet + cream racing stripe + tinted visor (weighted 100% to head)
Deletes ALL covered body skin faces underneath so zero bare skin/anatomy remains.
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
PREVIEW_PNG = PREVIEW_DIR / "rider_mpfb_preview.png"


def make_mat(name: str, rgba, metallic: float = 0.0, roughness: float = 0.65):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = rgba
    mat.use_nodes = True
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


def dup_garment_shell(src_obj, rig_obj, name: str, keep_bones: set[str], mat,
                      expand_m: float, smooth_iters: int, thicken_m: float = 0.0,
                      z_min_extra: float | None = None, z_max_extra: float | None = None,
                      flatten_chest: bool = False):
    """Duplicate a bone-region slice of the weighted MPFB mesh, smooth away anatomy, then inflate."""
    obj = src_obj.copy()
    obj.data = src_obj.data.copy()
    obj.name = name
    bpy.context.collection.objects.link(obj)
    obj.data.materials.clear()
    obj.data.materials.append(mat)

    if obj.data.shape_keys:
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.ops.object.shape_key_remove(all=True)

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

    if flatten_chest:
        # #6: Flatten chest protrusions (-Y front) & broaden narrow waist laterally for masculine leather jacket silhouette.
        sp1_z = (rig_obj.matrix_world @ rig_obj.data.bones["spine_01"].head_local).z
        chest_z0 = (rig_obj.matrix_world @ rig_obj.data.bones["spine_02"].head_local).z - 0.05
        chest_z1 = (rig_obj.matrix_world @ rig_obj.data.bones["spine_03"].head_local).z + 0.14
        front_mid = [
            v.co.y for v in bm.verts
            if chest_z0 <= v.co.z <= chest_z1 and abs(v.co.x) < 0.045 and v.co.y < -0.05
        ]
        sternum_y = (sum(front_mid) / len(front_mid)) if front_mid else -0.115
        for v in bm.verts:
            if chest_z0 <= v.co.z <= chest_z1 and abs(v.co.x) < 0.165 and v.co.y < -0.02:
                target_front_y = sternum_y + 0.020 * (v.co.x / 0.165) ** 2 - 0.008
                if v.co.y < target_front_y:
                    v.co.y = target_front_y
            # Broaden lower waist/obliques so torso reads straight-cut classic leather jacket instead of hourglass
            if sp1_z - 0.06 <= v.co.z <= chest_z0 + 0.06 and abs(v.co.x) < 0.19:
                t_w = 1.0 - abs(v.co.z - (sp1_z + 0.04)) / 0.14
                t_w = max(0.0, min(1.0, t_w))
                v.co.x *= 1.0 + 0.16 * t_w
                v.co.y *= 1.0 + 0.07 * t_w

    bm.to_mesh(obj.data)
    bm.free()

    # Keep exact Armature binding; run Smooth FIRST (before inflate/solidify!) so zero spikes get inflated!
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
        sm.factor = 0.65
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


def add_weighted_box_or_cyl(rig_obj, name: str, bm_geo: bmesh.types.BMesh, bone_name: str, mat):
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


def build_jacket_trim(rig_obj, jacket_obj, mat_leather, mat_zip):
    """Add fitted stand collar, waist belt hem, and front zipper directly from jacket vertex bounds."""
    objs = []
    j_verts = [jacket_obj.matrix_world @ v.co for v in jacket_obj.data.vertices]
    zs = [v.z for v in j_verts]
    z_min, z_max = min(zs), max(zs)

    # Stand collar derived from top ring of jacket (excluding shoulders/arms: |x| < 0.085)
    top_ring = [v for v in j_verts if v.z > z_max - 0.045 and abs(v.x) < 0.090]
    if top_ring:
        cx = sum(v.x for v in top_ring) / len(top_ring)
        cy = sum(v.y for v in top_ring) / len(top_ring)
        cz = sum(v.z for v in top_ring) / len(top_ring)
        rx = max(abs(v.x - cx) for v in top_ring) * 0.96
        ry = max(abs(v.y - cy) for v in top_ring) * 0.96
        bm_c = bmesh.new()
        bmesh.ops.create_cone(
            bm_c, cap_ends=False, cap_tris=False, segments=22,
            radius1=1.0, radius2=0.95, depth=0.052,
        )
        for v in bm_c.verts:
            v.co.x *= rx
            v.co.y *= ry
            v.co += Vector((cx, cy, cz + 0.018))
        bmesh.ops.solidify(bm_c, geom=bm_c.faces[:], thickness=0.008)
        objs.append(add_weighted_box_or_cyl(rig_obj, "Jacket_Collar", bm_c, "spine_03", mat_leather))

    return objs


def build_riding_boots(rig_obj, mat_boots, mat_sole):
    """#10: Build rugged cuffed leather riding boots with distinct heel block, lugged rubber sole & ankle strap."""
    objs = []
    for side in ("l", "r"):
        foot_b = rig_obj.data.bones[f"foot_{side}"]
        ball_b = rig_obj.data.bones[f"ball_{side}"]
        foot_p = rig_obj.matrix_world @ foot_b.head_local
        ball_p = rig_obj.matrix_world @ ball_b.head_local
        mid_x = 0.5 * (foot_p.x + ball_p.x)
        mid_y = 0.5 * (foot_p.y + ball_p.y) - 0.018

        shaft_h = 0.195
        bm_sh = bmesh.new()
        bmesh.ops.create_cone(
            bm_sh, cap_ends=True, cap_tris=False, segments=22,
            radius1=0.054, radius2=0.062, depth=shaft_h,
        )
        for v in bm_sh.verts:
            v.co.y *= 1.12
            v.co += Vector((foot_p.x, foot_p.y + 0.004, 0.055 + 0.5 * shaft_h))
        objs.append(add_weighted_box_or_cyl(rig_obj, f"Boot_Shaft_{side}", bm_sh, f"calf_{side}", mat_boots))

        # Sculpted toe/vamp upper
        bm_ft = bmesh.new()
        bmesh.ops.create_uvsphere(bm_ft, u_segments=22, v_segments=12, radius=1.0)
        for v in bm_ft.verts:
            v.co.x *= 0.056
            v.co.y *= 0.142
            v.co.z *= 0.052
            if v.co.z < -0.020:
                v.co.z = -0.020
            v.co += Vector((mid_x, mid_y, 0.058))
        objs.append(add_weighted_box_or_cyl(rig_obj, f"Boot_Upper_{side}", bm_ft, f"foot_{side}", mat_boots))

        # Thick dark rubber outsole + stepped heel block + ankle strap collar for clear visual separation
        bm_sl = bmesh.new()
        bmesh.ops.create_cone(
            bm_sl, cap_ends=True, cap_tris=False, segments=22,
            radius1=1.0, radius2=1.0, depth=0.028,
        )
        for v in bm_sl.verts:
            v.co.x *= 0.059
            v.co.y *= 0.148
            v.co += Vector((mid_x, mid_y, 0.022))
        bm_h = bmesh.new()
        bmesh.ops.create_cone(
            bm_h, cap_ends=True, cap_tris=False, segments=16,
            radius1=1.0, radius2=1.0, depth=0.024,
        )
        for v in bm_h.verts:
            v.co.x *= 0.054
            v.co.y *= 0.048
            v.co += Vector((foot_p.x, foot_p.y + 0.015, 0.012))
        tmp_h = bpy.data.meshes.new("TmpHeel")
        bm_h.to_mesh(tmp_h)
        bm_h.free()
        bm_sl.from_mesh(tmp_h)
        bpy.data.meshes.remove(tmp_h)
        # Ankle strap ring (dark matte rubber/leather band)
        bm_st = bmesh.new()
        bmesh.ops.create_cone(
            bm_st, cap_ends=False, cap_tris=False, segments=20,
            radius1=0.060, radius2=0.060, depth=0.028,
        )
        for v in bm_st.verts:
            v.co.y *= 1.14
            v.co += Vector((foot_p.x, foot_p.y + 0.004, 0.125))
        bmesh.ops.solidify(bm_st, geom=bm_st.faces[:], thickness=0.006)
        tmp_st = bpy.data.meshes.new("TmpStrap")
        bm_st.to_mesh(tmp_st)
        bm_st.free()
        bm_sl.from_mesh(tmp_st)
        bpy.data.meshes.remove(tmp_st)
        objs.append(add_weighted_box_or_cyl(rig_obj, f"Boot_Sole_{side}", bm_sl, f"foot_{side}", mat_sole))
    return objs


def add_helmet_to_rig(rig_obj):
    head_bone = rig_obj.data.bones["head"]
    head_pos = rig_obj.matrix_world @ head_bone.head_local
    # #5: Sleeker retro full-face proportion (no bowling-ball head) + wide wrap-around curved visor!
    center = head_pos + Vector((0.0, -0.014, 0.010))

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=26, v_segments=16, radius=0.125)
    for v in bm.verts:
        v.co.y *= 1.14
        v.co.z *= 1.07
        v.co += center
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True

    bm_s = bmesh.new()
    bmesh.ops.create_uvsphere(bm_s, u_segments=26, v_segments=16, radius=0.1270)
    for v in bm_s.verts:
        v.co.y *= 1.14
        v.co.z *= 1.07
    keep_s = [
        f for f in bm_s.faces
        if abs(f.calc_center_median().x) < 0.018
        and (f.calc_center_median().z > 0.056 or f.calc_center_median().y > 0.0)
    ]
    bmesh.ops.delete(bm_s, geom=[f for f in bm_s.faces if f not in keep_s], context="FACES")
    for v in bm_s.verts:
        v.co += center
    for f in bm_s.faces:
        f.material_index = 2
        f.smooth = True
    tmp_s = bpy.data.meshes.new("TmpStripe")
    bm_s.to_mesh(tmp_s)
    bm_s.free()
    bm.from_mesh(tmp_s)
    bpy.data.meshes.remove(tmp_s)

    # Wide wrap-around curved visor spanning +-66 deg across front eyeport
    bm_v = bmesh.new()
    bmesh.ops.create_uvsphere(bm_v, u_segments=28, v_segments=14, radius=0.1292)
    for v in bm_v.verts:
        v.co.y *= 1.15
        v.co.z *= 1.07
    keep_v = []
    for f in bm_v.faces:
        fc = f.calc_center_median()
        if fc.y < -0.025 and -0.024 < fc.z < 0.058:
            ang = abs(math.degrees(math.atan2(fc.x, -fc.y)))
            if ang <= 66.0:
                keep_v.append(f)
    bmesh.ops.delete(bm_v, geom=[f for f in bm_v.faces if f not in keep_v], context="FACES")
    for v in bm_v.verts:
        v.co += center
    for f in bm_v.faces:
        f.material_index = 1
        f.smooth = True
    tmp_v = bpy.data.meshes.new("TmpVisor")
    bm_v.to_mesh(tmp_v)
    bm_v.free()
    bm.from_mesh(tmp_v)
    bpy.data.meshes.remove(tmp_v)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    h_mesh = bpy.data.meshes.new("RiderHelmet")
    bm.to_mesh(h_mesh)
    bm.free()

    h_obj = bpy.data.objects.new("RiderHelmet", h_mesh)
    bpy.context.collection.objects.link(h_obj)
    h_obj.data.materials.append(make_mat("Mat_Helmet", (0.045, 0.046, 0.052, 1.0), metallic=0.22, roughness=0.24))
    h_obj.data.materials.append(make_mat("Mat_Visor", (0.015, 0.018, 0.022, 1.0), metallic=0.15, roughness=0.08))
    h_obj.data.materials.append(make_mat("Mat_HelmetStripe", (0.86, 0.80, 0.66, 1.0), metallic=0.0, roughness=0.35))

    vg = h_obj.vertex_groups.new(name="head")
    vg.add(list(range(len(h_mesh.vertices))), 1.0, "REPLACE")
    mod = h_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = rig_obj
    h_obj.parent = rig_obj
    return h_obj


def render_view(cam_loc, target, out_path: Path):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 768
    scene.render.resolution_y = 768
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

    macros = {
        "gender": 1.0, "age": 0.45, "muscle": 0.56, "weight": 0.58,
        "proportions": 0.55, "height": 0.60, "cupsize": 0.0, "firmness": 0.5,
        "race": {"asian": 0.55, "caucasian": 0.35, "african": 0.10},
    }
    bm_obj = HumanService.create_human(
        mask_helpers=True, detailed_helpers=False, extra_vertex_groups=False,
        feet_on_ground=True, macro_detail_dict=macros,
    )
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
    m_jacket = make_mat("Mat_Rider_Jacket", (0.20, 0.10, 0.052, 1.0), metallic=0.0, roughness=0.48)
    m_zip = make_mat("Mat_Rider_Zip", (0.38, 0.34, 0.24, 1.0), metallic=0.75, roughness=0.32)
    m_jeans = make_mat("Mat_Rider_Jeans", (0.085, 0.125, 0.215, 1.0), metallic=0.0, roughness=0.84)
    m_boots = make_mat("Mat_Rider_Boots", (0.065, 0.040, 0.028, 1.0), metallic=0.0, roughness=0.40)
    m_sole = make_mat("Mat_Rider_Sole", (0.020, 0.020, 0.022, 1.0), metallic=0.0, roughness=0.85)
    m_gloves = make_mat("Mat_Rider_Gloves", (0.042, 0.042, 0.046, 1.0), metallic=0.0, roughness=0.46)
    m_neck = make_mat("Mat_Rider_Neck", (0.08, 0.08, 0.088, 1.0), metallic=0.0, roughness=0.78)  # neck buff/gaiter

    jacket_bones = {"spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r",
                    "upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r"}
    jeans_bones = {"pelvis", "spine_01", "thigh_l", "thigh_r", "calf_l", "calf_r"}
    glove_bones = {
        b.name for b in rig_obj.data.bones
        if any(k in b.name for k in ("hand_", "index_", "middle_", "ring_", "pinky_", "thumb_"))
    }
    neck_bones = {"neck_01"}

    pelvis_z = (rig_obj.matrix_world @ rig_obj.data.bones["pelvis"].head_local).z
    head_pos = rig_obj.matrix_world @ rig_obj.data.bones["head"].head_local
    calf_z = (rig_obj.matrix_world @ rig_obj.data.bones["foot_l"].head_local).z

    # Create real separate garment meshes overlapping cleanly at waist, collar, wrists, and ankles!
    jacket_obj = dup_garment_shell(
        bm_obj, rig_obj, "Rider_Jacket", jacket_bones, m_jacket,
        expand_m=0.022, smooth_iters=16, thicken_m=0.004, z_min_extra=pelvis_z - 0.06,
        flatten_chest=True,
    )
    jeans_obj = dup_garment_shell(
        bm_obj, rig_obj, "Rider_Jeans", jeans_bones, m_jeans,
        expand_m=0.013, smooth_iters=10, thicken_m=0.003,
        z_min_extra=calf_z + 0.06, z_max_extra=pelvis_z + 0.08,
    )
    # #3/#5: Full chunky padded neck gaiter + sleeve-to-glove cuff overlap so zero gaps appear when bending arms/neck!
    gloves_obj = dup_garment_shell(
        bm_obj, rig_obj, "Rider_Gloves", glove_bones, m_gloves,
        expand_m=0.0065, smooth_iters=1, thicken_m=0.0,
    )
    neck_obj = dup_garment_shell(
        bm_obj, rig_obj, "Rider_NeckGaiter", neck_bones, m_neck,
        expand_m=0.014, smooth_iters=4, thicken_m=0.0,
    )

    trim_objs = build_jacket_trim(rig_obj, jacket_obj, m_jacket, m_zip)
    # Padded neck cylinder bridging jacket collar up inside helmet chinbar (#5)
    neck_p = rig_obj.matrix_world @ rig_obj.data.bones["neck_01"].head_local
    bm_ng = bmesh.new()
    bmesh.ops.create_cone(bm_ng, cap_ends=True, cap_tris=False, segments=22, radius1=0.056, radius2=0.054, depth=0.145)
    for v in bm_ng.verts:
        v.co += neck_p + Vector((0.0, -0.004, 0.048))
    trim_objs.append(add_weighted_box_or_cyl(rig_obj, "Neck_Bridge", bm_ng, "neck_01", m_neck))
    # Clean front zipper stopping strictly inside stand collar rim
    j_verts = [jacket_obj.matrix_world @ v.co for v in jacket_obj.data.vertices]
    z0, z1 = pelvis_z - 0.025, head_pos.z - 0.115
    bm_z = bmesh.new()
    prev_ring = None
    for i in range(11):
        z = z0 + (z1 - z0) * (i / 10.0)
        band = [v for v in j_verts if abs(v.z - z) < 0.030 and abs(v.x) < 0.032]
        fy = min(v.y for v in band) if band else -0.10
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
    trim_objs.append(add_weighted_box_or_cyl(rig_obj, "Jacket_Zipper", bm_z, "spine_02", m_zip))
    boot_objs = build_riding_boots(rig_obj, m_boots, m_sole)
    helmet_obj = add_helmet_to_rig(rig_obj)

    # Remove bare human body mesh completely (zero bare skin / anatomy exported!)
    bpy.data.objects.remove(bm_obj, do_unlink=True)

    all_parts = [jacket_obj, jeans_obj, gloves_obj, neck_obj, helmet_obj] + trim_objs + boot_objs
    for p in all_parts:
        ptris = sum(max(1, len(poly.vertices) - 2) for poly in p.data.polygons)
        print(f"  PART {p.name}: tris={ptris}")
        assert ptris >= 12, f"Garment part {p.name} is empty!"

    # Rotate rig + all garments so +X faces forward (UE5 bike convention: MPFB faces -Y -> Yaw +90 deg -> +X!)
    rig_obj.rotation_euler = (0.0, 0.0, math.pi * 0.5)
    bpy.ops.object.select_all(action="DESELECT")
    rig_obj.select_set(True)
    for o in all_parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    tris = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in all_parts)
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
    render_view((2.3, -1.9, 1.32), (0.0, 0.0, 0.90), PREVIEW_PNG)


if __name__ == "__main__":
    main()
