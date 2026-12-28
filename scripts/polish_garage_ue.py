"""Phase 1 polish: world-space concrete & wall noise, open-front workshop studio, HDRI, fog, and thump audio."""

import sys
from pathlib import Path

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
from surface_noise_ue import ensure_surface_noise_texture, import_normal_map, import_roughness_map, make_world_noise_material
from color_grading_ue import apply_color_grading


def _import_simple(unreal, file_path: Path, dest_pkg: str, dest_name: str, is_fbx: bool = False):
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


def _make_mat(unreal, pkg: str, name: str, rgb, metallic: float, roughness: float, emissive=0.0):
    full = f"{pkg}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        unreal.EditorAssetLibrary.delete_asset(full)

    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, pkg, unreal.Material, unreal.MaterialFactoryNew()
    )
    mel = unreal.MaterialEditingLibrary

    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -100)
    col.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 50)
    met.set_editor_property("r", float(metallic))
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    rgh = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 150)
    rgh.set_editor_property("r", float(roughness))
    mel.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if emissive > 0.0:
        em = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, 260)
        em.set_editor_property("constant", unreal.LinearColor(rgb[0] * emissive, rgb[1] * emissive, rgb[2] * emissive, 1.0))
        mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def polish_garage() -> None:
    import unreal

    root = Path(unreal.Paths.project_dir())

    # 1. Keep seat & tank sockets flush onto SM_Classic350_Base frame (synced with import_classic350_meshes_ue.py)
    base_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Bikes/classic_350/Meshes/SM_Classic350_Base")
    for sname, loc in [
        ("socket_exhaust", (-18.0, 21.0, 24.0)),
        ("socket_seat", (-28.0, 0.0, 72.0)),
        ("socket_tank", (16.0, 0.0, 84.0)),
        ("socket_handlebar", (28.0, 0.0, 99.0)),
        ("socket_mirrors", (29.0, 0.0, 106.0)),
        ("socket_headlamp", (50.0, 0.0, 93.0)),
        ("socket_front_wheel", (69.5, 0.0, 34.0)),
        ("socket_rear_wheel", (-69.5, 0.0, 33.0)),
    ]:
        sock = base_mesh.find_socket(sname)
        if sock:
            sock.set_editor_property("relative_location", unreal.Vector(*loc))
    unreal.EditorAssetLibrary.save_loaded_asset(base_mesh)

    # 2. Import looping Classic 350 idle thump WAV and wire to BP_Classic350
    audio_pkg = "/Game/Bikes/classic_350/Audio"
    unreal.EditorAssetLibrary.make_directory(audio_pkg)
    thump = _import_simple(unreal, root / "Art" / "classic_350" / "SFX_Classic350_Idle.wav", audio_pkg, "SFX_Classic350_Idle")
    if thump:
        thump.set_editor_property("looping", True)
        unreal.EditorAssetLibrary.save_loaded_asset(thump)

    bp = unreal.EditorAssetLibrary.load_asset("/Game/Bikes/classic_350/BP_Classic350")
    cdo = unreal.get_default_object(bp.generated_class())
    cdo.set_editor_property("default_exhaust_sound", thump)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)

    # 3. Import Poly Haven CC0 workshop HDRI + studio backdrop + concrete material
    hdri_pkg = "/Game/Environment/HDRI"
    mat_pkg = "/Game/Environment/Materials"
    env_mesh_pkg = "/Game/Environment/Meshes"
    for p in (hdri_pkg, mat_pkg, env_mesh_pkg):
        unreal.EditorAssetLibrary.make_directory(p)

    hdri = _import_simple(unreal, root / "Art" / "env" / "garage_1k.hdr", hdri_pkg, "T_Garage_HDRI")
    noise_tex = ensure_surface_noise_texture(unreal)
    nrm_pkg = "/Game/Environment/Textures"
    nrm_concrete = import_normal_map(unreal, "Art/env/T_Nrm_Concrete.png", nrm_pkg, "T_Nrm_Concrete")
    rgh_concrete = import_roughness_map(unreal, "Art/env/T_Rgh_Concrete.png", nrm_pkg, "T_Rgh_Concrete")
    # World-space dual-scale concrete floor with DirectX normal + TC_MASKS roughness (0.58-0.68)
    concrete = make_world_noise_material(
        unreal, mat_pkg, "M_GarageConcrete", noise_tex,
        base_rgb=(0.042, 0.044, 0.048), metallic=0.02, roughness=0.64,
        macro_scale_cm=900.0, fine_scale_cm=140.0,
        color_var=0.26, roughness_var=0.16, normal_strength=0.60,
        normal_tex=nrm_concrete, normal_tile_cm=160.0,
        roughness_tex=rgh_concrete, roughness_min=0.58, roughness_max=0.68, roughness_tile_cm=160.0,
    )

    if unreal.EditorAssetLibrary.does_asset_exist(f"{env_mesh_pkg}/SM_GarageStudio"):
        unreal.EditorAssetLibrary.delete_asset(f"{env_mesh_pkg}/SM_GarageStudio")
    studio_mesh = _import_simple(unreal, root / "Art" / "classic_350" / "SM_GarageStudio.fbx", env_mesh_pkg, "SM_GarageStudio", is_fbx=True)
    if studio_mesh:
        studio_mats = {
            "Mat_Wall": make_world_noise_material(
                unreal, mat_pkg, "M_StudioWall", noise_tex,
                base_rgb=(0.14, 0.145, 0.155), metallic=0.02, roughness=0.86,
                macro_scale_cm=650.0, fine_scale_cm=150.0,
                color_var=0.24, roughness_var=0.12, normal_strength=0.0, vertical_walls=True,
            ),
            "Mat_Steel": _make_mat(unreal, mat_pkg, "M_StudioSteel", (0.045, 0.048, 0.056), 0.72, 0.42),
            "Mat_Wood": _make_mat(unreal, mat_pkg, "M_StudioWood", (0.28, 0.16, 0.08), 0.0, 0.76),
            "Mat_ToolRed": _make_mat(unreal, mat_pkg, "M_ToolRed", (0.58, 0.07, 0.06), 0.25, 0.34),
            "Mat_ShopLamp": _make_mat(unreal, mat_pkg, "M_ShopLamp", (1.0, 0.94, 0.82), 0.0, 0.15, emissive=6.0),
            "Mat_Tire": unreal.EditorAssetLibrary.load_asset("/Game/Bikes/classic_350/Materials/M_Tire"),
        }
        for idx, sm in enumerate(studio_mesh.get_editor_property("static_materials")):
            sname = str(sm.get_editor_property("material_slot_name"))
            if studio_mats.get(sname):
                studio_mesh.set_material(idx, studio_mats[sname])
        unreal.EditorAssetLibrary.save_loaded_asset(studio_mesh)

    # 4. Polish L_Garage lighting, sky reflections, textured concrete floor, studio backdrop, and fog
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/L_Garage")
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    has_fog = has_rim = has_studio = has_overhead = has_ppv = False
    for actor in eas.get_all_level_actors():
        label = actor.get_actor_label()
        if label == "GarageFloor" and isinstance(actor, unreal.StaticMeshActor):
            actor.static_mesh_component.set_material(0, concrete)
        elif label == "BikeSpawn":
            actor.set_actor_location(unreal.Vector(0.0, 0.0, 8.0), False, False)
        elif label == "GarageStudio":
            has_studio = True
            if studio_mesh:
                actor.static_mesh_component.set_static_mesh(studio_mesh)
        elif label == "OverheadShopLight":
            has_overhead = True
        elif isinstance(actor, unreal.PostProcessVolume) and label == "GaragePostProcess":
            has_ppv = True
            ppv = actor
        elif isinstance(actor, unreal.SkyLight) and hdri:
            slc = actor.light_component
            slc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
            slc.set_editor_property("cubemap", hdri)
            slc.set_editor_property("real_time_capture", False)
            slc.set_editor_property("intensity", 1.8)
            slc.recapture_sky()
        elif isinstance(actor, unreal.ExponentialHeightFog):
            has_fog = True
        elif label == "WarmRimLight":
            has_rim = True
            actor.light_component.set_editor_property("intensity", 14.0)

    if not has_ppv:
        ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0.0, 0.0, 0.0))
        ppv.set_actor_label("GaragePostProcess")
    ppv.set_editor_property("unbound", True)
    pps = ppv.get_editor_property("settings")
    pps.set_editor_property("override_ambient_occlusion_intensity", True)
    pps.set_editor_property("ambient_occlusion_intensity", 0.68)
    pps.set_editor_property("override_ambient_occlusion_radius", True)
    pps.set_editor_property("ambient_occlusion_radius", 45.0)
    pps.set_editor_property("override_ambient_occlusion_static_fraction", True)
    pps.set_editor_property("ambient_occlusion_static_fraction", 0.0)
    pps.set_editor_property("override_ambient_occlusion_quality", True)
    pps.set_editor_property("ambient_occlusion_quality", 70.0)
    pps.set_editor_property("override_ambient_occlusion_bias", True)
    pps.set_editor_property("ambient_occlusion_bias", 1.5)
    pps.set_editor_property("override_ambient_occlusion_fade_distance", True)
    pps.set_editor_property("ambient_occlusion_fade_distance", 2500.0)
    ppv.set_editor_property("settings", pps)
    apply_color_grading(unreal, ppv, "garage_neutral")

    if not has_fog:
        fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0.0, 0.0, 0.0))
        fog.set_actor_label("HorizonFog")
        fog.component.set_editor_property("fog_density", 0.012)
        fog.component.set_editor_property("fog_height_falloff", 0.25)

    if not has_rim:
        rim = eas.spawn_actor_from_class(unreal.PointLight, unreal.Vector(-210.0, -170.0, 145.0))
        rim.set_actor_label("WarmRimLight")
        lc = rim.light_component
        lc.set_editor_property("intensity", 14.0)
        lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
        lc.set_editor_property("light_color", unreal.Color(255, 205, 145, 255))
        lc.set_editor_property("attenuation_radius", 650.0)

    if not has_overhead:
        oh = eas.spawn_actor_from_class(unreal.PointLight, unreal.Vector(20.0, 40.0, 320.0))
        oh.set_actor_label("OverheadShopLight")
        lc = oh.light_component
        lc.set_editor_property("intensity", 28.0)
        lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
        lc.set_editor_property("light_color", unreal.Color(255, 240, 215, 255))
        lc.set_editor_property("attenuation_radius", 900.0)

    if not has_studio and studio_mesh:
        st = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0.0, 0.0, 0.0))
        st.set_actor_label("GarageStudio")
        st.static_mesh_component.set_static_mesh(studio_mesh)
        st.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)

    les.save_current_level()
    unreal.log("Garage polish complete: workshop studio, textured concrete, upgraded bike details, thump audio.")


if __name__ == "__main__":
    polish_garage()
