"""Import the cleaned local Classic 350 photogrammetry scan into UE 5.4.4.

Imports Art/classic_350/source/{SM_RealClassic350.fbx, T_RealClassic350_4K.png}
strictly under the gitignored folder /Game/Bikes/classic_350/ScannedLocal/ so
the unverified third-party scan never enters Git while modular DA_classic_350
and all 27 DA_Part_* assets remain intact.

Pass env var MYCLASSIC_USE_MODULAR=1 to switch BP_Classic350 back to modular.
"""

import os
from pathlib import Path


def _import_asset(unreal, file_path: Path, dest_pkg: str, dest_name: str, is_fbx: bool = False):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(file_path))
    task.set_editor_property("destination_path", dest_pkg)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    if is_fbx:
        opts = unreal.FbxImportUI()
        opts.set_editor_property("import_mesh", True)
        opts.set_editor_property("import_as_skeletal", False)
        opts.set_editor_property("import_materials", False)
        opts.set_editor_property("import_textures", False)
        opts.static_mesh_import_data.set_editor_property("combine_meshes", True)
        opts.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
        opts.static_mesh_import_data.set_editor_property("convert_scene", True)
        opts.static_mesh_import_data.set_editor_property("force_front_x_axis", False)
        task.set_editor_property("options", opts)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    return unreal.EditorAssetLibrary.load_asset(f"{dest_pkg}/{dest_name}")


def _make_scan_material(unreal, pkg: str, name: str, texture):
    """PBR material tuned for dark matte paint + photogrammetry base color in Lumen."""
    full = f"{pkg}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        unreal.EditorAssetLibrary.delete_asset(full)
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, pkg, unreal.Material, unreal.MaterialFactoryNew()
    )
    # Photogrammetry shells have occasional single-sided gaps; two-sided hides back-face holes.
    mat.set_editor_property("two_sided", True)
    mel = unreal.MaterialEditingLibrary

    tex_node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -100)
    tex_node.set_editor_property("texture", texture)
    mel.connect_material_property(tex_node, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 60)
    met.set_editor_property("r", 0.32)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    rgh = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 160)
    rgh.set_editor_property("r", 0.42)
    mel.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def _get_or_create_spec(unreal, pkg: str, name: str):
    full = f"{pkg}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        return unreal.EditorAssetLibrary.load_asset(full)
    factory = unreal.DataAssetFactory()
    factory.set_editor_property("data_asset_class", unreal.BikeSpecData)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, pkg, None, factory)


def run() -> None:
    import unreal

    use_modular = os.environ.get("MYCLASSIC_USE_MODULAR", "0") == "1"
    bp = unreal.EditorAssetLibrary.load_asset("/Game/Bikes/classic_350/BP_Classic350")
    cdo = unreal.get_default_object(bp.generated_class())

    if use_modular:
        spec = unreal.EditorAssetLibrary.load_asset("/Game/Bikes/classic_350/DA_classic_350")
        mesh = unreal.EditorAssetLibrary.load_asset("/Game/Bikes/classic_350/Meshes/SM_Classic350_Base")
        cdo.set_editor_property("initial_bike_spec", spec)
        cdo.set_editor_property("ground_clearance_cm", 0.0)
        cdo.get_editor_property("base_bike_mesh").set_static_mesh(mesh)
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
        unreal.EditorAssetLibrary.save_loaded_asset(bp)
        unreal.log("Switched BP_Classic350 back to modular DA_classic_350.")
        return

    root = Path(unreal.Paths.project_dir())
    src = root / "Art" / "classic_350" / "source"
    fbx_path = src / "SM_RealClassic350.fbx"
    tex_path = src / "T_RealClassic350_4K.png"
    assert fbx_path.exists() and tex_path.exists(), f"Run scripts/clean_scanned_glb.py first: {src}"

    # Strictly gitignored path — never commit unverified third-party scans/plates.
    pkg = "/Game/Bikes/classic_350/ScannedLocal"
    unreal.EditorAssetLibrary.make_directory(pkg)

    tex = _import_asset(unreal, tex_path, pkg, "T_RealClassic350_4K", is_fbx=False)
    assert tex is not None, "Failed to import T_RealClassic350_4K.png"

    mat = _make_scan_material(unreal, pkg, "M_RealClassic350", tex)

    mesh = _import_asset(unreal, fbx_path, pkg, "SM_RealClassic350", is_fbx=True)
    assert mesh is not None, "Failed to import SM_RealClassic350.fbx"
    bounds = mesh.get_bounds().box_extent
    len_cm = bounds.x * 2.0
    w_cm = bounds.y * 2.0
    h_cm = bounds.z * 2.0
    unreal.log(f"SM_RealClassic350 bounds cm: L={len_cm:.1f} W={w_cm:.1f} H={h_cm:.1f}")
    assert 195.0 < len_cm < 230.0, f"FBX scale mismatch! Expected ~214.5cm, got {len_cm:.1f}cm"

    # Match material across every slot exported by Blender
    for idx in range(len(mesh.get_editor_property("static_materials"))):
        mesh.set_material(idx, mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)

    # shortcut: empty part lists keep modular DA_classic_350 intact while riding the single-shell scan
    spec = _get_or_create_spec(unreal, pkg, "DA_classic_350_Scanned")
    spec.set_editor_property("bike_id", "classic_350")
    spec.set_editor_property("display_name", unreal.Text("Royal Enfield Classic 350 (Scanned)"))
    stats = unreal.BikeStats()
    stats.set_editor_property("weight_kg", 195.0)
    stats.set_editor_property("torque_nm", 27.0)
    stats.set_editor_property("peak_power_bhp", 20.2)
    stats.set_editor_property("exhaust_pitch", 1.0)
    spec.set_editor_property("base_stats", stats)
    spec.set_editor_property("default_parts", [])
    spec.set_editor_property("available_parts", [])
    unreal.EditorAssetLibrary.save_loaded_asset(spec)

    cdo.set_editor_property("initial_bike_spec", spec)
    cdo.set_editor_property("ground_clearance_cm", 0.0)
    cdo.get_editor_property("base_bike_mesh").set_static_mesh(mesh)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
    unreal.log(f"Wired BP_Classic350 to local scan {pkg}/SM_RealClassic350 ({len_cm:.1f}cm).")


if __name__ == "__main__":
    run()
