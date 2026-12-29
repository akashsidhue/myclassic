"""Import Data/classic_350.json into UE5 DataAssets (run inside UE5 Editor Python)."""

import json
import re
from pathlib import Path


def pascal_to_ue_enum(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper()


def _stats_from_dict(unreal, raw: dict):
    stats = unreal.BikeStats()
    stats.set_editor_property("weight_kg", float(raw.get("weight_kg", 0.0)))
    stats.set_editor_property("torque_nm", float(raw.get("torque_nm", 0.0)))
    stats.set_editor_property("peak_power_bhp", float(raw.get("peak_power_bhp", 0.0)))
    stats.set_editor_property("exhaust_pitch", float(raw.get("exhaust_pitch", 0.0)))
    return stats


def _get_or_create_data_asset(unreal, package_path: str, asset_name: str, asset_class):
    full_path = f"{package_path}/{asset_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        return unreal.EditorAssetLibrary.load_asset(full_path)

    factory = unreal.DataAssetFactory()
    factory.set_editor_property("data_asset_class", asset_class)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        asset_name, package_path, None, factory
    )


def import_catalog(catalog_path: Path | None = None) -> None:
    import unreal  # Available only inside UE5 Editor with Python Editor Script Plugin enabled.

    root = Path(unreal.Paths.project_dir())
    path = catalog_path or (root / "Data" / "classic_350.json")
    catalog = json.loads(path.read_text(encoding="utf-8"))

    bike = catalog["bike"]
    base_pkg = f"/Game/Bikes/{bike['bike_id']}"
    parts_pkg = f"{base_pkg}/Parts"
    unreal.EditorAssetLibrary.make_directory(parts_pkg)

    part_assets = {}
    for raw in catalog["parts"]:
        asset_name = f"DA_Part_{raw['part_id']}"
        asset = _get_or_create_data_asset(unreal, parts_pkg, asset_name, unreal.BikePartData)
        asset.set_editor_property("part_id", raw["part_id"])
        asset.set_editor_property("display_name", unreal.Text(raw["display_name"]))
        asset.set_editor_property("brand", unreal.Text(raw.get("brand", "")))
        slot_member = pascal_to_ue_enum(raw["slot"])
        asset.set_editor_property("slot", getattr(unreal.BikePartSlot, slot_member))
        asset.set_editor_property("attach_socket", raw["attach_socket"])
        asset.set_editor_property("stat_delta", _stats_from_dict(unreal, raw["stat_delta"]))
        asset.set_editor_property("compatible_bike_ids", raw.get("compatible_bikes", []))
        rpose = raw.get("rider_pose")
        if rpose:
            ro = unreal.RiderPartOffsets()
            if "seat_hip_cm" in rpose:
                ro.set_editor_property("has_seat_hip", True)
                ro.set_editor_property("seat_hip_offset", unreal.Vector(*rpose["seat_hip_cm"]))
            if "grip_left_cm" in rpose and "grip_right_cm" in rpose:
                ro.set_editor_property("has_grips", True)
                ro.set_editor_property("grip_left_offset", unreal.Vector(*rpose["grip_left_cm"]))
                ro.set_editor_property("grip_right_offset", unreal.Vector(*rpose["grip_right_cm"]))
            if "peg_left_cm" in rpose and "peg_right_cm" in rpose:
                ro.set_editor_property("has_pegs", True)
                ro.set_editor_property("peg_left_offset", unreal.Vector(*rpose["peg_left_cm"]))
                ro.set_editor_property("peg_right_offset", unreal.Vector(*rpose["peg_right_cm"]))
            if "torso_lean_deg" in rpose:
                ro.set_editor_property("has_torso_lean", True)
                ro.set_editor_property("torso_lean_forward_deg", float(rpose["torso_lean_deg"]))
            asset.set_editor_property("rider_offsets", ro)
        unreal.EditorAssetLibrary.save_loaded_asset(asset)
        part_assets[raw["part_id"]] = asset

    spec_name = f"DA_{bike['bike_id']}"
    spec = _get_or_create_data_asset(unreal, base_pkg, spec_name, unreal.BikeSpecData)
    spec.set_editor_property("bike_id", bike["bike_id"])
    spec.set_editor_property("display_name", unreal.Text(bike["display_name"]))
    spec.set_editor_property("base_stats", _stats_from_dict(unreal, bike["base_stats"]))
    spec.set_editor_property(
        "default_parts", [part_assets[pid] for pid in bike["default_parts"]]
    )
    spec.set_editor_property("available_parts", list(part_assets.values()))
    unreal.EditorAssetLibrary.save_loaded_asset(spec)

    unreal.log(f"Imported {len(part_assets)} parts and {spec_name} into {base_pkg}.")


if __name__ == "__main__":
    import_catalog()
