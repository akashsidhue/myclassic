"""Create BP_Classic350, GM_MyClassic, and starter L_Garage map inside UE 5.4."""


def _get_or_create_blueprint(unreal, package_path: str, asset_name: str, parent_class):
    full_path = f"{package_path}/{asset_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        return unreal.EditorAssetLibrary.load_asset(full_path)

    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", parent_class)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        asset_name, package_path, unreal.Blueprint, factory
    )


def setup_garage() -> None:
    import unreal

    spec_path = "/Game/Bikes/classic_350/DA_classic_350"
    spec = unreal.EditorAssetLibrary.load_asset(spec_path)
    if not spec:
        raise RuntimeError(f"Missing {spec_path}; run scripts/import_catalog_ue.py first.")

    unreal.EditorAssetLibrary.make_directory("/Game/Core")
    unreal.EditorAssetLibrary.make_directory("/Game/Maps")

    # 1. BP_Classic350 (ABikePawn subclass wired to DA_classic_350; keeps real mesh if imported)
    bike_bp = _get_or_create_blueprint(unreal, "/Game/Bikes/classic_350", "BP_Classic350", unreal.BikePawn)
    bike_cdo = unreal.get_default_object(bike_bp.generated_class())
    bike_cdo.set_editor_property("initial_bike_spec", spec)
    base_mesh_asset = unreal.EditorAssetLibrary.load_asset("/Game/Bikes/classic_350/Meshes/SM_Classic350_Base")
    if base_mesh_asset:
        bike_cdo.set_editor_property("ground_clearance_cm", 0.0)
        bike_cdo.get_editor_property("base_bike_mesh").set_static_mesh(base_mesh_asset)
    else:
        bike_cdo.set_editor_property("ground_clearance_cm", 50.0)  # BasicShapes/Cube is 100cm tall centered at 0
        cube_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube")
        if cube_mesh:
            bike_cdo.get_editor_property("base_bike_mesh").set_static_mesh(cube_mesh)
    unreal.BlueprintEditorLibrary.compile_blueprint(bike_bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bike_bp)

    # 2. GM_MyClassic (GameModeBase wired to BP_Classic350 + AGarageHUD)
    gm_bp = _get_or_create_blueprint(unreal, "/Game/Core", "GM_MyClassic", unreal.GameModeBase)
    gm_cdo = unreal.get_default_object(gm_bp.generated_class())
    gm_cdo.set_editor_property("default_pawn_class", bike_bp.generated_class())
    gm_cdo.set_editor_property("hud_class", unreal.GarageHUD)
    unreal.BlueprintEditorLibrary.compile_blueprint(gm_bp)
    unreal.EditorAssetLibrary.save_loaded_asset(gm_bp)

    # 3. Starter playable map L_Garage (200m x 200m pad for Garage orbit + test-ride braking)
    map_path = "/Game/Maps/L_Garage"
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if unreal.EditorAssetLibrary.does_asset_exist(map_path):
        les.load_level(map_path)
    else:
        les.new_level(map_path)
        eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

        floor = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0.0, 0.0, 0.0))
        floor.set_actor_label("GarageFloor")
        plane_mesh = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane")
        floor_comp = floor.static_mesh_component
        floor_comp.set_static_mesh(plane_mesh)
        floor_comp.set_world_scale3d(unreal.Vector(200.0, 200.0, 1.0))

        sun = eas.spawn_actor_from_class(
            unreal.DirectionalLight,
            unreal.Vector(0.0, 0.0, 500.0),
            unreal.Rotator(roll=0.0, pitch=-35.0, yaw=-40.0),
        )
        sun.set_actor_label("Sun")

        eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0.0, 0.0, 0.0))
        sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0.0, 0.0, 300.0))
        sky.light_component.set_editor_property("real_time_capture", True)

        start = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0.0, 0.0, 60.0))
        start.set_actor_label("BikeSpawn")

    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    world.get_world_settings().set_editor_property("default_game_mode", gm_bp.generated_class())
    les.save_current_level()

    unreal.log("Setup complete: BP_Classic350, GM_MyClassic, and /Game/Maps/L_Garage ready.")


if __name__ == "__main__":
    setup_garage()
