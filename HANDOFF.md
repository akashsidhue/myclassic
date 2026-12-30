# myclassic — Session Handoff

## 1. Goal, Constraints & Preferences
- **Goal:** Open-source (MIT code), non-monetized 3D Royal Enfield Classic 350 simulator & modular mod game in **UE 5.4.4** (`L_Garage` + `L_WesternGhats` + `L_CrashTest`).
- **User profile:** Solo beginner. **Ponytail style** (`full` default): smallest complete change, concise plain-English reply ending with `Skipped:` / `Risks:`.
- **Automation preference:** User does **no** manual 3D modelling, rigging, or audio recording. Automate everything; ask only for logins, licence calls, or listening/riding sign-off.
- **Deferred:** Gamepad (`#17`, `F14`) is deferred — skip and leave unticked.
- **Rules:** CC0 / CC BY assets only (no NC/ND/SA/Pixabay/rips), credited in `CREDITS.md`, binaries in Git LFS (`.gitattributes`). Non-graphic crashes (zero blood/injury). Keep `>= 60 FPS` (`1% low >= 45`) and `< 7 GB` VRAM at 1080p on RTX 4060 Laptop (8 GB VRAM, 16 GB RAM). Visual-only polish must not alter physics. Never commit to profile repo `akashsidhue/akashsidhue`.

## 2. Git & Build State (verified on disk)
- **Repo:** `C:\Users\supar\.gemini\antigravity\scratch\myclassic` (`https://github.com/akashsidhue/myclassic.git`)
- **Branch:** `main` (tracking `origin/main`)
- **Latest pushed commit:** `98a3ee3` (`fix(visuals): paint flat road dashes, soften cracks, B&Y parapets, close neck, lock grip IK, pannier rack & minimal HUD`)
- **Recent commits:** `52a87d1` (CC0 Poly Haven ghats), `6810bf9` (male MPFB rider + helmet), `6d25f7b` (14 visual fixes), `55f9fcc` (MPFB rider + IK + ragdoll), `4e9f3f1` (multi-layer audio + CREDITS).
- **Uncommitted before handoff:** Only untracked `.planning/`, `GRAPH_REPORT.md`, `graph.html`, `graph.json`, `graphify-out/` (keep untracked; do not commit).
- **Safety nets (do not delete):** branch `backup/pre-lfs`, `stash@{0}`.
- **Packaged build:** `C:\Users\supar\.gemini\antigravity\scratch\myclassic_packaged\Windows\MyClassic.exe` (launcher `153,600 B`, `188.65 MB` Oodle pak, `679` packages, built `2026-12-30 11:39:12`).
- **Desktop shortcut:** `C:\Users\supar\OneDrive\Desktop\MyClassic.lnk`
- **Saved docs in repo:** `docs/myclassic_100_checklist.md`, `docs/myclassic_feel_checklist.md`, `docs/antigravity_audio_and_rider.md`.
- **Tools:** UE `5.4.4` (`C:\Users\supar\Epic Games\UE_5.4`), Blender `5.3.1` (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`), MSVC `14.38.33130` pinned via `%APPDATA%\Unreal Engine\UnrealBuildTool\BuildConfiguration.xml`.

## 3. Exact Build, Test, Package & Run Commands (PowerShell 5.1)
Use `;` (not `&&`). Close Unreal Editor before `Build.bat` or headless UE scripts.
- **Catalog validation:**
  `python tests\validate_catalog.py`
- **Build Editor module:**
  `& "C:\Users\supar\Epic Games\UE_5.4\Engine\Build\BatchFiles\Build.bat" MyClassicEditor Win64 Development -Project="$PWD\MyClassic.uproject" -WaitMutex -FromMsBuild`
- **All C++ automation tests (8 tests):**
  `& "C:\Users\supar\Epic Games\UE_5.4\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$PWD\MyClassic.uproject" -ExecCmds="Automation RunTests MyClassic; Quit" -TestExit="Automation Test Queue Empty" -unattended -nop4 -nosplash -nullrhi -stdout -FullStdOutLogOutput`
- **Live visual screenshot hook (`L_WesternGhats`, outputs to artifact dir):**
  `Start-Process -FilePath "C:\Users\supar\Epic Games\UE_5.4\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList "$PWD\MyClassic.uproject","/Game/Maps/L_WesternGhats","-game","-windowed","-ResX=1280","-ResY=720","-unattended","-nop4","-nosplash","-VerifyRiderShots" -Wait`
- **Full Win64 build/cook/stage/pak/archive (add `-skipbuild` for asset-only changes):**
  `& "C:\Users\supar\Epic Games\UE_5.4\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun -project="$PWD\MyClassic.uproject" -noP4 -platform=Win64 -clientconfig=Development -build -cook -stage -pak -archive -archivedirectory="C:\Users\supar\.gemini\antigravity\scratch\myclassic_packaged" -unattended -utf8output`
- **1080p packaged perf check (18 s smoke; use `300`/`1800` for 5/30 min):**
  `powershell -ExecutionPolicy Bypass -File scripts\run_p1_perf_check.ps1 -DurationSec 18`
- **Run game:** launch `MyClassic.lnk` or `C:\Users\supar\.gemini\antigravity\scratch\myclassic_packaged\Windows\MyClassic.exe -windowed -ResX=1920 -ResY=1080`

## 4. Recent Work — Verified vs Pending User Confirmation
**Verified programmatically & via live shots (`98a3ee3`, `52a87d1`, `6810bf9`):**
- `validate_catalog.py`: PASS (`2 bikes (43 parts) across 12 slots, 7 C++ pairs`).
- C++ automation tests: **8/8 `Success`** (`IncompatibleRejected`, `RestoreStockAndDelta`, `BrakesAbsAndWheelSpin`, `CrashAndFeel`, `LowSpeedAndFixedStep`, `P2DriveSystems`, `TorqueCurve`, `RiggedIkAndRagdoll`).
- `RunUAT BuildCookRun`: `ExitCode=0`, `679` packages, `188.65 MB` Oodle pak.
- 18 s 1080p packaged perf (`L_WesternGhats`): `Crashed=False`, `1,674` frames, **Avg `126.8` FPS**, **1% low `106.6` FPS**, **Peak VRAM `1,918 MB`**, RAM max `1,219.3 MB`.
- Packaged log: `RiderIK SolvedCS ... nan=0`, `Rider Init: rigged=SK_Rider_MPFB pa=SK_Rider_MPFB_PhysicsAsset`, `GhatRoad BeginPlay: segs=49 s10_hit=1 dz=-0.0`, zero `Error:` or `Failed to compile`.
- CC0 Poly Haven ghats upgrade (`52a87d1`): `asphalt_02`, `red_laterite_soil_stones`, `grass_ground`, `gravel_road`, `rock_face_03`; **all 23** old `SM_GhatTree` blob actors replaced (`remaining_blob_trees=0`); **5,029** instanced props (`330` `TreeA`, `310` `TreeB`, `460` `ShrubA`, `460` `ShrubB`, `540` `Fern`, `2,650` `Grass`, `240` `Boulder`, `39` `RockCutting`). Full credits in `CREDITS.md`.

**Claimed / awaiting user playtest & listening sign-off (left unticked):**
- Rider visual quality, feel, foot-down, grip wrapping across all bars, and C14 ragdoll feel (`#37–39`, `F15`, `C14`).
- Audio quality on JBL Flip 5 / speakers (`#62–65`, `#67–68`, `F11–F13`, `C16`).
- Full 30-min soak & World Partition streaming ride (`#84–87`).
- Physics feel targets (`#45`), trademark likeness decision (`#98`).

## 5. Open Checklist Items, Known Bugs & Half-Finished Work
- **`docs/myclassic_100_checklist.md`:** `83` ticked / **`17` open**: `#17` (deferred), `#37–39`, `#45`, `#62–65`, `#67–68`, `#81` (UMG garage UI; current UCanvas works), `#84–87`, `#98` (trademark review).
- **`docs/myclassic_feel_checklist.md`:** `21` ticked / **`42` open**: `G2`, `G5–G13`, `G15–G17`, `F1–F16` (`F14` deferred), `F18–F22`, `C11–C17`, `C21`.
- **Known bugs / unfinished items:**
  1. `bl_ext.user_default.mpfb` did **not** load in headless Blender 5.3 on the last run (MPFB missing from `AppData\Roaming\Blender Foundation\Blender\5.3\extensions`). The neck-gap fix was applied directly to baked `Art/classic_350/SK_Rider_MPFB.fbx`. Re-enable MPFB before re-running `scripts/generate_rider_fbx.py`.
  2. `scripts/import_classic350_meshes_ue.py` still has a legacy pre-split `SM_Classic350_Base` length assert (`180..250 cm`; actual length after `#33` fork split is `158.3 cm`) — do **not** run it directly until fixed, or it wipes polished bike materials.
  3. Foliage wind sway (`G10`) not wired: `MP_WORLD_POSITION_OFFSET` is omitted in UE 5.4's Python `MaterialProperty` enum (needs Material Editor or C++ graph helper).
  4. `enable_volumetric_fog=False` (deferred to lighting step 7; GPU headroom is plentiful).
  5. `RoadEndBarrier` (red slab) and stylized BasicShapes yellow/white traffic & animal boxes (`GhatRoadActor::SpawnTrafficAndAnimals`) remain placeholder geometry.
  6. Far hillside crest visible in `rider_stop_footdown_front.png` has sparse tree cover.
  7. `Mat_Rider_Armor` asset exists unused in `Content/Bikes/classic_350/Rider/Materials/`.
  8. `Saved/MyClassicUser.ini` caches user prefs (`ShowTelemetryExtras` was reset to `False` for default minimal HUD).

## 6. Status of `docs/antigravity_audio_and_rider.md`
- **Task A (Audio, `#63–65`, `#67–68`, `F11–F13`, `C16`):** Multi-layer pipeline implemented (`4e9f3f1`, credited in `CREDITS.md`).
  - **Approved/CC0 real clips:** `SFX_Classic350_Idle.wav` (CC BY 4.0, Freesound `158738`), `SFX_Tyre_Gravel.wav` (CC0 `251661`), `SFX_Crash_Impact.wav` (CC0 `237375`), `SFX_Scrape_Loop.wav` (CC0 `587443`), `SFX_Crash_Glass.wav` (CC BY 4.0 `41348`).
  - **Awaiting user licence/listening approval:**
    - `SFX_Crash_Metal.wav` (`422438` — verify CC0 badge on Freesound page before public release).
    - `SFX_Ambience_Night.wav` (`683091` — verify CC0 badge on Freesound page before public release).
    - **Derived placeholders** (need real recordings or user approval): `SFX_Classic350_Low/Mid/High/Decel.wav`, `SFX_Exhaust_Stock/Touring/FreeFlow.wav` (EQ/pitch variants of `158738`).
    - **Procedural pink-noise placeholders** (need real CC0/CC-BY clips): `SFX_Wind_Placeholder.wav`, `SFX_Tyre_Tarmac_Placeholder.wav`, `SFX_Rain_Placeholder.wav` + birds/village ambience.
    - All listening checkboxes remain unticked until user listens to a rev sweep / in-game audio.
- **Task B (Rider, `#37–39`, `F15`, `C14`):** **Built & verified programmatically** (`SK_Rider_MPFB`, `53` bones, `1.711 m`, `PhysicsAsset`, saved `Skeleton`, `URiderAnimInstance` Two-Bone IK, foot-down `<3 km/h`, C14 ragdoll detach/reset, fallback kept). Needs user playtest sign-off.

## 7. Latest Screenshot Defects (all 7 addressed in `98a3ee3`, awaiting user playtest)
1. **Slab-like centre line** → removed 3D `Dash1`/`Dash2` & `Edge_±1` boxes; painted **0 mm worn 12 cm dashes/edges** into `M_Asphalt` along spline UVs.
2. **Detached helmet / neck gap** → note: rider **is** `SK_Rider_MPFB` (not old mannequin); dropped helmet `-2.8 cm`, raised collar `1.32×`, extended `Neck_Bridge` to close gap.
3. **Far hand short of grip** → enabled `bAllowStretching=true` (`0.96..1.15`) on arm IK + shoulder yaw (`TorsoYawDeg`) & reach pitch in `BikePawn.cpp`.
4. **Unmounted panniers clipping exhaust** → raised `socket_panniers` `(-66, 0, 58)` → `(-66, 0, 67) cm` (`>=10 cm` gap) and added visible steel cradle, struts, diagonal braces & rear cross-bridge.
5. **Wood-like barriers** → cool grey concrete `M_CurbDark` + beveled caps + alternating weathered `M_ParapetBlack`/`M_ParapetYellow` (collision intact).
6. **Oversized road cracks** → softened `asphalt_02` to `38%` over charcoal at `520 cm` / `0.37×`, `NormalStrength=0.34`.
7. **Cluttered HUD / `"DMG 100%"`** → `BikeDamage` counts `0.0` (mint) → `1.0` (wrecked); changed to **`Cond %.0f%%`** (`100%` = mint), defaulted `bShowTelemetryExtras=false`, bound **`Tab`** (`ToggleHudExtras`), minimal bottom-left `216×68` Speed/Gear/RPM card.

## 8. Past Mistakes — How to Avoid Them
Read `.agents/skills/myclassic-checks/SKILL.md` (`#1–27`) before editing C++/UE Python/FBX/maps. Key traps:
- **Never run `import_classic350_meshes_ue.py` directly** after `#33` fork split (fails at `158.3 cm` *after* overwriting polished bike materials!). Update individual assets surgically.
- **World Partition `set_static_mesh()`** on existing external actors does **not** dirty packages — destroy & respawn + call `save_dirty_packages(True, True)` and assert count.
- **USkeletalMesh imports (`#27`):** always set `used_with_skeletal_mesh=True` on all materials AND explicitly `save_loaded_asset(skel)` asserting `SK_Rider_MPFB_Skeleton.uasset` exists on disk.
- **FBX root scale `100×`:** transform `HipTargetCS` via `ParentXf.InverseTransformPosition(...)` (never rotation-only inverse).
- **Blender FBX export (`#1`):** always `apply_unit_scale=False, apply_scale_options="FBX_SCALE_NONE"`. Do not launch multiple Blender instances simultaneously.
- **Headless `-nullrhi`** skips SM6 shader checks — always run live DX12 (`-VerifyRiderShots`) and grep `Saved/Logs/MyClassic.log` for `Failed to compile`.
- **PowerShell 5.1:** `git`/LFS/UE/Blender need `BypassSandbox: true`; never use `&&`/`||`.

## 9. Next 3 Tasks (in order)
1. **User playtest sign-off + step 6 bike PBR polish:** Have user test `MyClassic.lnk` for the 7 fixes & `Tab` HUD toggle; add clear-coat tank paint, richer seat leather/brushed metal/tyre tread PBR while preserving `Mat_Tank` slot 0 and all 27 mods.
2. **Step 7 lighting & step 5 polish:** Enable/tune volumetric fog & clouds + optional hardware Lumen High preset; add a distant ridge tree band to cover the sparse far hill crest; replace stylized `RoadEndBarrier`/traffic placeholder cubes when CC0 assets are approved.
3. **Close Task A audio & `import_classic350_meshes_ue.py` debt:** Verify Freesound badges `422438`/`683091`, supply rev-sweep WAV for user speaker check, fix the legacy `180..250 cm` base-length assert in `import_classic350_meshes_ue.py`, and run the 5-min/30-min perf soak (`#84–86`).
