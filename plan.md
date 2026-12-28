# myclassic — Master Project Plan

> **Status:** Finalized — user approved **"start"**. All work runs on Git feature branches off `main`.  
> **Companion doc:** See [decision.md](decision.md) for *why* every existing technical decision was made.

---

## 1. Vision & Confirmed Requirements

- **Game Name:** `myclassic` (UE5 project/module: `MyClassic`)
- **Platform:** Windows PC
- **Genre / Core Objective:** **Open-world** 3D motorcycle riding across India with deep **real-world bike modifications**
- **Bikes:** Real-world Royal Enfield motorcycles — **starting with Classic 350 (J-series)** (`195 kg`, `27.0 Nm`, `20.2 bhp`), later expanding to other models (e.g., Hunter 350, Meteor 350, Himalayan 450, Interceptor 650)
- **Visual Target:** Semi-realistic pushing toward **realistic** (Lumen, PBR metal/chrome/paint/leather/asphalt, golden hour, monsoon atmosphere)
- **License & Business Model:** **Non-monetized, open source (MIT code license)**; unofficial fan project (no copyrighted logos or ripped models committed)
- **Engine:** **Unreal Engine 5.4+** (user accepts ~40–55 GB install and slower compile times)
- **Coding Philosophy:** Always apply **`/ponytail`** (`full` mode default) before any code changes so code stays minimal, clean, and easy to optimize

## 2. User Context & Working Agreement

- **Experience Level:** User is brand new to game development.
- **Division of Work:** User guides the vision, picks requirements, reviews/tests builds, and handles unavoidable local installs/UE5 Editor clicks. AI writes maximum code, scripts, and automation.
- **Target Reference PC:**
  - CPU: **Intel i7-12700H**
  - GPU: **NVIDIA RTX 4060 Laptop (8 GB VRAM)**
  - RAM: **16 GB** *(tip: close heavy browser tabs during UE5 shader compiles)*
  - Disk budget: user is fine with ~40–55 GB for slim UE5 + VS2022 C++ install.

## 3. Verified Environment & Current Repo State

**Project Path:** `C:\Users\supar\.gemini\antigravity\scratch\myclassic`

### Verified Facts
- Ponytail plugin is installed globally at `C:\Users\supar\.gemini\config\plugins\ponytail\` (7 skills).
- **Unreal Engine 5.4.4** is installed at `C:\Users\supar\Epic Games\UE_5.4` (**36.0 GB**, 3/8 modules).
- **Visual Studio Community 2022 (`17.14.47`)** is installed with `NativeGame` + **MSVC `14.38.33130`** pinned in `%APPDATA%\Unreal Engine\UnrealBuildTool\BuildConfiguration.xml`.
- **First C++ build PASSED:** `MyClassicEditor Win64 Development` compiled **14/14** and linked `UnrealEditor-MyClassic.dll` in **51.3s** (zero errors, zero warnings).
- **Catalog importer PASSED:** `scripts/import_catalog_ue.py` ran headless in UE 5.4.4 (**10s**, exit 0) and populated `DA_classic_350.uasset` (`DefaultParts` + all **27** `AvailableParts`) and all **27** `DA_Part_*.uasset` files under `Content/Bikes/classic_350/`.
- **Phase 1 Garage slice compiled cleanly:** `MyClassicEditor Win64 Development` rebuilt **9/9** in **4.06s** (zero errors, zero warnings).
- **Modular 3D Classic 350 kit imported:** **25 FBX meshes**, **17 PBR materials**, and **12 sockets** generated via Blender 5.3 and wired into `DA_classic_350`, `BP_Classic350`, and all **27** `DA_Part_*` assets (`len = 214.2 cm`, verified in UE 5.4.4 log).
- **Phase 1 Garage Polish PASSED:** `scripts/polish_garage_ue.py` ran cleanly in UE 5.4.4 (**11s**, 0 errors) — seat/tank sockets nudged flush, `SFX_Classic350_Idle.wav` wired to `BP_Classic350`, Poly Haven CC0 `garage_1k.hdr` applied to SkyLight, `M_GarageConcrete` floor + horizon fog + warm rim light saved in `L_Garage.umap`.
- Python **is** installed; `python tests/validate_catalog.py` currently passes:
  `OK: myclassic | 27 parts across 12 slots, 4 C++ pairs, importer + rename + slope + braking math checked | default build: 195.0kg, 27.0Nm, 20.2bhp`

### Files Currently in Repo (v0.1 Skeleton)
- **Project & config:** `MyClassic.uproject`, `Config/DefaultEngine.ini`, `Config/DefaultInput.ini`, `Config/DefaultGame.ini`, `.gitignore`, `LICENSE`, `AGENTS.md`, `README.md`
- **Build & module:** `Source/MyClassic.Target.cs`, `Source/MyClassicEditor.Target.cs`, `Source/MyClassic/MyClassic.Build.cs`, `Source/MyClassic/MyClassic.h`, `Source/MyClassic/MyClassic.cpp`
- **C++ gameplay/mod classes:**
  - `Source/MyClassic/BikeModTypes.h` (`EBikePartSlot`, `FBikeStats`, `UBikePartData`, `UBikeSpecData`)
  - `Source/MyClassic/BikePawn.h` / `.cpp` (socket mod swapping, compatibility checks, exhaust audio pitch, slope-following ground trace)
  - `Source/MyClassic/GhatRoadActor.h` / `.cpp` (movable spline S-curve starter)
  - `Source/MyClassic/GarageHUD.h` / `.cpp` (`UCanvas` telemetry HUD)
- **Data & tooling:**
  - `Data/classic_350.json` (27 seeded stock + real-world aftermarket parts across 12 slots)
  - `scripts/import_catalog_ue.py` (UE5 Editor Python JSON → DataAsset importer)
  - `tests/validate_catalog.py` (standalone check, no UE5 required)
- **Docs:** `decision.md`, `plan.md`

### NOT Yet Verified / Not Yet Built
- Runtime feel of Garage hitbox clicks, orbit/zoom camera, `BikePawn` ground-trace, and realistic braking inside PIE
- Any 3D meshes (`.fbx`/`.glb`), PBR materials/textures, HDRIs, audio loops, `.umap` levels, or Blueprints
- Styled UMG Garage UI (current working version uses zero-asset `AHUD` hitboxes)
- Real open-world map (World Partition), Indian environments, weather, traffic, or Chaos/suspension physics

## 4. Classic 350 Modding Scope (Seed Catalog)

**12 Slots (`EBikePartSlot`) & Required Base-Mesh Socket Names:**
`Exhaust` (`socket_exhaust`), `Handlebar` (`socket_handlebar`), `Seat` (`socket_seat`), `FrontWheel` (`socket_front_wheel`), `RearWheel` (`socket_rear_wheel`), `CrashGuard` (`socket_crash_guard`), `Windshield` (`socket_windshield`), `Mirrors` (`socket_mirrors`), `Headlamp` (`socket_headlamp`), `Panniers` (`socket_panniers`), `BashPlate` (`socket_bash_plate`), `FuelTankPaint` (`socket_tank`)

**Currently Seeded (27 parts in `Data/classic_350.json`):**
- **Exhaust:** Stock Pea-Shooter, Red Rooster Polestar Pro, AEW TE-101, Short Bottle Slip-On
- **Handlebar:** Stock Chrome, 10" Ape Hanger, Low Cafe Clubman
- **Seat:** Stock Split, Touring Seat (Brown Tan), Single Spring Bobber
- **Wheels:** 19" Spoke / Black Alloy (front), 18" Spoke / Black Alloy (rear)
- **Crash Guard:** Airfly Butterfly Chrome, Zana Heavy-Duty Touring
- **Windshield:** Tall Clear Touring
- **Mirrors:** Stock Round Chrome, Touring Bar-End
- **Headlamp:** Stock Round Halogen + Visor, Projector LED + X-Grill
- **Panniers:** Zana Twin Aluminum Ladakh Panniers
- **Bash Plate:** Brushed Aluminum Sump Guard
- **Tank Paint:** Halcyon Black, Signals Marsh Grey, Chrome Red, Stealth Black

### Factory Classic 350 (J-Series) Reference Specs (Provided by User)
- **Engine:** `349 cc` single-cylinder, 4-stroke, air-oil cooled, EFI, `72 × 85.8 mm`, `9.5:1` compression, wet multi-plate clutch, **5-speed constant mesh**, electric start
- **Output:** **`20.2 bhp @ 6,100 RPM`** (`14.87 kW`) | **`27.0 Nm @ 4,000 RPM`** *(matches `BikePawn.cpp` + `classic_350.json`)*
- **Dimensions:** Length **`2,145 mm`**, Width `785 mm` (no mirrors), Height `1,090 mm` (no mirrors), Wheelbase **`1,390 mm`** (`±69.5 cm` raycasts), Ground clearance **`170 mm`**, Seat height **`805 mm`** (J1A), Kerb weight **`195 kg`** (90% fuel & oil), Fuel **`13 L`**
- **Suspension:** Twin downtube spine frame | Front telescopic **`41 mm`, `130 mm` travel** | Rear twin-tube emulsion shocks, **`90 mm` travel**
- **Brakes & Tires:** Front **`100/90-19 57P`**, **`300 mm` disc** (twin-piston floating caliper) | Rear **`120/80-18 62P`**, **`270 mm` disc** (single-piston floating caliper) | **Dual-channel ABS** *(queued physics upgrade)*
- **Electricals:** `12V DC`, `8 Ah` VRLA battery, LED headlamp/indicators/pilot lamps, `P21/5W` tail lamp

## 5. 3D Assets, Materials & Audio Plan

- **3D Bike & Aftermarket Parts:** Source free, properly licensed `.glb`/`.fbx` models online (prefer **CC0** or **CC-BY**; verify license before committing). Adapt/split merged parts in **Blender** (free) to match the 12 socket names above.
- **Textures & Lighting (CC0):** **Poly Haven** (HDRIs for Indian golden hour, overcast monsoon, concrete garage/workshop; asphalt/rock/concrete textures) & **ambientCG** (chrome, brushed aluminum, matte black metal, stitched tan leather, rubber tread).
- **Audio:** CC0 / royalty-free single-cylinder idle/rev loops layered & pitched per exhaust (plus classic horn sound later).
- **Attribution:** Create `CREDITS.md` as soon as the first external model, texture, HDRI, or sound is added.

## 6. Phased Roadmap

### Phase 0 — Environment & Plan Lock *(Complete)*
- [x] Install Ponytail skill globally & save rules in `AGENTS.md`
- [x] Rename repo to `myclassic`, set UE5 open-world defaults
- [x] Create `decision.md` and `plan.md`
- [x] Finalize all decisions below (user approved **"start"**)
- [x] Initialize Git (`main` baseline + feature branch workflow)
- [x] Install **Epic Games Launcher → UE5.4.4** (**36.0 GB**) + **VS2022 Community (Game dev with C++ + MSVC 14.38)**
- [x] First compile of `MyClassic.uproject` (`UnrealEditor-MyClassic.dll` built **14/14**, 0 errors/warnings)
- [x] Run `scripts/import_catalog_ue.py` inside UE5 (`DA_classic_350.uasset` + **27** part `.uasset` files generated)

### Phase 1 — Playable Classic 350 Garage & Real-World Mod Builder *(Complete — v1)*
- [x] Zero-asset clickable Garage UI (`AGarageHUD` hitboxes across all 12 slots + `START TEST RIDE (G)`), orbit/zoom camera, `AvailableParts` on `UBikeSpecData`, and live re-import into `DA_classic_350.uasset`
- [x] Shortlist & download verified free CC0 HDRI (`garage_1k.hdr`) in `CREDITS.md`
- [x] Build & import original parametric Blender 5.3 Classic 350 kit (25 FBX meshes, 17 PBR materials, 12 sockets, all 27 parts wired — zero licensing risk)
- [x] Polish `L_Garage` (flush seat/tank sockets, Poly Haven CC0 HDRI reflections, `M_GarageConcrete` floor, horizon fog, warm rim light) & wire looping procedural 350cc idle *thump* audio
- [ ] *Optional future polish:* swap in high-poly CC0/CC-BY Classic 350 mesh, real recorded exhaust clips per muffler, and styled UMG Garage UI

### Phase 2 — First Open-World Region (Western Ghats — v1 Built)
- [x] Create UE5 **Open World** template map `L_WesternGhats` (World Partition + Large World Coordinates + HLOD + Nanite + VolumetricCloud)
- [x] First Indian biome: **Western Ghats** (`SM_GhatRoadSeg` 14-point ascending climb, `M_GhatGrass`, golden-hour sun, volumetric valley fog, 23 roadside trees, `SM_ChaiTapri` pull-out)
- [x] Seamless **Garage ↔ Western Ghats** transition via `UMyClassicGameInstance` carrying exact modded Classic 350 (`RIDE WESTERN GHATS` / `GARAGE MAP` buttons)
- [ ] Playtest & polish in PIE: road width/collision/elevation feel, camera chase height, and exhaust audio upgrade (real CC0 recording)

### Phase 3 — Indian Riding Atmosphere & Life
- [x] Time-of-day lighting (`N`: Golden Hour / Dusk / Night / Dawn / Noon + headlamp beam `H`) & **monsoon rain / wet road reflections** (`R` + diagonal rain streaks overlay)
- [x] Roadside **chai tapri** pit stop landmark (`P` to refuel to `13.0 L` & rest)
- [x] Working **horn** (`F`, speaker-safe dual-tone `.wav`) + **speedbreakers** (`s=95, 235, 365 m` aligned to road spline)
- [ ] Basic Indian road traffic (auto-rickshaws, trucks, buses)

### Phase 4 — Physics Upgrade, More Regions & Community Mods
- [x] Replace `shortcut:` ground-trace kinematics in `BikePawn.cpp` with custom realistic 2-wheel simulator physics (5-speed gearbox `E`/`Q` + Auto `T`, J-series torque curve, dual-wheel raycasts, aero drag, weight transfer, separate Front/Rear brakes, friction circle + lowside reset)
- [x] Add **manual clutch** (`LeftShift`), surface-specific grip (dry/wet asphalt, gravel shoulder, grass), and visual wheel/handlebar/rider animation
- [ ] Split front fork lowers off `BaseBikeMesh` to steer visually with handlebars
- [ ] Expand open-world regions (Konkan coast, Rajasthan desert highway, Ladakh passes)
- [x] Add second real-world bike spec (`Data/hunter_350.json`, validated by `tests/validate_catalog.py`); 3D meshes & remaining models (Meteor 350, Himalayan 450, Interceptor 650) next
- [ ] Push to dedicated GitHub repo + contributor guide (`CONTRIBUTING.md`) for adding bikes/mods/regions

## 7. Finalized Choices

1. **First playable slice:** **Garage & Mod Builder** first (Phase 1).
2. **First open-world region:** **Western Ghats** (Phase 2).
3. **Controls & camera (v1):** **Keyboard (`W/A/S/D` + `Space`)** + **3rd-person chase camera**.
4. **Riding feel:** Accessible steering/leaning + **realistic braking** (weight- & grip-scaled deceleration, progressive build-up, nose-dive pitch).
5. **Repo setup:** **Git + feature branch workflow** (`main` kept clean; push to GitHub once remote URL is provided).
6. **UE5 version:** **UE 5.4** (most stable ecosystem & matches existing `.uproject`).
7. **Order of work:** **Install Epic Games Launcher + UE5.4 + VS2022 first** to verify compilation before heavy editor-dependent phases.
