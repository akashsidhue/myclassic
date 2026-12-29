---
name: myclassic-checks
description: >-
  Regression checklist of real bugs fixed in the myclassic UE 5.4 open-source
  project. Read before editing C++, UE Python scripts, materials, FBX exports,
  or maps, and add a new entry whenever a bug is fixed.
---

# myclassic — Fixed Bug & Regression Checklist

Every real bug we hit in `myclassic` becomes a permanent check here (and, where possible, an automated assertion in `tests/validate_catalog.py`).

## Mandatory Checks Before Editing / Committing

1. **Blender → UE5 FBX scale (`D-020`)**
   - Always export with `apply_unit_scale=False, apply_scale_options="FBX_SCALE_NONE"` in Blender.
   - Always assert imported bounding-box length inside UE Python (`SM_Classic350_Base`: `180..250 cm`; `SM_GhatRoadSeg`: `800..1200 cm`).
2. **UE 5.4 MSVC compiler pin (`D-018`)**
   - Keep `<CompilerVersion>14.38.33130</CompilerVersion>` in `%APPDATA%\Unreal Engine\UnrealBuildTool\BuildConfiguration.xml` (do not hack engine headers for MSVC `14.44`).
3. **`Config/DefaultEngine.ini` hygiene**
   - Keep `r.GenerateMeshDistanceFields=True` (required for software Lumen without warnings).
   - Keep `r.Streaming.LimitPoolSizeToVRAM=1` (protects 8 GB RTX 4060 Laptop VRAM).
   - Keep `AndroidFileServer` disabled in `MyClassic.uproject` so UE Editor stops injecting an Android `SecurityToken`.
4. **Never mutate a `TMap` while iterating it (`5335ba7`)**
   - `ABikePawn::BeginPlay()` crashed with a **51.14 GiB virtual-memory infinite loop** iterating `GI->SavedPartIds` while `EquipPart()`/`RemovePart()` called `SavedPartIds.Add(...)`.
   - Always snapshot (`const TMap<...> SavedCopy = GI->SavedPartIds;`) **before** calling `ApplyBikeSpec()` or iterating.
5. **SpringArm self-collapse & floor clipping (`02df461`, `b6fb7a2`)**
   - Keep `SpringArm->bDoCollisionTest = false` (marked `shortcut:` until self-ignore walls exist), clamp `ViewPitchMin=-65 / ViewPitchMax=2`, and run the ground-trace in `bGarageMode` too so the bike never floats above sloped or flat ground.
6. **Spline road materials, collision & spawn height (`L_WesternGhats`)**
   - **Every** material applied to a `USplineMeshComponent` must set `used_with_spline_meshes = True` (`bUsedWithSplineMeshes`) or UE5 drops it to the default material with a log warning.
   - Dynamic `USplineMeshComponent`s created via `NewObject` must call `SetCollisionProfileName(TEXT("BlockAll"))`, `SetCollisionResponseToChannel(ECC_Visibility, ECR_Block)`, `SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics)`, and `UpdateMesh()`.
   - `AGhatRoadActor::BeginPlay()` must rebuild segments if `RoadSegments` is empty after World Partition load.
   - `PlayerStart` (`GhatBikeSpawn`) must spawn cleanly **above** the road deck (`+110 cm` minimum, never inside the bike mesh height) so `SpawnActor` cannot shove the pawn underneath the road.
   - Seat trees & road skirts cleanly into terrain (`base_z` low, retaining-wall skirt extending below road deck) so nothing floats.
7. **World Partition commits**
   - Always stage `Content/__ExternalActors__/` and `Content/__ExternalObjects__/` together with World Partition `.umap` files (e.g., `L_WesternGhats.umap`).
8. **Log inspection after headless UE scripts**
   - UE `UnrealEditor-Cmd.exe` can exit `0` even when Python raises or saves fail. Always inspect the **newest** `Saved/Logs/MyClassic*.log` for `Traceback`, `Error:`, `Error moving file`, and `missing bUsedWithSplineMeshes=True`.
9. **Unreal Editor lock check**
   - Close Unreal Editor before running `Build.bat` (Live Coding blocks linking) or headless scripts that overwrite `.uasset`/`.umap` files.
10. **Repo scanner exclusions**
    - Always skip `.git`, `__pycache__`, `Saved`, `Intermediate`, `Binaries`, `DerivedDataCache` in scripts walking the repo.
11. **Audio changes**
    - Never push aggressive `tanh`/high-harmonic overdrive onto laptop/JBL speakers without testing on real speakers; prefer real CC0 recorded exhaust `.wav` clips.
12. **Git remotes**
    - Never push `myclassic` to a profile README repo (`<user>/<user>`); confirm the dedicated `myclassic` repo URL first.
13. **2-wheel simulator physics invariants (`BikePawn.cpp`)**
    - Use SI units (`m`, `m/s`, `kg`, `N`) internally inside `Tick()`, converting to UE `cm` only on actor transforms.
    - Keep `Dt` clamped (`<= 0.05s`) so hitches never explode suspension, RPM, or lowside timers.
    - Keep `check_bike_sim_physics()` green in `tests/validate_catalog.py` whenever changing gear ratios, torque curve, aero drag, or grip-circle thresholds.
14. **Keep `SOCKETS_CM` synced across scripts**
    - Whenever updating socket locations on `SM_Classic350_Base`, update both `scripts/import_classic350_meshes_ue.py` and `scripts/polish_garage_ue.py` so re-running polish never reverts sockets.
15. **Third-party model imports**
    - Reject smartphone photogrammetry scans for modular vehicles (fused shell breaks part swapping, muddy rims/exhaust, baked shadows). Only use clean hard-surface artist/CAD meshes with separate parts and a verified license.
    - When importing any glTF mesh in Blender, call `bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")` before joining/reading vertices (glTF exporters often wrap meshes in a `-90°` X parent empty).
    - Keep unverified third-party models strictly gitignored (`Art/classic_350/source/`, `Content/Bikes/classic_350/ScannedLocal/`) and **never** commit a `BP_Classic350.uasset` pointing to gitignored local assets.
16. **Procedural bike geometry verification (`generate_classic350_fbx.py`)**
    - Pass explicit `cx`/`cz` centers into `add_disc_ring()` (or offset geometry at creation) so sprockets/rotors never spawn at `(0, y, 0)` under the engine.
    - Keep `smooth=False` strictly on flat rings (`add_disc_ring()`) — never on curved tubes/fenders — so sprockets/rotors stay razor-flat while fenders remain silky smooth.
    - Always check front close-up, rear 3/4, and left-profile renders after edits to verify handlebar risers, switch-cube mirror bosses, headlamp bezel/reflector depth, and smooth fender normals before importing into UE5.
17. **UE5 `MaterialExpressionComponentMask` & SM6 shader compile check**
    - Always set all four flags (`r`, `g`, `b`, `a`) explicitly on `MaterialExpressionComponentMask` in UE Python (UE5 defaults leave `R`/`G` enabled, turning single-channel masks into multi-channel vectors that fail SM6 compilation inside `AppendVector`).
    - When editing materials via Python, always grep the newest `Saved/Logs/MyClassic*.log` for `Failed to compile Material` after an offscreen render pass (headless `-nullrhi` rebuilds do not catch SM6 shader errors).
18. **World Partition Landscape heightmap & `Rotator` kwargs (`L_WesternGhats`)**
    - Always pass keyword arguments to `unreal.Rotator(pitch=..., yaw=..., roll=...)` in Python — positional args are `(roll, pitch, yaw)` and previously tipped `ChaiTapri` sideways.
    - When generating heightmaps around a curved road, drive broad mountain/valley slopes from a smooth monotonic centerline `Y(x)/Z(x)` (not hard nearest-segment `argmin`), using polyline distance only inside the tight road corridor to avoid sharp Voronoi ridge seams.
    - Keep `Foliage`/`ImageWrapper` strictly inside `if (Target.bBuildEditor)` in `MyClassic.Build.cs` (`Landscape` stays in `PublicDependencyModuleNames` for runtime `LandscapeProxy.h` surface checks & packaged builds, `D-051`) and use `Info->GetLandscapeExtent(...)` inside `FHeightmapAccessor<false>`.
19. **Procedural mesh winding, spline spacing & triplanar pin safety (`D-041`)**
    - Always call `bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])` in Blender procedural helpers (`add_tube`, `add_fender`, tank/seat caps, pre-solidify shells) so no tube/cylinder exports inside-out.
    - Resample `USplineMeshComponent` spans to match the segment mesh's native length (`~10 m` for `SM_GhatRoadSeg`) and subdivide lengthwise along X so curves stay smooth and parapets/dashes never stretch `3–4×`.
    - Never rely on `MaterialExpressionIf` pin names in UE Python for triplanar world-space blending — use `Clamp` + `LinearInterpolate` instead, and verify zero `Failed to compile Material` errors in DX12.
20. **World Partition loading, stale HLODs & runtime material sync (`D-044`)**
    - Always call `WorldPartitionBlueprintLibrary.load_actors([d.guid for d in get_actor_descs()])` after `load_level()` in headless scripts before landscape imports, tree reseats, or scatter line traces (otherwise `GetLandscapeExtent` fails or traces hit zero proxies).
    - Keep `AGhatRoadActor::SetWetness()` dry roughness endpoints synced with `M_Asphalt` (`0.82f / 0.96f`), since `BeginPlay()` calls `SetWetness(0.0f)` and silently overwrites material defaults.
    - Verify `hlod_descs=0` in `L_WesternGhats` after map rebuilds (`OpenWorld` template clones carry 64 stale `WorldPartitionHLOD` external actor files that cause horizon tears and dev banners).
    - Keep rider meshes closed manifold (`cap=True`, `open_edges=0`) and derive tank badges/pads from the exact shared `tank_surface_y(x_local, z_local)` function used by `add_sculpted_tank()`.
21. **Seat piping & bolt-on contact clearance (`#24`)**
    - Compute seat piping coordinates from the exact saddle ellipse (`hy * sy`, `0.5*(top+bot) + hz * cz`) plus outward normal offset (`~0.0014 m`), never a fixed `top - const` Z drop (which buries piping along the contour).
    - Verify bash plate / accessory brackets touch the frame cradle/tubes (`min_dist_to_base_mm <= 2.5`) after any socket or geometry change.
22. **Surface grip in monsoon rain (`#57`)**
    - Every drivable surface (`Asphalt`, `Gravel`, `Grass`) must strictly lose grip when `bMonsoonEnabled` is true via `ABikePawn::ComputeSurfaceGripMu()` — do not apply wetness only to tarmac. Keep the check green inside `MyClassic.Physics.P2DriveSystems`.
23. **Cooked `USplineMeshComponent` collision & `bAllowCPUAccess` (`L_WesternGhats`)**
    - Any static mesh deformed by `USplineMeshComponent` with `CTF_UseComplexAsSimple` and zero simple collision (like `SM_GhatRoadSeg`) **must** set `allow_cpu_access = True` (`bAllowCPUAccess`) so cooked Win64 builds can build/recreate trimesh physics bodies — otherwise the bike falls through the road onto the buried `LandscapeProxy` (`GRS`).
    - In `AGhatRoadActor::BeginPlay()`, adopt existing serialized `USplineMeshComponent`s and call `RecreatePhysicsState()` instead of spawning duplicates while `RoadSegments` is `Transient`.
    - Log `GhatRoad BeginPlay: segs=... s10_hit=1 actor=GhatRoadActor...` in packaged `MyClassic.exe` after any road or packaging change.
24. **Steerable front fork pivot sync (`#33`)**
    - `SteeringPivot` sits at `(39, 0, 90) cm` matching `SM_Classic350_FrontFork.fbx` exported origin `(0.39, 0.0, 0.90) m`. Always compute offsets for `Handlebar`, `Mirrors`, `Headlamp`, `Windshield`, and `FrontWheel` dynamically from `BaseBikeMesh->GetSocketTransform(...) - SteeringPivot->GetRelativeLocation()` so mirror combo matrices and wheel compression (`#34`) never drift.
25. **Guard `les.new_level()` before `save_current_level()` (`C2` incident)**
    - `LevelEditorSubsystem.new_level(path)` logs an error and **keeps the default startup map (`L_Garage`) open** if `path` already exists. Always check `does_asset_exist(path)` first (reuse & clear actors) and assert `get_editor_world().get_name() == expected_name` right before `save_current_level()`.
26. **Rider visibility on crash-from-cockpit & forgiving crash grace timers**
    - Always exit `bFirstPersonView` on `EnterCrashState()` and `ApplyResetStateCleanup()`, restoring `SpringArm` `RelativeLocation=0`, `SocketOffset=(0,0,72)`, `TargetArmLength`, and `bUsePawnControlRotation=true` so crashing from cockpit never leaves a stuck half-cockpit/empty-bike camera.
    - Run `bCrashReplayActive` **before** `StepPhysics()` and `return;` early; clear `ReplayBuf` on reset so live physics never fights replay teleports.
    - Keep grace timers on lean/brake tuck (`C12`: `0.40 s` ABS ON / `0.28 s` ABS OFF), front lock (`C13`: `0.75 s`), lowside (`0.40 s` > `1.30f`), and airtime (`C22`: `>= 0.25 s`) so keyboard riding feels fair.
27. **Skeletal mesh material usage flag & saved skeleton (`SK_Rider_MPFB`)**
    - Every material assigned to a `USkeletalMesh` must set `used_with_skeletal_mesh = True` (`bUsedWithSkeletalMesh`) before saving, or UE5 falls back to the default grey checkerboard shader in DX12/packaged builds.
    - **Always** explicitly call `save_loaded_asset(skel)` and assert `SK_Rider_MPFB_Skeleton.uasset` exists on disk after FBX import (UE 5.4 can save the mesh + physics asset while leaving the skeleton unsaved, silently disabling `AnimInstance` at runtime!).
    - When modifying `pelvis`/`spine` inside a C++ `FAnimInstanceProxy::Evaluate()`, apply pelvis translation & spine rotations in local space (or rebuild `FCSPose` via `InitPose(Output.Pose)`) **before** calling `AnimationCore::SolveTwoBoneIK()` so child bones never stay orphaned at ref-pose positions.
