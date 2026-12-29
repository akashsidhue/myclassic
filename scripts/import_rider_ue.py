"""B3: Import SK_Rider_MPFB.fbx into UE 5.4 as a SkeletalMesh + PhysicsAsset + PBR materials (idempotent)."""
from pathlib import Path
import unreal

DEST_PKG = "/Game/Bikes/classic_350/Rider"
MAT_PKG = f"{DEST_PKG}/Materials"
ASSET_NAME = "SK_Rider_MPFB"

# Material name -> (linear RGB, metallic, roughness)
RIDER_MATS = {
    "Mat_Rider_Jacket": ((0.11, 0.048, 0.022), 0.0, 0.48),
    "Mat_Rider_Zip": ((0.42, 0.36, 0.24), 0.78, 0.30),
    "Mat_Rider_Jeans": ((0.032, 0.062, 0.135), 0.0, 0.85),
    "Mat_Rider_Boots": ((0.045, 0.025, 0.018), 0.0, 0.40),
    "Mat_Rider_Sole": ((0.015, 0.015, 0.018), 0.0, 0.88),
    "Mat_Rider_Gloves": ((0.028, 0.028, 0.032), 0.0, 0.45),
    "Mat_Rider_Neck": ((0.032, 0.032, 0.036), 0.0, 0.80),
    "Mat_Helmet": ((0.028, 0.030, 0.036), 0.22, 0.22),
    "Mat_Visor": ((0.008, 0.010, 0.014), 0.18, 0.07),
    "Mat_HelmetStripe": ((0.80, 0.74, 0.60), 0.0, 0.34),
}


def make_or_update_mat(name: str, rgb, metallic: float, roughness: float):
    eal = unreal.EditorAssetLibrary
    mel = unreal.MaterialEditingLibrary
    full = f"{MAT_PKG}/{name}"
    if eal.does_asset_exist(full):
        mat = eal.load_asset(full)
        mel.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, MAT_PKG, unreal.Material, unreal.MaterialFactoryNew()
        )
    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -100)
    col.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 40)
    met.set_editor_property("r", float(metallic))
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    rgh = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 140)
    rgh.set_editor_property("r", float(roughness))
    mel.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    mat.set_editor_property("used_with_skeletal_mesh", True)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def main():
    root = Path(unreal.Paths.project_dir())
    fbx_path = root / "Art" / "classic_350" / f"{ASSET_NAME}.fbx"
    assert fbx_path.exists(), f"Missing {fbx_path}; run scripts/generate_rider_fbx.py first."

    eal = unreal.EditorAssetLibrary
    eal.make_directory(DEST_PKG)
    eal.make_directory(MAT_PKG)

    mat_map = {k: make_or_update_mat(k, *v) for k, v in RIDER_MATS.items()}

    # Remove old skeletal/physics/skeleton assets so UE 5.4 generates a fresh PhysicsAsset cleanly
    for stale in (
        f"{DEST_PKG}/{ASSET_NAME}",
        f"{DEST_PKG}/{ASSET_NAME}_PhysicsAsset",
        f"{DEST_PKG}/{ASSET_NAME}_Skeleton",
    ):
        if eal.does_asset_exist(stale):
            eal.delete_asset(stale)

    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(fbx_path))
    task.set_editor_property("destination_path", DEST_PKG)
    task.set_editor_property("destination_name", ASSET_NAME)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", False)
    task.set_editor_property("save", True)

    opts = unreal.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("create_physics_asset", True)
    opts.skeletal_mesh_import_data.set_editor_property("convert_scene", True)
    opts.skeletal_mesh_import_data.set_editor_property("force_front_x_axis", False)
    task.set_editor_property("options", opts)

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    sk = eal.load_asset(f"{DEST_PKG}/{ASSET_NAME}")
    assert sk is not None, f"Failed to import {DEST_PKG}/{ASSET_NAME}"

    # Explicitly assign PhysicsAsset if generated alongside the SkeletalMesh
    pa_path = f"{DEST_PKG}/{ASSET_NAME}_PhysicsAsset"
    pa = sk.get_editor_property("physics_asset")
    if pa is None and eal.does_asset_exist(pa_path):
        pa = eal.load_asset(pa_path)
        sk.set_editor_property("physics_asset", pa)
    if pa is None:
        # Fallback: inspect package folder for any PhysicsAsset
        for ap in eal.list_assets(DEST_PKG, recursive=False):
            if "PhysicsAsset" in ap:
                pa = eal.load_asset(ap)
                sk.set_editor_property("physics_asset", pa)
                break

    # Assign crisp PBR material instances to every matching slot name
    mats = list(sk.get_editor_property("materials"))
    assigned = 0
    unmatched = []
    for i, sm in enumerate(mats):
        slot_name = str(sm.get_editor_property("material_slot_name"))
        base_name = slot_name.split(".")[0]
        if base_name in mat_map:
            sm.set_editor_property("material_interface", mat_map[base_name])
            assigned += 1
        else:
            unmatched.append(slot_name)
        mats[i] = sm
    sk.set_editor_property("materials", mats)
    if unmatched:
        unreal.log_warning(f"RIDER_UE_IMPORT unmatched mats: {unmatched}")

    skel = sk.get_editor_property("skeleton")
    assert skel is not None, "Skeleton missing after import!"
    eal.save_loaded_asset(skel)
    eal.save_loaded_asset(sk)
    if pa is not None:
        eal.save_loaded_asset(pa)

    bb = sk.get_bounds()
    height_cm = bb.box_extent.z * 2.0
    len_x_cm = bb.box_extent.x * 2.0
    width_y_cm = bb.box_extent.y * 2.0
    skel_saved = eal.does_asset_exist(f"{DEST_PKG}/{ASSET_NAME}_Skeleton")
    unreal.log(
        f"RIDER_UE_IMPORT: height_cm={height_cm:.1f} x_cm={len_x_cm:.1f} y_cm={width_y_cm:.1f} "
        f"mats_assigned={assigned}/{len(mats)} skel={skel.get_name()} saved={skel_saved} "
        f"physics_asset={pa.get_name() if pa else 'NONE'}"
    )
    assert 155.0 <= height_cm <= 198.0, f"Unexpected rider height in cm: {height_cm:.1f}"
    assert pa is not None, "PhysicsAsset missing after import!"
    assert skel_saved, "Skeleton .uasset missing on disk!"
    assert assigned >= 8, f"Expected >= 8 rider materials assigned, got {assigned}"


if __name__ == "__main__":
    main()
