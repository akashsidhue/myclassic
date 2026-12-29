"""Validate MyClassic UE5 project, open-world math, importer, and Classic 350 catalog."""

import importlib.util
import json
import math
import py_compile
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def parse_cpp_slots(header_path: Path) -> set[str]:
    text = header_path.read_text(encoding="utf-8")
    match = re.search(r"enum\s+class\s+EBikePartSlot\s*:\s*uint8\s*\{([^}]+)\}", text)
    assert match, "EBikePartSlot enum not found in BikeModTypes.h"
    return {tok.strip().rstrip(",") for tok in match.group(1).splitlines() if tok.strip()}


def check_importer_script(slots: set[str]) -> None:
    importer_path = ROOT / "scripts" / "import_catalog_ue.py"
    py_compile.compile(str(importer_path), doraise=True)
    spec = importlib.util.spec_from_file_location("import_catalog_ue", importer_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    assert mod.pascal_to_ue_enum("FuelTankPaint") == "FUEL_TANK_PAINT"
    for s in slots:
        assert mod.pascal_to_ue_enum(s).isupper()


def check_cpp_pairs() -> int:
    src_dir = ROOT / "Source" / "MyClassic"
    cpp_files = list(src_dir.glob("*.cpp"))
    assert cpp_files, "No C++ sources found under Source/MyClassic"
    for cpp in cpp_files:
        assert cpp.with_suffix(".h").exists(), f"Missing header for {cpp.name}"
    return len(cpp_files)


def check_no_stale_name() -> None:
    skip = {"validate_catalog.py", "README.md", "decision.md"}
    skip_dirs = {"__pycache__", ".git", "Saved", "Intermediate", "Binaries", "DerivedDataCache", "graphify-out", ".planning"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(d in skip_dirs for d in path.parts) or path.name in skip:
            continue
        assert "indiaride" not in path.name.lower(), f"Stale filename: {path}"
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "indiaride" not in text.lower(), f"Stale 'IndiaRide' reference in {path}"


def check_slope_pitch_math() -> None:
    def pitch_deg(nx: float, nz: float) -> float:
        # Matches BikePawn::Tick for horizontal forward = (+1, 0, 0)
        return math.degrees(math.atan2(-nx, nz))

    assert abs(pitch_deg(0.0, 1.0)) < 1e-6
    assert pitch_deg(-0.5, 0.866) > 29.0  # uphill -> nose up (+pitch)
    assert pitch_deg(0.5, 0.866) < -29.0  # downhill -> nose down (-pitch)


def check_braking_math() -> None:
    def stop_distance_m(speed_kmh: float, base_kg: float, total_kg: float, mu: float = 0.85) -> float:
        v = speed_kmh / 3.6
        mass_ratio = max(0.7, min(1.3, base_kg / total_kg))
        decel = 9.8 * mu * mass_ratio
        return (v * v) / (2.0 * decel)

    stock = stop_distance_m(80.0, 195.0, 195.0)
    touring = stop_distance_m(80.0, 195.0, 209.0)  # +4.2kg guard +9.8kg panniers
    assert 25.0 < stock < 35.0, f"Unexpected stock stopping distance: {stock:.1f}m"
    assert touring > stock, "Heavier modded bike must take longer to stop"


def check_no_unsafe_saved_map_iter() -> None:
    bike_cpp = (ROOT / "Source" / "MyClassic" / "BikePawn.cpp").read_text(encoding="utf-8")
    assert ": GI->SavedPartIds)" not in bike_cpp, "Snapshot GI->SavedPartIds before iterating"


def check_ghat_road_rules() -> None:
    road_cpp = (ROOT / "Source" / "MyClassic" / "GhatRoadActor.cpp").read_text(encoding="utf-8")
    assert 'SetCollisionProfileName(TEXT("BlockAll"))' in road_cpp, "GhatRoadActor must set BlockAll collision profile"
    assert "UpdateMesh()" in road_cpp, "GhatRoadActor must call UpdateMesh() on spline segments"
    assert "RebuildRoad()" in road_cpp, "GhatRoadActor must rebuild in BeginPlay if segments are empty"
    ghat_py = (ROOT / "scripts" / "setup_western_ghats_ue.py").read_text(encoding="utf-8")
    assert "used_with_spline_meshes" in ghat_py, "Road materials must set used_with_spline_meshes=True"
    assert "base_z + 110.0" in ghat_py, "GhatBikeSpawn must sit well above the road deck (+110 cm)"


def check_bike_sim_physics() -> None:
    # Classic 350 J-series real-world checks matching BikePawn.cpp
    primary_final = 2.312 * 2.800
    gears = [0.0, 2.769, 1.882, 1.400, 1.130, 0.960]
    r_w = 0.335
    circ = 2.0 * math.pi * r_w
    kmh_5th_6100 = (6100.0 / (primary_final * gears[5])) / 60.0 * circ * 3.6
    assert 115.0 < kmh_5th_6100 < 130.0, f"Unexpected 5th-gear speed @6100RPM: {kmh_5th_6100:.1f}"

    # Flat tarmac power-limited top speed with CdA=0.50, 195kg bike + 75kg rider, 27Nm peak @4000 / 20.2bhp @6100
    def torque(rpm: float) -> float:
        c = max(950.0, min(6500.0, rpm))
        if c <= 4000.0:
            return 27.0 * (0.72 + 0.28 * math.sin(((c - 950.0) / 3050.0) * math.pi * 0.5))
        t = (c - 4000.0) / 2500.0
        return 27.0 * (1.0 - 0.18 * t * t)

    # Checklist #1: 27 Nm (+/-1%) @ 4000 RPM, 20.2 bhp (+/-2%) @ 6100 RPM, redline 6500
    assert abs(torque(4000.0) - 27.0) <= 0.27, f"Torque @4000 out of spec: {torque(4000.0):.2f}Nm"
    bhp_6100 = torque(6100.0) * 6100.0 / 7120.9
    assert abs(bhp_6100 - 20.2) <= 0.404, f"Power @6100 out of spec: {bhp_6100:.2f}bhp"
    assert "Factor = 1.0f - 0.18f * (T * T);" in (ROOT / "Source" / "MyClassic" / "BikePawn.cpp").read_text(encoding="utf-8")
    assert "MaxSubDt = 1.0f / 120.0f" in (ROOT / "Source" / "MyClassic" / "BikePawn.cpp").read_text(encoding="utf-8")
    assert "RampedThrottle" in (ROOT / "Source" / "MyClassic" / "BikePawn.cpp").read_text(encoding="utf-8")
    assert "ReturnToNearestRoad()" in (ROOT / "Source" / "MyClassic" / "BikePawn.cpp").read_text(encoding="utf-8")
    assert "ChaseCamTerrain" in (ROOT / "Source" / "MyClassic" / "BikePawn.cpp").read_text(encoding="utf-8")

    def net_force(v: float, gear: int, slope_rad: float = 0.0) -> float:
        total_kg = 195.0 + 75.0
        ratio = primary_final * gears[gear]
        rpm = max(1050.0, min(6500.0, (v / circ) * 60.0 * ratio))
        drive = (torque(rpm) * ratio * 0.85) / r_w if rpm < 6440.0 else 0.0
        aero = 0.5 * 1.225 * 0.50 * v * v
        roll = 0.015 * total_kg * 9.81 * math.cos(slope_rad)
        grav = -total_kg * 9.81 * math.sin(slope_rad)
        return drive + grav - aero - roll

    assert net_force(30.0, 5, 0.0) > net_force(30.0, 5, math.radians(5.0))  # uphill resists climb
    assert "RiderMassKg = 75.0f" in (ROOT / "Source" / "MyClassic" / "BikePawn.cpp").read_text(encoding="utf-8")
    assert "RotationalInertiaFactor = 1.15f" in (ROOT / "Source" / "MyClassic" / "BikePawn.cpp").read_text(encoding="utf-8")
    assert "float CdA = 0.50f;" in (ROOT / "Source" / "MyClassic" / "BikePawn.cpp").read_text(encoding="utf-8")
    # Combined friction circle: safe 25deg lean vs hard brake at 40deg lean
    safe_grip = math.tan(math.radians(25.0)) / 0.90
    lowside_grip = math.hypot(math.tan(math.radians(40.0)) / 0.90, 0.85)
    assert safe_grip < 0.80, f"25deg lean should stay safe: {safe_grip:.2f}"
    assert lowside_grip > 1.18, f"Hard brake at 40deg lean must exceed lowside limit: {lowside_grip:.2f}"

    # Factory Classic 350 ABS / fuel / suspension travel checks
    input_ini = (ROOT / "Config" / "DefaultInput.ini").read_text(encoding="utf-8")
    pawn_cpp = (ROOT / "Source" / "MyClassic" / "BikePawn.cpp").read_text(encoding="utf-8")
    assert 'ActionName="ToggleAbs"' in input_ini, "Missing ToggleAbs binding in DefaultInput.ini"
    assert "0.065f" in pawn_cpp and "0.045f" in pawn_cpp, "Missing 130mm/90mm suspension travel clamps"
    assert "FuelLiters" in pawn_cpp and "bAbsEnabled" in pawn_cpp, "Missing ABS/fuel simulation in BikePawn.cpp"


def check_color_grading_presets() -> None:
    path = ROOT / "scripts" / "color_grading_ue.py"
    py_compile.compile(str(path), doraise=True)
    spec = importlib.util.spec_from_file_location("color_grading_ue", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    ghats = mod.GRADING_PRESETS["ghats_golden_hour"]
    garage = mod.GRADING_PRESETS["garage_neutral"]
    assert ghats["white_temp"] > garage["white_temp"] == 6500.0
    assert ghats["auto_exposure_min_brightness"] <= ghats["auto_exposure_max_brightness"]
    assert garage["auto_exposure_min_brightness"] == garage["auto_exposure_max_brightness"]
    assert ghats["vignette_intensity"] < 0.30 and garage["vignette_intensity"] == 0.0
    assert ghats["color_offset_shadows"][0] > 0.0 and garage["color_offset"][0] > 0.0


def check_round5_regressions() -> None:
    pawn_cpp = (ROOT / "Source" / "MyClassic" / "BikePawn.cpp").read_text(encoding="utf-8")
    gen_bike = (ROOT / "scripts" / "generate_classic350_fbx.py").read_text(encoding="utf-8")
    gen_ghat = (ROOT / "scripts" / "generate_ghat_assets_fbx.py").read_text(encoding="utf-8")
    imp_bike = (ROOT / "scripts" / "import_classic350_meshes_ue.py").read_text(encoding="utf-8")
    polish = (ROOT / "scripts" / "polish_garage_ue.py").read_text(encoding="utf-8")
    ghat_ue = (ROOT / "scripts" / "setup_western_ghats_ue.py").read_text(encoding="utf-8")
    scatter = (ROOT / "scripts" / "scatter_ghats_foliage_ue.py").read_text(encoding="utf-8")

    # 1. Braking suspension pitch must dive nose DOWN (negative Pitch when LongAccel < 0)
    assert "Atan2(RearTravelM - FrontTravelM" in pawn_cpp, "Inverted suspension pitch sign (braking wheelie!)"
    # 2. Empty fuel tank must cut drive force & crash state machine must clear brake forces
    assert "FuelLiters > 0.0f && PosThrottle > 0.05f" in pawn_cpp, "DriveForceN ignores empty fuel tank"
    assert "void ABikePawn::EnterCrashState(" in pawn_cpp and "FrontBrakeForce = 0.0f;" in pawn_cpp, "Crash state must clear brake forces"
    assert "enum class ECrashState" in (ROOT / "Source" / "MyClassic" / "BikePawn.h").read_text(encoding="utf-8"), "Missing ECrashState enum (C24)"
    assert "bRequireInputReleaseAfterReset" in pawn_cpp, "Missing post-reset input release latch (C8)"
    assert "ComputeSlideDecelMps2" in pawn_cpp, "Missing surface slide friction (C6)"
    assert "TuckGraceTimer" in pawn_cpp and "AirborneTimeSec" in pawn_cpp and "bShowRider" in pawn_cpp, "Missing crash grace timers or rider visibility sync (#26)"
    # 3. Dynamic EmissiveScale MIDs wired for headlamp & brake flare
    assert "EmissiveScale" in pawn_cpp and "EmissiveScale" in imp_bike, "Missing EmissiveScale MID control"
    # 4. Passive ForkReflector must NOT share glowing M_Amber
    assert 'Mat_ReflectorAmber' in gen_bike and 'M_ReflectorAmber' in imp_bike, "ForkReflector shares glowing M_Amber"
    # 5. Shared material isolation (BikeMat & RotorSteel)
    assert 'Mat_BikeMat' in gen_bike and 'M_BikeMat' in polish, "BikeMat must not share metallic M_StudioSteel"
    assert 'M_RotorSteel' in imp_bike, "BrakeRotor must not share M_Aluminum"
    # 6. Collision enabled on SM_Classic350_Base & SM_ChaiTapri
    assert 'auto_generate_collision", fbx_path.stem == "SM_Classic350_Base"' in imp_bike, "SM_Classic350_Base missing collision"
    assert "SM_ChaiTapri.fbx\", mesh_pkg, complex_collision=True" in ghat_ue, "SM_ChaiTapri missing complex collision"
    # 7. ISM usage flag & boulder material separation
    assert "used_with_instanced_static_meshes" in scatter, "Missing bUsedWithInstancedStaticMeshes=True in scatter"
    assert '"Mat_Rock": m_rock' in scatter and 'M_BasaltRock' in scatter, "Boulders must not use brick M_CurbDark"
    # 8. Single source of truth: SOCKETS_CM imported in polish_garage_ue.py, scatter chained in setup_western_ghats_ue.py
    assert "from import_classic350_meshes_ue import SOCKETS_CM" in polish, "polish_garage_ue.py duplicates SOCKETS_CM"
    assert "scatter_ghats_foliage()" in ghat_ue, "setup_western_ghats_ue.py must chain scatter_ghats_foliage()"
    # 9. Grass upward-biased normals & low height
    assert "normals_split_custom_set_from_vertices" in gen_ghat, "SM_GhatGrassClump missing upward-biased normals"
    # 10. Swingarm clears chain inboard at y=0.096 (dedicated oiled steel Mat_Sprocket) & BootCuff clears Shin
    assert "0.096, m_sprocket" in gen_bike and "0.064, 0.052" in gen_bike, "Swingarm/sprocket or BootCuff regression"
    # 11. Post-297b48a convergence guards (closed torso/arms, tank smoothstep, boulder smooth, berm, pitch, mirrors, dry asphalt, HLOD strip)
    road_cpp = (ROOT / "Source" / "MyClassic" / "GhatRoadActor.cpp").read_text(encoding="utf-8")
    hm_py = (ROOT / "scripts" / "generate_ghat_heightmap.py").read_text(encoding="utf-8")
    surf_py = (ROOT / "scripts" / "surface_noise_ue.py").read_text(encoding="utf-8")
    land_py = (ROOT / "scripts" / "apply_ghats_landscape_ue.py").read_text(encoding="utf-8")
    assert 'name="Torso", cap=True' in gen_bike and 'name=f"Arm_{sy}", cap=True' in gen_bike, "Torso/Arm must be closed manifold"
    assert "def tank_surface_y(" in gen_bike and "tank_surface_y(x_local, z_local)" in gen_bike, "Tank badges/pads must share tank_surface_y()"
    assert "subdivisions=3, radius=1.0" in gen_ghat and "use_smooth" in gen_ghat, "SM_GhatBoulder must be subdiv=3 smooth"
    assert "def apply_corridor_and_tapri(" in hm_py and "rz - 0.06" in hm_py, "Missing full-res asymmetric berm"
    assert "-1.5f, 1.5f" in pawn_cpp and "UpdateMirrorAttachment()" in pawn_cpp, "Missing SuspensionPitch clamp or mirror matrix"
    assert "Lerp(0.82f, 0.18f, W)" in road_cpp and "Lerp(0.96f, 0.36f, W)" in road_cpp, "GhatRoadActor dry roughness endpoints drifted"
    assert "const(0.08, 370, 880)" in surf_py, "Dry asphalt tyre_tracks deduction exceeds 0.08"
    assert "def remove_stale_hlods(" in land_py, "Missing stale HLOD removal helper"


def _validate_single_catalog(catalog_path: Path, slots: set[str]):
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    bike = catalog["bike"]
    parts = catalog["parts"]
    parts_by_id = {}

    for part in parts:
        pid = part["part_id"]
        assert pid not in parts_by_id, f"Duplicate part_id: {pid} in {catalog_path.name}"
        assert part["slot"] in slots, f"Unknown slot '{part['slot']}' on {pid} in {catalog_path.name}"
        assert part["attach_socket"], f"Missing attach_socket on {pid} in {catalog_path.name}"
        parts_by_id[pid] = part

    seen_default_slots = set()
    total = dict(bike["base_stats"])
    for pid in bike["default_parts"]:
        assert pid in parts_by_id, f"Default part missing: {pid} in {catalog_path.name}"
        part = parts_by_id[pid]
        assert part["slot"] not in seen_default_slots, f"Duplicate default slot: {part['slot']} in {catalog_path.name}"
        seen_default_slots.add(part["slot"])
        compat = part["compatible_bikes"]
        assert not compat or bike["bike_id"] in compat, f"Default part {pid} incompatible in {catalog_path.name}"
        for k, v in part["stat_delta"].items():
            total[k] += v

    assert total["weight_kg"] >= 50.0
    assert total["torque_nm"] >= 1.0
    assert total["peak_power_bhp"] >= 1.0
    assert 0.5 <= total["exhaust_pitch"] <= 2.0
    return len(parts), total


def main() -> None:
    uproject = json.loads((ROOT / "MyClassic.uproject").read_text(encoding="utf-8"))
    assert uproject["FileVersion"] == 3
    assert any(m["Name"] == "MyClassic" for m in uproject["Modules"])

    slots = parse_cpp_slots(ROOT / "Source" / "MyClassic" / "BikeModTypes.h")
    catalogs = sorted((ROOT / "Data").glob("*.json"))
    assert len(catalogs) >= 2, f"Expected multi-bike catalogs, found {[c.name for c in catalogs]}"
    total_parts = 0
    classic_total = None
    for cat_path in catalogs:
        n_parts, total = _validate_single_catalog(cat_path, slots)
        total_parts += n_parts
        if cat_path.name == "classic_350.json":
            classic_total = total
    assert classic_total is not None

    input_ini = (ROOT / "Config" / "DefaultInput.ini").read_text(encoding="utf-8")
    for act in ("Horn", "InteractTapri", "Clutch"):
        assert f'ActionName="{act}"' in input_ini, f"Missing {act} binding in DefaultInput.ini"
    road_cpp = (ROOT / "Source" / "MyClassic" / "GhatRoadActor.cpp").read_text(encoding="utf-8")
    assert "FVector(1.60f, 7.40f, 0.16f)" in road_cpp, "Speedbreaker BasicShapes/Cube scale bug!"
    assert (ROOT / "scripts" / "generate_horn_wav.py").exists(), "Missing generate_horn_wav.py"

    check_importer_script(slots)
    cpp_count = check_cpp_pairs()
    check_no_stale_name()
    check_slope_pitch_math()
    check_braking_math()
    check_no_unsafe_saved_map_iter()
    check_ghat_road_rules()
    check_bike_sim_physics()
    check_color_grading_presets()
    check_round5_regressions()

    print(
        f"OK: myclassic | {len(catalogs)} bikes ({total_parts} parts) across {len(slots)} slots, {cpp_count} C++ pairs, "
        f"importer + rename + slope + braking math checked | "
        f"default classic_350: {classic_total['weight_kg']}kg, {classic_total['torque_nm']}Nm, {classic_total['peak_power_bhp']}bhp"
    )


if __name__ == "__main__":
    main()
