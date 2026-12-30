"""Convert downloaded CC0 Poly Haven 3D models into game-ready, properly centered UE5 FBXs.

Outputs Art/western_ghats/:
  - SM_PH_TreeA.fbx      (searsia_lucida_a_LOD0 — full branching broadleaf tree, ~16k tris, 7.2 m)
  - SM_PH_TreeB.fbx      (searsia_lucida_c_LOD0 — secondary broadleaf tree variant, ~12k tris, 5.8 m)
  - SM_PH_ShrubA.fbx     (shrub_03 variants clustered radially into a full rounded bush)
  - SM_PH_ShrubB.fbx     (shrub_04 dense leafy shrub, ~1.2 m)
  - SM_PH_Fern.fbx       (fern_02 fronds arranged radially into a lush tropical fern clump)
  - SM_PH_Grass.fbx      (grass_bermuda_01 21 tufts arranged radially into a 0.9 m meadow patch)
  - SM_PH_RockCutting.fbx (rock_face_01 scanned basalt cliff/rock-cutting face)
  - SM_PH_Boulder.fbx    (rock_07 scanned roadside boulder scaled to ~1.4 m)

Applies myclassic-checks #1 (apply_unit_scale=False, FBX_SCALE_NONE) and #15 (clear parent transforms).
"""
import math
import random
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
PH_DIR = ROOT / "Art" / "western_ghats" / "polyhaven"
OUT_DIR = ROOT / "Art" / "western_ghats"


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def total_tris(objs):
    return sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in objs if o.type == "MESH")


def center_and_ground(obj):
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    obj.location.x -= 0.5 * (min(xs) + max(xs))
    obj.location.y -= 0.5 * (min(ys) + max(ys))
    obj.location.z -= min(zs)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)


def export_fbx(obj, out_name: str):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    out = OUT_DIR / f"{out_name}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out),
        use_selection=True,
        axis_forward="-Y",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_NONE",
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
    )
    print(f"  EXPORTED {out.name} ({out.stat().st_size // 1024} KB)")


def finish_mesh(meshes, out_name: str, max_tris: int = 0, target_h_m: float = 0.0, scale_mult: float = 1.0, rename_mat: str = ""):
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = out_name

    tris_before = total_tris([obj])
    if max_tris > 0 and tris_before > max_tris:
        ratio = max(0.05, min(1.0, max_tris / tris_before))
        mod = obj.modifiers.new("DecimatePH", "DECIMATE")
        mod.ratio = ratio
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
    tris_after = total_tris([obj])

    if scale_mult != 1.0:
        obj.scale = (scale_mult, scale_mult, scale_mult)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if target_h_m > 0.0:
        zs = [v.co.z for v in obj.data.vertices]
        cur_h = max(zs) - min(zs)
        if cur_h > 0.01:
            sc = target_h_m / cur_h
            obj.scale = (sc, sc, sc)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    center_and_ground(obj)
    if rename_mat and obj.data.materials:
        obj.data.materials[0].name = rename_mat

    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    print(f"  {out_name}: tris {tris_before} -> {tris_after} | size=({max(xs)-min(xs):.2f} x {max(ys)-min(ys):.2f} x {max(zs)-min(zs):.2f} m) | mats={[m.name for m in obj.data.materials if m]}")
    export_fbx(obj, out_name)


def arrange_radially(meshes, radius_m: float, seed: int, z_scale: float = 1.0, xy_scale: float = 1.0):
    rng = random.Random(seed)
    n = len(meshes)
    for i, m in enumerate(meshes):
        bpy.ops.object.select_all(action="DESELECT")
        m.select_set(True)
        bpy.context.view_layer.objects.active = m
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
        bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
        ang = (i / max(1, n)) * math.tau + rng.uniform(-0.22, 0.22)
        r = radius_m * math.sqrt((i + 0.5) / max(1, n)) if radius_m > 0 else 0.0
        m.location = (math.cos(ang) * r, math.sin(ang) * r, 0.0)
        m.rotation_euler = (rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), rng.uniform(0.0, math.tau))
        m.scale = (xy_scale * rng.uniform(0.88, 1.18), xy_scale * rng.uniform(0.88, 1.18), z_scale * rng.uniform(0.85, 1.25))
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def process_shrubs_and_foliage():
    # SM_PH_ShrubA: 4 variants clustered into a lush full rounded bush (~1.1 m wide, ~0.95 m tall)
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(next((PH_DIR / "shrub_03").glob("*.gltf"))))
    ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    arrange_radially(ms, radius_m=0.22, seed=101, z_scale=2.2, xy_scale=1.9)
    finish_mesh(ms, "SM_PH_ShrubA", max_tris=6000, target_h_m=1.15, rename_mat="Mat_ShrubA")

    # SM_PH_ShrubB: duplicate shrub_04 twice rotated 110 deg for lush 360-deg fullness
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(next((PH_DIR / "shrub_04").glob("*.gltf"))))
    ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    base = ms[0]
    for k in range(1, 3):
        dup = base.copy()
        dup.data = base.data.copy()
        bpy.context.collection.objects.link(dup)
        ms.append(dup)
    arrange_radially(ms, radius_m=0.14, seed=202, z_scale=1.8, xy_scale=1.6)
    finish_mesh(ms, "SM_PH_ShrubB", max_tris=7500, target_h_m=0.95, rename_mat="Mat_ShrubB")

    # SM_PH_Fern: 4 fern clusters arranged radially into a full Western Ghats fern (~1.2 m wide, ~0.68 m tall)
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(next((PH_DIR / "fern_02").glob("*.gltf"))))
    ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    arrange_radially(ms, radius_m=0.16, seed=303, z_scale=1.65, xy_scale=1.15)
    finish_mesh(ms, "SM_PH_Fern", max_tris=4200, target_h_m=0.68, rename_mat="Mat_Fern")

    # SM_PH_Grass: all 21 bermuda tufts scattered in a 0.9 m patch (~0.32 m tall — soft, dense, zero spikes!)
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(next((PH_DIR / "grass_bermuda_01").glob("*.gltf"))))
    ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    arrange_radially(ms, radius_m=0.45, seed=404, z_scale=2.8, xy_scale=2.4)
    finish_mesh(ms, "SM_PH_Grass", max_tris=3200, target_h_m=0.34, rename_mat="Mat_GrassPH")

    # SM_PH_RockCutting: real scanned basalt cliff face (5 m x 3.8 m x 3.6 m)
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(next((PH_DIR / "rock_face_01").glob("*.gltf"))))
    ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    finish_mesh(ms, "SM_PH_RockCutting", max_tris=7500, rename_mat="Mat_RockCutting")

    # SM_PH_Boulder: scanned rock scaled from small cobble to ~1.4 m boulder
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(next((PH_DIR / "rock_07").glob("*.gltf"))))
    ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    finish_mesh(ms, "SM_PH_Boulder", max_tris=4500, scale_mult=4.6, rename_mat="Mat_BoulderPH")


def process_trees():
    for target_sub, out_name, max_tris, h_m in (
        ("searsia_lucida_a_LOD0", "SM_PH_TreeA", 18000, 7.2),
        ("searsia_lucida_c_LOD0", "SM_PH_TreeB", 14000, 5.8),
    ):
        clear_scene()
        bpy.ops.import_scene.fbx(filepath=str(next((PH_DIR / "searsia_lucida").glob("*.fbx"))))
        pick = [o for o in bpy.context.scene.objects if o.type == "MESH" and target_sub in o.name]
        if not pick:
            raise RuntimeError(f"Could not find {target_sub} in searsia_lucida FBX")
        for o in list(bpy.context.scene.objects):
            if o.type == "MESH" and o not in pick:
                bpy.data.objects.remove(o, do_unlink=True)
        # Keep the 3 original slot names: searsia_lucida (bark), searsia_lucida_leaves, searsia_lucida_twigs
        finish_mesh(pick, out_name, max_tris=max_tris, target_h_m=h_m)


def main():
    process_shrubs_and_foliage()
    process_trees()
    print("ALL CLEAN POLY HAVEN FBXs READY.")


if __name__ == "__main__":
    main()
