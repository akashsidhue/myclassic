"""Build /Game/Maps/L_WesternGhats from UE 5.4's OpenWorld (World Partition) template."""

import math
import sys
from pathlib import Path

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
from surface_noise_ue import ensure_surface_noise_texture, import_normal_map, import_roughness_map, make_foliage_material, make_world_noise_material
from color_grading_ue import apply_color_grading


def _import_fbx(unreal, fbx_path: Path, dest_pkg: str, complex_collision: bool = False):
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
    opts.static_mesh_import_data.set_editor_property("auto_generate_collision", complex_collision)
    opts.static_mesh_import_data.set_editor_property("convert_scene", True)
    opts.static_mesh_import_data.set_editor_property("force_front_x_axis", False)
    task.set_editor_property("options", opts)

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = unreal.EditorAssetLibrary.load_asset(full)
    if mesh and complex_collision:
        bs = mesh.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    return mesh


def _make_mat(unreal, pkg: str, name: str, rgb, metallic: float = 0.0, roughness: float = 0.75, emissive: float = 0.0, spline_mesh: bool = False):
    full = f"{pkg}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        unreal.EditorAssetLibrary.delete_asset(full)

    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, pkg, unreal.Material, unreal.MaterialFactoryNew()
    )
    if spline_mesh:
        mat.set_editor_property("used_with_spline_meshes", True)
    mel = unreal.MaterialEditingLibrary

    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -100)
    col.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 40)
    met.set_editor_property("r", float(metallic))
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    rgh = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 140)
    rgh.set_editor_property("r", float(roughness))
    mel.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if emissive > 0.0:
        em = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, 240)
        em.set_editor_property("constant", unreal.LinearColor(rgb[0] * emissive, rgb[1] * emissive, rgb[2] * emissive, 1.0))
        mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def _assign_slots(mesh, mapping: dict):
    for idx, sm in enumerate(mesh.get_editor_property("static_materials")):
        sname = str(sm.get_editor_property("material_slot_name"))
        if mapping.get(sname):
            mesh.set_material(idx, mapping[sname])


def setup_western_ghats() -> None:
    import unreal

    root = Path(unreal.Paths.project_dir())
    fbx_dir = root / "Art" / "western_ghats"
    mesh_pkg = "/Game/Environment/WesternGhats/Meshes"
    mat_pkg = "/Game/Environment/WesternGhats/Materials"
    for p in (mesh_pkg, mat_pkg):
        unreal.EditorAssetLibrary.make_directory(p)

    # 1. Import road, chai tapri (complex collision!), and tree meshes
    road_mesh = _import_fbx(unreal, fbx_dir / "SM_GhatRoadSeg.fbx", mesh_pkg, complex_collision=True)
    tapri_mesh = _import_fbx(unreal, fbx_dir / "SM_ChaiTapri.fbx", mesh_pkg, complex_collision=True)
    tree_mesh = _import_fbx(unreal, fbx_dir / "SM_GhatTree.fbx", mesh_pkg, complex_collision=False)

    road_bb = road_mesh.get_bounding_box()
    road_len = road_bb.max.x - road_bb.min.x
    unreal.log(f"Ghat road seg bounds len={road_len:.1f}cm z_max={road_bb.max.z:.1f}cm")
    if not (800.0 < road_len < 1200.0):
        raise RuntimeError(f"Unexpected road segment length: {road_len:.1f}cm (expected ~1000cm)")

    noise_tex = ensure_surface_noise_texture(unreal)
    nrm_pkg = "/Game/Environment/Textures"
    nrm_asphalt = import_normal_map(unreal, "Art/env/T_Nrm_Asphalt.png", nrm_pkg, "T_Nrm_Asphalt")
    nrm_ground = import_normal_map(unreal, "Art/env/T_Nrm_Ground.png", nrm_pkg, "T_Nrm_Ground")
    nrm_stone = import_normal_map(unreal, "Art/env/T_Nrm_StoneWall.png", nrm_pkg, "T_Nrm_StoneWall")
    rgh_asphalt = import_roughness_map(unreal, "Art/env/T_Rgh_Asphalt.png", nrm_pkg, "T_Rgh_Asphalt")
    rgh_gs = import_roughness_map(unreal, "Art/env/T_Rgh_GroundStone.png", nrm_pkg, "T_Rgh_GroundStone")
    # World-space dual-scale materials with DirectX normal + TC_MASKS roughness maps.
    # All 5 road materials keep used_with_spline_meshes=True (myclassic-checks #6).
    m_asphalt = make_world_noise_material(
        unreal, mat_pkg, "M_Asphalt", noise_tex,
        base_rgb=(0.046, 0.048, 0.054), metallic=0.02, roughness=0.78,
        macro_scale_cm=1100.0, fine_scale_cm=110.0,
        color_var=0.40, roughness_var=0.22, normal_strength=0.45, spline_mesh=True,
        normal_tex=nrm_asphalt, normal_tile_cm=85.0,
        roughness_tex=rgh_asphalt, roughness_min=0.70, roughness_max=0.90, roughness_tile_cm=110.0,
        tyre_tracks=True,
    )
    m_shoulder = make_world_noise_material(
        unreal, mat_pkg, "M_LateriteShoulder", noise_tex,
        base_rgb=(0.14, 0.095, 0.058), metallic=0.0, roughness=0.92,
        macro_scale_cm=750.0, fine_scale_cm=95.0,
        color_var=0.38, roughness_var=0.14, normal_strength=0.55, vertical_walls=True, spline_mesh=True,
        normal_tex=nrm_ground, normal_tile_cm=90.0,
        roughness_tex=rgh_gs, roughness_min=0.80, roughness_max=0.95, roughness_tile_cm=90.0,
    )
    m_yellow = _make_mat(unreal, mat_pkg, "M_CenterYellow", (0.85, 0.62, 0.06), 0.0, 0.68, spline_mesh=True)
    m_white = make_world_noise_material(
        unreal, mat_pkg, "M_WhitePaint", noise_tex,
        base_rgb=(0.66, 0.65, 0.62), metallic=0.0, roughness=0.80,
        macro_scale_cm=600.0, fine_scale_cm=125.0,
        color_var=0.22, roughness_var=0.14, normal_strength=0.28, vertical_walls=True, spline_mesh=True,
        normal_tex=nrm_ground, normal_tile_cm=120.0,
    )
    m_dark = make_world_noise_material(
        unreal, mat_pkg, "M_CurbDark", noise_tex,
        base_rgb=(0.13, 0.13, 0.135), metallic=0.0, roughness=0.84,
        macro_scale_cm=650.0, fine_scale_cm=115.0,
        color_var=0.34, roughness_var=0.16, normal_strength=0.35, vertical_walls=True, spline_mesh=True,
        normal_tex=nrm_stone, normal_tile_cm=140.0,
        roughness_tex=rgh_gs, roughness_min=0.80, roughness_max=0.95, roughness_tile_cm=140.0,
    )
    m_wood = _make_mat(unreal, mat_pkg, "M_TapriWood", (0.26, 0.15, 0.07), 0.0, 0.82)
    m_tin = _make_mat(unreal, mat_pkg, "M_TinRoof", (0.24, 0.30, 0.34), 0.78, 0.48)
    m_red = _make_mat(unreal, mat_pkg, "M_BannerRed", (0.68, 0.10, 0.07), 0.05, 0.55)
    m_bulb = _make_mat(unreal, mat_pkg, "M_WarmBulb", (1.0, 0.84, 0.42), 0.0, 0.15, emissive=8.0)
    m_steel = _make_mat(unreal, mat_pkg, "M_KettleSteel", (0.76, 0.78, 0.82), 0.92, 0.24)
    m_trunk = _make_mat(unreal, mat_pkg, "M_Trunk", (0.18, 0.11, 0.06), 0.0, 0.92)
    m_trunk.set_editor_property("used_with_instanced_static_meshes", True)
    unreal.EditorAssetLibrary.save_loaded_asset(m_trunk)
    m_leaves = make_foliage_material(unreal, mat_pkg, "M_Leaves", (0.055, 0.15, 0.042), 0.80, (0.38, 0.52, 0.12), 0.55)
    m_leaves.set_editor_property("used_with_instanced_static_meshes", True)
    unreal.EditorAssetLibrary.save_loaded_asset(m_leaves)
    m_leaves_d = make_foliage_material(unreal, mat_pkg, "M_LeavesDark", (0.032, 0.105, 0.032), 0.84, (0.30, 0.44, 0.10), 0.45)
    m_leaves_d.set_editor_property("used_with_instanced_static_meshes", True)
    unreal.EditorAssetLibrary.save_loaded_asset(m_leaves_d)
    m_grass = make_world_noise_material(
        unreal, mat_pkg, "M_GhatGrass", noise_tex,
        base_rgb=(0.068, 0.145, 0.038), metallic=0.0, roughness=0.88,
        macro_scale_cm=1800.0, fine_scale_cm=220.0,
        color_var=0.58, roughness_var=0.14, normal_strength=0.65,
        normal_tex=nrm_ground, normal_tile_cm=180.0,
        roughness_tex=rgh_gs, roughness_min=0.80, roughness_max=0.95, roughness_tile_cm=180.0,
    )

    _assign_slots(road_mesh, {
        "Mat_Asphalt": m_asphalt, "Mat_Shoulder": m_shoulder, "Mat_CenterLine": m_yellow,
        "Mat_WhitePaint": m_white, "Mat_CurbDark": m_dark,
    })
    _assign_slots(tapri_mesh, {
        "Mat_Wood": m_wood, "Mat_TinRoof": m_tin, "Mat_BannerRed": m_red,
        "Mat_WarmBulb": m_bulb, "Mat_Steel": m_steel,
    })
    _assign_slots(tree_mesh, {"Mat_Trunk": m_trunk, "Mat_Leaves": m_leaves, "Mat_LeavesDark": m_leaves_d})
    for m in (road_mesh, tapri_mesh, tree_mesh):
        unreal.EditorAssetLibrary.save_loaded_asset(m)

    # 2. Create /Game/Maps/L_WesternGhats from UE 5.4's native OpenWorld (World Partition) template
    map_path = "/Game/Maps/L_WesternGhats"
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if unreal.EditorAssetLibrary.does_asset_exist(map_path):
        unreal.EditorAssetLibrary.delete_asset(map_path)
    ok = les.new_level_from_template(map_path, "/Engine/Maps/Templates/OpenWorld")
    if not ok:
        raise RuntimeError("Failed to create L_WesternGhats from OpenWorld template.")

    gm_bp = unreal.EditorAssetLibrary.load_asset("/Game/Core/GM_MyClassic")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    world.get_world_settings().set_editor_property("default_game_mode", gm_bp.generated_class())

    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    # Tune OpenWorld landscape material, golden-hour sun, valley mist, and clear old PlayerStart
    for actor in eas.get_all_level_actors():
        if isinstance(actor, unreal.PlayerStart):
            eas.destroy_actor(actor)
        elif isinstance(actor, unreal.LandscapeProxy):
            actor.set_editor_property("landscape_material", m_grass)
        elif isinstance(actor, unreal.DirectionalLight):
            # Keyword args mandatory: positional Rotator(roll, pitch, yaw) previously pitched sun to -58°!
            actor.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-16.0, yaw=-58.0), False)
            actor.light_component.set_editor_property("light_color", unreal.Color(255, 224, 178, 255))
            actor.light_component.set_editor_property("intensity", 8.5)
        elif isinstance(actor, unreal.ExponentialHeightFog):
            fc = actor.component
            fc.set_editor_property("fog_density", 0.0055)
            fc.set_editor_property("fog_height_falloff", 0.22)
            fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.55, 0.46, 0.34, 1.0))
            fc.set_editor_property("enable_volumetric_fog", False)

    # 3. Spawn winding ascending Western Ghats road spline anchored onto terrain (retaining skirt seats deep)
    base_z = 80.0
    road_pts = [
        (0.0, 0.0, 0.0),
        (3600.0, 120.0, 80.0),
        (7200.0, 950.0, 220.0),
        (10600.0, 2300.0, 420.0),
        (14000.0, 2600.0, 620.0),
        (17200.0, 1400.0, 820.0),
        (20600.0, -200.0, 1020.0),
        (24200.0, -1450.0, 1210.0),
        (27800.0, -1200.0, 1400.0),
        (31200.0, 350.0, 1580.0),
        (34800.0, 1900.0, 1750.0),
        (38600.0, 2200.0, 1900.0),
        (42400.0, 1050.0, 2020.0),
        (46200.0, -250.0, 2100.0),
    ]

    road_actor = eas.spawn_actor_from_class(unreal.GhatRoadActor, unreal.Vector(0.0, 0.0, base_z))
    road_actor.set_actor_label("WesternGhatsRoad")
    road_actor.set_editor_property("road_mesh", road_mesh)
    spline = road_actor.get_editor_property("road_spline")
    spline.clear_spline_points(False)
    for i, (px, py, pz) in enumerate(road_pts):
        spline.add_spline_point(unreal.Vector(px, py, pz), unreal.SplineCoordinateSpace.LOCAL, i == len(road_pts) - 1)
    road_actor.rebuild_road()

    # 4. Place scenic Chai Tapri pull-out overlooking the mid-climb bend (near index 5)
    tapri_pos = unreal.Vector(17200.0, 620.0, base_z + 780.0)
    tapri = eas.spawn_actor_from_class(unreal.StaticMeshActor, tapri_pos, unreal.Rotator(pitch=0.0, yaw=-90.0, roll=0.0))
    tapri.set_actor_label("ChaiTapri")
    tapri.static_mesh_component.set_static_mesh(tapri_mesh)
    bulb = eas.spawn_actor_from_class(unreal.PointLight, tapri_pos + unreal.Vector(0.0, 0.0, 210.0))
    bulb.set_actor_label("ChaiTapriBulb")
    bulb.light_component.set_editor_property("intensity", 24.0)
    bulb.light_component.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    bulb.light_component.set_editor_property("light_color", unreal.Color(255, 205, 120, 255))
    bulb.light_component.set_editor_property("attenuation_radius", 700.0)

    # 5. Scatter lush Western Ghats trees along both shoulders of the climb
    for idx in range(1, len(road_pts) - 1):
        px, py, pz = road_pts[idx]
        for side in (-1.0, 1.0):
            # Leave clear pull-out space right in front of the Chai Tapri
            if idx == 5 and side < 0:
                continue
            tx = px + (side * 380.0)
            ty = py + side * (780.0 + (idx % 3) * 180.0)
            tz = base_z + pz - 240.0
            tree = eas.spawn_actor_from_class(
                unreal.StaticMeshActor,
                unreal.Vector(tx, ty, tz),
                unreal.Rotator(roll=0.0, pitch=0.0, yaw=(idx * 73.0 + side * 41.0) % 360.0),
            )
            tree.set_actor_label(f"GhatTree_{idx}_{'R' if side > 0 else 'L'}")
            sc = 0.9 + ((idx * 17) % 5) * 0.14
            tree.static_mesh_component.set_static_mesh(tree_mesh)
            tree.static_mesh_component.set_world_scale3d(unreal.Vector(sc, sc, sc))
            tree.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)

    # 6. Spawn PlayerStart well above the asphalt deck (+110 cm) in the left riding lane (not on centerline)
    start = eas.spawn_actor_from_class(
        unreal.PlayerStart,
        unreal.Vector(450.0, -180.0, base_z + 110.0),
        unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0),
    )
    start.set_actor_label("GhatBikeSpawn")

    # 7. Unbound PostProcessVolume for crisp short-range contact AO without crushing valley shadows
    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0.0, 0.0, 0.0))
    ppv.set_actor_label("GhatsPostProcess")
    ppv.set_editor_property("unbound", True)
    pps = ppv.get_editor_property("settings")
    pps.set_editor_property("override_ambient_occlusion_intensity", True)
    pps.set_editor_property("ambient_occlusion_intensity", 0.58)
    pps.set_editor_property("override_ambient_occlusion_radius", True)
    pps.set_editor_property("ambient_occlusion_radius", 65.0)
    pps.set_editor_property("override_ambient_occlusion_static_fraction", True)
    pps.set_editor_property("ambient_occlusion_static_fraction", 0.0)
    pps.set_editor_property("override_ambient_occlusion_quality", True)
    pps.set_editor_property("ambient_occlusion_quality", 60.0)
    pps.set_editor_property("override_ambient_occlusion_bias", True)
    pps.set_editor_property("ambient_occlusion_bias", 2.0)
    pps.set_editor_property("override_ambient_occlusion_fade_distance", True)
    pps.set_editor_property("ambient_occlusion_fade_distance", 8000.0)
    ppv.set_editor_property("settings", pps)
    apply_color_grading(unreal, ppv, "ghats_golden_hour")

    les.save_current_level()
    # Simple road-end barrier at x=462m so riders don't drop off the cliff deck edge
    end_cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube")
    if end_cube:
        bar = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(46250.0, -250.0, base_z + 2150.0))
        bar.set_actor_label("RoadEndBarrier")
        bar.static_mesh_component.set_static_mesh(end_cube)
        bar.static_mesh_component.set_world_scale3d(unreal.Vector(0.8, 10.5, 1.3))
        bar.static_mesh_component.set_material(0, m_red)
        bar.static_mesh_component.set_collision_profile_name("BlockAll")
    les.save_current_level()
    # Apply the 2x2 km Western Ghats hills heightmap + slope-blended material + tree reseat + vegetation scatter
    from apply_ghats_landscape_ue import apply_ghats_landscape
    from scatter_ghats_foliage_ue import scatter_ghats_foliage
    apply_ghats_landscape()
    scatter_ghats_foliage()
    unreal.log("Western Ghats ready: OpenWorld (World Partition), 2x2 km hills, 14-point climb road, Chai Tapri, 23 trees + 608 scattered props.")


if __name__ == "__main__":
    setup_western_ghats()
