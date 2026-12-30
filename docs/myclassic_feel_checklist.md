# myclassic: graphics, game feel and crash physics checklist

## Instructions for the agent
- This goes deeper than `myclassic_100_checklist.md`. Where they overlap, do the work once and tick both.
- All instructions in the 100-item list also apply. Where the two lists differ, follow this one.
- Order: all P1 items in both lists, then P2, then P3. Build the crash test map (C2) before C1. Inspect existing code and assets first.
- Smallest complete change. Run `tests/validate_catalog.py` and `.agents/skills/myclassic-checks` after each.
- Target: UE 5.4.4, RTX 4060 Laptop 8 GB, 16 GB RAM. Visual changes must still meet items 84 and 85 of the main list.
- Still visuals need same-camera before/after screenshots; motion and lighting changes need a short clip from a fixed route. Feel items need the user to ride in PIE; leave them unticked until the user confirms.
- Numbers marked "start" are tuning starting points, not specs.
- Keep crashes non-graphic: no blood or injury.

## A. Graphics
- [x] G1. P1 Fixed test cameras in both maps give repeatable before/after shots.
- [ ] G2. P1 Shade-to-sun exposure adapts smoothly within about 1 s, keeping detail on the black bike.
- [x] G3. P1 Stealth Black paint shows shape and highlights, not a flat black.
- [x] G4. P2 Paint, chrome, rubber, leather and cast metal are clearly different materials.
- [ ] G5. P2 Road, ground and walls have normal and roughness detail with no obvious tiling.
- [ ] G6. P2 Road has worn tyre tracks, patches, edge dirt and lane paint.
- [ ] G7. P2 Road edges blend into terrain with no floating or gaps.
- [ ] G8. P2 Shadows stay attached and stable at speed.
- [ ] G9. P2 Crevices and contact points have ambient occlusion without muddiness.
- [ ] G10. P2 Vegetation is varied, sways in wind and has no visible pop-in within 50 m (start).
- [ ] G11. P2 Distant hills, fog and sky give depth.
- [ ] G12. P2 No visible flicker, shimmer or ghosting on spokes, cables or leaves.
- [ ] G13. P2 Headlamp, DRL, brake light and indicators glow and light the surroundings correctly.
- [x] G14. P2 Golden-hour ghats are warm and the garage neutral; night and rain are not forced warm.
- [ ] G15. P2 Wet road darkens, reflects and forms puddles in rain.
- [ ] G16. P3 Dust and water spray come off the rear wheel on the right surfaces.
- [ ] G17. P3 Dirt and wetness build up on the bike and clear in the garage.

## B. Game feel
- [ ] F1. P1 Input starts to take effect by the next frame, then ramps smoothly.
- [ ] F2. P1 Pulling away feels weighty but easy, with no jerk.
- [ ] F3. P1 Lean builds progressively; releasing steering returns the bike upright smoothly (adjustable assist).
- [ ] F4. P1 The bike stays upright and steady from walking pace to a stop.
- [ ] F5. P1 No visible camera jitter at 30, 60 and 120 FPS.
- [ ] F6. P1 Braking pitches the bike forward and acceleration squats it, without overshoot.
- [ ] F7. P2 Horizontal FOV goes from 75 degrees at rest to 85 at 100 km/h (start).
- [ ] F8. P2 Camera leans a little with the bike (start: 20 to 30% of lean).
- [ ] F9. P2 Gear changes have a brief torque cut, sound and small pitch movement.
- [ ] F10. P2 Engine vibration is visible at idle and fades smoothly, not distracting.
- [ ] F11. P2 Engine sound follows RPM and load with no gaps or sudden jumps.
- [ ] F12. P2 Wind and tyre sound rise with speed.
- [ ] F13. P2 Potholes, speedbreakers and gravel are felt in suspension, camera and sound.
- [ ] F14. P2 Gamepad vibration reflects engine, bumps, ABS and impacts (needs gamepad support).
- [ ] F15. P2 With a rigged rider, the body shifts in corners and braking, and a foot goes down at stops.
- [ ] F16. P1 Grip loss warns the player before a fall, through sound, movement or HUD.
- [x] F17. P1 Camera shake, camera lean, FOV change, motion blur and vibration each have an off setting.
- [ ] F18. P3 Heavier mods are noticeably different to ride.
- [ ] F19. P1 Tyres stay on the road through lean, slopes and crests, with no floating or sinking.
- [ ] F20. P1 Visible handlebar angle is larger at low speed and very small at speed, with a brief countersteer on turn-in.
- [ ] F21. P2 Footpeg scrape (sound, sparks) warns of the lean limit.
- [ ] F22. P2 When stopped on a slope, a brake or the rider's foot holds the bike without creeping.

## C. Crash physics
- [x] C1. P1 At up to 150 km/h (start), repeated hits at varied angles and at 30 FPS never pass through walls, barriers, trees or buildings.
- [x] C2. P1 A test map has repeatable wall, kerb, ramp and obstacle crashes at set speeds.
- [x] C3. P1 Speed into the surface decides the result (start: under 10 km/h bump, 10-25 wobble, over 25 crash).
- [x] C4. P1 Impacts under 10 km/h into the surface never cause a crash.
- [x] C5. P1 Glancing hits deflect the bike; head-on hits stop it.
- [x] C6. P1 A lowside leaves along the direction of travel, slows by surface friction, follows the slope and comes to rest.
- [x] C7. P1 Reset happens once the bike is at rest (2.2 to 6 s) or on the reset key: upright, on the nearest clear road point, facing along the road.
- [x] C8. P1 Reset clears velocities, lean, steering, wheel lock and crash state; held keys do nothing until released.
- [x] C9. P1 No crash sinks the bike, throws it more than 3 m up (start) or leaves it spinning.
- [x] C10. P1 At 30, 60 and 120 FPS the same scripted crash gives the same result and a rest position within 1 m (start).
- [ ] C11. P3 With ABS off, releasing a locked rear brake while the rear is far out of line can highside; small slides recover.
- [ ] C12. P2 Hard front braking at large lean can lose the front even with ABS on (it is not cornering ABS); with ABS off it happens sooner.
- [ ] C13. P2 Upright with ABS off, a locked front causes a fall unless released quickly; a locked rear skids and stays controllable.
- [ ] C14. P3 With a rigged, licensed rider, the rider separates from the bike and ragdolls in big crashes.
- [ ] C15. P1 Camera follows the crash smoothly without clipping into geometry.
- [ ] C16. P2 Scrape, impact and glass sounds scale with impact speed.
- [ ] C17. P2 Sparks on tarmac and dust on dirt appear at contact points.
- [x] C18. P2 The engine stalls after a fall and restarts on reset.
- [x] C19. P3 Mirrors, indicators and crash guard show simple damage, repaired in the garage.
- [x] C20. P3 Crash guards reduce damage from low-speed falls.
- [ ] C21. P3 A short replay shows the last crash and can be skipped.
- [x] C22. P1 Leaving the road edge, dropping off a ledge or landing hard gives a clear result (ride on, wobble or crash) and a safe reset.
- [x] C23. P1 A wobble is a brief steering and camera disturbance, recoverable by easing off.
- [x] C24. P1 One crash state (riding, falling, sliding, at rest, resetting) controls input, camera, audio and HUD; pause works in all.
