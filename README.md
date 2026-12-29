# myclassic

Open-source, non-commercial **open-world** 3D motorcycle riding and real-world modification game in **Unreal Engine 5**, starting with the **Classic 350**.

> **License & Disclaimer:** **Source code is MIT licensed** ([LICENSE](LICENSE)). **Third-party assets carry their own separate licenses** (CC0 / CC-BY) documented in [CREDITS.md](CREDITS.md). This is an **unofficial, non-monetized fan/open-source project** — not affiliated with or endorsed by Royal Enfield or any aftermarket brand. Do not commit copyrighted logos, ripped 3D meshes, or proprietary engine files to this repository.

## Core Architecture (Open World from Day 1)

- **UE5 Native Open World:** Use UE5's built-in **World Partition** map template, **Large World Coordinates (LWC)**, **HLOD**, **Nanite**, **Lumen**, **Virtual Shadow Maps**, and adaptive VRAM streaming (`Config/DefaultEngine.ini`) — no custom streaming/floating-origin hacks.
- **Modular data-driven bikes & mods** (`Source/MyClassic/BikeModTypes.h`): 12 `EBikePartSlot` slots using `TSoftObjectPtr` so adding bikes and dozens of real-world parts stays lightweight in memory.
- **Rideable slope-following bike pawn** (`Source/MyClassic/BikePawn.*`): swaps meshes on sockets (or tank material directly), checks compatibility, swaps exhaust audio, recomputes live `WeightKg` / `TorqueNm` / `PeakPowerBhp` / `ExhaustPitch`, and aligns pitch/height to open-world hills and ghat roads.
- **Seed mod catalog & UE5 importer:** [classic_350.json](Data/classic_350.json) (27 stock + real-world aftermarket parts) and [import_catalog_ue.py](scripts/import_catalog_ue.py) to auto-generate all UE5 DataAssets in one click.
- **Ghat road starter** (`Source/MyClassic/GhatRoadActor.*`): spline-based winding S-curve for quick test stretches (use UE5 native Landscape Splines / PCG for 10+ km open-world highways).
- **Zero-asset telemetry HUD** (`Source/MyClassic/GarageHUD.*`): draws live speed (km/h), modded specs, and active parts via `UCanvas`.
- **Validator** (`tests/validate_catalog.py`): checks `.uproject`, zero stale `IndiaRide` refs, catalog schema vs C++ enum, importer syntax, C++ pairs, and slope-pitch math.

## First-Time UE5 Setup (i7 / RTX 4060 / 16 GB RAM Friendly)

1. Install **Epic Games Launcher** → **Unreal Engine 5.4** (or 5.5/5.6; right-click `MyClassic.uproject` → *Switch Unreal Engine version*).
   - Under **Options**, uncheck **Editor symbols for debugging**, **Engine Source**, **Android**, **iOS**, and **Linux** to stay around ~40–55 GB.
2. Install **Visual Studio 2022 Community** with only the **Game development with C++** workload.
3. Right-click `MyClassic.uproject` → **Generate Visual Studio project files**, then build **Development Editor / Win64** (close heavy browser tabs during shader compile on 16 GB RAM).
4. Enable **Python Editor Script Plugin** (*Edit → Plugins*), restart, then run **Tools → Execute Python Script…** → `scripts/import_catalog_ue.py` to generate `/Game/Bikes/classic_350/DA_classic_350` and all 27 `UBikePartData` assets.
5. Create a new level using UE5's **Open World** template (enables **World Partition** + **Landscape** + **Sky/Atmosphere** automatically).
6. Create `BP_Classic350` (child of `ABikePawn`), assign `InitialBikeSpec = DA_classic_350`, set **Default Pawn Class** = `BP_Classic350` and **HUD Class** = `AGarageHUD` in your GameMode, and press **Play**.

## Base Mesh Socket Names

`socket_exhaust`, `socket_handlebar`, `socket_seat`, `socket_front_wheel`, `socket_rear_wheel`, `socket_crash_guard`, `socket_windshield`, `socket_mirrors`, `socket_headlamp`, `socket_panniers`, `socket_bash_plate`, `socket_tank`

## Self-Check (no UE5 needed)

```powershell
python tests/validate_catalog.py
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for MSVC `14.38` setup, running UE automation tests, and adding bikes or mods.

## Roadmap

1. **Garage + real 3D Classic 350 base** (free CC0/CC-BY `.glb`/`.fbx` split to the 12 sockets, Poly Haven workshop HDRI, exhaust audio loops).
2. **First Open-World Region** (World Partition tile: Western Ghats climb + golden hour + roadside *chai tapri*).
3. **Garage UMG menu** (click-swap mods live and test ride directly into the open world).
4. **More regions & bikes** (Ladakh pass, Konkan coast, Rajasthan highway; Hunter, Meteor, Himalayan, Interceptor).
5. **Chaos / custom motorcycle suspension** replacing the `shortcut:` ground-trace kinematics.
