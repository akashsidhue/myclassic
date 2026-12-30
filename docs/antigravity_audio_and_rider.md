# myclassic: engine audio and rigged rider tasks

Do Task A, then Task B. Follow AGENTS.md, ponytail style and the myclassic-checks
checklist. Gamepad work (#17, F14) is deferred: skip it and leave it unticked.
I will not make or rig anything by hand. Automate it, and ask me only for
logins, licence decisions, or listening and riding tests.

## Task A: engine audio (#63-65, #67-68, F11-F13, C16)

A1. Search the internet (Freesound, OpenGameArt, Wikimedia Commons first) for:
- single-cylinder 4-stroke motorcycle: idle, low, mid, high RPM, deceleration
  (Royal Enfield 350/500 preferred; another big single is acceptable)
- horn, wind, tyres on tarmac and gravel, scrape, impact, glass, rain, birds,
  village ambience

A2. Licence rules: CC0 or CC BY only. No NC, ND, SA, "royalty free" with a
redistribution ban (including Pixabay), YouTube rips or unclear licences.

A3. Before adding anything, show me a table: sound, link, author, licence, which
layer it covers, and what is still missing. Wait for my approval. If a download
needs a login, ask me to download the file; do not work around it.

A4. Keep the existing Bullet 350 idle. Cut steady seamless loops, equal-power
crossfade, 44.1 kHz 16-bit mono, -3 dBFS peak, no tanh or overdrive.

A5. MetaSounds: all layers looping together, crossfade by RPM, blend on-load and
decel by throttle, pitch shift within about +/-20%. Make the three exhausts
differ by EQ and level, and say plainly that they are processed variants.

A6. If no good recording exists for a layer, derive it from the closest licensed
one, label it a placeholder, and leave that item unticked. Credit every file in
CREDITS.md.

## Task B: rigged rider (#37-39, F15, C14)

B1. Tool: MPFB 2 (MakeHuman for Blender), needs Blender 4.2 LTS or newer. First
check that it loads and runs headless in Blender 5.3.1. If it fails, use a
portable Blender LTS alongside it, without replacing 5.3.1.

B2. New script scripts/generate_rider_fbx.py: create an adult male about 175 cm,
add MPFB's game-engine rig, and dress him in jacket, jeans, boots, gloves and
the existing helmet. Use only CC0 assets; check each clothing asset's licence.
Keep under about 40k triangles and 1K textures. Delete body faces hidden under
clothes.

B3. Export FBX with the same scale settings as the bike script. Import with a UE
Python script as a Skeletal Mesh with a Physics Asset. Check height and axis
orientation in cm. Both scripts must be safe to rerun.

B4. Pose: add sockets for seat (hips), grips (hands) and pegs (feet), defined
per handlebar and seat part in Data/*.json. Drive hands and feet with Two Bone
IK (Control Rig or an AnimInstance in C++), with elbow and knee pole targets.
Rotate the hands to wrap the grips and curl the fingers.

B5. Motion: lean the torso in corners and braking, turn the head into corners,
follow the handlebar steering, and put the left foot down below about 3 km/h,
blending smoothly.

B6. Crash (C14): on a big crash, detach the rider and enable ragdoll with an
impulse from bike velocity. On reset, disable physics, reattach and restore the
pose. Small falls keep him seated. No blood or injury.

B7. Keep the old rider as a fallback until the new one passes. Keep the rider
hidden in the garage, and keep first-person view and crash replay working.

## Verify
- Run tests/validate_catalog.py, all C++ automation tests and the packaged build.
- Rider: screenshots from side, front and rear for all 3 handlebars and every
  seat, plus a clip of stop, corner and crash. Report frame time and VRAM.
- Audio: give me a rev-sweep WAV to listen to. Do not tick listening items until
  I confirm.
