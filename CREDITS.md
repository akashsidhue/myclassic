# Third-Party Asset Credits

Track every external 3D model, PBR texture, HDRI, and audio clip added to `myclassic` here before committing. Prefer **CC0** or **CC-BY** licenses only.

| Asset | Category | Source URL | Author | License | Notes |
|---|---|---|---|---|---|
| `Art/env/garage_1k.hdr` | Workshop HDRI (1K) | https://polyhaven.com/a/garage | Poly Haven (Dimitrios Savva / Greg Zaal) | CC0 | Used in `L_Garage` SkyLight for chrome & paint reflections |
| `Art/classic_350/SFX_Classic350_Idle.wav` | Exhaust audio loop | https://freesound.org/people/Calcuttan/sounds/158738/ | Calcuttan (Freesound) | CC BY 4.0 | Real 1986 Royal Enfield Bullet 350 idle (`BulletJuneEdited192012.wav`, `ss=8.0s t=6.5s`, original pitch, 48Hz–3200Hz JBL-safe EQ, equal-power crossfade loop) |
| `Art/audio/SFX_Classic350_Low.wav`, `_Mid.wav`, `_High.wav`, `_Decel.wav` | Engine RPM/decel layers (**placeholder**) | https://freesound.org/people/Calcuttan/sounds/158738/ | Calcuttan (Freesound) | CC BY 4.0 | Derived placeholder pitch/EQ loops from the 1986 RE Bullet 350 recording until dedicated steady RPM/decel recordings are available |
| `Art/audio/SFX_Exhaust_Stock.wav`, `_Touring.wav`, `_FreeFlow.wav` | Exhaust variants (**processed**) | https://freesound.org/people/Calcuttan/sounds/158738/ | Calcuttan (Freesound) | CC BY 4.0 | **Processed EQ/level variants** (no tanh/overdrive) of `SFX_Classic350_Idle.wav` |
| `Art/audio/SFX_Tyre_Gravel.wav` | Gravel tyre loop | https://freesound.org/people/OBXJohn/sounds/251661/ | OBXJohn (Freesound) | CC0 | `Tires on Gravel Road 1`, trimmed 8 s equal-power loop, 44.1 kHz mono |
| `Art/audio/SFX_Crash_Impact.wav` | Crash impact SFX | https://freesound.org/s/237375/ | squareal (Freesound) | CC0 | `Car Crash`, trimmed 2.2 s, 44.1 kHz mono |
| `Art/audio/SFX_Crash_Metal.wav` | Metallic crash SFX | https://freesound.org/people/BehanSean/sounds/422438/ | BehanSean (Freesound) | CC0 | Downloaded as `422438__behansean__metallic-crash.wav`, trimmed 2.0 s, 44.1 kHz mono (verify licence badge on page before public release) |
| `Art/audio/SFX_Scrape_Loop.wav` | Scrape slide loop | https://freesound.org/s/587443/ | SamsterBirdies (Freesound) | CC0 | `Scrap metal dropping / crashing`, 5.75 s equal-power loop |
| `Art/audio/SFX_Crash_Glass.wav` | Glass shatter SFX | https://freesound.org/s/41348/ | datasoundsample (Freesound) | CC BY 4.0 | `glass shatter.wav`, trimmed 1.0 s, 44.1 kHz mono |
| `Art/audio/SFX_Ambience_Night.wav` | Night street loop | https://freesound.org/people/orlandorizo/sounds/683091/ | orlandorizo (Freesound) | CC0 | Downloaded as `683091__orlandorizo__urban-street-ambiance-at-night.wav`, trimmed 13.4 s equal-power loop (verify licence badge on page before public release) |
| `Art/audio/SFX_Wind_Placeholder.wav`, `_Tyre_Tarmac_Placeholder.wav`, `_Rain_Placeholder.wav` | Wind/tarmac/rain (**placeholder**) | Generated via `scripts/process_audio_assets.py` | Local procedural pink-noise filter | CC0 | Temporary placeholders until dedicated Freesound CC0/CC-BY clips are downloaded |
| `Art/classic_350/SK_Rider_MPFB.fbx` | Rigged rider skeletal mesh | Generated via `scripts/generate_rider_fbx.py` (MPFB 2 `game_engine` rig) | Local script + MPFB 2 | CC0 | 53 UE5 bones, 25,138 tris, original local leather jacket/jeans/boots/gloves/helmet garment meshes (zero external downloads, zero bare skin) |

## Shortlisted Free Sources (Not Yet Downloaded/Committed)

| Asset | Category | Source URL | License | Notes |
|---|---|---|---|---|
| Autoshop 01 HDRI | Workshop lighting | https://polyhaven.com/a/autoshop_01 | CC0 | Automotive shop interior |
| Small Workshop HDRI | Workshop lighting | https://polyhaven.com/a/small_workshop | CC0 | Compact indoor workshop |
| Table Mountain 1 HDRI | Golden hour sky | https://polyhaven.com/a/table_mountain_1 | CC0 | Low golden-hour sun over mountain plateau |
| Toposcope Sunset HDRI | Mountain sunset sky | https://polyhaven.com/a/toposcope_sunset | CC0 | Mountain-top sunset lighting |
| Asphalt / Road PBR sets | Road textures | https://polyhaven.com/textures | CC0 | Filter `Roads & Paving` / `Asphalt` (1K–4K) |
| Classic 350 3D base mesh | Bike model | GrabCAD / Printables (search `Classic 350`) | Check per file | Few free CC downloadable Classic 350 meshes exist on Sketchfab; verify redistribution license before committing to GitHub |
