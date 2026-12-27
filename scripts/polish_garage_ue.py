"""Phase 1 garage polish: fix seat/tank sockets, import thump WAV + Poly Haven HDRI, concrete floor & horizon fog."""

from pathlib import Path


def _import_simple(unreal, file_path: Path, dest_pkg: str, dest_name: str):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(file_path))
    task.set_editor_property("destination_path", dest_pkg)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    return unreal.EditorAssetLibrary.load_asset(f"{dest_pkg}/{dest_name}")


def _make_concrete_material(unreal, pkg: str, name: str):
    full = f"{pkg}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        unreal.EditorAssetLibrary.delete_asset(full)

    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, pkg, unreal.Material, unreal.MaterialFactoryNew()
    )
    mel = unreal.MaterialEditingLibrary

    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -100)
    col.set_editor_property("constant", unreal.LinearColor(0.030, 0.032, 0.036, 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 50)
    met.set_editor_property("r", 0.02)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    rgh = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 150)
    rgh.set_editor_property("r", 0.58)
    mel.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def polish_garage() -> None:
    import unreal

    root = Path(unreal.Paths.project_dir())

    # 1. Nudge seat & tank sockets flush onto SM_Classic350_Base frame
    base_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Bikes/classic_350/Meshes/SM_Classic350_Base")
    for sname, loc in [("socket_seat", (-26.0, 0.0, 73.0)), ("socket_tank", (22.0, 0.0, 86.0))]:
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

    # 3. Import Poly Haven CC0 workshop HDRI + smooth dark concrete material
    hdri_pkg = "/Game/Environment/HDRI"
    mat_pkg = "/Game/Environment/Materials"
    unreal.EditorAssetLibrary.make_directory(hdri_pkg)
    unreal.EditorAssetLibrary.make_directory(mat_pkg)
    hdri = _import_simple(unreal, root / "Art" / "env" / "garage_1k.hdr", hdri_pkg, "T_Garage_HDRI")
    concrete = _make_concrete_material(unreal, mat_pkg, "M_GarageConcrete")

    # 4. Polish L_Garage lighting, sky reflections, concrete floor, and horizon fog
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/L_Garage")
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    has_fog = False
    has_rim = False
    for actor in eas.get_all_level_actors():
        label = actor.get_actor_label()
        if label == "GarageFloor" and isinstance(actor, unreal.StaticMeshActor):
            actor.static_mesh_component.set_material(0, concrete)
        elif isinstance(actor, unreal.SkyLight) and hdri:
            slc = actor.light_component
            slc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
            slc.set_editor_property("cubemap", hdri)
            slc.set_editor_property("real_time_capture", False)
            slc.set_editor_property("intensity", 1.8)
            slc.recapture_sky()
        elif isinstance(actor, unreal.ExponentialHeightFog):
            has_fog = True
        elif label == "BikeSpawn":
            actor.set_actor_location(unreal.Vector(0.0, 0.0, 8.0), False, False)
        elif label == "WarmRimLight":
            has_rim = True
            actor.light_component.set_editor_property("intensity", 14.0)

    if not has_fog:
        fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0.0, 0.0, 0.0))
        fog.set_actor_label("HorizonFog")
        fog_comp = fog.component
        fog_comp.set_editor_property("fog_density", 0.015)
        fog_comp.set_editor_property("fog_height_falloff", 0.25)

    if not has_rim:
        rim = eas.spawn_actor_from_class(unreal.PointLight, unreal.Vector(-210.0, -170.0, 145.0))
        rim.set_actor_label("WarmRimLight")
        lc = rim.light_component
        lc.set_editor_property("intensity", 14.0)
        lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
        lc.set_editor_property("light_color", unreal.Color(255, 205, 145, 255))
        lc.set_editor_property("attenuation_radius", 650.0)

    les.save_current_level()
    unreal.log("Garage polish complete: sockets nudged, thump audio wired, HDRI + concrete floor + fog ready.")


if __name__ == "__main__":
    polish_garage()
