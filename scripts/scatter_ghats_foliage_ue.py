"""Scatter lightweight instanced trees, shrubs, boulders, and grass clumps across L_WesternGhats."""

import math
import random
import sys
from pathlib import Path

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from generate_ghat_heightmap import ROAD_PTS_M, TAPRI_XY_M, _catmull_rom_samples, _nearest_road


def _import_fbx(unreal, fbx_path: Path, dest_pkg: str):
    full = f"{dest_pkg}/{fbx_path.stem}"
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        unreal.EditorAssetLibrary.delete_asset(full)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(fbx_path))
    task.set_editor_property("destination_path", dest_pkg)
    task.set_editor_property("destination_name", fbx_path.stem)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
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
    return unreal.EditorAssetLibrary.load_asset(full)


def _assign(mesh, mapping):
    for idx, sm in enumerate(mesh.get_editor_property("static_materials")):
        sname = str(sm.get_editor_property("material_slot_name"))
        if mapping.get(sname):
            mesh.set_material(idx, mapping[sname])


def scatter_ghats_foliage() -> None:
    import unreal

    root = Path(unreal.Paths.project_dir())
    fbx_dir = root / "Art" / "western_ghats"
    mesh_pkg = "/Game/Environment/WesternGhats/Meshes"
    mat_pkg = "/Game/Environment/WesternGhats/Materials"

    m_trunk = unreal.EditorAssetLibrary.load_asset(f"{mat_pkg}/M_Trunk")
    m_leaves = unreal.EditorAssetLibrary.load_asset(f"{mat_pkg}/M_Leaves")
    m_leaves_d = unreal.EditorAssetLibrary.load_asset(f"{mat_pkg}/M_LeavesDark")
    # Dedicated natural basalt rock material (never brick-mortar M_CurbDark!) with ISM flag enabled.
    from surface_noise_ue import ensure_surface_noise_texture, import_normal_map, import_roughness_map, make_world_noise_material
    nrm_pkg = "/Game/Environment/Textures"
    m_rock = make_world_noise_material(
        unreal, mat_pkg, "M_BasaltRock", ensure_surface_noise_texture(unreal),
        base_rgb=(0.085, 0.080, 0.075), metallic=0.0, roughness=0.90,
        macro_scale_cm=220.0, fine_scale_cm=60.0,
        color_var=0.35, roughness_var=0.14, normal_strength=0.65,
        normal_tex=import_normal_map(unreal, "Art/env/T_Nrm_Ground.png", nrm_pkg, "T_Nrm_Ground"), normal_tile_cm=75.0,
        roughness_tex=import_roughness_map(unreal, "Art/env/T_Rgh_GroundStone.png", nrm_pkg, "T_Rgh_GroundStone"),
        roughness_min=0.82, roughness_max=0.96, roughness_tile_cm=75.0,
    )
    for mat in (m_trunk, m_leaves, m_leaves_d, m_rock):
        if mat and not mat.get_editor_property("used_with_instanced_static_meshes"):
            mat.set_editor_property("used_with_instanced_static_meshes", True)
            unreal.EditorAssetLibrary.save_loaded_asset(mat)

    sm_tree = unreal.EditorAssetLibrary.load_asset(f"{mesh_pkg}/SM_GhatTree")
    sm_shrub = _import_fbx(unreal, fbx_dir / "SM_GhatShrub.fbx", mesh_pkg)
    sm_boulder = _import_fbx(unreal, fbx_dir / "SM_GhatBoulder.fbx", mesh_pkg)
    sm_grass = _import_fbx(unreal, fbx_dir / "SM_GhatGrassClump.fbx", mesh_pkg)

    _assign(sm_shrub, {"Mat_Leaves": m_leaves, "Mat_LeavesDark": m_leaves_d})
    _assign(sm_boulder, {"Mat_Rock": m_rock})
    _assign(sm_grass, {"Mat_Leaves": m_leaves})
    for m in (sm_shrub, sm_boulder, sm_grass):
        unreal.EditorAssetLibrary.save_loaded_asset(m)

    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/L_WesternGhats")
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    # Load World Partition landscape proxies so downward line traces hit solid terrain.
    wp_lib = getattr(unreal, "WorldPartitionBlueprintLibrary", None)
    if wp_lib:
        try:
            descs = wp_lib.get_actor_descs()
            if descs:
                wp_lib.load_actors([d.guid for d in descs])
        except Exception as exc:
            unreal.log_warning(f"SCATTER_WP_LOAD_SKIP: {exc}")

    # Remove previous scatter actor so reruns stay idempotent.
    for a in list(eas.get_all_level_actors()):
        if a.get_actor_label() == "GhatsFoliageScatter":
            eas.destroy_actor(a)

    scatter = eas.spawn_actor_from_class(unreal.Actor, unreal.Vector(0.0, 0.0, 0.0))
    scatter.set_actor_label("GhatsFoliageScatter")
    root_comp = scatter.get_editor_property("root_component")

    poly = _catmull_rom_samples(ROAD_PTS_M, per_seg=10)
    rng = random.Random(2026)

    def trace_ground_z(wx_cm: float, wy_cm: float):
        hit = unreal.SystemLibrary.line_trace_single(
            world,
            unreal.Vector(wx_cm, wy_cm, 22000.0),
            unreal.Vector(wx_cm, wy_cm, -12000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
            False,
            [],
            unreal.DrawDebugTrace.NONE,
            True,
        )
        if not hit:
            return None
        tup = hit.to_tuple()
        return tup[4].z if tup[0] else None

    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    root_handles = sds.k2_gather_subobject_data_for_instance(scatter)
    if not root_handles:
        raise RuntimeError("No root subobject handle on GhatsFoliageScatter")
    root_handle = root_handles[0]

    def make_ism(name: str, mesh, cast_shadow: bool):
        params = unreal.AddNewSubobjectParams(
            parent_handle=root_handle,
            new_class=unreal.InstancedStaticMeshComponent,
        )
        new_handle, fail_reason = sds.add_new_subobject(params)
        if not unreal.SubobjectDataBlueprintFunctionLibrary.is_handle_valid(new_handle):
            raise RuntimeError(f"Failed adding ISM {name}: {fail_reason}")
        data = unreal.SubobjectDataBlueprintFunctionLibrary.get_data(new_handle)
        comp = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(data)
        comp.set_editor_property("static_mesh", mesh)
        comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        comp.set_editor_property("cast_shadow", cast_shadow)
        return comp

    # #11: Lush Western Ghats hillside density (same 4 ISM draw calls, ~2.5x fuller tree/shrub canopy!).
    specs = [
        ("Trees", sm_tree, True, [
            (115, 11.5, 145.0, (0.95, 1.85)),
            (180, 145.0, 520.0, (1.35, 2.75)),
        ], -18.0),
        ("Shrubs", sm_shrub, True, [
            (360, 8.0, 115.0, (0.90, 2.10)),
            (280, 145.0, 520.0, (1.25, 2.80)),
        ], -14.0),
        ("Boulders", sm_boulder, True, [
            (140, 7.6, 125.0, (0.65, 2.15)),
            (100, 145.0, 520.0, (1.10, 2.90)),
        ], -22.0),
        ("Grass", sm_grass, False, [
            (420, 7.4, 72.0, (0.85, 1.55)),
            (360, 5.2, 32.0, (0.75, 1.35)),
        ], -3.0),
    ]
    totals = {}
    for label, mesh, shadows, bands, z_sink in specs:
        ism = make_ism(label, mesh, shadows)
        placed = 0
        for target_count, d_min, d_max, (s_min, s_max) in bands:
            band_placed = 0
            attempts = 0
            while band_placed < target_count and attempts < target_count * 6:
                attempts += 1
                # Sample biased along the 462m climb corridor where the player rides & sees the hills.
                rx = rng.uniform(-120.0, 620.0) if d_max > 200.0 else rng.uniform(-35.0, 505.0)
                base_pt = poly[min(len(poly) - 1, max(0, int((max(0.0, min(462.0, rx)) / 462.0) * (len(poly) - 1))))]
                side = rng.choice((-1.0, 1.0))
                dist_band = rng.uniform(d_min, d_max)
                ry = base_pt[1] + side * dist_band
                dist, _, _ = _nearest_road(rx, ry, poly)
                if dist < d_min:
                    continue
                if math.hypot(rx - TAPRI_XY_M[0], ry - TAPRI_XY_M[1]) < 15.0:
                    continue
                gz = trace_ground_z(rx * 100.0, ry * 100.0)
                if gz is None:
                    continue
                sc = rng.uniform(s_min, s_max)
                rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=rng.uniform(0.0, 360.0))
                tr = unreal.Transform(location=unreal.Vector(rx * 100.0, ry * 100.0, gz + z_sink), rotation=rot, scale=unreal.Vector(sc, sc, sc * rng.uniform(0.88, 1.15)))
                ism.add_instance(tr, True)
                band_placed += 1
            placed += band_placed
        totals[label] = placed

    les.save_current_level()
    unreal.log(f"SCATTER_DONE {totals}")


if __name__ == "__main__":
    scatter_ghats_foliage()
