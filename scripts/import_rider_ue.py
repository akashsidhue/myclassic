"""B3: Import SK_Rider_MPFB.fbx into UE 5.4 as a SkeletalMesh + PhysicsAsset (idempotent)."""
from pathlib import Path
import unreal

DEST_PKG = "/Game/Bikes/classic_350/Rider"
ASSET_NAME = "SK_Rider_MPFB"


def main():
    root = Path(unreal.Paths.project_dir())
    fbx_path = root / "Art" / "classic_350" / f"{ASSET_NAME}.fbx"
    assert fbx_path.exists(), f"Missing {fbx_path}; run scripts/generate_rider_fbx.py first."

    unreal.EditorAssetLibrary.make_directory(DEST_PKG)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(fbx_path))
    task.set_editor_property("destination_path", DEST_PKG)
    task.set_editor_property("destination_name", ASSET_NAME)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)

    opts = unreal.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", True)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("create_physics_asset", True)
    opts.skeletal_mesh_import_data.set_editor_property("convert_scene", True)
    opts.skeletal_mesh_import_data.set_editor_property("force_front_x_axis", False)
    task.set_editor_property("options", opts)

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    sk = unreal.EditorAssetLibrary.load_asset(f"{DEST_PKG}/{ASSET_NAME}")
    assert sk is not None, f"Failed to import {DEST_PKG}/{ASSET_NAME}"
    bb = sk.get_bounds()
    height_cm = bb.box_extent.z * 2.0
    pa = sk.get_editor_property("physics_asset")
    unreal.log(f"RIDER_UE_IMPORT: height_cm={height_cm:.1f} physics_asset={pa.get_name() if pa else 'NONE'}")
    assert 155.0 <= height_cm <= 195.0, f"Unexpected rider height in cm: {height_cm:.1f}"
    unreal.EditorAssetLibrary.save_loaded_asset(sk)


if __name__ == "__main__":
    main()
