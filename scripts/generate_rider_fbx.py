"""B2: Generate SK_Rider_MPFB.fbx (175 cm rigged adult male, MPFB 2 game_engine rig, CC0).

Uses MPFB 2 (Blender 5.3.1 headless) with exact UE5 bone hierarchy (Root, pelvis, spine_01..03,
clavicle/upperarm/lowerarm/hand + fingers, neck_01, head, thigh/calf/foot/ball).
Assigns leather jacket, jeans, boots, gloves, and a helmet weighted 100% to `head`,
removes hidden skull faces inside the helmet, and exports with myclassic-checks #1 scale flags.
"""
import math
from pathlib import Path
import bmesh
import bpy
from mathutils import Vector

OUT_FBX = Path(__file__).resolve().parents[1] / "Art" / "classic_350" / "SK_Rider_MPFB.fbx"
PREVIEW_PNG = Path(r"C:\Users\supar\.gemini\antigravity\brain\4ece200c-ba2b-463f-9fd7-118bff887106\rider_mpfb_preview.png")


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


def dominant_bone_for_vert(mesh_obj, v_idx: int) -> str:
    best_name = ""
    best_w = -1.0
    v = mesh_obj.data.vertices[v_idx]
    for g in v.groups:
        if g.weight > best_w:
            best_w = g.weight
            best_name = mesh_obj.vertex_groups[g.group].name
    return best_name


def add_helmet_to_rig(rig_obj):
    head_bone = rig_obj.data.bones["head"]
    head_pos = rig_obj.matrix_world @ head_bone.head_local
    # Center helmet shell cleanly around full skull + jaw (~+5.8 cm above head pivot)
    center = head_pos + Vector((0.0, -0.016, 0.058))

    bm = bmesh.new()
    # Main glossy dark charcoal helmet shell (retro open-classic full-face proportions)
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=0.126)
    for v in bm.verts:
        v.co.y *= 1.14
        v.co.z *= 1.09
        v.co += center
    shell_faces = bm.faces[:]
    for f in shell_faces:
        f.material_index = 0
        f.smooth = True

    # Cream center racing stripe (only top & back, stopping cleanly above visor!)
    bm_s = bmesh.new()
    bmesh.ops.create_uvsphere(bm_s, u_segments=24, v_segments=14, radius=0.1282)
    for v in bm_s.verts:
        v.co.y *= 1.14
        v.co.z *= 1.09
    keep_s = [
        f for f in bm_s.faces
        if abs(f.calc_center_median().x) < 0.020
        and (f.calc_center_median().z > 0.052 or f.calc_center_median().y > 0.0)
    ]
    del_s = [f for f in bm_s.faces if f not in keep_s]
    bmesh.ops.delete(bm_s, geom=del_s, context="FACES")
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

    # Dark tinted visor across front (-Y forward in Blender MPFB coordinates, in front of stripe!)
    bm_v = bmesh.new()
    bmesh.ops.create_uvsphere(bm_v, u_segments=24, v_segments=12, radius=0.130)
    for v in bm_v.verts:
        v.co.y *= 1.15
        v.co.z *= 1.09
    keep_v = [f for f in bm_v.faces if f.calc_center_median().y < -0.058 and -0.022 < f.calc_center_median().z < 0.054]
    del_v = [f for f in bm_v.faces if f not in keep_v]
    bmesh.ops.delete(bm_v, geom=del_v, context="FACES")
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
    h_obj.data.materials.append(make_mat("Mat_Helmet", (0.045, 0.045, 0.050, 1.0), metallic=0.25, roughness=0.22))
    h_obj.data.materials.append(make_mat("Mat_Visor", (0.015, 0.018, 0.022, 1.0), metallic=0.15, roughness=0.08))
    h_obj.data.materials.append(make_mat("Mat_HelmetStripe", (0.86, 0.80, 0.66, 1.0), metallic=0.0, roughness=0.35))

    vg = h_obj.vertex_groups.new(name="head")
    vg.add(list(range(len(h_mesh.vertices))), 1.0, "REPLACE")
    mod = h_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = rig_obj
    h_obj.parent = rig_obj
    return h_obj


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    from bl_ext.user_default.mpfb.services.humanservice import HumanService

    macros = {
        "gender": 1.0, "age": 0.45, "muscle": 0.62, "weight": 0.56,
        "proportions": 0.55, "height": 0.60, "cupsize": 0.0, "firmness": 0.5,
        "race": {"asian": 0.55, "caucasian": 0.35, "african": 0.10},
    }
    bm_obj = HumanService.create_human(
        mask_helpers=True, detailed_helpers=False, extra_vertex_groups=False,
        feet_on_ground=True, macro_detail_dict=macros,
    )
    rig_obj = HumanService.add_builtin_rig(bm_obj, "game_engine")

    # Scale cleanly to 1.750 m adult male height (apply scale so UE FBX stays 1:1 cm!)
    z_min = min(v.co.z for v in bm_obj.data.vertices)
    z_max = max(v.co.z for v in bm_obj.data.vertices)
    raw_h = z_max - z_min
    scale_f = 1.750 / max(0.5, raw_h)
    bpy.ops.object.select_all(action="DESELECT")
    rig_obj.select_set(True)
    bm_obj.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    rig_obj.scale = (scale_f, scale_f, scale_f)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Clear inherited MPFB material slots and assign fitted CC0 riding gear materials by bone zone.
    bm_obj.data.materials.clear()
    m_jacket = make_mat("Mat_Rider_Jacket", (0.24, 0.12, 0.06, 1.0), metallic=0.0, roughness=0.52)
    m_jeans = make_mat("Mat_Rider_Jeans", (0.09, 0.13, 0.22, 1.0), metallic=0.0, roughness=0.82)
    m_boots = make_mat("Mat_Rider_Boots", (0.07, 0.045, 0.032, 1.0), metallic=0.0, roughness=0.42)
    m_gloves = make_mat("Mat_Rider_Gloves", (0.045, 0.045, 0.048, 1.0), metallic=0.0, roughness=0.48)
    m_skin = make_mat("Mat_Rider_Skin", (0.48, 0.31, 0.21, 1.0), metallic=0.0, roughness=0.62)
    for m in (m_jacket, m_jeans, m_boots, m_gloves, m_skin):
        bm_obj.data.materials.append(m)

    jacket_bones = {"spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r", "upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r"}
    jeans_bones = {"pelvis", "thigh_l", "thigh_r", "calf_l", "calf_r"}
    boot_bones = {"foot_l", "foot_r", "ball_l", "ball_r"}
    glove_bones = {
        b.name for b in rig_obj.data.bones
        if any(k in b.name for k in ("hand_", "index_", "middle_", "ring_", "pinky_", "thumb_"))
    }

    # Assign clothing gear zones directly by anatomical world height/X inside bmesh (100% reliable across all MPFB rigs!)
    head_z = (rig_obj.matrix_world @ rig_obj.data.bones["head"].head_local).z
    neck_z = (rig_obj.matrix_world @ rig_obj.data.bones["neck_01"].head_local).z
    pelvis_z = (rig_obj.matrix_world @ rig_obj.data.bones["pelvis"].head_local).z
    foot_z = (rig_obj.matrix_world @ rig_obj.data.bones["foot_l"].head_local).z + 0.14
    wrist_lx = abs((rig_obj.matrix_world @ rig_obj.data.bones["hand_l"].head_local).x) - 0.04

    bpy.ops.object.select_all(action="DESELECT")
    bm_obj.select_set(True)
    bpy.context.view_layer.objects.active = bm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bmesh_data = bmesh.from_edit_mesh(bm_obj.data)
    bmesh_data.faces.ensure_lookup_table()
    to_del = []
    for f in bmesh_data.faces:
        c = bm_obj.matrix_world @ f.calc_center_median()
        if c.z > head_z + 0.015:
            to_del.append(f)  # hidden skull inside closed helmet
        elif c.z > neck_z + 0.01:
            f.material_index = 4  # neck skin
        elif abs(c.x) >= wrist_lx and c.z > pelvis_z - 0.25:
            f.material_index = 3  # gloves
        elif c.z <= foot_z:
            f.material_index = 2  # riding boots
        elif c.z <= pelvis_z + 0.04:
            f.material_index = 1  # denim jeans
        else:
            f.material_index = 0  # leather jacket
    if to_del:
        bmesh.ops.delete(bmesh_data, geom=to_del, context="FACES")
    bmesh_data.normal_update()
    for v in bmesh_data.verts:
        mats = {f.material_index for f in v.link_faces}
        if 0 in mats:
            v.co += v.normal * 0.0085  # leather jacket bulk
        elif 1 in mats:
            v.co += v.normal * 0.0055  # denim jeans bulk
        elif 2 in mats:
            v.co += v.normal * 0.0070  # riding boot leather
        elif 3 in mats:
            v.co += v.normal * 0.0028  # glove leather
    bmesh.update_edit_mesh(bm_obj.data)
    bpy.ops.object.mode_set(mode="OBJECT")
    from collections import Counter
    print("RIDER_MAT_COUNTS:", dict(Counter(p.material_index for p in bm_obj.data.polygons)))

    # Add closed-shell helmet parented & weighted 100% to `head`.
    helmet_obj = add_helmet_to_rig(rig_obj)

    # Rotate rig+meshes so +X faces forward (UE5 bike convention: MPFB faces -Y, so Yaw +90 deg -> +X!)
    rig_obj.rotation_euler = (0.0, 0.0, math.pi * 0.5)
    bpy.ops.object.select_all(action="DESELECT")
    rig_obj.select_set(True)
    bm_obj.select_set(True)
    helmet_obj.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    # Print diagnostics for B2/B3 audit
    tris = sum(max(1, len(p.vertices) - 2) for p in bm_obj.data.polygons) + sum(
        max(1, len(p.vertices) - 2) for p in helmet_obj.data.polygons
    )
    h_final = max(v.co.z for v in helmet_obj.data.vertices) - min(v.co.z for v in bm_obj.data.vertices)
    print(f"RIDER_MPFB: height_m={h_final:.3f} tris={tris} bones={len(rig_obj.data.bones)}")
    assert tris < 40000, f"Rider exceeds 40k tri budget: {tris}"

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

    # Quick front 3/4 preview render so we verify silhouette & gear cleanly.
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 800
    scene.render.resolution_y = 800
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    cam_data = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = (2.6, -2.0, 1.35)
    direction = Vector((0.0, 0.0, 0.92)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    PREVIEW_PNG.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(PREVIEW_PNG)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
