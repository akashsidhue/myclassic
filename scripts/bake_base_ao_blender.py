"""Bake self-only local crevice AO for SM_Classic350_Base (zero swappable parts in scene).

Outputs:
  - Art/classic_350/T_AO_Classic350_Base.png (512x512 linear grayscale AO, non-color)
  - Updates Art/classic_350/SM_Classic350_Base.fbx ONLY with clean non-overlapping UV0 for AO sampling

Run:
  blender --background --python scripts/bake_base_ao_blender.py
"""

from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
FBX_PATH = ROOT / "Art" / "classic_350" / "SM_Classic350_Base.fbx"
OUT_PNG = ROOT / "Art" / "classic_350" / "T_AO_Classic350_Base.png"
SIZE = 1024


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(FBX_PATH))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert meshes, f"No mesh found in {FBX_PATH}"
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    obj = meshes[0]
    bpy.context.view_layer.objects.active = obj
    if len(meshes) > 1:
        bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    dims = obj.dimensions
    # Scale-agnostic local crevice radius (~6% of bike length: ~13 cm)
    ao_dist = max(0.05, float(dims.x) * 0.06)
    print(f"Base dims=({dims.x:.2f},{dims.y:.2f},{dims.z:.2f}), ao_dist={ao_dist:.3f}")

    # Smart-project clean non-overlapping UV0 strictly for self-AO (existing bike shaders use triplanar, not UV0)
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    mesh.uv_layers.active_index = 0
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    # Ensure outward normals on procedural tubes/boxes so Cycles AO rays don't fire inside closed solids
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(angle_limit=1.1519, island_margin=0.008, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Configure Cycles CPU self-only AO bake (short ray distance keeps outer panels bright, fins/crevices crisp)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False

    img = bpy.data.images.new("T_AO_Classic350_Base", width=SIZE, height=SIZE, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    # Pre-fill canvas pure white so gutters/margins never bleed black seams onto UV islands
    img.pixels.foreach_set([1.0] * (SIZE * SIZE * 4))

    # Attach temporary active Image Texture node to every material slot for baking
    temp_nodes = []
    for mat in mesh.materials:
        if not mat:
            continue
        if not mat.node_tree:
            mat.use_nodes = True
        nt = mat.node_tree
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.image = img
        tex_node.select = True
        nt.nodes.active = tex_node
        temp_nodes.append((nt, tex_node))

    scene.render.bake.margin = 8
    scene.render.bake.use_clear = False
    scene.world = bpy.data.worlds.new("AOWorld")

    # Build explicit AO shader emit bake (short distance, mapped [0.22..1.0] so nothing crushes to dead black)
    orig_outputs = []
    for mat in mesh.materials:
        if not mat or not mat.node_tree:
            continue
        nt = mat.node_tree
        out_node = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if not out_node:
            continue
        orig_link = out_node.inputs["Surface"].links[0].from_socket if out_node.inputs["Surface"].is_linked else None
        ao_node = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao_node.samples = 16
        ao_node.only_local = True
        ao_node.inputs["Distance"].default_value = ao_dist
        em_node = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(ao_node.outputs["AO"], em_node.inputs["Color"])
        nt.links.new(em_node.outputs["Emission"], out_node.inputs["Surface"])
        orig_outputs.append((nt, out_node, orig_link, ao_node, em_node))

    bpy.ops.object.bake(type="EMIT", margin=8, use_clear=False)

    # Restore original materials and remove temporary bake nodes before re-exporting FBX
    for nt, out_node, orig_link, ao_node, em_node in orig_outputs:
        if orig_link:
            nt.links.new(orig_link, out_node.inputs["Surface"])
        nt.nodes.remove(ao_node)
        nt.nodes.remove(em_node)
    for nt, tex_node in temp_nodes:
        nt.nodes.remove(tex_node)

    # Soft lift so overlapping internal seams never go pitch-black (keep crisp crevice contrast!)
    px = list(img.pixels)
    for i in range(0, len(px), 4):
        v = 0.25 + 0.75 * px[i]
        px[i] = px[i + 1] = px[i + 2] = v
    img.pixels.foreach_set(px)

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    img.filepath_raw = str(OUT_PNG)
    img.file_format = "PNG"
    img.save()

    # Re-export SM_Classic350_Base.fbx ONLY using verified UE5 cm convention (myclassic-checks #1)
    bpy.ops.export_scene.fbx(
        filepath=str(FBX_PATH),
        use_selection=True,
        axis_forward="-Y",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_NONE",
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
    )

    lum = [px[i] for i in range(0, len(px), 4)]
    avg = sum(lum) / len(lum)
    dark_frac = sum(1 for v in lum if v < 0.7) / len(lum)
    print(f"OK: {OUT_PNG.name} ({SIZE}x{SIZE} AO, avg={avg:.3f}, dark<0.7={dark_frac:.2%}, {OUT_PNG.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
