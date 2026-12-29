"""Create /Game/Maps/L_CrashTest (C2): repeatable wall, kerb, ramp/ledge & obstacle crash stations.

Idempotent: rebuilds the level cleanly each run.
"""
import math
import unreal

MAP_PATH = "/Game/Maps/L_CrashTest"


def _spawn_box(eas, cube, label, loc, rot, scale, mat=None):
    actor = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc))
    actor.set_actor_label(label)
    actor.set_actor_rotation(unreal.Rotator(pitch=rot[0], yaw=rot[1], roll=rot[2]), False)
    comp = actor.static_mesh_component
    comp.set_static_mesh(cube)
    comp.set_relative_scale3d(unreal.Vector(*scale))
    comp.set_collision_profile_name("BlockAll")
    comp.set_collision_response_to_channel(unreal.CollisionChannel.ECC_VISIBILITY, unreal.CollisionResponseType.ECR_BLOCK)
    comp.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    if mat:
        comp.set_material(0, mat)
    return actor


def setup_crash_test_map():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    eal = unreal.EditorAssetLibrary

    # Idempotent: reuse existing map & clear spawned actors cleanly (NewLevel rejects existing path).
    if eal.does_asset_exist(MAP_PATH):
        les.load_level(MAP_PATH)
        for existing in list(eas.get_all_level_actors()):
            cls_name = existing.get_class().get_name()
            if cls_name not in ("WorldSettings", "DefaultPhysicsVolume", "Brush", "AbstractNavData"):
                existing.destroy_actor()
    else:
        les.new_level(MAP_PATH)

    cube = eal.load_asset("/Engine/BasicShapes/Cube.Cube")
    mat_asphalt = eal.load_asset("/Game/Environment/WesternGhats/Materials/M_Asphalt.M_Asphalt")
    mat_yellow = eal.load_asset("/Game/Environment/WesternGhats/Materials/M_CenterYellow.M_CenterYellow")
    mat_white = eal.load_asset("/Game/Environment/WesternGhats/Materials/M_WhitePaint.M_WhitePaint")
    mat_red = eal.load_asset("/Game/Environment/Materials/M_ToolRed.M_ToolRed")
    bp_bike = eal.load_asset("/Game/Bikes/classic_350/BP_Classic350.BP_Classic350")

    # Lighting + sky + neutral unbound PostProcessVolume
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 1200))
    sun.set_actor_label("CrashTestSun")
    sun.set_actor_rotation(unreal.Rotator(pitch=-38.0, yaw=-40.0, roll=0.0), False)
    sun.light_component.set_editor_property("intensity", 6.5)

    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 1500))
    sky.set_actor_label("CrashTestSky")
    sky.light_component.set_editor_property("intensity", 0.9)
    sky.light_component.set_editor_property("real_time_capture", True)
    eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)).set_actor_label("CrashTestAtmosphere")

    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    ppv.set_actor_label("CrashTestPPV")
    import os, sys
    scripts_dir = os.path.dirname(os.path.abspath(__file__))
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from color_grading_ue import apply_color_grading
    apply_color_grading(unreal, ppv, "garage_neutral")

    # Main 240 m x 90 m flat asphalt pad (top surface at Z = 0)
    _spawn_box(eas, cube, "CrashPad_Main", (8000.0, 0.0, -50.0), (0.0, 0.0, 0.0), (240.0, 90.0, 1.0), mat_asphalt)

    # Lane 0 (Y = 0): Head-on concrete wall (X = 110 m, thick 1.2 m so never tunnels at 150 km/h)
    _spawn_box(eas, cube, "Station_HeadOnWall", (11000.0, 0.0, 150.0), (0.0, 0.0, 0.0), (1.2, 16.0, 3.0), mat_white)
    # 10 m, 25 m, 50 m, 100 m run-up strips
    for d_m in (10, 25, 50, 100):
        _spawn_box(eas, cube, f"Mark_{d_m}m", (d_m * 100.0, 0.0, 0.5), (0.0, 0.0, 0.0), (0.3, 12.0, 0.01), mat_yellow)

    # Lane 1 (Y = -16 m): Angled walls (30 deg & 45 deg) for glancing deflection tests (C5)
    _spawn_box(eas, cube, "Station_Wall_30deg", (7500.0, -1600.0, 150.0), (0.0, 30.0, 0.0), (1.2, 18.0, 3.0), mat_red)
    _spawn_box(eas, cube, "Station_Wall_45deg", (12500.0, -1600.0, 150.0), (0.0, 45.0, 0.0), (1.2, 18.0, 3.0), mat_yellow)

    # Lane 2 (Y = +16 m): Low kerb series (12 cm & 24 cm) for bump/wobble tests (C3/C4/C23)
    _spawn_box(eas, cube, "Station_Kerb_12cm", (4500.0, 1600.0, 6.0), (0.0, 0.0, 0.0), (2.2, 10.0, 0.12), mat_yellow)
    _spawn_box(eas, cube, "Station_Kerb_24cm", (8500.0, 1600.0, 12.0), (0.0, 0.0, 0.0), (2.2, 10.0, 0.24), mat_red)

    # Lane 3 (Y = +30 m): Launch ramp + elevated deck + sharp ledge drop (C22)
    _spawn_box(eas, cube, "Station_Ramp_Up", (5200.0, 3000.0, 65.0), (12.0, 0.0, 0.0), (12.0, 6.0, 0.4), mat_white)
    _spawn_box(eas, cube, "Station_Ledge_Deck", (6800.0, 3000.0, 190.0), (0.0, 0.0, 0.0), (18.0, 6.0, 0.4), mat_yellow)

    # Lane 4 (Y = -30 m): Pillar obstacle slalom (1.0 m thick) for repeated 150 km/h hits (C1)
    for idx, px in enumerate((5000.0, 7200.0, 9400.0, 11600.0)):
        py = -3000.0 + (220.0 if idx % 2 == 0 else -220.0)
        _spawn_box(eas, cube, f"Station_Pillar_{idx}", (px, py, 200.0), (0.0, 0.0, 0.0), (1.0, 1.0, 4.0), mat_red)

    # PlayerStart cleanly above deck (+110 cm) facing +X down Lane 0
    ps = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0.0, 0.0, 110.0))
    ps.set_actor_label("CrashTestSpawn")
    ps.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False)

    # Set WorldSettings game mode override to MyClassic game mode if available (uses same BP_Classic350)
    gm_cls = eal.load_blueprint_class("/Game/Core/GM_MyClassic.GM_MyClassic")
    if gm_cls:
        ws = unreal.EditorLevelLibrary.get_editor_world().get_world_settings()
        ws.set_editor_property("default_game_mode", gm_cls)

    # Guard: never overwrite L_Garage or L_WesternGhats if new_level/load_level fails!
    cur_world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if cur_world.get_name() != "L_CrashTest":
        raise RuntimeError(f"Refusing to save crash test actors into wrong level: {cur_world.get_name()}")
    les.save_current_level()
    unreal.log(f"L_CrashTest built and saved at {MAP_PATH} (bp_bike={'ok' if bp_bike else 'missing'})")


if __name__ == "__main__":
    try:
        setup_crash_test_map()
    finally:
        unreal.SystemLibrary.quit_editor()
