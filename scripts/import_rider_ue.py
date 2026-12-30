"""B3: Import SK_Rider_MPFB.fbx into UE 5.4 with PhysicsAsset, saved Skeleton, and textured PBR materials."""
import sys
from pathlib import Path
import unreal

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
from surface_noise_ue import import_normal_map, import_roughness_map, make_object_normal_material

DEST_PKG = "/Game/Bikes/classic_350/Rider"
MAT_PKG = f"{DEST_PKG}/Materials"
ASSET_NAME = "SK_Rider_MPFB"


def make_flat_mat(name: str, rgb, metallic: float, roughness: float):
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


def make_textured_rider_mat(name: str, nrm_tex, rgb, metallic: float, rgh_base: float,
                            nrm_str: float, nrm_tile: float, rgh_tex=None, rgh_min: float = 0.4, rgh_max: float = 0.65):
    mat = make_object_normal_material(
        unreal, MAT_PKG, name, nrm_tex, rgb, metallic, rgh_base,
        normal_strength=nrm_str, normal_tile_cm=nrm_tile,
        roughness_tex=rgh_tex, roughness_min=rgh_min, roughness_max=rgh_max, roughness_tile_cm=nrm_tile,
    )
    mat.set_editor_property("used_with_skeletal_mesh", True)
    unreal.MaterialEditingLibrary.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def main():
    root = Path(unreal.Paths.project_dir())
    fbx_path = root / "Art" / "classic_350" / f"{ASSET_NAME}.fbx"
    assert fbx_path.exists(), f"Missing {fbx_path}; run scripts/generate_rider_fbx.py first."

    eal = unreal.EditorAssetLibrary
    eal.make_directory(DEST_PKG)
    eal.make_directory(MAT_PKG)

    # Reuse existing seamless 1K leather & paint PBR maps from Art/classic_350/
    tex_pkg = "/Game/Bikes/classic_350/Textures"
    nrm_leather = import_normal_map(unreal, "Art/classic_350/T_Nrm_Leather.png", tex_pkg, "T_Nrm_Leather")
    rgh_leather = import_roughness_map(unreal, "Art/classic_350/T_Rgh_Leather.png", tex_pkg, "T_Rgh_Leather")
    rgh_paint = import_roughness_map(unreal, "Art/classic_350/T_Rgh_Paint.png", tex_pkg, "T_Rgh_Paint")

    mat_map = {
        "Mat_Rider_Jacket": make_textured_rider_mat("Mat_Rider_Jacket", nrm_leather, (0.088, 0.040, 0.020), 0.0, 0.70, 0.65, 6.5, rgh_leather, 0.62, 0.80),
        "Mat_Rider_Armor":  make_textured_rider_mat("Mat_Rider_Armor",  nrm_leather, (0.032, 0.022, 0.018), 0.0, 0.72, 0.70, 6.0, rgh_leather, 0.64, 0.82),
        "Mat_Rider_Jeans":  make_textured_rider_mat("Mat_Rider_Jeans",  nrm_leather, (0.036, 0.068, 0.145), 0.0, 0.90, 0.35, 3.8, rgh_leather, 0.84, 0.96),
        "Mat_Rider_Boots":  make_textured_rider_mat("Mat_Rider_Boots",  nrm_leather, (0.044, 0.024, 0.016), 0.0, 0.56, 0.70, 6.5, rgh_leather, 0.48, 0.68),
        "Mat_Rider_Gloves": make_textured_rider_mat("Mat_Rider_Gloves", nrm_leather, (0.024, 0.024, 0.028), 0.0, 0.58, 0.75, 5.0, rgh_leather, 0.50, 0.70),
        "Mat_Rider_Sole":   make_flat_mat("Mat_Rider_Sole", (0.015, 0.015, 0.018), 0.0, 0.90),
        "Mat_Rider_Zip":    make_flat_mat("Mat_Rider_Zip", (0.58, 0.48, 0.30), 0.88, 0.24),
        "Mat_Rider_Neck":   make_flat_mat("Mat_Rider_Neck", (0.026, 0.026, 0.030), 0.0, 0.86),
        "Mat_Helmet":       make_textured_rider_mat("Mat_Helmet", None, (0.055, 0.060, 0.070), 0.35, 0.30, 0.0, 22.0, rgh_paint, 0.26, 0.36),
        "Mat_Visor":        make_flat_mat("Mat_Visor", (0.012, 0.016, 0.024), 0.78, 0.03),
        "Mat_HelmetTrim":   make_flat_mat("Mat_HelmetTrim", (0.016, 0.016, 0.020), 0.05, 0.82),
        "Mat_HelmetStripe": make_flat_mat("Mat_HelmetStripe", (0.84, 0.78, 0.62), 0.0, 0.24),
    }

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

    pa_path = f"{DEST_PKG}/{ASSET_NAME}_PhysicsAsset"
    pa = sk.get_editor_property("physics_asset")
    if pa is None and eal.does_asset_exist(pa_path):
        pa = eal.load_asset(pa_path)
        sk.set_editor_property("physics_asset", pa)
    if pa is None:
        for ap in eal.list_assets(DEST_PKG, recursive=False):
            if "PhysicsAsset" in ap:
                pa = eal.load_asset(ap)
                sk.set_editor_property("physics_asset", pa)
                break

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
    assert assigned >= 9, f"Expected >= 9 rider materials assigned, got {assigned}"


if __name__ == "__main__":
    main()
