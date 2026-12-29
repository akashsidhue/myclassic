# myclassic — Engineering & Design Decisions

Every technical and design decision is recorded here with the **reason** it was made, its **tradeoff**, and **when to revisit it**. Update this file whenever a decision changes.

---

## D-001: Project name `myclassic`, non-commercial open-source (MIT)
- **Context:** User named the game `myclassic`, confirmed zero monetization, and chose open source.
- **Decision:** Rename all project files/module from `IndiaRide` → `MyClassic` (`MyClassic.uproject`, `MYCLASSIC_API`), ship code under MIT `LICENSE`, and keep official-brand disclaimer in `Config/DefaultGame.ini` and `README.md`.
- **Why:** Even non-commercial repos can face trademark/DMCA issues if official logos or ripped models are committed. Keeping code clean and assets swappable protects the open-source repo.
- **Revisit when:** Publishing a public GitHub repo or accepting external asset PRs (verify every model/audio license in a `CREDITS.md`).

## D-002: Unreal Engine 5 instead of Godot 4 or Three.js
- **Context:** User expects high graphics quality, accepts ~40–55 GB install and slower compile times, wants open world as the main objective, and runs an i7-12700H + RTX 4060 Laptop (8 GB) + 16 GB RAM.
- **Decision:** Use **Unreal Engine 5.4+** (C++ + Editor Python + native open-world features).
- **Why:** Highest photorealism ceiling (Lumen, Nanite, Virtual Shadow Maps, Niagara weather) and native open-world tooling (World Partition, Large World Coordinates, HLOD).
- **Tradeoff:** UE5 levels, Blueprints, Material graphs, and UMG widgets are binary `.uasset`/`.umap` files, so the AI cannot edit them directly—some manual Editor clicking is required compared to plain-text engines like Godot 4.
- **Revisit when:** Manual UE5 Editor steps ever become a blocker for the user.

## D-003: Always apply `/ponytail` (`full` default)
- **Context:** User explicitly requested using `/ponytail` before any code changes to prevent bloated/messy code and make later optimization easy.
- **Decision:** Installed `DietrichGebert/ponytail` globally at `C:\Users\supar\.gemini\config\plugins\ponytail\` and persisted the rule inside `AGENTS.md`.
- **Why:** Forces minimal complete changes, reuses engine built-ins before inventing custom systems, marks known compromises with `shortcut:`, and requires a check for non-trivial logic.
- **Revisit when:** User switches Ponytail level (`lite`, `full`, `ultra`, or `off`).

## D-004: Open World via UE5-native systems from Day 1
- **Context:** User clarified that **open world** is the main objective.
- **Decision:** Rely on UE5's built-in **World Partition**, **Data Layers**, **One File Per Actor (OFPA)**, **HLOD**, **Nanite**, and **Large World Coordinates (LWC)**—no custom chunk streamer, region manager, or floating-origin code.
- **Why:** Writing custom open-world streaming in C++ is massive bloat and slower/buggier than UE5's native stack.
- **Revisit when:** A real open-world map is created in UE5 (use UE5's *Open World* map template) and profiled on the RTX 4060 Laptop.

## D-005: Laptop-friendly high-graphics renderer config (`Config/DefaultEngine.ini`)
- **Context:** Target reference machine is i7-12700H, RTX 4060 Laptop (**8 GB VRAM**), **16 GB RAM**.
- **Decision:** Enable DX12 SM6, Lumen GI (`1`), Lumen Reflections (`1`), Virtual Shadow Maps (`1`), Nanite (`True`), Motion Blur off, and `r.Streaming.LimitPoolSizeToVRAM=1`. Hardware Ray Tracing is intentionally left off.
- **Why:** Crisp semi-realistic → realistic lighting and reflections out of the box without hard-coding a huge texture pool that could OOM on 8 GB laptop VRAM or contributors' GPUs.
- **Revisit when:** First benchmark inside UE5 on real 3D assets and open-world terrain.

## D-006: Data-driven modular bikes & mods (`Source/MyClassic/BikeModTypes.h`, `Data/classic_350.json`)
- **Context:** Starting with Royal Enfield Classic 350 (J-series) with heavy real-world aftermarket modifications, planning to expand to more bikes and community mod packs.
- **Decision:** Use `EBikePartSlot` (12 slots), `UBikePartData` & `UBikeSpecData` (`UDataAsset`), `TSoftObjectPtr` for all meshes/materials/sounds, and additive `FBikeStats` (`WeightKg`, `TorqueNm`, `PeakPowerBhp`, `ExhaustPitch`) clamped to safe minimums in `RecomputeStats()`. Mirror the schema in `Data/classic_350.json`.
- **Why:**
  - `TSoftObjectPtr` keeps RAM low as the aftermarket catalog and open world grow.
  - Recomputing stats from `BaseStats + sum(equipped StatDelta)` prevents floating-point or equip/unequip drift.
  - JSON seed data lets non-C++ contributors author bikes/mods cleanly.
- **Revisit when:** Adding multi-part assemblies (e.g., separate left/right mirrors or tank + decal layers) or custom engine maps/ECU tunes.

## D-007: `ABikePawn` minimal socket swapping & ground-trace kinematics (`Source/MyClassic/BikePawn.*`)
- **Context:** Need a working modular bike pawn immediately without pulling in `ChaosVehiclesPlugin` complexity before 3D meshes and terrain exist.
- **Decision:**
  - Reuse one `UStaticMeshComponent` per equipped slot, attached to named sockets on `BaseBikeMesh` (logs warning and falls back to root if socket missing).
  - For `FuelTankPaint` with no separate mesh, apply `MaterialOverride` to slot `0` and cache `OriginalBaseMaterial` in both `ApplyBikeSpec()` and `EquipPart()` so removing paint always restores the original material.
  - Reject incompatible parts when `CompatibleBikeIds` is non-empty and doesn't match `ActiveSpec->BikeId`.
  - Use a lightweight `LineTraceSingleByChannel` (`ECC_Visibility`) ground trace to adjust height (`Z`) and slope pitch (`[-35°, 35°]`) across hills/ghats, marked with `shortcut:`.
- **Why:** Smallest complete code that compiles with only `Core`, `CoreUObject`, `Engine`, `InputCore`, supports real modded stats (power-to-weight accel, top speed, exhaust pitch), and handles sloped open-world terrain.
- **Revisit when:** Real bike 3D mesh, wheel spin, airborne/jump behavior, suspension feel, and off-road traction (Ladakh gravel, monsoon mud) are ready → replace with Chaos or custom motorcycle suspension physics.

## D-008: `AGhatRoadActor` movable spline starter (`Source/MyClassic/GhatRoadActor.*`)
- **Context:** Wanted a quick winding Indian ghat stretch to test slopes and corner leaning inside the Editor.
- **Decision:** Built a single `AActor` using UE5's `USplineComponent` + `USplineMeshComponent` seeded with an ascending 4-point S-curve and `EComponentMobility::Movable`, marked with `shortcut:`.
- **Why:** `Movable` avoids baked lightmap warnings under Lumen when dragging spline points in the Editor. Zero extra module deps.
- **Revisit when:** Building 10+ km open-world highways → switch to UE5 native **Landscape Splines** or **PCG**.

## D-009: Zero-asset `AGarageHUD` via `UCanvas` (`Source/MyClassic/GarageHUD.*`)
- **Context:** Need live telemetry (speed, weight, torque, power, pitch, active parts) without creating binary UMG `.uasset` widgets first.
- **Decision:** Subclass `AHUD` and draw directly with `UCanvas::DrawRect` / `DrawText`.
- **Why:** Compiles cleanly with zero `UMG`/`Slate`/`SlateCore` dependencies and zero manual Blueprint wiring to see live mod stats.
- **Revisit when:** Building the interactive clickable Garage Mod Builder UI (UMG widget).

## D-010: Idempotent UE5 Editor Python importer (`scripts/import_catalog_ue.py`)
- **Context:** Manually creating 27+ `UBikePartData` assets and `DA_classic_350` in UE5 Content Browser is tedious and error-prone.
- **Decision:** One-click Editor Python script that reads `Data/classic_350.json`, updates existing assets or creates missing ones under `/Game/Bikes/<bike_id>/Parts/`, and converts C++ `PascalCase` enum values to UE5 Python `UPPER_SNAKE_CASE`.
- **Why:** Supports repeatable open-source workflows whenever contributors edit JSON catalogs.
- **Revisit when:** Extending JSON schema with mesh/material/audio soft-object paths or multiple bikes (`Data/*.json` loop).

## D-011: Standalone validator (`tests/validate_catalog.py`)
- **Context:** UE5 is not yet installed in this environment, so C++ compilation cannot run here.
- **Decision:** Single zero-dependency Python script verifying `MyClassic.uproject`, `Data/classic_350.json` against `EBikePartSlot` parsed directly from `BikeModTypes.h`, duplicate IDs/slots, default stats, `import_catalog_ue.py` syntax & enum conversion, C++ `.h`/`.cpp` pairing, no stale `IndiaRide` references, and slope-pitch math.
- **Why:** Catches structural/data/logic regressions immediately in <1 second without UE5.
- **Revisit when:** Adding CI (GitHub Actions) or UE5 Automation Tests after UE5 is installed.

## D-012: Free/licensed online 3D assets & CC0 textures/HDRIs
- **Context:** User chose finding free/licensed 3D models online and adapting them, targeting semi-realistic pushing toward realistic, in an open-source repo.
- **Decision:** Prefer **CC0** (Poly Haven, ambientCG) for HDRIs/textures and **CC0 / CC-BY** downloadable `.glb`/`.fbx` models (e.g., Sketchfab) with full attribution in a future `CREDITS.md`. Split merged bike meshes in Blender to match the 12 socket names.
- **Why:** Realistic look without modeling from scratch for months, while keeping licensing clean for open source.
- **Revisit when:** Selecting specific Classic 350 / aftermarket part models and verifying each license.

## D-013: Finalized plan gate (resolved)
- **Context:** User requested holding all code changes until `decision.md` and `plan.md` were finalized.
- **Decision:** All 7 open questions finalized below (`D-014` to `D-017`); user approved **"start"**.

## D-014: Target Unreal Engine 5.4
- **Context:** User asked which UE5 version is best for `myclassic`.
- **Decision:** Stay on **UE 5.4** (already set in `MyClassic.uproject` and `EngineIncludeOrderVersion.Unreal5_4`).
- **Why:** Stable ecosystem, mature Lumen/Nanite/World Partition support, broad tutorial and plugin/asset compatibility without bleeding-edge 5.5/5.6 breakage for a first-time UE5 project.
- **Revisit when:** A required plugin or asset explicitly requires UE 5.5+.

## D-015: Sim-cade steering + realistic braking model
- **Context:** User picked **realistic braking** for `myclassic` (with keyboard + 3rd-person chase camera in v1).
- **Decision:** Keep accessible steering/leaning for v1, and implement **weight- and grip-scaled braking**: separate front/rear brake bias (70/30 default, `Space` = front+rear, `Shift` optional rear brake later), progressive brake build-up, nose-dive pitch under hard braking, and speed/mass-dependent stopping distance (`decel = mu * g * (baseMass / currentMass)`) instead of instant stopping.
- **Why:** Gives authentic Royal Enfield Classic 350 weight (195 kg + heavy mods like Zana panniers +9.8 kg *actually* increase stopping feel) without requiring full Chaos tire physics on day 1.
- **Revisit when:** Upgrading to Chaos / custom motorcycle suspension + gravel/wet-monsoon tire grip surfaces.

## D-016: Git + feature branch workflow
- **Context:** User wants code pushed to Git using feature branches so `main` never breaks.
- **Decision:** Initialize Git with `main` as the clean baseline; implement every feature/slice on a dedicated branch (`feat/...`, `fix/...`) before merging to `main`. Never force-push or commit directly to `main` after baseline.
- **Revisit when:** User supplies the remote GitHub repository URL.

## D-017: Phase order — Garage first, Western Ghats first region, install UE5 first
- **Context:** User confirmed Garage & Mod Builder first, Western Ghats as first open-world region, keyboard + 3rd-person camera for v1, and installing UE5 + VS2022 before heavy editor-dependent phases.
- **Decision:** Lock Phase 1 = Garage & Mod Builder, Phase 2 = Western Ghats World Partition region, Phase 0 = UE5.4 + VS2022 install & first compile.

## D-018: Pin MSVC 14.38.33130 via user-level `BuildConfiguration.xml`
- **Context:** VS2022 Community `17.14.47` ships MSVC `14.44.35230`, which fails inside UE 5.4.4's `ConcurrentLinearAllocator.h` (`C4668`/`C4067` on `__has_feature`).
- **Decision:** Installed `Microsoft.VisualStudio.Component.VC.14.38.17.8.x86.x64` side-by-side and pinned `<CompilerVersion>14.38.33130</CompilerVersion>` in `%APPDATA%\Unreal Engine\UnrealBuildTool\BuildConfiguration.xml`.
- **Why:** Keeps `MyClassic.Build.cs`, `Target.cs`, and UE engine headers 100% untouched and clean for contributors.
- **Verified:** `MyClassicEditor Win64 Development` compiled **14/14** and linked `UnrealEditor-MyClassic.dll` in **51.3s** with zero errors/warnings.

## D-019: Zero-asset clickable Garage Mod Builder (`AHUD` hitboxes + `AvailableParts`)
- **Context:** Phase 1 first slice is the **Garage & Mod Builder** without forcing manual UMG/Slate Blueprint wiring before the user even sees mods swap.
- **Decision:**
  - Store `AvailableParts` on `UBikeSpecData` (populated automatically by `scripts/import_catalog_ue.py`).
  - Add `CyclePartInSlot`, `GetEquippedPartDisplayName`, `bGarageMode` (default `true`), drag-to-orbit camera, and scroll zoom to `ABikePawn`.
  - Render clickable `< Part >` rows across all 12 slots + `START TEST RIDE (G)` button in `AGarageHUD` via UE5's built-in `AHUD::AddHitBox` + `NotifyHitBoxClick`.
  - Disable unused `AndroidFileServer` plugin in `MyClassic.uproject` to stop UE Editor from injecting a generated `SecurityToken` into `Config/DefaultEngine.ini`.
- **Why:** Zero `UMG`/`Slate` module dependencies, zero manual binary widget setup, works immediately on placeholder or real meshes, and stays trivial to swap for a styled UMG widget later.
- **Revisit when:** Replacing placeholder visuals with a styled UMG Garage UI and 3D Classic 350 `.fbx` model.

## D-020: Parametric Blender 5.3 Classic 350 kit (`Art/classic_350/`, 25 FBX, 17 PBR materials)
- **Context:** Needed every click in the Garage Mod Builder to visibly transform a recognizable Classic 350 immediately, before sourcing/splitting a third-party high-poly scan.
- **Decision:** Built `scripts/generate_classic350_fbx.py` (reusing installed Blender 5.3 headless) + `scripts/import_classic350_meshes_ue.py` to generate and wire `SM_Classic350_Base`, sculpted teardrop tank (`4` paint materials), `4` exhausts, `3` handlebars, `3` seats, spoke + machined black alloy `19"/18"` wheels, butterfly + Zana crash guards, translucent windshield, chrome + bar-end mirrors, halogen + LED X-grill headlamps, Ladakh aluminum panniers, and bash plate — with all 12 `UStaticMeshSocket`s on `SM_Classic350_Base`.
- **Scale fix verified:** Blender 5.3 FBX export uses `apply_unit_scale=False, apply_scale_options="FBX_SCALE_NONE"` so UE 5.4.4 imports exact centimeters (`len = 214.2 cm`, guarded by assertion in the importer).
- **Why:** Zero C++ changes needed, zero external licensing issues (100% original procedural geometry), and any future photorealistic downloaded `.fbx` drops into the same `DA_Part_*` slots.
- **Revisit when:** Replacing blockout kit with a licensed high-poly Classic 350 mesh / baked textures.

## D-021: Phase 1 Garage Polish (Poly Haven HDRI, concrete floor, procedural thump WAV, socket nudges)
- **Context:** First live PIE screenshot confirmed the Classic 350 silhouette, wheels on ground, and live mod math, and surfaced 3 polish items: slight seat/tank gaps, noisy default checkered floor + harsh horizon line, and missing exhaust audio.
- **Decision:**
  - Nudge `socket_seat` (`-26, 0, 73`) and `socket_tank` (`22, 0, 86`) flush on `SM_Classic350_Base` (synced in `import_classic350_meshes_ue.py`).
  - Synthesize a seamless 0.889s 350cc single-cylinder idle loop (`scripts/generate_thump_audio.py`, pure Python stdlib) → `SFX_Classic350_Idle.wav`, wired as `DefaultExhaustSound` on `BP_Classic350` so exhaust swaps immediately shift pitch.
  - Import CC0 Poly Haven `garage_1k.hdr` (1.6 MB) into `L_Garage` SkyLight (`SLS_SPECIFIED_CUBEMAP`, `intensity = 1.8`), replace default checker floor with satin `M_GarageConcrete`, add `ExponentialHeightFog` and a subtle warm amber `WarmRimLight`.
- **Why:** Zero C++ changes, zero external audio licensing risk, fast headless script (`11s`, zero errors), and real workshop reflections on chrome & tank paint.
- **Revisit when:** Swapping in recorded real-world Royal Enfield exhaust loops per aftermarket muffler (`Red Rooster`, `AEW`, `Short Bottle`) and a full 3D workshop enclosure.

## D-022: Classic 350 detail pass, open-front workshop studio, textured concrete, HUD centering
- **Context:** Reviewed the live PIE screenshot (`15:33`) while user was away and identified 4 high-impact upgrades without adding dependencies or bloat.
- **Decision:**
  - Upgraded `generate_classic350_fbx.py` (fixed Blender 5.3 `use_nodes` deprecation warning): tucked rounded toolboxes, round analog speedometer pod, 4 amber turn indicators, rear number plate holder, kickstart lever, side stand, front/rear brake calipers, exhaust collar, tank rubber knee-pads + chrome filler cap (`Mat_Tank` stays slot `0` so paint overrides never clobber pads/cap), and low rigid seat pans flush on `socket_seat` (`Z=73`).
  - Added open-front concrete custom workshop backdrop `SM_GarageStudio.fbx` (concrete back/side walls, steel pillars, overhead trusses & LED light bars, wood workbench, red rolling toolbox, stacked spare tires, subtle bike parking mat; no collision so test rides exit cleanly out `+X`).
  - Switched `M_GarageConcrete` to UE5 built-in `MaterialExpressionNoise` varying albedo (`0.022..0.052`) and roughness (`0.34..0.68`) + added `OverheadShopLight`.
  - Centered all `AGarageHUD` button labels via `Canvas->StrLen`, added gold top accent bar, divider line, and bottom-right translucent control pill.
- **Why:** Turns an empty plane into a cohesive custom motorcycle garage and removes the boxy/unfinished silhouettes spotted in the screenshot, keeping total FBX assets tiny and zero-license-risk.
- **Verified:** Blender exported `26` FBX (0 warnings), `Build.bat` linked `8/8` in `7.70s`, `import_classic350_meshes_ue.py` (`len=214.2cm`, 25 meshes, 27 parts, 12 sockets) + `polish_garage_ue.py` succeeded in `28s` with zero errors.

## D-023: Phase 2 — Western Ghats World Partition map & `UGameInstance` mod persistence
- **Context:** User approved Phase 2 (Western Ghats open world) and seamless Garage → Ride transitions carrying the exact modded Classic 350.
- **Decision:**
  - Added header-only `UMyClassicGameInstance` (`SavedPartIds`, `bStartInRideMode`) configured in `Config/DefaultEngine.ini` so equipped mods and removed optional slots survive `OpenLevel` (`L_Garage` ↔ `L_WesternGhats`).
  - Wired `RIDE WESTERN GHATS` (in Garage Mode) and `GARAGE MAP` (in Ride Mode on `L_WesternGhats`) buttons in `AGarageHUD` via `ABikePawn::TravelToLevel`.
  - Added 1-line `RebuildRoad()` (`BlueprintCallable, CallInEditor`) on `AGhatRoadActor` so Python setup scripts and contributors can regenerate spline segments reliably.
  - Built `/Game/Maps/L_WesternGhats` from UE 5.4's native `OpenWorld` (**World Partition + HLOD + Large World Coordinates + VolumetricCloud**) template with a 14-point winding ascending road (`SM_GhatRoadSeg.fbx` at exact `1000.0 cm`, complex-as-simple collision), scenic `SM_ChaiTapri` pull-out with warm bulb, 23 roadside `SM_GhatTree` meshes, lush `M_GhatGrass` landscape material, golden-hour sun, and volumetric valley fog.
- **Why:** Reuses UE5's native Open World stack with zero custom streaming code and keeps road/landmark assets lightweight and license-clean.
- **Verified:** `Build.bat` linked `8/8` (`13.33s`) then `6/6` (`4.36s`), `setup_western_ghats_ue.py` succeeded in `21s` (`len=1000.0cm z_max=72.0cm`, zero errors).

## D-024: Realistic 2-wheel motorcycle simulator physics in `ABikePawn`
- **Context:** User confirmed `myclassic` is a realistic bike simulator (manual 5-speed `E`/`Q` + Auto-Shift `T`, separate Front `Space` / Rear `S` brakes, and real lowside/slide + auto-reset).
- **Decision:** Implemented custom SI-unit 2-wheel simulator physics directly in `ABikePawn::Tick()` instead of UE5's car-oriented `ChaosVehiclesPlugin`:
  - Classic 350 J-series torque curve (peak `TorqueNm @ 4,000 RPM`, `20.2 bhp @ 6,100 RPM`, redline `6,500`), real 5-speed ratios + primary/final (`6.4736`), engine braking, and RPM-driven exhaust pitch.
  - True slope gravity, aero drag (`CdA` responds to `Panniers` and `Windshield`), and rolling resistance.
  - Dual-wheel suspension raycasts (front `+69.5 cm`, rear `-69.5 cm`) with airborne gravity fallback, dynamic weight transfer, and fork-dive / squat pitch.
  - Physics-driven lean cornering (`turn_rate = g * tan(lean) / v`), handlebar leverage (`CafeClubman` sharper, `ApeHanger` slower), separate Front/Rear brakes, combined friction circle (`GripUsage`), and real lowside slide + `2.2s` auto-reset.
- **Why:** Stable leaning 2-wheel dynamics, zero plugin bloat, and mathematically verifiable right in `tests/validate_catalog.py`.
- **Revisit when:** Adding manual clutch, surface-dependent tire grip (wet monsoon tarmac / gravel shoulder / mud), and wheel spin/steering-bar visual animation.

## D-025: Smooth garage concrete floor (photogrammetry scan rejected & reverted)
- **Context:** Tested local Sketchfab photogrammetry scan `my_royal_enfield.glb` (`Hibu.CP`) as Option B. User rejected it after PIE review (`media_1798398830188_cad6b326.jpg`): melted/muddy wheels, exhaust, and seat, plus all 27 modular mods disabled by the fused single-shell mesh.
- **Decision:**
  - **Reverted** the scan scripts (`scripts/clean_scanned_glb.py`, `scripts/import_scanned_re_ue.py`), restoring `BP_Classic350.uasset` to modular `DA_classic_350` + all 27 `DA_Part_*` mods and deleting local `/Game/Bikes/classic_350/ScannedLocal/`.
  - **Kept** the `M_GarageConcrete` noise scale fix (`0.018` → `0.28`, roughness `0.62..0.82`) in `scripts/polish_garage_ue.py` (user's screenshot confirmed the blotchy cow-spot pattern is gone).
  - **Kept** `Art/classic_350/source/` and `Content/Bikes/classic_350/ScannedLocal/` in `.gitignore` as a guardrail against accidentally committing third-party models.
- **Lesson / Revisit when:** Only adopt a **clean hard-surface artist or CAD Classic 350 model** (separate wheels, forks, tank, seats, exhaust, engine, verified license) — never smartphone photogrammetry scans — for a vehicle modification simulator.

## D-026: Stealth-Black photo-traced modular Classic 350 rebuild
- **Context:** User asked us to build a clean Classic 350 directly from their Stealth Black factory side-profile photo (`media_1798397241298_66965667.png`), keeping all 27 modular mods intact.
- **Decision:** Traced silhouette proportions from the photo alpha mask and upgraded `scripts/generate_classic350_fbx.py` (smooth cast headlamp casquette with tucked brow, `add_disc_ring()` vertical 300mm rotor + dark ABS carrier ring, 10-spoke Stealth Black alloy wheels, helical coil-over shocks, oval airbox + curved teardrop toolbox closing mid-frame gap, sculpted Stealth-Black J-series engine with 12 cooling fins, solo sprung saddle with stitched piping, horizontal front fender stay, and optional `MYCLASSIC_RENDER_PREVIEW=1` Blender render verification). Synced `socket_headlamp=(57, 0, 93)` across both import and polish scripts.
- **Why:** Crisp, license-clean, tiny FBX files, exact Stealth Black factory look, and 100% compatible with all 12 sockets / 27 aftermarket mods.

## D-027: Side-by-side structural polish + 73.1% silhouette overlay match
- **Context:** Compared live UE5 Western Ghats side view (`media_1798400083834_fffa178b.jpg`) against the real Classic 350 factory photo (`media_1798400104530_db0c85c0.jpg`).
- **Decision:** Fixed 8 structural gaps in `scripts/generate_classic350_fbx.py` and verified with a pixel-level orthographic silhouette overlay (`OVERLAY_IOU = 73.1%`):
  - Deeper teardrop fuel tank closing the sky gap above the rounded J-series valve cover & 13-fin barrel.
  - Slimmer `100/90-19` & `120/80-18` low-profile tires with factory `300 mm` / `270 mm` stainless rotors & ABS tone rings.
  - Taller proud rear fender arch (`r=0.432`), lower front fender hug (`r=0.354`, `36°–190°`), raised solo saddle flush onto frame rail.
  - Compact casquette bridge (`-0.07 m`) eliminating headlamp glass clipping + angled mirror stalks + synced sockets across `import_classic350_meshes_ue.py` and `polish_garage_ue.py`.
  - Left-side mechanical detail (`RearSprocket` fixed with explicit `cx=-0.695, cz=0.335`, chain guard, lower chain run, tucked side stand) and gunmetal tank badge (no green-tinted mirror reflection).
- **Verified:** UE 5.4 import log `Base bounds len=211.1cm height=107.9cm clearance=20.3cm`, 25 meshes, 27 parts, 12 sockets, zero errors.

## D-028: Fixed all 15 close-up structural & material defects
- **Context:** Close-up UE5 screenshots (`media_1798439578514`, `media_1798439615513`, `media_1798439654052`) exposed 15 structural/material issues.
- **Decision:** Fixed all 15 in one pass across `generate_classic350_fbx.py`, `import_classic350_meshes_ue.py`, and `polish_garage_ue.py`:
  - Upper/lower triple-tree yokes, handlebar risers/bridge, switch cubes, brake/clutch levers, and master cylinder.
  - Mirrors moved inboard onto switch-cube hex bosses with metallic `M_MirrorGlass` faces.
  - `add_disc_ring()` flat-shaded (`smooth=False`) for crisp flat brake rotors & toothed-look rear sprocket (+6 hub bolts); `add_fender()`/`add_tube()` kept smooth.
  - Curved wrapping chain guard + upper/lower chain runs, gear shifter & rear brake pedals, angled side stand + foot + center stand hoop.
  - Under-seat mounting brackets, sloped subframe triangle, tucked front fender stay, proud ribbed tank knee pads, recessed fuel filler collar, fork gaiter seal rings, tapered J-series cooling fins + spark-plug lead.
  - Recessed headlamp bezel/reflector/DRL halo ring, dark indicator/tail housings with smaller inset lenses, hollow exhaust bores (`M_DarkBore`, `socket_exhaust` +3 cm outward to `Y=21.0`).
  - Deep matte leather `M_SeatBlack` (`(0.018, 0.018, 0.022)`, roughness `0.86`) and silky satin `M_GarageConcrete` (`scale=0.0045`, roughness `0.58..0.68`).
- **Verified:** Close-up Blender renders (`preview_fix_front_cu.png`, `preview_fix_rear3q.png`, `preview_fix_left.png`), UE 5.4 logs (`len=210.8cm height=107.9cm clearance=18.6cm`, zero errors).

## D-029: Routed cables/harnesses and embossed `MYCLASSIC 350` tank emblem
- **Context:** User requested cables/wiring harnesses, embossed tank script decals, and a live post-import UE5 screenshot.
- **Decision:**
  - Added 5 routed cables/lines in `scripts/generate_classic350_fbx.py` (front brake hose, clutch Bowden cable, throttle cable, steering-head wiring harness loom, rear brake line) anchored directly to switch-cube world coordinates `(0.27, ±0.24, 1.12)` and routed past the steering head so zero tank clipping occurs.
  - Added open-source embossed 3D chrome script (`MYCLASSIC` / `350`) over the gunmetal oval tank crest on both sides (`_add_embossed_badge()`, keeping `Mat_Tank` slot `0` and trademark-clean).
- **Verified:** Blender close-up renders (`preview_cables_cu.png`, `preview_cables_left.png`), UE 5.4 import log (`len=210.8cm`, zero errors).

## D-030: Dual-Channel ABS, 130/90 mm suspension travel, fuel weight, wheel spin & steering
- **Context:** Implementing next roadmap step (#1) using the user's exact Classic 350 J-series factory spec sheet (`plan.md`).
- **Decision:**
  - Added toggleable **Dual-Channel ABS** (`B` key, `bAbsEnabled=true` default, modulates brake requests to `0.92 * load * mu` and lights `ABS*` on HUD when pulsing).
  - Added **`13 L` fuel weight simulation** starting at `11.7 L` (90% of tank matching `195 kg` kerb spec; burns under RPM/throttle, `0.74 kg/L`).
  - Clamped suspension fork dive / shock squat pitch to factory **`130 mm` front (`±65 mm`) / `90 mm` rear (`±45 mm`)** travel.
  - Added visual **wheel spin** on `FrontWheel`/`RearWheel` socket meshes (`r=0.340 m` / `0.330 m`) and **handlebar/mirror steering turn** (`±14°` yaw; `shortcut:` forks stay rigid on `BaseBikeMesh`).
  - Trimmed the 2–3 cm rear seat piping overhang spotted in `ue_live_rear.png` in `scripts/generate_classic350_fbx.py` and re-exported FBXs.
- **Verified:** `Build.bat` linked `7/7` (`10.41s`, 0 errors), UE 5.4 import/polish logs clean (`len=210.8cm`), and `tests/validate_catalog.py` checks `ToggleAbs`, `130mm/90mm` clamps, `FuelLiters`, and `bAbsEnabled`.

## D-031: Real CC BY 3.0 4-stroke exhaust recording (JBL-safe mastered loop)
- **Context:** Procedural WAV sounded synthetic on real JBL speakers (`myclassic-checks #11`); roadmap #2 calls for a real open-licensed exhaust loop.
- **Decision:** Replaced `Art/classic_350/SFX_Classic350_Idle.wav` with a mastered loop cut from Wikimedia Commons `Lextek_CP8C_Exhaust_Sound-_Suzuki_SV650_(15-17).ogg` (**CC BY 3.0**, `Lextek Products`, credited in `CREDITS.md`): `ss=1.20s, t=2.80s` steady idle, pitched `0.64x` (~`70 Hz` warm single-cylinder thump feel), `55 Hz` HPF / `1400 Hz` LPF (zero `tanh` overdrive), normalized `-2.5 dBFS` (`pk=0.750, rms=0.166`), and `0.45 s` equal-power crossfade (`seam_delta=0.0009`).
- **Why:** Genuine recorded combustion resonance, zero clipping/fizz on JBL Flip 5 speakers, properly attributed CC BY 3.0 license, and keeps existing `ExhaustPitch` mod multipliers working seamlessly in `ABikePawn`.

## D-032: Replaced SV650 with authentic Royal Enfield Bullet 350 recording (CC BY 4.0)
- **Context:** User rightly rejected the pitched-down Suzuki SV650 V-twin audio (wrong engine cadence for a Royal Enfield single-cylinder).
- **Decision:** Replaced `Art/classic_350/SFX_Classic350_Idle.wav` with **Freesound #158738 (`BulletJuneEdited192012.wav` by `Calcuttan`, CC BY 4.0)** — a **real 1986 Royal Enfield Bullet 350 idle** at **100% original pitch** (`ss=8.0s, t=6.5s`), gentle `48 Hz` HPF / `3200 Hz` LPF (zero `tanh` overdrive), `-2.5 dBFS` peak, `0.55 s` equal-power crossfade loop. Credited in `CREDITS.md`.

## D-033: Seated touring rider (`SM_Rider_Classic`) visible in Ride Mode
- **Context:** User requested adding a rider on the Classic 350.
- **Decision:**
  - Built `build_rider()` in `scripts/generate_classic350_fbx.py` exporting `SM_Rider_Classic.fbx` with `keep_world_origin=True` (prevents Blender origin drift after joining!).
  - Relaxed upright Indian touring posture: dark brown leather jacket, indigo denim jeans, riding boots resting on footpegs, knees hugging ribbed tank pads with rounded joint caps, gloved hands gripping handlebars, retro full-face helmet with cream racing stripe & tinted visor.
  - Added `RiderMesh` component in `ABikePawn` (`BikePawn.h`/`.cpp`): **hidden in Garage Mode** (mods unobstructed) and **visible in Ride Mode** with subtle body-english lean (`CurrentLeanDeg * 0.14`).
- **Verified:** `Build.bat` linked `7/7` (`6.27s`, 0 errors), UE 5.4 import log (`26` meshes, zero errors), `tests/validate_catalog.py` passed.

## D-034: World-space dual-scale surface noise via single `T_SurfaceNoise` texture
- **Context:** Surface materials (`M_Asphalt`, `M_LateriteShoulder`, `M_WhitePaint`, `M_CurbDark`, `M_GhatGrass`, `M_GarageConcrete`, `M_StudioWall`) looked flat/uniform or used costly per-pixel `MaterialExpressionNoise` nodes that caused shimmering/blotches.
- **Decision:**
  - Generated one seamless `512×512` linear RGBA tileable texture (`scripts/generate_surface_noise.py` → `Art/env/T_SurfaceNoise.png`, pure stdlib, seam `dx=0.0003 dy=0.0003`): `R` = periodic macro fBm `[4,8,16]`, `G` = fine mineral grain `[16,32,64,128]`, `B/A` = wrapped `dG/dx`, `dG/dy`.
  - Built shared helper `scripts/surface_noise_ue.py` (`ensure_surface_noise_texture` + `make_world_noise_material`) that rebuilds material graphs **in place** (`delete_all_material_expressions`) with zero `MaterialExpressionNoise` nodes, preserves `used_with_spline_meshes=True`, uses world-space XY (and `(X+Y, Z)` for vertical walls), blends macro `R` across two incommensurate scales (`1.0x` and `0.37x`), and wires tangent normal **only** on `M_Asphalt` (`0.45`) and `M_GarageConcrete` (`0.24`).
  - Exposed tuning parameters: `BaseColor`, `BaseRoughness`, `MacroScaleCm`, `FineScaleCm`, `ColorVarStrength`, `RoughnessVarStrength`, and `NormalStrength` (on road & concrete).
  - Explicitly set all four `r/g/b/a` flags on every `MaterialExpressionComponentMask` (preventing SM6 compile failure on `vertical_walls=True` materials; logged as `myclassic-checks #17`).
- **Why:** Fast on RTX 4060 Laptop 8 GB (single 512×512 texture), zero spline-mesh stretching, safe to rerun without breaking level/mesh references, and visuals-only (physics, grip, collision, and road geometry untouched).
- **Verified:** `apply_surface_noise_ue.py` rebuilt all 7 materials cleanly (`M_CenterYellow` spline flag verified); DX12 SM6 offscreen capture produced matched `before`/`after` shots (`after_garage.png`, `after_ghats.png`) with zero shader warnings; `tests/validate_catalog.py` passed.

## D-035: Seamless DirectX normal maps for environment & bike leather/cast metal
- **Context:** Surfaces needed tactile normal-mapped relief under low grazing sunlight and garage lighting without adding geometry or breaking spline roads, paint swaps (`Mat_Tank` slot 0), or any of the 27 mods.
- **Decision:**
  - Inspected meshes first: procedural `bmesh` meshes report `uv_channels=1` but have no unwrapped UVs, so all normal maps project via world-space XY/wall coordinates (environment) or local-space triplanar coordinates (bike) with **zero geometry/FBX edits**.
  - Added `scripts/generate_normal_maps.py` (reusing `_fbm_field` from `generate_surface_noise.py`) generating 6 seamless `512×512` **DirectX RGB** normal maps (`T_Nrm_Asphalt`, `T_Nrm_Ground`, `T_Nrm_StoneWall`, `T_Nrm_Concrete` in `Art/env/`, and `T_Nrm_Leather`, `T_Nrm_CastMetal` in `Art/classic_350/`). Verified wrap seam ratio (`0.75–1.25`) and DirectX polarity (`top_g=16, bot_g=239, left_r=16, right_r=239`).
  - Added `import_normal_map()` (`TC_NORMALMAP`, `sRGB=False`, `flip_green_channel=False`, `TA_WRAP`) and `make_object_normal_material()` in `scripts/surface_noise_ue.py`; extended `make_world_noise_material()` to accept `normal_tex` + `normal_tile_cm` (using `tangent_space_normal=False` world-space perturbation so spline road bends never stretch or rotate bumps).
  - Updated `polish_garage_ue.py` (`M_GarageConcrete`), `setup_western_ghats_ue.py` (`M_Asphalt`, `M_LateriteShoulder`, `M_CurbDark` stone wall, `M_GhatGrass`), and `import_classic350_meshes_ue.py` (`M_SeatBlack`, `M_SeatTan`, `M_EngineBlack` **only**).
  - Exposed `NormalStrength` and `NormalTileCm` on all 8 materials; kept `bUsedWithSplineMeshes=True` on all 5 road materials and `Mat_Tank` at slot `0`.
- **Verified:** DX12 SM6 low-sun before/after captures (`after_nrm_ghats.png`, `after_nrm_bike.png`, `after_nrm_garage.png`) with zero material compile/spline warnings; bump lighting matches sun direction on road/shoulder/ground/stone walls/leather/cast metal; `tests/validate_catalog.py` passed.

## D-036: Seamless `TC_MASKS` roughness wear maps & spline-locked tyre tracks
- **Context:** Surfaces still reflected light fairly uniformly despite normal & macro noise passes. Added dedicated roughness wear maps for uneven real-world specular breakup (visuals only; zero grip/physics changes).
- **Decision:**
  - Inspected current roughness values first: env materials used `BaseRoughness ± RoughnessVarStrength`, bike `M_Tank_*` were constants (`0.11–0.62`), `M_SeatBlack`/`M_SeatTan` were matte scalars (`0.86`/`0.78`), `M_EngineBlack` was `0.48`, and `M_Chrome`/`M_MirrorGlass` were `0.09`/`0.04` (left untouched).
  - Generated 6 seamless `512×512` grayscale maps via `scripts/generate_roughness_maps.py` (reusing periodic fBm/cells from `generate_surface_noise.py` and `generate_normal_maps.py`): `T_Rgh_Asphalt`, `T_Rgh_Concrete`, `T_Rgh_GroundStone` (`Art/env/`), and `T_Rgh_Paint`, `T_Rgh_Leather`, `T_Rgh_CastMetal` (`Art/classic_350/`). Seam ratios `0.30–1.16`.
  - Imported via `import_roughness_map()` (`TC_MASKS`, `sRGB=False`, `TA_WRAP`) in `scripts/surface_noise_ue.py`.
  - Replaced `MP_ROUGHNESS` with `Lerp(RoughnessMin, RoughnessMax, mask)` exposing `RoughnessMin`, `RoughnessMax`, `RoughnessTileCm`:
    - `M_Asphalt`: `0.70–0.90` + spline-following tyre-track smoothness (`-0.14` along all 4 wheel ruts using `SM_GhatRoadSeg`'s verified `V ∈ [0.25, 0.50]` deck UVs, so tracks bend around every curve without swimming).
    - `M_GarageConcrete`: `0.58–0.68` (tile `160 cm`, matching normal map).
    - `M_CurbDark`, `M_LateriteShoulder`, `M_GhatGrass`: `0.80–0.95` (reusing normal-map tiling `140 / 90 / 180 cm`).
    - `M_Tank_*` (all 4 paints): `0.20–0.35` (`Mat_Tank` stays slot `0`, no normal map added).
    - `M_SeatBlack`, `M_SeatTan`: `0.45–0.65` (tile `6.5 cm`, matching normal map).
    - `M_EngineBlack`: `0.40–0.60` (tile `5.5 cm`, matching normal map).
    - `M_Chrome` & `M_MirrorGlass`: untouched (`0.09`, `0.04`).
- **Verified:** DX12 SM6 matched before/after captures (`after_rgh_garage.png`, `after_rgh_ghats.png` at golden hour) with zero shader/spline warnings; `tests/validate_catalog.py` passed.

## D-037: Software Lumen Short-Range AO, PPVs, and self-only `M_EngineBlack` AO bake
- **Context:** Neither `L_Garage` nor `L_WesternGhats` had a `PostProcessVolume`, and UE 5.4's `AmbientOcclusion` buffer view rendered solid white under software Lumen defaults — leaving engine cooling fins, wall joints, and contact points flat.
- **Decision:**
  - Updated `Config/DefaultEngine.ini` with verified UE 5.4.4 CVars only (`r.Lumen.ScreenProbeGather.ShortRangeAO=1`, `MaxMultibounceAlbedo=0.25`, `HardwareRayTracing=0`, `r.Lumen.DiffuseIndirect.SSAO=1`, `r.AmbientOcclusionStaticFraction=0.0`, `r.AmbientOcclusionRadiusScale=0.75`). Removed UE 5.5+ dummy CVars (`HorizonSearch`, `BentNormal`) after log inspection caught `deferred - dummy variable created`.
  - Added unbound `PostProcessVolume` actors idempotently in `polish_garage_ue.py` (`GaragePostProcess`: intensity `0.68`, radius `45`, bias `1.5`, static fraction `0`) and `setup_western_ghats_ue.py` (`GhatsPostProcess`: intensity `0.58`, radius `65`, bias `2.0`, static fraction `0`).
  - Added `scripts/bake_base_ao_blender.py` to smart-project UV0 (fixing outward normals via `normals_make_consistent(inside=False)`) and bake a **self-only** `1024×1024` linear AO map (`Art/classic_350/T_AO_Classic350_Base.png`, `distance=6%` of bike length, lifted `[0.25..1.0]`, white gutter margin) strictly from `SM_Classic350_Base.fbx` with **zero swappable parts in the scene**.
  - Wired `T_AO_Classic350_Base` (`TC_MASKS`, `sRGB=False`, `TA_CLAMP`) strictly to `MP_AMBIENT_OCCLUSION` (never `BaseColor`) on **`M_EngineBlack` only** (exclusive to `SM_Classic350_Base`, so none of the 27 mods ever sample mismatched UVs or inherit dark patches).
- **Verified:** `apply_ao_to_ue.py` re-imported `SM_Classic350_Base` (`len=210.8 cm`, all 12 sockets, `Mat_Tank` slot `0`, all 5 spline materials enabled); DX12 captures (`after_ao_garage_lit.png`, `after_ao_engine_cu.png`, `after_ao_ghats_lit.png`) clean with zero material/spline warnings; `tests/validate_catalog.py` passed.

## D-038: 2×2 km Western Ghats World Partition Landscape hills & slope-blended material
- **Context:** `L_WesternGhats` had a flat default OpenWorld terrain beneath the ascending 14-point ghat road. Needed real Sahyadri hills/valley relief using UE 5.4's built-in Landscape (no third-party terrain plugins).
- **Decision:**
  - Reused the existing OpenWorld **World Partition Landscape** (`1` `ALandscape` + `64` `LandscapeStreamingProxy` actors, `2016 × 2016 m`, `2017 × 2017` vertices, scale `100 cm`).
  - Added `scripts/generate_ghat_heightmap.py` (pure stdlib) generating `Art/western_ghats/T_GhatsHeightmap_2017.png` (16-bit grayscale, `z=[-60.5 m .. +150.9 m]`): smooth monotonic `Y(x)/Z(x)` cross-section puts rising hills on `-Y` (`+92.4 m`) and a valley drop on `+Y` (`-53.1 m`) with zero Voronoi cliff seams, while exact polyline distance carves the tight road corridor `0.55 m` below the road deck and flattens a `ChaiTapri` terrace (`8.58 m`).
  - Added editor-only `AGhatRoadActor::ImportHeightmapPng16` (`#if WITH_EDITOR`, `Landscape`/`Foliage`/`ImageWrapper` in `if (Target.bBuildEditor)` of `MyClassic.Build.cs`) to load the lossless 16-bit PNG straight into `FHeightmapAccessor<false>` across all 64 WP proxies (flattens Edit Layers synchronously to update normals, bounds, and collision immediately without needing RG16 render-target hacks).
  - Upgraded `M_GhatGrass` via `make_ghat_landscape_material()` in `scripts/surface_noise_ue.py` to slope-blend grass / red laterite soil / basalt rock, reusing `T_SurfaceNoise`, `T_Nrm_Ground`, `T_Nrm_StoneWall`, and `T_Rgh_GroundStone` (zero extra VRAM).
  - Added idempotent `scripts/apply_ghats_landscape_ue.py` (chained at end of `setup_western_ghats_ue.py`) that imports the heightmap, applies `M_GhatGrass` to all 65 proxies, reseats `23/23` `GhatTree_*` actors via vertical line trace, fixes legacy `ChaiTapri` positional `Rotator(0, -90, 0)` bug (`pitch=0, yaw=-90, roll=0`), and asserts road clearance (`>= 15 cm`).
- **Verified:** `Build.bat` linked `13/13` in `9.63s`; all 14 road points `46–57 cm` above terrain; `ChaiTapri` upright at `858 cm`; `23/23` trees reseated; `PEAK_RAM_MB=3279 MB`; `avg_frame_ms=16.68 ms (60.0 FPS)`; 4 DX12 screenshots clean with zero Voronoi seams; `tests/validate_catalog.py` passed.

## D-039: Two Sided Foliage light transmission on Western Ghats tree leaves
- **Context:** Roadside `SM_GhatTree` canopies turned opaque dark green when backlit by the golden-hour sun (`MSM_DEFAULT_LIT`, `two_sided=False`).
- **Decision:**
  - Inspected `SM_GhatTree`: already split cleanly into 3 separate material slots (`Mat_Trunk`, `Mat_Leaves`, `Mat_LeavesDark`) — no Blender split/re-export needed.
  - Added `make_foliage_material()` in `scripts/surface_noise_ue.py` (`MSM_TWO_SIDED_FOLIAGE`, `two_sided=True`, `TransmissionColor * TransmissionStrength → MP_SUBSURFACE_COLOR`).
  - Upgraded **only** `M_Leaves` (`TransmissionColor=(0.62, 0.78, 0.14)`, `TransmissionStrength=0.90`) and `M_LeavesDark` (`(0.48, 0.64, 0.10)`, `0.68`) in place; synced `scripts/setup_western_ghats_ue.py`. Left `M_Trunk` (`MSM_DEFAULT_LIT`), road, bike, rider, tree placement, and collision untouched.
- **Verified:** Matched backlit DX12 shots looking toward the sun (`before_foliage_sun.png` vs `after_foliage_sun.png`) show soft warm yellow-green leaf transmission; frame time stayed locked (`16.65 ms` before → `16.66 ms` after, `60.0 FPS`); zero material/shader warnings; `tests/validate_catalog.py` passed.

## D-040: Built-in PostProcessVolume color grading presets & narrow/locked exposure
- **Context:** Both `GhatsPostProcess` and `GaragePostProcess` only overrode AO, running UE 5.4's default wide auto-exposure (`0.03..8.0`, `bias=+1.0`, `ExtendDefaultLuminanceRange=False` linear luminance scale), `vignette_intensity=0.40`, and neutral ungraded ACES (`film_toe=0.55`). Western Ghats looked pale/minty and brightness pumped between sky and shadow.
- **Decision:**
  - Added `scripts/color_grading_ue.py` with `GRADING_PRESETS` dict (`ghats_golden_hour`, `garage_neutral`) and idempotent `apply_color_grading(unreal, ppv, preset_name)` using **built-in UE 5.4 controls only** (no external LUTs). Easy to extend with future time-of-day or monsoon presets.
  - Wired `apply_color_grading()` into `scripts/polish_garage_ue.py` and `scripts/setup_western_ghats_ue.py`.
  - `L_WesternGhats` (`ghats_golden_hour`): narrow linear auto-exposure (`0.80..1.40`, `bias=0.35`), warm `white_temp=7250K`, warm highlights `(1.10, 1.03, 0.90)`, cool shadows `(0.91, 0.96, 1.07)`, non-neon olive-shifted midtone greens, gentle contrast `1.08`, very light vignette `0.18`, softer `film_toe=0.50`.
  - `L_Garage` (`garage_neutral`): locked linear exposure (`1.00..1.00`, `bias=0.85`), neutral `6500K` white balance, mild contrast `1.05`, zero saturation/hue tint shift, `vignette_intensity=0.0`, subtle black lift (`0.002`) + `film_toe=0.50` so `Stealth Black` never crushes.
  - `AGarageHUD` draws on `UCanvas` post-tonemapper, so HUD readability is unaffected.
- **Verified:** Matched DX12 captures (`before_grade_ghats.png`/`after_grade_ghats.png`, `before_grade_garage.png`/`after_grade_garage.png`) + all 4 garage tank paints (`Halcyon Black`, `Stealth Black`, `Signals Marsh Grey`, `Chrome Red`); zero shader/Python errors; `tests/validate_catalog.py` passed.

## D-041: Comprehensive SS-audit & validator fixes (normals, Rotator kwargs, spline road, rider, glass, terrain)
- **Context:** User uploaded 4 PIE screenshots for critique + independent `research` subagent validation. Confirmed 12/12 visual bugs and uncovered 10 root causes (notably 100% inverted `add_tube`/`add_cyl` winding across bike & rider, positional `Rotator` bugs pitching sun `-58°` and trees `0°–359°`, unsubdivided 10 m road stretched `3.5×`, `4 cm` floating parapets, buried retaining wall, and `If` pin fragility).
- **Decision:**
  - **`scripts/generate_classic350_fbx.py`:** Fixed `add_tube()` winding `(r0[s], r1[s], r1[ns], r0[ns])`, end caps on `add_sculpted_tank` & `add_contoured_saddle`, and called `bmesh.ops.recalc_face_normals` on `add_tube`/`add_fender`/tank/seat/windshield/visor. Smoothed crash-guard polylines (`_smooth_polyline`), gave `SM_WS_TouringTall` a rounded crown + fork clamps, added Ladakh pannier corner bumpers/latches/grab rails/tubular rack, closed `3 cm` seat gap, darkened `M_Jeans`, lifted `Helmet` for visible `Neck`, replaced boxy `Visor` with curved shell, and raised `HelmetStripe` (`r=0.139`, `valance=0.0`). Re-baked self-only `T_AO_Classic350_Base.png` (`avg=0.722`).
  - **`scripts/generate_ghat_assets_fbx.py` & `Source/MyClassic/GhatRoadActor.cpp`:** Subdivided road segments along X (`add_subdiv_box` with planar `[0,1]` deck UVs), thinned lane/edge paint to `3 mm`, grounded parapets `6 cm` into shoulder (`center_z=0.30`), aligned flush `RetainingWall`, upgraded `SM_GhatTree` canopies (`subdivisions=3` + organic ripple), and resampled `USplineMeshComponent` every `~10 m` (`RoadSegments=49`).
  - **`scripts/surface_noise_ue.py`, `generate_normal_maps.py`, `import_classic350_meshes_ue.py`:** Replaced `X+Y` wall math with `Clamp+Lerp` dominant-axis triplanar (zero `If` pin failures, zero `135°/315°` collapse), wired `vertical_walls=True` on `M_LateriteShoulder`, darkened tyre-track albedo (`-18%`), lowered `T_Nrm_Asphalt` `slope_scale` `24.0 → 11.0`, desaturated `GrassColor` to stop neon-green bounce, upgraded `M_Glass` to Fresnel (`0.06 → 0.38`, `TLM_Surface`), and softened `M_Aluminum` to brushed finish.
  - **`scripts/setup_western_ghats_ue.py` & `setup_garage_ue.py`:** Converted all positional `Rotator(...)` calls to keyword args (`Sun pitch=-16° yaw=-58°`, upright `GhatTree_*`), lowered `fog_density` `0.018 → 0.0055` with warm golden inscattering (no snowy ridges), toned `M_WhitePaint`/`M_CurbDark`, and offset `PlayerStart` into the left lane (`y=-180 cm`).
- **Verified:** `Build.bat` `4/4` (`8.26 s`); `Sun pitch=-16.0 yaw=-58.0`, `RoadSegments=49`, `23/23` upright trees, `14/14` road clearances `46–57 cm`; DX12 matched 4-angle shots (`after_fix_ss1_side.png`..`after_fix_ss4_road.png`) with **zero** SM6 shader/spline/Python errors; `tests/validate_catalog.py` passed.

## D-042: Motion blur, surface-specific grip, instanced ghat vegetation, Time-of-Day/Monsoon & headlamp
- **Context:** User requested roadmap items #1 (motion blur), #3 (vegetation scatter), #4 (surface-specific physics), #5 (time-of-day + monsoon + headlamp), and #2 (PIE playtest checklist).
- **Decision:**
  - **#1 Motion blur:** Enabled `r.DefaultFeature.MotionBlur=True` (`DefaultEngine.ini`), added `M` (`ToggleMotionBlur`) persisted on `UMyClassicGameInstance::bMotionBlurEnabled`, and wired `ABikePawn::UpdateMotionBlur()` (`Amount=0.3`, `Max=2.0%`, `TargetFPS=60` in active Ride Mode; `0.0` in Garage Mode or toggled off).
  - **#3 Vegetation scatter:** Added low-poly `SM_GhatShrub`, `SM_GhatBoulder`, and opaque crossed-blade `SM_GhatGrassClump` (`generate_ghat_assets_fbx.py`) + idempotent `scripts/scatter_ghats_foliage_ue.py` using `SubobjectDataSubsystem` to place **608 props in 4 `InstancedStaticMeshComponent` draw calls** on one `GhatsFoliageScatter` actor (`48` trees, `190` shrubs, `110` boulders, `260` grass clumps), clearing the road corridor and Chai Tapri terrace.
  - **#4 Surface-specific grip:** Reused existing wheel raycast (`HitF`/`HitR`) with `AGhatRoadActor::IsPointOnShoulder()` (`> 380 cm` lateral) — zero extra traces — scaling `ActiveGripMu` & `ActiveRollCoeff` across `Asphalt` (`1.00×`, `0.015`), `WetAsphalt` (`0.69×`, `0.018`), `Gravel` (`0.80×`, `0.032`), and `Grass` (`0.64×`, `0.055`).
  - **#5 Time-of-day, Monsoon & Headlamp:** Added reference presets (`ghats_dusk`, `ghats_night`, `ghats_dawn`, `ghats_noon`, `ghats_monsoon`) to `scripts/color_grading_ue.py`, dynamic `AGhatRoadActor::SetWetness()` (`M_Asphalt` MID `RoughnessMin/Max` → `0.18..0.36`), `USpotLightComponent` headlamp (`4800 lm`, `-8°`, `H` toggle, auto-on at Dusk/Night/Monsoon), `N` cycle time-of-day, and `R` monsoon toggle — all persisted on `UMyClassicGameInstance` and surfaced compactly on `AGarageHUD`.
- **Verified:** `Build.bat` `10/10` (`5.99 s`) + headlamp tune `4/4` (`2.85 s`); `SCATTER_DONE {'Trees': 48, 'Shrubs': 190, 'Boulders': 110, 'Grass': 260}`; `FEAT_CHECK ScatterISMs=4 TotalInstances=608`; DX12 shots (`after_veg_ghats.png`, `after_monsoon_ghats.png`, `after_night_ghats.png`) clean with zero shader/Python errors; `tests/validate_catalog.py` passed.

## D-043: 5-round adversarial audit fixes (braking pitch, collisions, ISM flags, textures, rider, bike)
- **Context:** Ran 5 adversarial critique ↔ validation rounds (`research` subagent) across 3 new PIE screenshots, raw PNG textures, `.uasset` binary collision tags, `FRotationMatrix` math, and `Saved/Logs/MyClassic.log`. Round 5 caught 3 draft-plan conflicts (`M_StudioSteel` shared by garage beams, `RearSprocket` vs `Shock_L`, `M_Aluminum` shared by exhaust/panniers/bash plate).
- **Decision:**
  - **Batch B (textures):** Tightened `T_Rgh_Paint.png` clearcoat range (`0.38..0.63`, zero cow spots), replaced orthogonal grid in `T_Nrm_Concrete.png` (`seam x=1.12 y=0.92`, `normal_strength=0.18`), added border-damped organic wobble to `T_Nrm_StoneWall.png` (`seam x=1.20 y=0.98`, `normal_strength=0.35`).
  - **Batch C (Blender FBXs):** Separated `Mat_ReflectorAmber` (passive fork reflector), `Mat_BikeMat` (matte rubber garage mat), `Mat_Rotor` → `M_RotorSteel`; slimmed/shifted `Swingarm_L` outboard (`y=0.125, r=0.015`) with chain/sprocket inboard at `y=0.096` (clears `Shock_L` at `0.145`); aligned `KneePad`, `Crest` (`MYCLASSIC 350`), and `FuelCap` mathematically to the tank surface; trimmed headlamp brow hood (`70°..110°`); raised `Mir_BarEndBlack` to `z=+0.05` (exact `StockTouring` grip match); tucked rider `Arm` inside `Shoulders` with deltoid caps + collar/zipper/belt + matte neck + visor pivot discs + slim `HelmetStripe` + lifted `Boot`/`BootCuff` (`+20 mm`, `+12 mm` radial clearance); biased `SM_GhatGrassClump` normals upward (`nz>=0.85`); added corrugated roof ridges to `SM_ChaiTapri`. Re-baked `T_AO_Classic350_Base.png` (`avg=0.727`).
  - **Batch A (C++ & tests):** Fixed inverted `SuspensionPitch` braking wheelie (`Atan2(RearTravelM - FrontTravelM, WheelbaseM)`), added empty-fuel power cutoff, cleared brakes & froze steering on lowside, blocked walk-back while front-braking, added ground re-trace on `ResetFromLowside()`, wired `EmissiveScale` MIDs (headlamp/signals/brake flare), fixed Garage/Monsoon sticky headlamp & night `SkyLight` moonlight (`0.14`), tuned headlamp to `1600 lm`, offset HUD (`PY=56, alpha=0.92`) with `W/S/A/D`/`Space` hints & `5%` idle RPM floor, and added 10 static regression assertions in `tests/validate_catalog.py`.
  - **Batch D (UE assets & flags):** Enabled `auto_generate_collision=True` on `SM_Classic350_Base`, `complex_collision=True` on `SM_ChaiTapri`, `used_with_instanced_static_meshes=True` on `M_Trunk`/`M_Leaves`/`M_LeavesDark`/`M_BasaltRock` (eliminating all 4 packaged-build warnings), isolated `M_BasaltRock` from brick mortar, tuned `M_Tire` (`0.014,0.014,0.016`), `M_Jacket` (espresso leather + normal/roughness), `M_Jeans` (dark indigo), `M_LateriteShoulder`, `M_Leaves` transmission, and `tyre_tracks` (`-0.34` darkening / `-0.24` roughness); added `RoadEndBarrier` at `x=462 m`; shared `SOCKETS_CM` and chained `scatter_ghats_foliage()` inside `setup_western_ghats_ue.py`.
- **Known UE 5.4 engine quirk:** `WorldPartitionHLODsBuilder` asserts (`Levels mismatch ... _InstanceOf_/Engine/Maps/Templates/OpenWorld`) on template-cloned maps; HUD offset clears the dev-only HLOD banner cleanly.
- **Verified:** `Build.bat` `7/7` (`3.22 s`, 0 errors/warnings); `tests/validate_catalog.py` passed (all 10 Round 5 assertions); DX12 captures (`r5_garage.png`, `r5_ghats_side.png`, `r5_ghats_front.png`, `r5_monsoon.png`, `r5_night.png`) with **0** SM6 shader/ISM/spline/Python errors.

## D-044: Post-297b48a 5-round audit fixes (berm, tire-sink, physics, HLOD strip, closed rider, sprocket, tank, dry asphalt)
- **Context:** Ran 5 adversarial critique ↔ validation rounds on 3 post-`297b48a` PIE screenshots (`SS1` 25–30° edge wheelie on `GRS`, `SS2` Marsh Grey cream clip + d20 boulder + Ape Hanger hand miss/mirror float, `SS3` floating front tire + horizon paper-ribbon tears + glowing mint-green `RearSprocket` + dark rider torso wedge + stale HLOD banner). Round 5 caught a runtime roughness clobber in `GhatRoadActor::SetWetness()` (`0.70/0.90` overwriting `M_Asphalt` `0.82/0.96` on `BeginPlay()`).
- **Decision:**
  - **Batch A (terrain & HLODs):** `generate_ghat_heightmap.py` keeps `505×505` for macro FBM only and evaluates the road corridor (`dist < 28 m`) at full `2017×2017` (`1.0 m`) via `_nearest_road()` exclusively, with an asymmetric berm (`rz - 0.06 m` flush on unguarded `-Y` hillside at `dy=4.90 m`, `<= rz - 0.48 m` on parapet-guarded `+Y` valley), softer `ridge_shape` power (`1.25`), and `120 m` border taper. `apply_ghats_landscape_ue.py` loads all WP actor descriptors (`WorldPartitionBlueprintLibrary.load_actors`) before heightmap import/tree reseat and strips stale HLODs. Removed all **64** stale `WorldPartitionHLOD` `.uasset` files from `Content/__ExternalActors__/Maps/L_WesternGhats/` (`hlod_descs=0`, `103` non-HLOD external actor files remain).
  - **Batch B (Blender FBXs):** `generate_classic350_fbx.py` closes `Torso` and `Arm_R`/`Arm_L` (`open_edges=0`), tucks `Torso` inside `Shoulders`, smooths `Deltoid`/`BootCuff`, aligns `Zipper`/`Belt` to torso pitch, tapers `HelmetStripe`, and exports 3 handlebar-matched rider meshes (`SM_Rider_Classic`, `SM_Rider_Ape`, `SM_Rider_Cafe`). Replaced hard tank tuck `if` with shared smoothstep `tank_surface_y(x_local, z_local)` (keeps `Mat_Tank` slot `0`). Replaced smooth chrome `RearSprocket` with 36-tooth oiled steel `Mat_Sprocket` + gunmetal `Mat_Chain`, raised `ChainGuardCurved` (`z=0.470/0.452`), raised `CenterStand`/`SideStand`. `generate_ghat_assets_fbx.py` adds continuous valley curb tie-bar reusing `Mat_CurbDark` and makes `SM_GhatBoulder` `subdiv=3` smooth (`320` tris).
  - **Batch C (C++ & tests):** `BikePawn.h/.cpp` adds `RiderMassKg=75.0f`, `RotationalInertiaFactor=1.15f`, `CdA=0.50f` (factory Classic 350 accel & `116 km/h` `Vmax`), clamps `SuspensionPitch` to `[-1.5°, +1.5°]`, applies symmetric `69.5 * abs(sin(CurrentPitchDeg - SlopePitchDeg))` ground bias, slew-limits `SlopePitchDeg` on steps `> 35 cm`, moves with `Hit.Normal` wall-slide before rotating, adds `UpdateMirrorAttachment()` 6-combo matrix, and swaps `RiderMesh` per handlebar. `GhatRoadActor.cpp` updates `SetWetness()` dry endpoints to `0.82f / 0.96f`. `GarageHUD.cpp` moves to `PY=68, alpha=0.94` and shows `R`/`P` angles. Added 8 new regression assertions in `tests/validate_catalog.py`.
  - **Batch D (UE materials & scatter):** `import_classic350_meshes_ue.py` creates `M_Sprocket`/`M_Chain`, tunes `M_Tank_SignalsMarshGrey (0.19, 0.18, 0.135, met=0.05, rgh=0.38..0.48)`, `M_Aluminum (0.46, 0.48, 0.51, met=0.86, rgh=0.34)`, `M_Jacket (0.016, 0.010, 0.007)`, assigns all 3 riders, and rewires `rider_mesh_{stock,ape,cafe}` on `BP_Classic350` CDO. `surface_noise_ue.py` caps dry `tyre_tracks` roughness deduction at `-0.08`. `scatter_ghats_foliage_ue.py` loads WP descriptors before tracing and expands to **1,178 props** on the same 4 ISM draw calls (adding distant ridge band `145..520 m` and roadside grass `5.2..32 m`).
- **Verified:** `Build.bat` `8/8` (`13.07 s`, 0 errors/warnings); Blender FBX topology audit (`open_edges=0` on all 3 riders, `slot0=Mat_Tank`, `Boulder tris=320 smooth=True`); `DX12_STATE hlod_descs=0 scatter_total=1178`; 5 DX12 captures (`fix_garage_marsh.png`, `fix_ghats_marsh_side.png`, `fix_ghats_left_cu.png`, `fix_ghats_rear.png`, `fix_ghats_sun_glare.png`) with **0** SM6 shader/HLOD/ISM/spline/Python errors; `tests/validate_catalog.py` passed.

## D-045: Horn, Chai Tapri refuel pit stop, speedbreakers, monsoon rain overlay, manual clutch & Hunter 350 spec
- **Context:** User requested continuing down the remaining roadmap after `49e82f1`.
- **Decision:**
  - **Horn (`F`):** Generated a speaker-safe dual-tone `.wav` (`392 + 494 Hz`, gentle 2nd harmonics, `peak <= 0.35`, zero clipping/overdrive per `myclassic-checks #11`) via `scripts/generate_horn_wav.py`, imported as `SFX_Classic350_Horn`, and wired to `ABikePawn::HornSound` (`BP_Classic350`).
  - **Chai Tapri pit stop (`P`):** Cached `ChaiTapri` actor once per level load (with world-coord fallback `(17200, 620, 858)`), showing HUD prompt within `14 m` at `< 12 km/h`; pressing `P` refills `FuelLiters` to `13.0 L` with a `2.0 s` toast.
  - **Speedbreakers (`GhatRoadActor.cpp`):** Spawned 3 yellow-striped spline-aligned humps (`s=95, 235, 365 m`) reusing `/Engine/BasicShapes/Cube` (`1.1 m × 7.4 m × 0.18 m`, `~7.5 cm` exposed) with `BlockAll` so existing dual-wheel raycasts ride over them with zero extra assets or math.
  - **Monsoon rain overlay (`GarageHUD.cpp`):** Drew `110` speed/lean-tilted diagonal `UCanvas` rain streaks when `bMonsoonEnabled && !bGarageMode` (zero VRAM/shader cost).
  - **Manual clutch (`LeftShift`):** Disengages `DriveForceN` and lets `EngineRpm` free-rev with throttle while held (`CL` tag on HUD).
  - **Multi-bike catalog (`Data/hunter_350.json`):** Added Royal Enfield Hunter 350 (`181 kg`, `27 Nm`, `20.2 bhp`, `16` parts) and upgraded `tests/validate_catalog.py` to validate every `Data/*.json`.
  - **Note on exhaust recordings:** Did not fabricate an aggressive procedural exhaust loop (per `myclassic-checks #11`); real CC0 single-cylinder exhaust `.wav` clips remain queued when sourced cleanly.

## D-046: Checklist P1 pass — torque curve bug fix, 120 Hz accumulator, input ramping, recover-to-road, chase cam probe, MIT/asset clarity
- **Context:** Audited `myclassic_100_checklist.md` starting with baseline `#92` (MSVC `14.38` build) and `#93` (`tests/validate_catalog.py`). Item `#1` caught a real physics bug: `EvaluateEngineTorqueNm()` used `1.0 - 0.34 * t^2`, producing only `17.58 bhp` at `6,100 RPM` (`-13%` short of factory `20.2 bhp`).
- **Decision:**
  - **#1:** Changed falloff coefficient `0.34f -> 0.18f` (`@4,000 RPM = 27.00 Nm`, `@6,100 RPM = 23.57 Nm / 20.19 bhp`, redline `6,500`).
  - **#15:** Wrapped `BikePawn::Tick()` physics inside a fixed `120 Hz` (`1/120 s`) accumulator (`StepPhysics(Dt)`) for identical behavior at `30`, `60`, and `120 FPS` (verified `0–60 = 5.90/5.93/5.94 s`, `0–100 = 18.00/18.03/18.05 s`, `Vmax = 112.9/112.9/112.8 km/h`).
  - **#16:** Added `ThrottleRampTimeSec = 0.22f` and `SteerRampTimeSec = 0.18f` (`RampedThrottle`/`RampedSteer` via `FInterpConstantTo`); brakes remain ramped at `3.8/s` & `4.5/s`.
  - **#19:** Added `RecoverRoad=BackSpace` + fall-off-map rescue (`Z < -15000 cm`) calling `ReturnToNearestRoad()` via `AGhatRoadActor::GetClosestRoadTransform()`.
  - **#20:** Added `ChaseCamTerrain` line trace inside `BikePawn::Tick()` pulling `SpringArm->TargetArmLength` inward over hills while respecting `UserTargetArmLength` and never collapsing on the bike mesh.
  - **#97:** Clarified MIT code license vs separate CC0/CC-BY asset licenses (`CREDITS.md`) and unofficial fan project status in `README.md`.
  - **#45 baseline logged:** `60–0 km/h`: `20.47 m` (ABS ON) / `19.34 m` (ABS OFF); `80–0 km/h`: `35.19 m` (ABS ON).
- **Verified:** `Build.bat` `9/9` (`19.03 s`, 0 errors/warnings); `tests/validate_catalog.py` passed with new torque/P1 guards.

## D-047: Pause menu (`Esc`), Controls screen, UE C++ automation tests, null-world guard & Git LFS rules
- **Context:** Executed next P1 checklist batch (`#25`, `#30`, `#78`, `#79`, `#83` scaling, `#95`). Running `MyClassic.Mods.IncompatibleRejected` headlessly caught a real null-`UWorld` crash in `ABikePawn::EquipPart()`/`RemovePart()` when calling `GetGameInstance()` without checking `GetWorld()`.
- **Decision:**
  - **`#78/#79` Pause Menu & Controls Screen (`GarageHUD.cpp`, `BikePawn.h/.cpp`):** Added `PauseMenu=Escape` (`bExecuteWhenPaused=true`), `ABikePawn::SetPaused()` calling `UGameplayStatics::SetGamePaused()`, and centered resolution-scaled (`UIScale = Clamp(SizeY/720, 1, 2)`) `UCanvas` Pause (`RESUME`, `CONTROLS`, `GARAGE MAP`/`RIDE GHATS`, `QUIT`) and 15-row Controls panels. Kept `UCanvas` for zero-asset minimalism.
  - **`#30/#25` UE C++ Automation Tests (`MyClassicAutomationTests.h/.cpp`):** Added 3 tests (`TorqueCurve`, `IncompatibleRejected`, `LowSpeedAndFixedStep`), guarded `GetWorld()` before `GetGameInstance()` in `EquipPart()`/`RemovePart()`, and ran them headlessly via `UnrealEditor-Cmd.exe`.
  - **`#95` Git hygiene:** Added `Art/*/preview_*.png`, `.env`, `*.pem`, `*.key` to `.gitignore` and created `.gitattributes` with Git LFS patterns for `.uasset`, `.umap`, `.fbx`, `.png`, `.wav`, `.hdr`.
- **Verified:** `Build.bat` `4/4` (`4.21 s`, 0 errors/warnings); `tests/validate_catalog.py` passed (`5 C++ pairs`); `MyClassic_AutoTests2.log`: **3/3 `Result={Success}`**.

## D-048: Non-spatialized ExhaustAudio & audio diagnostic logs
- **Context:** User reported no sound in game; audit confirmed `GM_MyClassic` spawns `BP_Classic350`, both SoundWaves are valid (`SFX_Classic350_Idle`: `5.95 s, looping=True, peak=0.75`; `SFX_Classic350_Horn`: `0.55 s, peak=0.31`), and `XAudio2` opened `Speakers (JBL Flip 5)`.
- **Decision:** Set `ExhaustAudio->bAllowSpatialization = false`, `bOverridePriority = true`, `Priority = 10.0f`, `VolumeMultiplier = 1.0f`; skipped redundant `SetSound()` calls when the sound matches; bumped horn gain `0.70f -> 0.85f`; added `LogTemp` confirmation lines in `ApplyBikeSpec()` (`playing=%d`) and `SoundHorn()`.
- **Verified:** `Build.bat` `4/4` (`8.78 s`, 0 errors/warnings); `tests/validate_catalog.py` passed; UE automation suite clean.

## D-049: P1 verification batch (`#5–8, #22–23, #26, #32, #76, #83`) + head-on barrier stop (`#44`) + `#98` trademark risk notes
- **Context:** Executed next P1 checklist batch to close automated physics/catalog/UI-scaling checks and harden top-speed barrier collisions.
- **Decision:**
  - **`#44`:** Zeroed forward `CurrentSpeedMps` / `LongAccelMps2` on head-on impacts (`Dot(HorizForward, MoveHit.Normal) < -0.5f`) inside `BikePawn::StepPhysics()`. *(Note: the 23 placed `GhatTree_*` actors still have `NO_COLLISION`, so `#44` stays unticked until trunk collision is enabled in `L_WesternGhats`.)*
  - **`#83`:** Applied `UIScale = Clamp(SizeY / 720.0f, 1.0f, 2.0f)` to Garage Builder and Ride HUD panels in `GarageHUD.cpp` (Pause & Controls already scaled).
  - **`#5–8, #22, #32`:** Added `MyClassic.Physics.BrakesAbsAndWheelSpin` to `MyClassicAutomationTests.cpp`.
  - **`#23, #26`:** Audited all 27 `DA_Part_*` assets across 12 slots (`missing_assets=[]`) and confirmed `UMyClassicGameInstance::SavedPartIds`.
  - **`#98` Trademark & likeness risk list (unticked for user decision):**
    1. Bike/model names in `Data/*.json`, `README.md`, `plan.md`: *"Royal Enfield"*, *"Classic 350"*, *"Hunter 350"*, *"Signals Marsh Grey"*, *"Halcyon Black"*, *"Stealth Black"*.
    2. Aftermarket brand/part names: *"Red Rooster Polestar Pro"*, *"AEW TE-101"*, *"Zana"*, *"Airfly"*.
    3. Tank crest script: uses original `"MYCLASSIC 350"` (no RE winged logo), but photo-traced silhouette in `preview_overlay.png` closely matches the J-series Classic 350 (keep `preview_*.png` gitignored).
    4. Audio source: `SFX_Classic350_Idle.wav` is CC BY 4.0 (attribution kept in `CREDITS.md`).
- **Verified:** `Build.bat` `6/6` (`6.22 s`, 0 errors/warnings); `tests/validate_catalog.py` passed; `MyClassic_P1Batch2.log`: **4/4 `Result={Success}`**; `MyClassic_Audit2326.log`: `parts=27 slots=12 missing_assets=[]`.

## D-050: Tree trunk collisions (`#44`), INI persistence (`#27`), stock reset (`#28`), part deltas (`#29`), HUD extras toggle (`#77`)
- **Decision:**
  - **`#44`:** Added `ensure_tree_trunk_collisions()` to `scripts/apply_ghats_landscape_ue.py` spawning `23` slim hidden `BlockAll` cylinders (`GhatTreeTrunkCol_*`, scale `0.55 × 0.55 × 3.6`) around near-road `GhatTree_*` actors in `L_WesternGhats` (no canopy box).
  - **`#27`:** Added `Source/MyClassic/MyClassicGameInstance.cpp` using `GConfig` (`Saved/MyClassicUser.ini`) to persist `SavedPartIds`, `MotionBlur`, `TimeOfDay`, `Monsoon`, `Headlamp`, and `ShowTelemetryExtras` across restarts (auto-loaded in `Init()`).
  - **`#28/#29`:** Added `ABikePawn::RestoreStockBuild()` (`RESTORE STOCK` button in Garage Builder) and `GetEquippedPartDeltaText()` (inline `[+X.XNm -X.Xkg]` per row).
  - **`#77`:** Added `ABikePawn::ToggleTelemetryExtras()` (`HUD EXTRAS: ON/OFF` in Pause Menu) hiding grip bar, lean/pitch, brake & ABS tags while keeping speed, gear `N`, RPM, and fuel visible.
- **Verified:** `Build.bat` `10/10` (`9.20 s`, 0 errors/warnings); `tests/validate_catalog.py` passed (`6 C++ pairs`); `MyClassic_P2Batch.log`: **5/5 `Result={Success}`**; `MyClassic_TreeCols.log`: `TREE_TRUNK_COLS created=23`.

## D-051: First Win64 packaged build (`#91`), `"Landscape"` runtime module fix, `#42/#43/#90` audits
- **Context:** First `RunUAT BuildCookRun` Win64 standalone build failed compiling `BikePawn.cpp` (`LandscapeProxy.h`) and `GhatRoadActor.gen.cpp` (`ALandscape`) because `"Landscape"` lived inside `if (Target.bBuildEditor)` in `MyClassic.Build.cs`.
- **Decision:** Moved `"Landscape"` to `PublicDependencyModuleNames` (keeping `"Foliage"` and `"ImageWrapper"` editor-only). Re-ran `BuildCookRun` (`Win64 Development`, `-cook -allmaps -stage -pak -archive`).
- **Verified:**
  - `BuildCookRun`: **`BUILD SUCCESSFUL` (`ExitCode=0`, `2m 35s`, `587` packages, `155.68 MB` Oodle pak)** archived to `C:\Users\supar\.gemini\antigravity\scratch\myclassic_packaged`.
  - `#42` (`MyClassic_P1_42_43_90.log`): `spawn_z=190.0 deck_z=89.5 clearance_cm=100.5`.
  - `#43` (`MyClassic_P1_42_43_90.log`, `MyClassic_SpikeScan.log`): `242` samples, `len_m=485.9`, `gaps=0`, zero spikes on rideable road (`s=2.0..484 m`; single `56.5 cm` step is behind start edge `s=0.0->2.0 m`).
  - `#90`: `round_trips=10/10`, 0 errors.

## D-052: `#24` mesh fixes recooked, `#62` idle FFT check, and `#84–86/#91` standalone 1080p baseline harness
- **Context:** User requested completing all remaining P1 items (`#45, #62, #84, #85, #86, #91, #98`).
- **Decision:**
  - Recooked `MyClassic.exe` (`23.33 s`, `ExitCode=0`, `587` packages, `155.68 MB` Oodle pak) to include commit `8f210fd` (`#24` seat piping + bash plate lugs).
  - Added `scripts/run_p1_perf_check.ps1` (launches packaged `MyClassic.exe`, samples `nvidia-smi` VRAM + game process RAM every second, parses UE CSV `FrameTime` without failing on duplicate columns).
  - **`#45` proposed targets (awaiting user sign-off; baseline from `D-046`):**
    - `0–60 km/h`: **5.93 s** (target `5.5–6.5 s`)
    - `0–100 km/h`: **18.03 s** (target `17–19 s`)
    - Top speed: **112.9 km/h** (target `110–115 km/h`)
    - `60–0 km/h` braking: **20.47 m** ABS ON / **19.34 m** ABS OFF (target `<= 22 m`)
- **Verified (RTX 4060 Laptop 8 GB, 1920×1080 DX12 SM6 Lumen, `L_WesternGhats`, windowed):**
  - 45 s run (`Profile(20261229_163429).csv`, `4,754` steady frames): **`118.9 FPS` avg** (`8.41 ms`), **`103.3 FPS` 1% low** (`9.68 ms`), `PhysicalUsedMB`: `1,491.5 / 1,494.1 MB` (`+2.6 MB`), `GameThread`: `1.47 ms`, `RenderThread`: `8.14 ms`.
  - 20 s run (`Profile(20261229_163654).csv`, `1,939` steady frames): **`117.9 FPS` avg**, **`100.2 FPS` 1% low**, **Peak VRAM: `2,869 MB`** (`< 7,168 MB`), `Crashed: False`.
  - Full `L_Garage` 15 s run (`Profile(20261229_164054).csv`, `1,423` frames): **`120.1 FPS` avg**, **`101.8 FPS` 1% low**, Peak VRAM **`2,831 MB`**, Max RAM **`1,129.9 MB`**, `Crashed: False`.
  - Full 5-min `L_WesternGhats` run (`Profile(20261229_164112).csv`, `35,198` frames): **`118.8 FPS` avg**, **`106.7 FPS` 1% low**, Peak VRAM **`2,869 MB`**, `PhysicalUsedMB`: `1,078.0 -> 1,178.3 -> 1,160.7 MB` (max `1,181.1 MB`, flat after warmup), `Crashed: False`.
  - Standalone log: `Audio ApplyBikeSpec: sound=SFX_Classic350_Idle playing=1`, 0 crashes / 0 missing assets / 0 shader compile errors.
  - `#62` WAV/FFT audit (`SFX_Classic350_Idle.wav`): `44.1 kHz, 5.95 s, peak=-2.5 dBFS, rms=-16.7 dBFS, DC=0.00000, clipped=0, seam_jump=0.0009, 2–6 kHz harshness=0.0%` (`99.2%` energy `< 250 Hz`).
  - Kept `#45, #62, #84, #85, #86, #91, #98` **unticked** honestly until user confirms ears, targets, full 5/30-min ridden runs, standalone check, and trademark decision.

## D-053: P2 batch — manual clutch/stall/restart, gamepad, turn indicators, high/low beam, settings, graphics presets, `CONTRIBUTING.md`
- **Decision:**
  - **`#12/#13` Manual clutch biting point & stall/restart (`BikePawn.h/.cpp`):** Smooth `ClutchEngage` (`0.25..0.70` biting zone) scaling drive & engine braking; optional `CLUTCH MODE: AUTO/MANUAL` persisted in `MyClassicUser.ini`; stalls below `1.8 m/s` in gear with clutch released and no throttle; restart with `I` (`Starter`) in neutral/clutch-in.
  - **`#17` Analog gamepad (`Config/DefaultInput.ini`):** Right/Left triggers for throttle/rear brake, Left stick X for steering, Right stick for camera, `A`/Cross front brake, bumpers shift, Menu pause.
  - **`#35` Turn indicators (`Z`/`X`):** `0.42 s` blink pulsing `SignalAmberMID` + Ride HUD `<<<` / `>>>` arrows.
  - **`#54` Headlamp High/Low beam (`H`):** 3-state `OFF -> LOW (1600 lm, -8°, 45 m) -> HIGH (3800 lm, -2.5°, 110 m)`.
  - **`#36/#89` Settings & graphics presets (`GarageHUD`, `MyClassicGameInstance`):** Pause → `SETTINGS` panel with `km/h / mph`, steering sensitivity (`0.5–2.0x`), camera distance (`180–650 cm`), clutch mode, graphics preset (`LOW/MED/HIGH` via `UGameUserSettings::SetOverallScalabilityLevel`), and HUD extras toggle — all persisted in `Saved/MyClassicUser.ini`.
  - **`#100` `CONTRIBUTING.md`:** Setup (UE 5.4.4, MSVC `14.38`), test commands, adding bikes/mods, licensing & audio hygiene; linked from `README.md`.
- **Verified:** `Build.bat MyClassicEditor` **11/11** (`10.66 s`, 0 errors/warnings); `tests/validate_catalog.py` passed; UE automation suite (`MyClassic_P2AutoTests.log`): **6/6 `Result={Success}`** (including new `MyClassic.Physics.P2DriveSystems` verifying `#3, #4, #9, #10, #11, #12, #13, #35, #36, #49, #54, #89`).

## D-054: Kilometre stones, speedbreaker warning signs (`#47`), spline minimap (`#82`), importer idempotency (`#94`)
- **Decision:**
  - **`#47` (`GhatRoadActor.cpp`):** Spawned Indian-highway kilometre stones every `100 m` (white base + yellow crown, `+4.75 m` shoulder) and yellow diamond warning signs (`Roll=45°`) `14 m` ahead of each speedbreaker (`s = 81, 221, 351 m`), reusing `/Engine/BasicShapes/Cube` + `M_EdgeWhite`/`M_CenterYellow` with zero new binary assets.
  - **`#82` (`GhatRoadActor::GetRoadPoints2D`, `GarageHUD.cpp`):** Added top-right `148×148 px` `UCanvas` minimap in `L_WesternGhats` drawing the 32-point road spline polyline, gold player dot, and heading tick (zero VRAM/render target cost).
  - **`#94`:** Verified `scripts/import_catalog_ue.py` twice headlessly against `/Game/Bikes/classic_350/Parts` (`AUDIT_94 before=27 after1=27 after2=27`, `AUDIT_94_PASS idempotent=True`).
- **Verified:** `Build.bat MyClassicEditor` **7/7** (`6.76 s`, 0 errors/warnings); `MyClassic_Audit94.log`: `AUDIT_94_PASS`.

## D-055: P2 Batch A & B — volume sliders, wet gravel/grass grip, speedbreaker kick, wheel suspension travel & world audits
- **Decision:**
  - **`#69` Audio volumes (`MyClassicGameInstance`, `BikePawn`, `GarageHUD`):** Added `EngineVolume`, `EffectsVolume`, and `AmbienceVolume` (`0.0–1.0`, persisted in `MyClassicUser.ini`) wired to `ExhaustAudio->SetVolumeMultiplier()`, `SoundHorn()`, and Pause → `SETTINGS` `-/+` rows.
  - **`#57` Wet gravel & grass grip bug fix (`BikePawn::ComputeSurfaceGripMu`):** Previously only asphalt lost grip in monsoon rain. Now rain strictly lowers grip on **all** surfaces: asphalt `0.90 → 0.621`, gravel `0.72 → 0.585`, grass `0.576 → 0.459`.
  - **`#48` Speedbreaker kick (`BikePawn::StepPhysics`):** Detects abrupt road steps (`2.5–18 cm`) at `> 4 m/s`, applying suspension pitch kick and mild `0.965×` speed scrub.
  - **`#34` Visible wheel travel (`BikePawn::StepPhysics`):** Applies `LastFrontTravelM` (`±65 mm`) and `LastRearTravelM` (`±45 mm`) directly to `FrontWheel`/`RearWheel` relative Z.
- **Verified:**
  - `Build.bat MyClassicEditor` **10/10** (`12.12 s`, 0 errors/warnings); `tests/validate_catalog.py` passed.
  - UE automation suite (`MyClassic_BatchAAutoTests.log`): **6/6 `Result={Success}`** (extended `P2DriveSystems` with `#57` & `#69`).
  - Headless world/material audits (`MyClassic_BatchBAudit.log`, `MyClassic_Audit4050b.log`):
    - `#40`: `M_Tank_HalcyonBlack` (roughness LERP), `M_SeatBlack` & `M_EngineBlack` (normal + roughness), `M_Asphalt` (normal + clamped roughness).
    - `#46`: `road_len_m=485.9`, `samples=61`, `pokes=0`, `holes=0`, `has_landscape=True`.
    - `#50`: `trees=23`, `blocked_lt_4_2m=0`, `min_dist_m=5.41 m`.
    - `#58`: Fog transmittance at 80 m = `0.468–0.738` across all 5 time-of-day presets.
    - `#60`: EV locked `0.80–1.40` (ghats) & `1.00–1.00` (garage).
    - `#66`: `SFX_Classic350_Horn` valid (`0.55 s`), bound to `F`.
    - `#88`: `ism_components=4`, `total_instances=1178`.

## D-056: P2/P3 polish slice — smooth time-of-day lerp (`#53`), cockpit view (`#21`), downshift judder (`#14`), crash feedback (`#73`), checkpoints (`#74`), tutorial (`#80`), spec audit (`#31`)
- **Decision:**
  - **`#53` (`BikePawn::ApplyAtmosphere(Alpha)`):** Replaced instant sun/sky/fog/exposure/grading/wetness snaps with smooth per-frame lerp (`Alpha = DeltaTime * 1.4f`).
  - **`#21` (`V` key, `ToggleCameraView`):** Switches between chase cam and cockpit view (`TargetArmLength = 0`, `SocketOffset = (6, 0, 134)`), hiding `RiderMesh` so handlebar/mirrors stay clear.
  - **`#14` (`ShiftDown`):** Rough downshift without clutch/rev-match (`Speed > 5 m/s`, `RampedThrottle < 0.15`) triggers `0.35 s` rear-wheel drag pulse & `±0.55°` pitch chatter.
  - **`#73` (`StepPhysics`):** Speed-based head-on impact consequences (`< 20 km/h` soft stop; `20–50 km/h` `BUMP @ XX km/h` flash + kick; `>= 50 km/h` `CRASH @ XX km/h` lowside reset).
  - **`#74` (`K` key, `GhatRoadActor::GetDistanceAlongRoadM`):** Auto-timed 4-checkpoint ghat run (`s = 100, 200, 300, 400 m`) with persisted `BestCheckpointTimeSec`.
  - **`#80` (`Enter` key or `30 m` ridden):** Dismissible first-ride hint bar persisted via `bTutorialSeen`.
  - **`#31` Classic 350 dimensions vs factory spec (Blender FBX audit):** Length `2,162 mm` (`2,145`, `+0.8%`), width `796 mm` (`785`, `+1.4%`), height no-mirrors `1,159 mm` (`1,090`), wheelbase `1,390 mm` (`1,390`, exact), seat dip/lip `826 / 840 mm` (`805`), base clearance `203 mm` (`170`).
  - **`#52` / `#59` / `#61`:** Verified Chai Tapri refuel (`P` -> `13.0 L`), Virtual Shadow Maps (`r.Shadow.Virtual.Enable=1`), and Motion Blur (`0.3`, `Max 2%`, `Target 60`, off in garage, `M` toggle).
- **Verified:** `Build.bat MyClassicEditor` **13/13** (`23.66 s`, 0 errors/warnings); `tests/validate_catalog.py` passed; UE automation suite (`MyClassic_P3AutoTests.log`): **6/6 `Result={Success}`**.

## D-057: Split steerable front forks (`#33`)
- **Decision:** Extracted `build_front_fork()` in `scripts/generate_classic350_fbx.py` exporting `SM_Classic350_FrontFork.fbx` pivoted at the steering stem `(0.39, 0.0, 0.90)` (containing nacelle, yokes, speedo pod, fork tubes/shrouds/gaiters/reflectors, front indicators, front fender, caliper, and front brake hose; removed duplicates from `SM_Classic350_Base.fbx`). Added `SteeringPivot` (`(39, 0, 90) cm`) and `FrontForkMesh` (`FrontForkStaticMesh` wired on `BP_Classic350` CDO) in `ABikePawn`. Steering slots (`Handlebar`, `Mirrors`, `Headlamp`, `Windshield`, `FrontWheel`) and `HeadlampLight` attach to `SteeringPivot` with dynamic socket-relative offsets so wheel spin/compression (`#34`) and mirror combo matrices stay intact. Added `ForkSignalAmberMID` so front turn indicators blink in sync with rear.
- **Verified:** Both `SM_Classic350_Base` and `SM_Classic350_FrontFork` `open_edges=0`; turned `+18°` preview (`p2_33_fork_turned.png`) clean; `Build.bat MyClassicEditor` **8/8** (`16.59 s`, 0 errors); `MyClassic_ImportFork.log`: `IMPORT_FORK_OK cdo_wired=True`; UE automation suite (`MyClassic_ForkTests.log`): **6/6 `Result={Success}`**.

## D-058: Left-hand Indian traffic, yielding & roadside animals (`#70–72`)
- **Decision:** Added spline-driven `FTrafficUnit` simulation directly inside `AGhatRoadActor` (`PrimaryActorTick.bCanEverTick = true`), reusing `/Engine/BasicShapes/Cube` + already-cooked materials (`M_CenterYellow`, `M_EdgeWhite`, `M_StudioWood`, `M_ToolRed`) with `BlockAll` collision and zero new binary assets (`shortcut:` until CC0 vehicle/animal meshes are imported):
  - **#70:** Indian left-hand traffic (`GetTrafficLaneSign(+1) = -1` left, `(-1) = +1` oncoming): auto-rickshaw (`s=130 m`), car (`s=240 m`), cargo truck (`s=315 m`), state bus (`s=410 m`).
  - **#71:** Smooth braking/stopping ahead of player, slower vehicles, or animals in the same lane.
  - **#72:** Roadside cow (`s=165 m`) & dog (`s=295 m`) with `IsAnimalHazardAhead(BikePos, 45 m)` driving a centered amber `CAUTION: ANIMAL ON ROAD AHEAD` Ride HUD pill.
- **Verified:** `BuildCookRun` **`64.99 s`** (`ExitCode=0`); **6/6** UE C++ automation tests PASS (`MyClassic_TrafficTests.log`); live `MyClassic.exe`: `GhatRoad BeginPlay: segs=49 s10_hit=1 dz=-0.0`, `GhatTraffic BeginPlay: spawned=6`, `Audio ApplyBikeSpec: sound=SFX_Classic350_Idle playing=1`; `tests/validate_catalog.py` passed.
