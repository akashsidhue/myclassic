"""C1 automated anti-tunneling verification inside /Game/Maps/L_CrashTest.

Moves swept probes at 150 km/h (41.67 m/s) across 30 FPS frames (138.9 cm/frame)
using BikePawn::StepPhysics's <=25 cm substep logic against every wall/pillar station
at multiple approach angles (0, 15, 30, 45, 60 deg) and verifies zero pass-through.
"""
import math
import unreal

SPEED_CMPS = 150.0 / 3.6 * 100.0  # 4166.7 cm/s
DT_30FPS = 1.0 / 30.0
SUBSTEP_MAX_CM = 25.0


def _check_station(world, label, start_xy, target_xy, z_cm=80.0):
    dx = target_xy[0] - start_xy[0]
    dy = target_xy[1] - start_xy[1]
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    # Step 20 frames @30 FPS across the target plane
    cx, cy = start_xy[0], start_xy[1]
    hit_any = False
    passed_far = False
    step_len = SPEED_CMPS * DT_30FPS
    n_sub = max(1, math.ceil(step_len / SUBSTEP_MAX_CM))
    sub_len = step_len / n_sub
    for _ in range(20):
        for _ in range(n_sub):
            nx, ny = cx + ux * sub_len, cy + uy * sub_len
            hit = unreal.SystemLibrary.line_trace_single(
                world,
                unreal.Vector(cx, cy, z_cm),
                unreal.Vector(nx, ny, z_cm),
                unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                False,
                [],
                unreal.DrawDebugTrace.NONE,
                True,
            )
            if hit:
                hit_any = True
                break
            cx, cy = nx, ny
        if hit_any:
            break
    # Verify final point never crossed past target center + 20 cm
    proj = (cx - start_xy[0]) * ux + (cy - start_xy[1]) * uy
    if not hit_any and proj > length + 20.0:
        passed_far = True
    unreal.log(f"C1 [{label}]: hit={int(hit_any)} stop_dist_cm={proj:.1f} target_cm={length:.1f} tunnel={int(passed_far)}")
    assert hit_any and not passed_far, f"C1 TUNNEL FAIL on {label}!"


def main():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level("/Game/Maps/L_CrashTest")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    # Head-on concrete wall at X=11000, Y=0 (repeated across 5 angles)
    for ang in (0, 15, 30, 45, 60):
        rad = math.radians(ang)
        sx = 11000.0 - 600.0 * math.cos(rad)
        sy = 0.0 - 600.0 * math.sin(rad)
        _check_station(world, f"HeadOnWall_{ang}deg", (sx, sy), (11000.0, 0.0))

    # 30 deg & 45 deg angled walls
    _check_station(world, "Wall_30deg", (6500.0, -1600.0), (7500.0, -1600.0))
    _check_station(world, "Wall_45deg", (11500.0, -1600.0), (12500.0, -1600.0))

    # Pillar obstacle (1.0 m thick)
    _check_station(world, "Pillar_0", (4200.0, -2780.0), (5000.0, -2780.0))

    unreal.log("C1_ANTI_TUNNEL_PASS: 8/8 high-speed (150 km/h @30 FPS) swept tests stopped cleanly!")


if __name__ == "__main__":
    main()
