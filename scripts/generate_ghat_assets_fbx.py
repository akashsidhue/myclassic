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


def add_subdiv_box(center, size, mat, segs_x=12, name="SubdivBox"):
    """Box subdivided along X so USplineMeshComponent curves cleanly with zero miter kinks."""
    import bmesh

    cx, cy, cz = center
    sx, sy, sz = size
    bm = bmesh.new()
    rings = []
    for ix in range(segs_x + 1):
        x = cx - sx * 0.5 + sx * (ix / segs_x)
        # 4 corners in YZ around box perimeter
        v0 = bm.verts.new((x, cy - sy * 0.5, cz - sz * 0.5))
        v1 = bm.verts.new((x, cy + sy * 0.5, cz - sz * 0.5))
        v2 = bm.verts.new((x, cy + sy * 0.5, cz + sz * 0.5))
        v3 = bm.verts.new((x, cy - sy * 0.5, cz + sz * 0.5))
        rings.append((v0, v1, v2, v3))
    for i in range(segs_x):
        a, b = rings[i], rings[i + 1]
        for j in range(4):
            nj = (j + 1) % 4
            bm.faces.new((a[j], b[j], b[nj], a[nj]))
    bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0]))
    bm.faces.new(rings[-1])
    # Assign planar top-down UVs so tyre_tracks map V in [0, 1] across Deck width.
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = ((co.x - (cx - sx * 0.5)) / max(1e-4, sx), (co.y - (cy - sy * 0.5)) / max(1e-4, sy))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def build_road_segment():
    """10m x 9.8m Indian ghat road strip (+X forward) subdivided for smooth spline curves."""
    clear_scene()
    m_asphalt = get_mat("Mat_Asphalt", (0.075, 0.078, 0.085, 1.0), 0.0, 0.82)
    m_shoulder = get_mat("Mat_Shoulder", (0.30, 0.22, 0.14, 1.0), 0.0, 0.92)
    m_yellow = get_mat("Mat_CenterLine", (0.95, 0.72, 0.08, 1.0), 0.0, 0.65)
    m_white = get_mat("Mat_WhitePaint", (0.90, 0.90, 0.88, 1.0), 0.0, 0.72)
    m_dark = get_mat("Mat_CurbDark", (0.08, 0.08, 0.09, 1.0), 0.0, 0.78)

    # Subdivided roadbed deck (top at Z=0.0) + exposed flush RetainingWall skirt below shoulder
    add_subdiv_box((5.0, 0.0, -0.21), (10.0, 7.6, 0.42), m_asphalt, segs_x=12, name="Deck")
    add_subdiv_box((5.0, 0.0, -2.11), (10.0, 9.8, 3.38), m_dark, segs_x=12, name="RetainingWall")
    # Laterite gravel shoulders flush with deck (-0.42..0.00) and RetainingWall outer edge (±4.90)
    for sy in (-1.0, 1.0):
        add_subdiv_box((5.0, sy * 4.35, -0.21), (10.0, 1.1, 0.42), m_shoulder, segs_x=12, name=f"Shoulder_{sy}")
    # Thin painted road markings (3 mm thick, zero plank look)
    add_subdiv_box((2.5, 0.0, 0.0015), (3.2, 0.16, 0.003), m_yellow, segs_x=4, name="Dash1")
    add_subdiv_box((7.5, 0.0, 0.0015), (3.2, 0.16, 0.003), m_yellow, segs_x=4, name="Dash2")
    for sy in (-1.0, 1.0):
        add_subdiv_box((5.0, sy * 3.55, 0.0015), (10.0, 0.14, 0.003), m_white, segs_x=12, name=f"Edge_{sy}")
    # Parapet stones sunk 6 cm INTO shoulder + continuous valley curb tie-bar reusing Mat_CurbDark (spline flag on)
    add_subdiv_box((5.0, -4.08, 0.05), (10.0, 0.24, 0.22), m_dark, segs_x=12, name="ValleyCurbTieBar")
    for i in range(5):
        px = 1.0 + i * 2.0
        add_box((px, -4.08, 0.30), (1.05, 0.42, 0.72), m_white if i % 2 == 0 else m_dark, bevel=0.04, name=f"Parapet_{i}")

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
    # Sloped corrugated tin roof ridges + back windbreak
    add_box((0.0, 0.0, 2.48), (4.0, 2.9, 0.08), m_tin, rot=(0.14, 0.0, 0.0), name="Roof")
    for rx in range(-9, 10):
        add_box((rx * 0.20, 0.0, 2.525), (0.06, 2.92, 0.035), m_tin, rot=(0.14, 0.0, 0.0), name=f"RoofRib_{rx}")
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
    """Lush monsoon-emerald Western Ghats roadside tree with smooth organic canopy."""
    clear_scene()
    m_trunk = get_mat("Mat_Trunk", (0.20, 0.13, 0.08, 1.0), 0.0, 0.92)
    m_leaf = get_mat("Mat_Leaves", (0.06, 0.15, 0.04, 1.0), 0.0, 0.80)
    m_leaf2 = get_mat("Mat_LeavesDark", (0.035, 0.105, 0.03, 1.0), 0.0, 0.84)

    bpy.ops.mesh.primitive_cone_add(vertices=14, radius1=0.30, radius2=0.14, depth=4.0, location=(0.0, 0.0, 2.0))
    tr = bpy.context.active_object
    tr.data.materials.append(m_trunk)
    tr.data.polygons.foreach_set("use_smooth", [True] * len(tr.data.polygons))
    for i, (loc, r, mat) in enumerate([
        ((0.0, 0.0, 4.7), 2.15, m_leaf),
        ((1.05, 0.72, 4.1), 1.55, m_leaf2),
        ((-0.95, -0.82, 4.2), 1.48, m_leaf2),
        ((0.32, -0.95, 5.15), 1.38, m_leaf),
        ((-0.85, 0.92, 4.95), 1.32, m_leaf),
    ]):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=r, location=loc)
        sp = bpy.context.active_object
        sp.scale = (1.06, 1.0, 0.74)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        for v in sp.data.vertices:
            n = math.sin(v.co.x * 2.7 + i) * math.cos(v.co.y * 2.5 - i) * math.sin(v.co.z * 3.1)
            v.co += v.normal * (0.14 * n)
        sp.data.materials.append(mat)
        sp.data.polygons.foreach_set("use_smooth", [True] * len(sp.data.polygons))

    export_fbx("SM_GhatTree")


def build_ghat_shrub():
    """Low organic hillside shrub cluster for Sahyadri slopes."""
    clear_scene()
    m_leaf = get_mat("Mat_Leaves", (0.06, 0.15, 0.04, 1.0), 0.0, 0.82)
    m_leaf2 = get_mat("Mat_LeavesDark", (0.035, 0.105, 0.03, 1.0), 0.0, 0.86)
    for i, (loc, r, mat) in enumerate([
        ((0.0, 0.0, 0.55), 0.95, m_leaf),
        ((0.68, 0.42, 0.42), 0.68, m_leaf2),
        ((-0.62, -0.38, 0.40), 0.65, m_leaf2),
        ((0.15, -0.58, 0.48), 0.58, m_leaf),
    ]):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=r, location=loc)
        sp = bpy.context.active_object
        sp.scale = (1.18, 1.05, 0.62)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        for v in sp.data.vertices:
            w = (
                math.sin(v.co.x * 4.2 + i) * math.cos(v.co.y * 3.9 - i)
                + 0.45 * math.sin(v.co.x * 7.8 - v.co.z * 6.3 + i)
            )
            v.co += v.normal * (0.10 * w)
        sp.data.materials.append(mat)
        sp.data.polygons.foreach_set("use_smooth", [True] * len(sp.data.polygons))
    export_fbx("SM_GhatShrub")


def build_ghat_boulder():
    """Weathered Deccan basalt roadside boulder (smooth subdiv=3 stratified rock, never d20 die)."""
    clear_scene()
    m_rock = get_mat("Mat_Rock", (0.11, 0.10, 0.095, 1.0), 0.0, 0.90)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0, location=(0.0, 0.0, 0.42))
    sp = bpy.context.active_object
    sp.scale = (1.35, 0.96, 0.62)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for v in sp.data.vertices:
        n = (
            math.sin(v.co.x * 2.1) * math.cos(v.co.y * 2.6)
            + 0.38 * math.sin(v.co.z * 7.2 + v.co.x * 1.4)
            + 0.22 * math.cos(v.co.x * 5.1 - v.co.y * 4.8)
        )
        v.co += v.normal * (0.12 * n)
    sp.data.materials.append(m_rock)
    sp.data.polygons.foreach_set("use_smooth", [True] * len(sp.data.polygons))
    export_fbx("SM_GhatBoulder")


def build_ghat_grass_clump():
    """Low soft crossed grass tuft with upward-biased normals (never dark spikes!)."""
    import bmesh

    clear_scene()
    m_leaf = get_mat("Mat_Leaves", (0.06, 0.14, 0.038, 1.0), 0.0, 0.85)
    bm = bmesh.new()
    for i in range(9):
        ang = (i / 9.0) * math.tau
        ca, sa = math.cos(ang), math.sin(ang)
        r = 0.06 + (i % 3) * 0.05
        h = 0.24 + (i % 3) * 0.08
        w = 0.055
        # Soft upright inward-cupped blades so sunlight catches faces cleanly (nz > 0)
        lean = 0.08 + (i % 2) * 0.05
        bx, by = ca * r, sa * r
        px, py = -sa * w, ca * w
        v0 = bm.verts.new((bx - px, by - py, 0.0))
        v1 = bm.verts.new((bx + px, by + py, 0.0))
        v2 = bm.verts.new((bx + ca * lean * 0.4 + px * 0.7, by + sa * lean * 0.4 + py * 0.7, h * 0.58))
        v3 = bm.verts.new((bx + ca * lean * 0.4 - px * 0.7, by + sa * lean * 0.4 - py * 0.7, h * 0.58))
        vt = bm.verts.new((bx + ca * lean, by + sa * lean, h))
        bm.faces.new((v0, v1, v2, v3))
        bm.faces.new((v3, v2, vt))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    mesh = bpy.data.meshes.new("GrassClump")
    bm.to_mesh(mesh)
    bm.free()
    # Bias vertex normals gently upward so sunlit hillside tufts never turn dark brown under grazing sun.
    mesh.normals_split_custom_set_from_vertices([(v.normal.x * 0.25, v.normal.y * 0.25, max(0.85, abs(v.normal.z))) for v in mesh.vertices])
    obj = bpy.data.objects.new("GrassClump", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(m_leaf)
    export_fbx("SM_GhatGrassClump")


def main():
    build_road_segment()
    build_chai_tapri()
    build_ghat_tree()
    build_ghat_shrub()
    build_ghat_boulder()
    build_ghat_grass_clump()
    print(f"Done generating Western Ghats assets into {OUT_DIR}")


if __name__ == "__main__":
    main()
