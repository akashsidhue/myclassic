# Contributing to `myclassic`

Welcome! `myclassic` is an MIT-licensed, non-monetized open-world motorcycle simulator and mod builder built in **Unreal Engine 5.4.4**.

## 1. Local Setup

1. **Unreal Engine 5.4.4** via Epic Games Launcher.
2. **Visual Studio 2022** with the *Game development with C++* workload and **MSVC `14.38.33130`** side-by-side (`Microsoft.VisualStudio.Component.VC.14.38.17.8.x86.x64`).
   Pin it in `%APPDATA%\Unreal Engine\UnrealBuildTool\BuildConfiguration.xml`:
   ```xml
   <Configuration xmlns="https://www.unrealengine.com/BuildConfiguration">
     <WindowsPlatform>
       <CompilerVersion>14.38.33130</CompilerVersion>
     </WindowsPlatform>
   </Configuration>
   ```
3. **Python 3.10+** (standard library only — zero pip dependencies needed for validation).
4. **Blender 5.x** (only required when editing procedural bike/ghat meshes in `scripts/generate_*.py`).

## 2. Build & Run Checks

Before opening a PR, run all three:

```powershell
# 1. Catalog, schema, physics & hygiene validator (<1 s)
python tests/validate_catalog.py

# 2. C++ build (close Unreal Editor first so Live Coding does not lock DLLs)
& "C:\Users\supar\Epic Games\UE_5.4\Engine\Build\BatchFiles\Build.bat" MyClassicEditor Win64 Development -Project="$PWD\MyClassic.uproject" -WaitMutex

# 3. UE C++ Automation Tests (headless)
& "C:\Users\supar\Epic Games\UE_5.4\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$PWD\MyClassic.uproject" -ExecCmds="Automation RunTests MyClassic; Quit" -unattended -nopause -nosplash -NullRHI
```

Also review `.agents/skills/myclassic-checks/SKILL.md` for all project-specific regression checks.

## 3. Adding a Bike or Aftermarket Mod

1. Add or edit a JSON file under `Data/<bike_id>.json` (copy `Data/hunter_350.json` as a minimal template).
2. Use only valid `EBikePartSlot` values defined in `Source/MyClassic/BikeModTypes.h`.
3. Run `python tests/validate_catalog.py` to confirm no duplicate IDs, missing fields, or invalid slots.
4. Import the catalog into Unreal Editor via `scripts/import_catalog_ue.py`.

## 4. Assets, Licensing & Git Hygiene

- Code is **MIT** (`LICENSE`). External 3D models, textures, HDRIs, and audio must be **CC0** or **CC-BY** and credited in `CREDITS.md` before committing.
- Never commit official brand logos, ripped models, unverified assets, local `preview_*.png` renders, or secrets.
- Always use feature branches (never push directly to `main`).
- Do **not** include aggressive `tanh`/procedural overdrive audio untested on laptop/Bluetooth speakers.
