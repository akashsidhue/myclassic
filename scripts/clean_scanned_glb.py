"""Clean the local photogrammetry scan (my_royal_enfield.glb) for UE 5.4.4.

Bakes parent glTF transforms, levels & removes the flat dirt ground slab,
aligns bike +X forward with tires at Z=0, scales to real Classic 350 length
(214.5 cm), exports FBX + 4K texture locally (kept strictly gitignored).
"""

import collections
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

SRC_DIR = Path(__file__).resolve().parents[1] / "Art" / "classic_350" / "source"
SRC_GLB = SRC_DIR / "my_royal_enfield.glb"
OUT_FBX = SRC_DIR / "SM_RealClassic350.fbx"
OUT_TEX = SRC_DIR / "T_RealClassic350_4K.png"


def _prune_small_islands(bm, keep_min_verts=250):
    """Drop tiny floating photogrammetry crumbs while keeping the bike and large attached chunks."""
    bm.verts.ensure_lookup_table()
    visited = set()
    to_del = []
    sizes = []
    for v in bm.verts:
        if v.index in visited:
            continue
        stack = [v]
        comp = []
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                other = e.other_vert(cur)
                if other.index not in visited:
                    visited.add(other.index)
                    stack.append(other)
        sizes.append((len(comp), min(p.co.z for p in comp), max(p.co.z for p in comp)))
        if len(comp) < keep_min_verts:
            to_del.extend(comp)
    sizes.sort(reverse=True)
    print(f"ISLANDS_TOP {sizes[:8]}")
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="VERTS")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(SRC_GLB))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]

    # Bake parent glTF rotations (e.g. Sketchfab -90 X) before reading vertices
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    bm.faces.ensure_lookup_table()

    # 1. Detect dominant flat ground plane normal and level it to +Z
    bins = collections.Counter()
    normal_sum = collections.defaultdict(Vector)
    for f in bm.faces:
        if f.calc_area() > 0.0001:
            key = (round(f.normal.x, 1), round(f.normal.y, 1), round(f.normal.z, 1))
            bins[key] += 1
            normal_sum[key] += f.normal
    dom_key, dom_cnt = bins.most_common(1)[0]
    g_norm = normal_sum[dom_key].normalized()
    # Ensure g_norm points TOWARD the bike centroid (upward from dirt slab)
    pts_sample = [v.co for v in bm.verts if v.index % 25 == 0]
    centroid = sum(pts_sample, Vector((0, 0, 0))) / len(pts_sample)
    proj = sorted((v.co - centroid).dot(g_norm) for v in bm.verts[::1] if v.index % 10 == 0)
    if abs(proj[-1]) < abs(proj[0]):
        g_norm = -g_norm
    level_q = g_norm.rotation_difference(Vector((0.0, 0.0, 1.0)))
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=level_q.to_matrix())
    bm.normal_update()
    print(f"LEVELLED dom_key={dom_key} cnt={dom_cnt} g_norm={tuple(round(c,3) for c in g_norm)}")

    # 2. Slice off the flat brown dirt slab (lowest dense horizontal sheet)
    zs = sorted(v.co.z for v in bm.verts)
    ground_z = zs[int(len(zs) * 0.06)]
    print(f"Z_RANGE raw {zs[0]:.3f}..{zs[-1]:.3f} ground_z={ground_z:.3f}")

    # First pass: delete flat horizontal faces near ground_z + thin skirt below ground_z + 0.022
    slab_faces = [
        f for f in bm.faces
        if (f.calc_center_median().z < ground_z + 0.055 and abs(f.normal.z) > 0.48)
        or f.calc_center_median().z < ground_z + 0.015
    ]
    bmesh.ops.delete(bm, geom=slab_faces, context="FACES")

    # 3. Align bike length along +X using mid-height body (excludes low dirt remnants & mirrors)
    bike_pts = [v.co.copy() for v in bm.verts if ground_z + 0.32 < v.co.z < ground_z + 0.96]
    step_pts = bike_pts[::max(1, len(bike_pts) // 3000)]
    best_yaw, best_w = 0.0, 999.0
    for deg in range(-90, 90, 1):
        rot = Matrix.Rotation(-math.radians(deg), 3, "Z")
        xs = [(rot @ p).x for p in step_pts]
        ys = [(rot @ p).y for p in step_pts]
        w = max(ys) - min(ys)
        l = max(xs) - min(xs)
        if l > w and w < best_w:
            best_w = w
            best_yaw = deg

    # Determine front (+X) = end with the higher max Z (headlamp/handlebars/mirrors)
    rot_tmp = Matrix.Rotation(-math.radians(best_yaw), 3, "Z")
    high_pts = [rot_tmp @ v.co for v in bm.verts if v.co.z > ground_z + 1.02]
    all_mid = [rot_tmp @ p for p in step_pts]
    cx = 0.5 * (max(p.x for p in all_mid) + min(p.x for p in all_mid))
    pos_top = sum(1 for p in high_pts if p.x > cx)
    neg_top = sum(1 for p in high_pts if p.x <= cx)
    if neg_top > pos_top:
        best_yaw += 180
    print(f"YAW {best_yaw} (pos_top={pos_top} neg_top={neg_top})")

    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(-math.radians(best_yaw), 3, "Z"))

    # 4. Straighten side-stand lean (bike sits ~10 deg left on kickstand in scan)
    # Estimate lean from upper bike symmetry (rear/front wheel + tank top above axle height)
    # Using front wheel vertical plane around center X: fit line y = m*z for wheel/fork pts near x > 0.50
    front_pts = [v.co for v in bm.verts if v.co.x > 0.50 and v.co.z > ground_z + 0.15 and v.co.z < ground_z + 0.95]
    if len(front_pts) > 50:
        zm = sum(p.z for p in front_pts) / len(front_pts)
        ym = sum(p.y for p in front_pts) / len(front_pts)
        num = sum((p.z - zm) * (p.y - ym) for p in front_pts)
        den = sum((p.z - zm) ** 2 for p in front_pts)
        lean_rad = math.atan2(num, den)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, ym, zm), matrix=Matrix.Rotation(lean_rad, 3, "X"))
        print(f"UNLEANED roll={math.degrees(lean_rad):.1f} deg")

    # 5. Trim leftover dirt skirt outside tire footprint & jagged grass triangles between wheels
    b_xs = [v.co.x for v in bm.verts if v.co.z > ground_z + 0.30]
    b_ys = [v.co.y for v in bm.verts if v.co.z > ground_z + 0.30]
    bcx = 0.5 * (max(b_xs) + min(b_xs))
    bcy = 0.5 * (max(b_ys) + min(b_ys))
    min_bike_z = min(v.co.z for v in bm.verts if abs(v.co.x - bcx) > 0.55)
    skirt = [
        f for f in bm.faces
        if (
            f.calc_center_median().z < min_bike_z + 0.22
            and (
                abs(f.calc_center_median().y - bcy) > 0.16
                or abs(f.calc_center_median().x - bcx) > 1.08
            )
        )
        or (
            f.calc_center_median().z < min_bike_z + 0.12
            and abs(f.calc_center_median().x - bcx) < 0.45
        )
    ]
    bmesh.ops.delete(bm, geom=skirt, context="FACES")

    # Drop only tiny floating dust crumbs (< 10 verts) so UV-split bike panels stay intact
    bm.verts.ensure_lookup_table()
    visited = set()
    crumbs = []
    for v in bm.verts:
        if v.index in visited:
            continue
        stack, comp = [v], []
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in visited:
                    visited.add(o.index)
                    stack.append(o)
        if len(comp) < 10:
            crumbs.extend(comp)
    if crumbs:
        bmesh.ops.delete(bm, geom=crumbs, context="VERTS")
        print(f"PRUNED_CRUMBS {len(crumbs)} verts")

    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")

    # 5. Scale to real Classic 350 length (2.145 m), center X/Y, place tire bottoms at Z=0
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs_clean = [v.co.z for v in bm.verts]
    raw_len = max(xs) - min(xs)
    raw_h = max(zs_clean) - min(zs_clean)
    raw_w = max(ys) - min(ys)
    assert raw_len > 1.2 and raw_h > 0.8, f"Unexpected cleaned bounds L={raw_len:.3f} W={raw_w:.3f} H={raw_h:.3f}"
    scale = 2.145 / raw_len
    mid_x = 0.5 * (max(xs) + min(xs))
    mid_y = 0.5 * (max(ys) + min(ys))
    min_z = min(zs_clean)
    for v in bm.verts:
        v.co = Vector(((v.co.x - mid_x) * scale, (v.co.y - mid_y) * scale, (v.co.z - min_z) * scale))

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))

    # Downsize 8K texture to crisp 4096x2048 PNG (4x lighter on 8GB VRAM)
    if bpy.data.images:
        img = bpy.data.images[0]
        if img.size[0] > 4096:
            img.scale(4096, 2048)
        img.filepath_raw = str(OUT_TEX)
        img.file_format = "PNG"
        img.save()
        print(f"SAVED_TEX {OUT_TEX.name} {tuple(img.size)}")

    # Render full uncropped verification previews (side, 3/4, rear, front)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "TEXTURE"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.image_settings.file_format = "PNG"
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 35.0
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    for name, loc, tgt in [
        ("clean_side", (0.0, -3.6, 0.72), (0.0, 0.0, 0.65)),
        ("clean_3q", (2.6, -2.8, 1.15), (0.0, 0.0, 0.65)),
        ("clean_rear", (-2.6, -2.2, 1.05), (0.0, 0.0, 0.62)),
        ("clean_front", (3.2, 0.8, 0.95), (0.0, 0.0, 0.65)),
    ]:
        cam.location = loc
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(SRC_DIR / f"{name}.png")
        bpy.ops.render.render(write_still=True)

    # Export FBX (verified myclassic-checks #1: apply_unit_scale=False, FBX_SCALE_NONE)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
        use_selection=True,
        axis_forward="-Y",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_NONE",
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
    )
    print(
        f"EXPORTED {OUT_FBX.name} | L={raw_len*scale:.3f}m W={raw_w*scale:.3f}m H={raw_h*scale:.3f}m "
        f"| verts={len(obj.data.vertices)} polys={len(obj.data.polygons)} scale={scale:.3f}"
    )


if __name__ == "__main__":
    main()
