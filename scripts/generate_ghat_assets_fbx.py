"""Generate Western Ghats Open World modular assets via Blender 5.3 headless.

Outputs Art/western_ghats/{SM_GhatRoadSeg, SM_ChaiTapri, SM_GhatTree}.fbx
using verified UE5 cm scale convention (apply_unit_scale=False, FBX_SCALE_NONE).
"""

import math
from pathlib import Path

import bpy

OUT_DIR = Path(__file__).resolve().parents[1] / "Art" / "western_ghats"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_mat(name: str, rgba=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.6):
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
    obj.data.materials.append(mat)
    return obj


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


def build_road_segment():
    """10m x 8.0m Indian ghat road strip (+X forward) with lane markings and valley parapet blocks."""
    clear_scene()
    m_asphalt = get_mat("Mat_Asphalt", (0.075, 0.078, 0.085, 1.0), 0.0, 0.82)
    m_shoulder = get_mat("Mat_Shoulder", (0.30, 0.22, 0.14, 1.0), 0.0, 0.92)
    m_yellow = get_mat("Mat_CenterLine", (0.95, 0.72, 0.08, 1.0), 0.0, 0.65)
    m_white = get_mat("Mat_WhitePaint", (0.90, 0.90, 0.88, 1.0), 0.0, 0.72)
    m_dark = get_mat("Mat_CurbDark", (0.08, 0.08, 0.09, 1.0), 0.0, 0.78)

    # Roadbed deck (top face sits flush at Z = 0.0) + deep stone retaining skirt so road never looks paper-thin
    add_box((5.0, 0.0, -0.35), (10.0, 7.6, 0.70), m_asphalt, name="Deck")
    add_box((5.0, 0.0, -2.20), (10.0, 9.8, 3.20), m_dark, name="RetainingWall")
    # Reddish Western Ghats laterite gravel shoulders
    for sy in (-1.0, 1.0):
        add_box((5.0, sy * 4.55, -0.37), (10.0, 1.5, 0.66), m_shoulder, name=f"Shoulder_{sy}")
    # Dashed yellow center line
    add_box((2.5, 0.0, 0.008), (3.2, 0.16, 0.016), m_yellow, name="Dash1")
    add_box((7.5, 0.0, 0.008), (3.2, 0.16, 0.016), m_yellow, name="Dash2")
    # Crisp edge lines
    for sy in (-1.0, 1.0):
        add_box((5.0, sy * 3.55, 0.008), (10.0, 0.14, 0.016), m_white, name=f"Edge_{sy}")
    # Classic alternating black/white Indian ghat parapet stones on valley side (Y = -4.1 -> UE5 right side +Y)
    for i in range(5):
        px = 1.0 + i * 2.0
        add_box((px, -4.05, 0.36), (1.05, 0.42, 0.72), m_white if i % 2 == 0 else m_dark, bevel=0.04, name=f"Parapet_{i}")

    export_fbx("SM_GhatRoadSeg")


def build_chai_tapri():
    """Roadside Indian chai tapri stall with corrugated tin roof, counter, bench, warm bulb."""
    clear_scene()
    m_wood = get_mat("Mat_Wood", (0.28, 0.16, 0.08, 1.0), 0.0, 0.80)
    m_tin = get_mat("Mat_TinRoof", (0.26, 0.32, 0.36, 1.0), 0.78, 0.48)
    m_red = get_mat("Mat_BannerRed", (0.68, 0.11, 0.08, 1.0), 0.05, 0.55)
    m_bulb = get_mat("Mat_WarmBulb", (1.0, 0.86, 0.48, 1.0), 0.0, 0.15)
    m_steel = get_mat("Mat_Steel", (0.72, 0.74, 0.77, 1.0), 0.90, 0.28)

    # 4 corner timber posts
    for px, py in [(-1.6, -1.0), (1.6, -1.0), (-1.6, 1.0), (1.6, 1.0)]:
        h = 2.55 if py > 0 else 2.25
        add_box((px, py, h * 0.5), (0.11, 0.11, h), m_wood, name="Post")
    # Sloped corrugated roof + back windbreak
    add_box((0.0, 0.0, 2.48), (4.0, 2.9, 0.08), m_tin, rot=(0.14, 0.0, 0.0), name="Roof")
    add_box((0.0, -1.02, 1.12), (3.3, 0.08, 2.24), m_wood, name="BackWall")
    # Signboard banner
    add_box((0.0, 1.12, 2.20), (2.8, 0.06, 0.45), m_red, name="SignBoard")
    # Tea counter + bench + stainless kettle
    add_box((0.0, 0.65, 0.50), (3.1, 0.68, 1.0), m_wood, bevel=0.02, name="Counter")
    add_box((0.0, 1.65, 0.42), (2.4, 0.42, 0.08), m_wood, bevel=0.015, name="BenchTop")
    for bx in (-0.95, 0.95):
        add_box((bx, 1.65, 0.20), (0.08, 0.38, 0.40), m_wood, name="BenchLeg")
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.12, depth=0.22, location=(0.55, 0.65, 1.11))
    k = bpy.context.active_object
    k.data.materials.append(m_steel)
    # Hanging warm bulb
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.075, location=(0.0, 0.55, 2.05))
    b = bpy.context.active_object
    b.data.materials.append(m_bulb)

    export_fbx("SM_ChaiTapri")


def build_ghat_tree():
    """Lush monsoon-emerald Western Ghats roadside tree."""
    clear_scene()
    m_trunk = get_mat("Mat_Trunk", (0.20, 0.13, 0.08, 1.0), 0.0, 0.92)
    m_leaf = get_mat("Mat_Leaves", (0.09, 0.24, 0.08, 1.0), 0.0, 0.78)
    m_leaf2 = get_mat("Mat_LeavesDark", (0.05, 0.17, 0.06, 1.0), 0.0, 0.82)

    bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.28, radius2=0.14, depth=3.6, location=(0.0, 0.0, 1.8))
    tr = bpy.context.active_object
    tr.data.materials.append(m_trunk)
    for loc, r, mat in [
        ((0.0, 0.0, 4.4), 2.1, m_leaf),
        ((1.0, 0.7, 3.8), 1.5, m_leaf2),
        ((-0.9, -0.8, 3.9), 1.45, m_leaf2),
        ((0.3, -0.9, 4.8), 1.35, m_leaf),
        ((-0.8, 0.9, 4.6), 1.3, m_leaf),
    ]:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=r, location=loc)
        sp = bpy.context.active_object
        sp.scale = (1.0, 1.0, 0.78)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        sp.data.materials.append(mat)
        sp.data.polygons.foreach_set("use_smooth", [True] * len(sp.data.polygons))

    export_fbx("SM_GhatTree")


def main():
    build_road_segment()
    build_chai_tapri()
    build_ghat_tree()
    print(f"Done generating Western Ghats assets into {OUT_DIR}")


if __name__ == "__main__":
    main()
