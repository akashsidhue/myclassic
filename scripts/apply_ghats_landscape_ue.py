"""Import T_GhatsHeightmap_2017.png into L_WesternGhats's 2x2 km World Partition Landscape & reseat trees.

Safe to rerun: reuses existing Landscape proxies, road actor, Chai Tapri, and GhatBikeSpawn without moving the road.
"""

import sys
from pathlib import Path
import unreal

PROJECT_ROOT = Path(unreal.Paths.project_dir())
SCRIPTS_DIR = str(PROJECT_ROOT / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from surface_noise_ue import ensure_surface_noise_texture, import_normal_map, import_roughness_map, make_ghat_landscape_material


def apply_ghats_landscape():
    env_tex = "/Game/Environment/Textures"
    wg_mat = "/Game/Environment/WesternGhats/Materials"

    # 1. Upgrade M_GhatGrass in place to slope-blended grass / red laterite soil / basalt rock
    noise_tex = ensure_surface_noise_texture(unreal)
    nrm_ground = unreal.EditorAssetLibrary.load_asset(f"{env_tex}/T_Nrm_Ground") or import_normal_map(unreal, "Art/env/T_Nrm_Ground.png", env_tex, "T_Nrm_Ground")
    nrm_rock = unreal.EditorAssetLibrary.load_asset(f"{env_tex}/T_Nrm_StoneWall") or import_normal_map(unreal, "Art/env/T_Nrm_StoneWall.png", env_tex, "T_Nrm_StoneWall")
    rgh_gs = unreal.EditorAssetLibrary.load_asset(f"{env_tex}/T_Rgh_GroundStone") or import_roughness_map(unreal, "Art/env/T_Rgh_GroundStone.png", env_tex, "T_Rgh_GroundStone")
    m_land = make_ghat_landscape_material(unreal, wg_mat, "M_GhatGrass", noise_tex, nrm_ground, nrm_rock, rgh_gs)
    unreal.log(f"LAND_MAT OK {m_land.get_path_name()}")

    # 2. Import exact 16-bit grayscale heightmap straight into the 2x2 km World Partition Landscape
    hm_path = PROJECT_ROOT / "Art" / "western_ghats" / "T_GhatsHeightmap_2017.png"
    assert hm_path.exists(), f"Missing {hm_path}; run scripts/generate_ghat_heightmap.py first."

    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    les.load_level("/Game/Maps/L_WesternGhats")
    world = ues.get_editor_world()

    # Load all unloaded World Partition actor descriptors (proxies + stale HLODs) so headless runs see the full map.
    wp_lib = getattr(unreal, "WorldPartitionBlueprintLibrary", None)
    if wp_lib:
        try:
            descs = wp_lib.get_actor_descs()
            guids = [d.guid for d in descs]
            if guids:
                wp_lib.load_actors(guids)
                unreal.log(f"WP_LOADED count={len(guids)}")
        except Exception as exc:
            unreal.log_warning(f"WP_LOAD_SKIP: {exc}")

    landscapes = [a for a in eas.get_all_level_actors() if isinstance(a, unreal.Landscape)]
    assert landscapes, "No main Landscape actor found in L_WesternGhats!"
    land = landscapes[0]
    ok = unreal.GhatRoadActor.import_heightmap_png16(land, str(hm_path))
    unreal.log(f"LAND_IMP ok={ok} actor={land.get_actor_label()}")
    assert ok, "GhatRoadActor.import_heightmap_png16 returned False!"

    # Ensure every proxy uses the upgraded slope-blended material
    proxies = [a for a in eas.get_all_level_actors() if isinstance(a, unreal.LandscapeProxy)]
    for proxy in proxies:
        proxy.set_editor_property("landscape_material", m_land)
    unreal.log(f"LAND_PROXIES updated={len(proxies)}")

    # 3. Reseat all 23 GhatTree_* actors onto solid terrain (trace ignores road & trees)
    road = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == "WesternGhatsRoad"), None)
    trees = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("GhatTree_")]
    ignore = [road] + trees if road else trees
    reseated = 0
    for tree in trees:
        loc = tree.get_actor_location()
        hit = unreal.SystemLibrary.line_trace_single(
            world,
            unreal.Vector(loc.x, loc.y, 35000.0),
            unreal.Vector(loc.x, loc.y, -20000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
            False,
            ignore,
            unreal.DrawDebugTrace.NONE,
            True,
        )
        if hit:
            # Seat trunk 50 cm into terrain so roots never float on steep slopes
            pos = hit.to_tuple()[4]
            tree.set_actor_location(unreal.Vector(loc.x, loc.y, pos.z - 50.0), False, False)
            reseated += 1
    unreal.log(f"LAND_TREES reseated={reseated}/{len(trees)}")

    # 4. Verify road deck clears terrain everywhere and Chai Tapri sits on solid ground
    road_check_ok = True
    if road:
        sp = road.get_editor_property("road_spline")
        for i in range(sp.get_number_of_spline_points()):
            p = sp.get_location_at_spline_point(i, unreal.SplineCoordinateSpace.WORLD)
            hit = unreal.SystemLibrary.line_trace_single(
                world, unreal.Vector(p.x, p.y, 35000.0), unreal.Vector(p.x, p.y, -20000.0),
                unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [road] + trees, unreal.DrawDebugTrace.NONE, True,
            )
            if hit:
                tz = hit.to_tuple()[4].z
                clearance = p.z - tz
                unreal.log(f"LAND_CHK pt={i} road_z={p.z:.0f} land_z={tz:.0f} clearance={clearance:.0f}cm")
                if clearance < 15.0:
                    road_check_ok = False
    tapri = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == "ChaiTapri"), None)
    if tapri:
        # Fix legacy positional Rotator(0, -90, 0) bug that pitched ChaiTapri sideways
        tapri.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=-90.0, roll=0.0), False)
        tp = tapri.get_actor_location()
        hit = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(tp.x, tp.y, 35000.0), unreal.Vector(tp.x, tp.y, -20000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [road, tapri] + trees, unreal.DrawDebugTrace.NONE, True,
        )
        if hit:
            lz = hit.to_tuple()[4].z
            tapri.set_actor_location(unreal.Vector(tp.x, tp.y, lz), False, False)
            unreal.log(f"LAND_CHK TAPRI tapri_z={lz:.0f} land_z={lz:.0f}cm (upright)")

    # Log combined Landscape Z range after import
    min_z, max_z = 1e12, -1e12
    for l in proxies:
        o, e = l.get_actor_bounds(False)
        if e.x > 0:
            min_z = min(min_z, o.z - e.z)
            max_z = max(max_z, o.z + e.z)
    unreal.log(f"LAND_BOUNDS z=[{min_z:.0f} .. {max_z:.0f}] cm")

    remove_stale_hlods(unreal, eas, world, proxies)
    ensure_tree_trunk_collisions(unreal, eas, trees)

    les.save_current_level()
    assert road_check_ok, "Terrain poked too close to the road deck!"
    unreal.log("LAND_DONE: 2x2 km Western Ghats World Partition hills applied cleanly.")


def ensure_tree_trunk_collisions(unreal, eas, trees=None):
    """Add slim hidden BlockAll trunk cylinders around near-road GhatTree_* actors (#44, no canopy box)."""
    for a in list(eas.get_all_level_actors()):
        if a and a.get_actor_label().startswith("GhatTreeTrunkCol_"):
            eas.destroy_actor(a)
    if trees is None:
        trees = [a for a in eas.get_all_level_actors() if a and a.get_actor_label().startswith("GhatTree_")]
    cyl = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cylinder")
    if not cyl:
        return 0
    count = 0
    for tree in trees:
        loc = tree.get_actor_location()
        col = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(loc.x, loc.y, loc.z + 180.0))
        col.set_actor_label(f"GhatTreeTrunkCol_{tree.get_actor_label()}")
        smc = col.static_mesh_component
        smc.set_static_mesh(cyl)
        smc.set_world_scale3d(unreal.Vector(0.55, 0.55, 3.6))
        smc.set_collision_profile_name("BlockAll")
        col.set_actor_hidden_in_game(True)
        col.set_is_temporarily_hidden_in_editor(True)
        count += 1
    unreal.log(f"TREE_TRUNK_COLS created={count}")
    return count


def remove_stale_hlods(unreal, eas, world, proxies=None):
    """Strip stale OpenWorld WorldPartitionHLOD actors that cause paper-ribbon horizon tears & yellow banner."""
    # 1. Defensively clear default_hlod_layer on WorldSettings / WorldPartition (UE 5.4 uses try/except on get/set_editor_property).
    ws = world.get_world_settings() if world else None
    if ws:
        for prop in ("default_hlod_layer", "hlod_layer"):
            try:
                ws.get_editor_property(prop)
                ws.set_editor_property(prop, None)
                unreal.log(f"HLOD_CLR world_settings.{prop}=None")
            except Exception as exc:
                unreal.log(f"HLOD_SKIP world_settings.{prop}: {exc}")
        if hasattr(ws, "get_world_partition"):
            try:
                wp = ws.get_world_partition()
                if wp:
                    wp.set_editor_property("default_hlod_layer", None)
                    unreal.log("HLOD_CLR world_partition.default_hlod_layer=None")
            except Exception as exc:
                unreal.log(f"HLOD_SKIP world_partition: {exc}")

    # 2. Clear hlod_layer on all LandscapeProxy actors so HLODs aren't flagged dirty again.
    if proxies is None:
        proxies = [a for a in eas.get_all_level_actors() if isinstance(a, unreal.LandscapeProxy)]
    for proxy in proxies:
        try:
            proxy.set_editor_property("hlod_layer", None)
        except Exception:
            pass

    # 3. Destroy all stale WorldPartitionHLOD actors (embedded pre-heightmap proxy meshes).
    removed = 0
    for actor in list(eas.get_all_level_actors()):
        cls_name = actor.get_class().get_name() if actor else ""
        if "HLOD" in cls_name or "WorldPartitionHLOD" in cls_name:
            if eas.destroy_actor(actor):
                removed += 1
    remaining = sum(1 for a in eas.get_all_level_actors() if a and "HLOD" in a.get_class().get_name())
    unreal.log(f"HLOD_REMOVED removed={removed} remaining={remaining}")
    return removed, remaining


if __name__ == "__main__":
    apply_ghats_landscape()
