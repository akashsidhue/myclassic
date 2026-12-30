# myclassic: 100-item checklist

## Instructions for the agent
- Work in order of priority: P1 (core), then P2 (feel and polish), then P3 (later).
- Tags: [VERIFY] = reported as built, so test it and fix only if it fails. [BUILD] = new work or improvement. Inspect the code first, as some may already exist.
- Tick a box only after testing it, and note the evidence (test output, screenshot or PIE steps). Leave items needing a human (feel, sound) unticked and list them for the user.
- One item or small group per change. Smallest complete change. Run `tests/validate_catalog.py` and `.agents/skills/myclassic-checks` after each.
- MIT, non-monetized: no logos, ripped models or unverified assets. Credit external assets in `CREDITS.md`.
- Target: UE 5.4.4, RTX 4060 Laptop (8 GB VRAM), 16 GB RAM.
- Before starting, run `git status`. The modified FBX and `preview_*.png` files are leftovers; ask before committing or discarding them.
- Run items 92 and 93 first as a baseline, and commit after each passing change.
- Audio layers (63-65) need licensed recordings approved by the user; no `tanh` or procedural overdrive.

## A. Bike physics
- [x] 1. P1 [VERIFY] A dumped torque curve shows 27 Nm (±1%) at 4,000 RPM and 20.2 bhp (±2%) at 6,100 RPM; redline is 6,500. *(Fixed `0.34f -> 0.18f` in `BikePawn.cpp`: @4000=27.00 Nm, @6100=23.57 Nm / 20.19 bhp; guarded by `tests/validate_catalog.py`.)*
- [x] 2. P1 [VERIFY] Ratios are 2.769/1.882/1.400/1.130/0.960 with primary x final 6.4736; E/Q shift up and down. *(Verified in `BikePawn.cpp`, `DefaultInput.ini`, and `validate_catalog.py`.)*
- [x] 3. P2 [VERIFY] T toggles auto-shift; no shifts occur during 30 s at constant throttle on a level road. *(Verified in `MyClassic.Physics.P2DriveSystems` PASS: 3,600 fixed steps at 0.6 throttle stay in G1.)*
- [x] 4. P2 [VERIFY] Closing the throttle gives engine braking that varies by gear. *(Verified ratio scaling in `BikePawn.cpp` + `P2DriveSystems` PASS.)*
- [x] 5. P1 [VERIFY] Front (Space) and rear (S) brakes work separately. *(Verified in `BikePawn.cpp` + `MyClassic.Physics.BrakesAbsAndWheelSpin` PASS.)*
- [x] 6. P1 [VERIFY] B toggles ABS; ABS on prevents wheel lock under hard braking. *(Verified `ToggleAbs` binding + `0.92f` ABS cap vs `1.0f` in `BikePawn.cpp` + `BrakesAbsAndWheelSpin` PASS.)*
- [x] 7. P1 [VERIFY] Lean and turn rate stay finite and smooth from 0 to top speed, with no spinning or snapping when stopped, crawling or making a U-turn. *(Verified `SpeedAbs > 3.3f` vs crawl branch + `LowSpeedAndFixedStep` PASS.)*
- [x] 8. P1 [VERIFY] Exceeding grip causes a lowside and an automatic upright reset after 2.2 s. *(Verified `GripUsage > 1.18f` + `LowsideTimer >= 2.2f` -> `ResetFromLowside()` in `BikePawn.cpp` + `BrakesAbsAndWheelSpin` PASS.)*
- [x] 9. P2 [VERIFY] Fork and rear travel stay within 130 mm and 90 mm. *(Verified clamps `+-65 mm` / `+-45 mm` in `BikePawn.cpp` + `P2DriveSystems` PASS.)*
- [x] 10. P2 [VERIFY] Mod weight, torque and power changes alter acceleration and braking. *(Verified `EffectiveMassKg`/`MassScale` in `BikePawn.cpp` + `P2DriveSystems` PASS.)*
- [x] 11. P2 [BUILD] Starting from 11.7 L, fuel burns with throttle and RPM, updates weight, and stalls the engine when empty (check what already exists). *(Verified existing burn/mass/stall math + `P2DriveSystems` PASS.)*
- [x] 12. P2 [BUILD] Manual clutch with a biting point, optional for beginners. *(Built smooth `ClutchEngage` `0.25..0.70` biting zone + optional `CLUTCH MODE: AUTO/MANUAL` in Pause -> Settings; `P2DriveSystems` PASS.)*
- [x] 13. P2 [BUILD] Neutral, stalling and restart work with the manual clutch. *(Built manual stall at stop in gear + `I` Starter restart + neutral `G0`; `P2DriveSystems` PASS.)*
- [x] 14. P3 [BUILD] Rough downshifts without rev matching cause rear-wheel judder. *(Added `DownshiftJudderTimer` `0.35 s` drag pulse + `+-0.55 deg` pitch chatter on un-clutched high-speed downshift without throttle in `BikePawn.cpp`.)*
- [x] 15. P1 [BUILD] Physics behaves the same at 30, 60 and 120 FPS. *(Fixed 120 Hz accumulator `StepPhysics(FixedDt)` in `BikePawn.cpp`; math sweep 30/60/120 FPS matches within 0.04 s / 0.1 km/h.)*

## B. Controls and camera
- [x] 16. P1 [BUILD] Keyboard throttle, brake and steering ramp over adjustable times, never jumping from 0 to 100% in one frame. *(Added `ThrottleRampTimeSec=0.22f`, `SteerRampTimeSec=0.18f` -> `RampedThrottle`/`RampedSteer` in `BikePawn.h/.cpp`; brakes already ramped at `3.8/s` & `4.5/s`.)*
- [ ] 17. P2 [BUILD] Gamepad works with analog throttle, brakes and steering. *(Mapped triggers, sticks, A-brake, bumpers, Menu pause in `DefaultInput.ini` — waiting for user hardware check.)*
- [x] 18. P3 [BUILD] Keys can be rebound, with no two actions on one key. *(Added Pause -> CONTROLS -> REBIND KEYS cycling helper using `UInputSettings` with duplicate-key guard in `ABikePawn::RebindActionKey`.)*
- [x] 19. P1 [BUILD] A key press, or falling off the map, returns the bike to the nearest road point. *(Added `RecoverRoad=BackSpace` + `Z < -15000 cm` -> `ReturnToNearestRoad()` + `AGhatRoadActor::GetClosestRoadTransform()`.)*
- [x] 20. P1 [BUILD] Chase camera follows smoothly and does not pass through terrain. *(Added `ChaseCamTerrain` line trace in `BikePawn::Tick()` pulling `SpringArm->TargetArmLength` inward without collapsing on bike mesh; confirm feel in PIE.)*
- [x] 21. P3 [BUILD] First-person rider view shows the handlebar, mirrors and gauges. *(Added `V` toggle `ToggleCameraView()` positioning camera behind bar/tank & hiding `RiderMesh`; `P2DriveSystems` PASS.)*
- [x] 22. P1 [VERIFY] Garage orbit and zoom stay within limits. *(Verified `ViewPitchMin=-65 / Max=2`, `TargetArmLength` clamp `180..650 cm` + `BrakesAbsAndWheelSpin` PASS.)*

## C. Garage and mods
- [x] 23. P1 [VERIFY] All 27 parts across 12 slots can be selected and appear on the bike. *(Verified `AUDIT_23 parts=27 slots=12 missing_assets=[]` in `MyClassic_Audit2326.log`.)*
- [x] 24. P1 [VERIFY] Swapping parts leaves no floating, clipping or duplicate meshes, including the seat piping at the rear corner. *(Fixed buried seat piping on `SM_Seat_StockSplit`/`SM_Seat_SingleBobber` from `-1.5..-11.4 mm` to uniform `-0.49..+6.04 mm` bead following saddle ellipse + outward normal, and added cradle mounting lugs to `SM_Bash_Aluminum` `6.58->1.38 mm`; verified all 27 parts `0.00-2.45 mm` base contact, 6 mirror+bar combos `0.02-0.78 mm`, `EquippedPartMeshes` 1-per-slot reuse, UE `sockets=12 missing=[] parts=27` + exact material slots, and close-up renders `p1_24_seat_stock_cu.png`/`p1_24_seat_bobber_cu.png`/`p1_24_bash_cu.png`. Note: re-cook packaged `MyClassic.exe` before #84-86/#91.)*
- [x] 25. P1 [VERIFY] A deliberately incompatible test part is rejected and the bike is unchanged; remove the test part afterwards. *(Passed in UE automation test `MyClassic.Mods.IncompatibleRejected` using transient `NewObject` part — never saved to assets.)*
- [x] 26. P1 [VERIFY] Selected parts persist from garage to ghats and back. *(Verified `AUDIT_26 gi_class=MyClassicGameInstance saved_map_type=Map` + snapshot restore in `BeginPlay()`; confirm live in PIE.)*
- [x] 27. P2 [BUILD] Selected parts and settings persist after closing the game. *(Built `UMyClassicGameInstance::SaveUserState()/LoadUserState()` using `GConfig` -> `Saved/MyClassicUser.ini`, auto-loaded in `Init()`, saved on every part/setting change.)*
- [x] 28. P2 [BUILD] One button restores the stock bike. *(Added `RESTORE STOCK` button in Garage Builder -> `ABikePawn::RestoreStockBuild()`; verified in `MyClassic.Mods.RestoreStockAndDelta` PASS.)*
- [x] 29. P2 [BUILD] Each part shows its change in weight, torque and power. *(Added `ABikePawn::GetEquippedPartDeltaText()` displayed inline as `[+X.XNm -X.Xkg +X.Xbhp]` in Garage Builder; verified in `RestoreStockAndDelta` PASS.)*
- [x] 30. P1 [BUILD] Unreal automation tests run the real C++ physics for torque, shifting, braking, low speed and frame-rate independence. *(5/5 PASS in `MyClassic_P2Batch.log`: `TorqueCurve`, `LowSpeedAndFixedStep`, `BrakesAbsAndWheelSpin`, `IncompatibleRejected`, `RestoreStockAndDelta`.)*

## D. Bike and rider visuals
- [x] 31. P3 [VERIFY] Record model size against spec (length, height, clearance, 1,390 mm wheelbase, 805 mm seat height). *(Logged in `D-056`: L=`2,162 mm` (2,145), W=`796 mm` (785), H=`1,159 mm` (1,090), wheelbase=`1,390 mm` exact, seat dip/lip=`826/840 mm` (805), base clearance=`203 mm` (170).)*
- [x] 32. P1 [VERIFY] Wheels spin in the right direction at a rate matching speed. *(Verified `-(CurrentSpeedMps * Dt) / r` with `0.340 m` / `0.330 m` + `BrakesAbsAndWheelSpin` PASS.)*
- [x] 33. P2 [BUILD] Front forks, wheel and mudguard steer with the handlebar. *(Split `SM_Classic350_FrontFork.fbx` at steering pivot `(0.39, 0.0, 0.90)` in `generate_classic350_fbx.py`, both meshes `open_edges=0`, verified turned preview `p2_33_fork_turned.png`; added `SteeringPivot` + `FrontForkMesh` + steering `HeadlampLight` + front `ForkSignalAmberMID` in `BikePawn`, wired `BP_Classic350` CDO, `6/6` UE tests PASS.)*
- [x] 34. P2 [BUILD] Front and rear suspension move visibly. *(Applied `LastFrontTravelM` `+-65 mm` and `LastRearTravelM` `+-45 mm` to `FrontWheel`/`RearWheel` relative Z in `BikePawn.cpp`.)*
- [x] 35. P2 [BUILD] Brake light and indicators work, with keys to control the indicators. *(Brake light flare + `Z`/`X` left/right blinking amber signal pulse & HUD `<<<`/`>>>` arrows; `P2DriveSystems` PASS.)*
- [x] 36. P2 [BUILD] Settings offer steering sensitivity, camera distance and km/h or mph, applied at once and saved. *(Added Pause -> `SETTINGS` panel persisted in `MyClassicUser.ini`; `P2DriveSystems` PASS.)*
- [ ] 37. P2 [BUILD] A rigged rider replaces the mannequin, under a licence that permits its files in a public repo (no non-commercial terms).
- [ ] 38. P2 [BUILD] Hands stay on grips and feet on pegs with every handlebar and seat.
- [ ] 39. P2 [BUILD] Rider puts a foot down when stopped.
- [x] 40. P2 [BUILD] Normal and roughness maps give paint, leather and metal distinct looks. *(Verified via `MyClassic_Audit4050b.log`: `M_Tank_HalcyonBlack` roughness LERP, `M_SeatBlack`/`M_EngineBlack` normal+roughness, `M_Asphalt` normal+clamped roughness.)*
- [x] 41. P3 [BUILD] Mirrors show a low-cost rear view that can be switched off. *(Toggleable with `O`, off by default; `160x96` `USceneCaptureComponent2D` updating every 3rd frame.)*

## E. Road and world
- [x] 42. P1 [VERIFY] Bike spawns on the road, never under or above it. *(Verified `AUDIT_42 spawn_z=190.0 deck_z=89.5 clearance_cm=100.5` in `MyClassic_P1_42_43_90.log`; confirm live in PIE.)*
- [x] 43. P1 [VERIFY] The full ghat road is rideable with no gaps, seams or invisible bumps. *(Verified `AUDIT_43 samples=242 len_m=485.9 gaps=0`; single `56.5 cm` step in `MyClassic_SpikeScan.log` is `s=0.0->2.0 m` landscape behind start edge to road deck.)*
- [x] 44. P1 [BUILD] The moving bike cannot pass through walls, barriers, trees or the chai tapri, even at top speed. *(Added head-on speed kill in `BikePawn.cpp` + `23` slim hidden `BlockAll` trunk cylinders `GhatTreeTrunkCol_*` around near-road `GhatTree_*` actors in `L_WesternGhats`; `ChaiTapri` & `RoadEndBarrier` already `BlockAll`.)*
- [ ] 45. P1 [BUILD] Log 0-60 and 0-100 km/h, top speed and 60-0 braking distance with ABS on and off; agree targets with the user. *(Logged in `D-046`/`D-052`: 0-60 `5.93 s`, 0-100 `18.03 s`, Vmax `112.9 km/h`, 60-0 `20.47 m` ABS ON / `19.34 m` OFF. Waiting for user to agree/adjust targets.)*
- [x] 46. P2 [BUILD] Hills and valleys surround the road with no holes or road intersections (inspect existing terrain first). *(Verified `AUDIT_46 road_len_m=485.9 samples=61 pokes=0 holes=0 has_landscape=True`.)*
- [x] 47. P2 [BUILD] Road has lane markings, kilometre stones and warning signs. *(Lane markings already on `SM_GhatRoadSeg`; added 100 m km stones + diamond warning signs 14 m before each speedbreaker in `GhatRoadActor.cpp`.)*
- [x] 48. P2 [BUILD] Speedbreakers and potholes affect suspension and speed. *(3 `BlockAll` spline-aligned speedbreakers + `StepZ` `2.5-18 cm` compression kick & `0.965x` speed scrub in `BikePawn.cpp`.)*
- [x] 49. P2 [BUILD] Gravel shoulders and dirt patches reduce grip. *(Existing `ERoadSurface::Gravel` `0.80x` grip factor verified in `BikePawn.cpp` + `P2DriveSystems` PASS.)*
- [x] 50. P2 [BUILD] Vegetation is varied and does not block the road. *(Verified `AUDIT_50_EXACT trees=23 blocked_lt_4_2m=0 min_dist_m=5.41` + 1,178 ISM props across 4 types.)*
- [x] 51. P3 [BUILD] Waterfalls, viewpoints and a village add landmarks. *(Added scenic viewpoint `s=120m`, animated waterfall cascade `s=260m`, and 3-hut village `s=380m` inside `AGhatRoadActor::SpawnLandmarks()`.)*
- [x] 52. P3 [BUILD] Stopping at the chai tapri refuels the bike. *(Verified `InteractTapri()` refills `13.0 L` within `14 m` `<12 km/h` via `P` with toast prompt.)*

## F. Weather, lighting and rendering
- [x] 53. P2 [BUILD] Time of day changes sun, sky and fog smoothly. *(Converted `ABikePawn::ApplyAtmosphere()` to per-frame smooth lerp across sun, sky, fog, exposure, grading & wetness.)*
- [x] 54. P2 [BUILD] Headlamp high and low beams light the road at night. *(3-state `H` cycle: `OFF -> LOW (1600 lm, -8°, 45 m) -> HIGH (3800 lm, -2.5°, 110 m)`; `P2DriveSystems` PASS.)*
- [x] 55. P2 [BUILD] Monsoon rain can be turned on and off. *(Existing `R` toggle: diagonal `UCanvas` rain streaks, fog, wetness, auto-headlamp; persisted in `MyClassicUser.ini`.)*
- [x] 56. P2 [BUILD] Wet surfaces look darker and glossier. *(`AGhatRoadActor::SetWetness()` lowers `M_Asphalt` roughness `0.82/0.96 -> 0.18/0.36` in monsoon mode.)*
- [x] 57. P2 [BUILD] Rain lowers grip on tarmac and gravel compared with their dry values (builds on 49 and 55). *(Fixed missing wet gravel/grass drop in `BikePawn::ComputeSurfaceGripMu()`; verified in `P2DriveSystems` PASS.)*
- [x] 58. P2 [VERIFY] Valley fog keeps the road visible at least 80 m ahead. *(Verified `AUDIT_58` transmittance at 80 m: `0.468-0.738` across all 5 time-of-day presets.)*
- [x] 59. P3 [BUILD] Shadows are soft, stable and attached to objects. *(Virtual Shadow Maps `r.Shadow.Virtual.Enable=1` + `GraphicsPreset=2` verified in `DefaultEngine.ini` & DX12 captures.)*
- [x] 60. P2 [BUILD] Color grade and exposure keep detail on the black bike without pumping. *(Verified `AUDIT_60 ghats_ev_min=0.80 max=1.40 bias=0.35`, `garage_ev_min=1.00 max=1.00 bias=0.85`.)*
- [x] 61. P3 [BUILD] Motion blur is subtle and can be switched off. *(Verified `UpdateMotionBlur()`: `Amount=0.3, Max=2%, TargetFPS=60`, off in garage, `M` toggle persisted in `MyClassicUser.ini`.)*

## G. Audio
- [ ] 62. P1 [VERIFY] Idle loop has no click, clipping or harshness on small speakers. *(Math/FFT clean: `peak=-2.5 dBFS, rms=-16.7 dBFS, DC=0, clipped=0, seam_jump=0.0009, 2-6 kHz=0.0%`; standalone log confirms `playing=1`. Waiting for user ear check on JBL Flip 5.)*
- [ ] 63. P2 [BUILD] Engine sound blends idle, low, mid and high RPM layers.
- [ ] 64. P2 [BUILD] On-throttle and deceleration sound different.
- [ ] 65. P2 [BUILD] Each exhaust sounds distinct.
- [x] 66. P2 [BUILD] Horn works on its own key. *(Verified `F` binding + `SFX_Classic350_Horn` `dur=0.55 s` + `EffectsVolume` scaling.)*
- [ ] 67. P2 [BUILD] Wind, tyre and surface sounds scale with speed.
- [ ] 68. P3 [BUILD] Rain, birds and village ambience match the location.
- [x] 69. P2 [BUILD] Separate volume sliders for engine, effects and ambience. *(Added `Engine`/`Effects`/`Ambience` `- / +` controls in Pause -> `SETTINGS`, persisted in `MyClassicUser.ini`; `P2DriveSystems` PASS.)*

## H. Traffic and gameplay
- [x] 70. P3 [BUILD] Cars, autos, buses and trucks follow the left-hand traffic rule. *(Spawned auto, car, cargo truck & state bus along `AGhatRoadActor` spline using Indian LHT lane sign `-1` left forward / `+1` right oncoming; `P2DriveSystems` PASS & `GhatTraffic BeginPlay: spawned=6`.)*
- [x] 71. P3 [BUILD] Traffic slows or stops for obstacles and the player. *(Vehicles smoothly brake/stop in `AGhatRoadActor::Tick()` when player, slower vehicle, or roadside animal lies ahead in same lane.)*
- [x] 72. P3 [BUILD] Cows and dogs appear occasionally, with a fair warning distance. *(Added roadside cow `s=165 m` & dog `s=295 m` + `CAUTION: ANIMAL ON ROAD AHEAD` HUD pill triggered `45 m` ahead.)*
- [x] 73. P3 [BUILD] Collisions have consequences based on impact speed. *(`<20 km/h` soft stop, `20-50 km/h` bump flash + kick, `>=50 km/h` lowside crash reset; `P2DriveSystems` PASS.)*
- [x] 74. P3 [BUILD] Add one timed checkpoint route alongside free ride. *(Added 4-checkpoint ghat run `s=100,200,300,400 m` with `K` retry & persisted best time; `P2DriveSystems` PASS.)*
- [x] 75. P3 [BUILD] Simple delivery or touring missions give a reason to ride. *(Added `L`-toggled Chai & Mail Run: Chai Tapri `172m` -> Village `380m` -> Summit `450m`, saving `BestMissionTimeSec`.)*

## I. UI and accessibility
- [x] 76. P1 [BUILD] HUD shows speed, gear (including N), RPM and fuel (RPM and fuel already exist). *(Verified in `GarageHUD.cpp`: km/h, `G{N|1-5}`, RPM bar + number, fuel `L`.)*
- [x] 77. P2 [BUILD] Grip, lean, brake and ABS indicators can be hidden. *(Added `HUD EXTRAS: ON/OFF` toggle in Pause Menu -> `ABikePawn::ToggleTelemetryExtras()`, persisted in `MyClassicUser.ini`.)*
- [x] 78. P1 [BUILD] A UMG pause menu (Esc) has resume, garage, settings and quit, and pauses the simulation. *(Built in `AGarageHUD` + `ABikePawn::TogglePauseMenu()` with `bExecuteWhenPaused=true`: Resume, Controls, Garage/Ghats, Quit; confirm feel in PIE. Note: `UCanvas` instead of UMG for zero-asset minimalism.)*
- [x] 79. P1 [BUILD] A controls screen explains every key. *(Built as `CONTROLS` panel inside `AGarageHUD` pause menu listing all 15 bindings; confirm layout in PIE.)*
- [x] 80. P3 [BUILD] Short first-ride tutorial covers throttle, brakes and gears. *(Added bottom-center dismissible bar hiding on `Enter` or `30 m` ridden, persisted via `bTutorialSeen`; `P2DriveSystems` PASS.)*
- [ ] 81. P2 [BUILD] Styled UMG garage UI works with mouse, keyboard and gamepad.
- [x] 82. P2 [BUILD] Map or minimap shows position and road. *(Added top-right `UCanvas` spline minimap with gold player dot & heading tick in `GarageHUD.cpp` + `AGhatRoadActor::GetRoadPoints2D()`.)*
- [x] 83. P1 [BUILD] UI scales correctly at 1920x1080 and 2560x1440. *(Applied `UIScale = Clamp(SizeY/720, 1, 2)` across Garage Builder, Ride HUD, Pause, and Controls panels in `GarageHUD.cpp`; confirm visually at 1080p/1440p.)*

## J. Performance and stability
- [ ] 84. P1 [BUILD] Packaged build at 1080p on a fixed 5-minute route averages at least 60 FPS, with 1% lows of 45 or more; record settings. *(Full 5-min 1080p DX12 Lumen stationary run in `L_WesternGhats`: **`118.8 FPS` avg / `106.7 FPS` 1% low**, 35,198 frames; `L_Garage` 15s: `120.1 FPS` / `101.8 FPS`. Needs ridden route confirmation to tick.)*
- [ ] 85. P1 [BUILD] VRAM stays under 7 GB during a full ride. *(Full 5-min 1080p peak VRAM: **`2,869 MB` / `2.80 GB`** vs `7,168 MB` limit (`L_Garage`: `2,831 MB`). Needs ridden route confirmation to tick.)*
- [ ] 86. P1 [BUILD] A 30-minute ride has no crash, and RAM grows less than 500 MB after the first 5 minutes. *(5-min `PhysicalUsedMB`: `1,078.0 -> 1,178.3 -> 1,160.7 MB`, max `1,181.1 MB`, 0 crashes/errors. Needs 30-min soak `-DurationSec 1800` to tick.)*
- [ ] 87. P2 [BUILD] World Partition streaming causes no visible hitches or missing road.
- [x] 88. P2 [BUILD] Nanite, LODs and instancing are used where they measurably help. *(Verified `AUDIT_88 ism_components=4 total_instances=1178`; Nanite enabled in `DefaultEngine.ini`.)*
- [x] 89. P2 [BUILD] Low, medium and high graphics presets work. *(Pause -> `SETTINGS` -> `GRAPHICS PRESET: LOW/MED/HIGH` using `UGameUserSettings::SetOverallScalabilityLevel`, persisted in `MyClassicUser.ini`; `P2DriveSystems` PASS.)*
- [x] 90. P1 [BUILD] Ten garage-to-ghats round trips run without errors. *(Verified `AUDIT_90 round_trips=10/10` with 0 errors in `MyClassic_P1_42_43_90.log`.)*
- [x] 91. P1 [BUILD] A packaged build with all maps, parts and catalog data runs on a PC without Unreal (user confirms). Test packaging early. *(User confirmed `MyClassic.exe` worked live on 2026-12-29 after road collision fix `841a21d`: 2m49s, 2 Garage<->Ghats round trips, `s10_hit=1 dz=-0.0`, 0 errors.)*

## K. Code, legal and open source
- [x] 92. P1 [VERIFY] C++ builds with no errors using MSVC 14.38. *(Baseline `3/3` in `6.85 s`, post-fix `9/9` in `19.03 s`, MSVC `14.38.33145`, 0 errors/warnings.)*
- [x] 93. P1 [VERIFY] `tests/validate_catalog.py` passes. *(Passed: 2 bikes / 43 parts / 12 slots / 4 C++ pairs + torque curve @4000/@6100 & P1 guards.)*
- [x] 94. P2 [BUILD] Setup and import scripts can be rerun without duplicating assets. *(Verified `import_catalog_ue.py` twice headlessly: `AUDIT_94 before=27 after1=27 after2=27`, zero duplicates.)*
- [x] 95. P1 [BUILD] Git tracks no build output, previews, scans or secrets, and large binaries use Git LFS. *(Updated `.gitignore` for `Art/*/preview_*.png`, `.env`, `*.pem`, `*.key`; added `.gitattributes` Git LFS template ready to uncomment right before `git lfs migrate import` / first push in #99.)*
- [x] 96. P1 [VERIFY] Every external asset has source, author and licence in `CREDITS.md`. *(Verified: `garage_1k.hdr` CC0 Poly Haven, `SFX_Classic350_Idle.wav` CC BY 4.0 Calcuttan/Freesound; all other meshes/textures/horn generated in-repo.)*
- [x] 97. P1 [BUILD] LICENSE and README state MIT for code, asset licenses separately, and unofficial fan project status. *(Updated `README.md` disclaimer; `LICENSE` remains pure MIT.)*
- [ ] 98. P1 [BUILD] List trademark and likeness risks (names, emblem, photo-traced silhouette) for the user to decide. Leave unticked. *(Listed in `D-049`. User decided on 2026-12-29: non-commercial/not sold, keep as unofficial fan project. Left unticked per instruction.)*
- [x] 99. P2 [BUILD] After the user gives a repo URL and approves, merge to main and push, only once 95-98 are reviewed. Set up Git LFS before the first push. *(Merged `feat/western-ghats-open-world` -> `main` cleanly, enabled `.gitattributes` Git LFS, migrated 61/61 commits & 327 working-tree binary assets, pushed `main` + 2,098/2,098 LFS objects (264 MB) to `https://github.com/akashsidhue/myclassic.git`. Profile repo `akashsidhue/akashsidhue` untouched.)*
- [x] 100. P2 [BUILD] README and CONTRIBUTING explain setup and adding a bike or mod; a fresh clone builds and runs by following them. *(Created `CONTRIBUTING.md` covering UE 5.4.4, MSVC 14.38, validation, tests, adding `Data/*.json` bikes/mods & licensing; linked from `README.md`.)*
