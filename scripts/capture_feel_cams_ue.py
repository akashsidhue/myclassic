"""G1 fixed repeatable test cameras for L_Garage, L_WesternGhats, and L_CrashTest.

Uses Slate post-tick warm-up frames so Lumen, Landscape proxies, and SM6 shaders settle
before capturing PNGs via SceneCapture2D. Spawns a transient BP_Classic350 in L_Garage
(never saved) so G3 (Stealth Black) and G4 (material contrast) are inspected clearly.
"""
import os
import unreal

OUT_DIR = r"C:\Users\supar\.gemini\antigravity\brain\4ece200c-ba2b-463f-9fd7-118bff887106"

# Single source of truth for reproducible visual verification cameras (G1).
JOBS = [
    ("/Game/Maps/L_Garage", True, [
        ("g1_garage_hero", (215.0, -230.0, 130.0), (-12.0, 132.0, 0.0), 50.0),
        ("g1_garage_stealth_cu", (105.0, -135.0, 108.0), (-10.0, 126.0, 0.0), 42.0),
    ]),
    ("/Game/Maps/L_WesternGhats", True, [
        ("g1_ghats_chase", (-360.0, -15.0, 195.0), (-10.0, 2.0, 0.0), 75.0),
        ("g1_ghats_low_sun", (150.0, -260.0, 130.0), (-6.0, 58.0, 0.0), 65.0),
    ]),
    ("/Game/Maps/L_CrashTest", False, [
        ("g1_crashtest_overview", (-900.0, -2400.0, 1100.0), (-22.0, 22.0, 0.0), 72.0),
    ]),
]

_state = {"job": 0, "phase": "load", "wait": 0, "cap": None, "rt": None, "bike": None, "handle": None}


def _finish():
    if _state["handle"] is not None:
        unreal.unregister_slate_post_tick_callback(_state["handle"])
        _state["handle"] = None
    unreal.SystemLibrary.quit_editor()


def _tick(_dt):
    if _state["job"] >= len(JOBS):
        _finish()
        return

    map_path, spawn_bike, cams = JOBS[_state["job"]]
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    if _state["phase"] == "load":
        les.load_level(map_path)
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        try:
            descs = unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
            if descs:
                unreal.WorldPartitionBlueprintLibrary.load_actors([d.guid for d in descs])
        except Exception:
            pass
        _state["bike"] = None
        if spawn_bike:
            bp_cls = unreal.EditorAssetLibrary.load_blueprint_class("/Game/Bikes/classic_350/BP_Classic350.BP_Classic350")
            if bp_cls:
                # L_Garage floor mat top is at Z=1 cm; L_WesternGhats PlayerStart sits 110 cm above deck.
                if "Garage" in map_path:
                    loc = unreal.Vector(0.0, 0.0, 1.5)
                else:
                    loc = unreal.Vector(1000.0, 0.0, 15.0)
                    for a in eas.get_all_level_actors():
                        if isinstance(a, unreal.PlayerStart):
                            p = a.get_actor_location()
                            loc = unreal.Vector(p.x, p.y, p.z - 108.0)
                            break
                _state["bike"] = eas.spawn_actor_from_class(bp_cls, loc)
        rt = unreal.RenderingLibrary.create_render_target2d(
            world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB
        )
        cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 200))
        cc = cap.capture_component2d
        cc.set_editor_property("texture_target", rt)
        cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        cc.set_editor_property("capture_every_frame", True)
        cc.set_editor_property("capture_on_movement", True)
        _state["rt"] = rt
        _state["cap"] = cap
        _state["wait"] = 35  # Allow Lumen, Landscape proxies & SM6 shaders to compile & settle
        _state["phase"] = "warmup"
        return

    if _state["phase"] == "warmup":
        _state["wait"] -= 1
        if _state["wait"] <= 0:
            _state["cam_idx"] = 0
            _state["phase"] = "capture"
        return

    if _state["phase"] == "capture":
        cap = _state["cap"]
        cc = cap.capture_component2d
        rt = _state["rt"]
        name, loc, rot, fov = cams[_state["cam_idx"]]
        if _state["wait"] == 0:
            cap.set_actor_location(unreal.Vector(*loc), False, False)
            cap.set_actor_rotation(unreal.Rotator(pitch=rot[0], yaw=rot[1], roll=rot[2]), False)
            cc.set_editor_property("fov_angle", fov)
            _state["wait"] = 6
            return
        _state["wait"] -= 1
        if _state["wait"] > 0:
            return
        cc.capture_scene()
        unreal.RenderingLibrary.export_render_target(world, rt, OUT_DIR, f"{name}.png")
        unreal.log(f"G1 captured {os.path.join(OUT_DIR, name + '.png')}")
        _state["cam_idx"] += 1
        if _state["cam_idx"] >= len(cams):
            if _state["cap"]:
                _state["cap"].destroy_actor()
            if _state["bike"]:
                _state["bike"].destroy_actor()
            _state["job"] += 1
            _state["phase"] = "load"


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    _state["handle"] = unreal.register_slate_post_tick_callback(_tick)


if __name__ == "__main__":
    main()
