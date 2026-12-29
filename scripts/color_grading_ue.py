"""Built-in UE 5.4 PostProcessVolume color grading presets (no external LUTs).

Add future moods (e.g. 'ghats_monsoon', 'ghats_noon', 'ghats_night') to GRADING_PRESETS
and pass the preset name to apply_color_grading().
"""

GRADING_PRESETS = {
    "ghats_golden_hour": {
        # Narrow auto-exposure (ExtendDefaultLuminanceRange=False -> linear luminance) so sky/trees don't pump.
        "auto_exposure_method": "AEM_HISTOGRAM",
        "auto_exposure_min_brightness": 0.72,
        "auto_exposure_max_brightness": 1.38,
        "auto_exposure_bias": 0.55,
        "auto_exposure_speed_up": 2.4,
        "auto_exposure_speed_down": 1.8,
        # Warm golden-hour white balance (6500 = neutral; higher = warmer).
        "white_temp": 7250.0,
        "white_tint": 0.0,
        # Gentle contrast + richer natural foliage without neon greens.
        "color_saturation": (1.08, 1.04, 1.02, 1.0),
        "color_contrast": (1.08, 1.08, 1.08, 1.0),
        "color_gamma": (1.00, 1.00, 1.00, 1.0),
        "color_gain": (1.02, 1.00, 0.98, 1.0),
        "color_offset": (0.002, 0.002, 0.003, 0.0),
        # Split toning: slightly warm highlights, slightly cool shadows, deeper non-neon midtone greens.
        "color_gain_highlights": (1.10, 1.03, 0.90, 1.0),
        "color_saturation_highlights": (1.04, 1.02, 0.98, 1.0),
        "color_gain_midtones": (1.03, 0.98, 0.92, 1.0),
        "color_gamma_midtones": (0.96, 0.94, 0.92, 1.0),
        "color_saturation_midtones": (1.06, 1.00, 0.96, 1.0),
        "color_gain_shadows": (0.91, 0.96, 1.07, 1.0),
        "color_gamma_shadows": (0.99, 1.00, 1.02, 1.0),
        "color_offset_shadows": (0.004, 0.005, 0.007, 0.0),
        "color_correction_shadows_max": 0.16,
        "color_correction_highlights_min": 0.45,
        # Very light vignette (lower than UE default 0.40).
        "vignette_intensity": 0.18,
        # Softer ACES toe keeps Stealth Black and shaded engine fins detailed.
        "film_slope": 0.86,
        "film_toe": 0.46,
        "film_shoulder": 0.26,
    },
    "garage_neutral": {
        # Locked exposure so orbiting never pumps brightness (linear luminance scale).
        "auto_exposure_method": "AEM_HISTOGRAM",
        "auto_exposure_min_brightness": 1.00,
        "auto_exposure_max_brightness": 1.00,
        "auto_exposure_bias": 0.85,
        "auto_exposure_speed_up": 3.0,
        "auto_exposure_speed_down": 3.0,
        # Strictly neutral white balance so all 4 tank paints stay color-accurate.
        "white_temp": 6500.0,
        "white_tint": 0.0,
        # Mild contrast only; zero saturation/hue tint shift; subtle black lift for Stealth Black.
        "color_saturation": (1.00, 1.00, 1.00, 1.0),
        "color_contrast": (1.05, 1.05, 1.05, 1.0),
        "color_gamma": (1.00, 1.00, 1.00, 1.0),
        "color_gain": (1.00, 1.00, 1.00, 1.0),
        "color_offset": (0.002, 0.002, 0.002, 0.0),
        "color_gain_highlights": (1.00, 1.00, 1.00, 1.0),
        "color_saturation_highlights": (1.00, 1.00, 1.00, 1.0),
        "color_gain_midtones": (1.00, 1.00, 1.00, 1.0),
        "color_gamma_midtones": (1.00, 1.00, 1.00, 1.0),
        "color_saturation_midtones": (1.00, 1.00, 1.00, 1.0),
        "color_gain_shadows": (1.00, 1.00, 1.00, 1.0),
        "color_gamma_shadows": (1.00, 1.00, 1.00, 1.0),
        "color_offset_shadows": (0.002, 0.002, 0.002, 0.0),
        "color_correction_shadows_max": 0.09,
        "color_correction_highlights_min": 0.50,
        # Clean studio frame with no corner darkening.
        "vignette_intensity": 0.0,
        "film_slope": 0.88,
        "film_toe": 0.50,
        "film_shoulder": 0.26,
    },
    # Reference presets mirrored inside ABikePawn::ApplyAtmosphere() for runtime N/R toggles.
    "ghats_dusk": {
        "auto_exposure_method": "AEM_HISTOGRAM",
        "auto_exposure_min_brightness": 0.65,
        "auto_exposure_max_brightness": 1.35,
        "auto_exposure_bias": 0.05,
        "white_temp": 7700.0,
        "white_tint": 0.0,
        "color_saturation": (1.06, 1.00, 1.02, 1.0),
        "color_gain_highlights": (1.14, 0.95, 0.84, 1.0),
        "color_gain_shadows": (0.82, 0.88, 1.12, 1.0),
        "vignette_intensity": 0.22,
    },
    "ghats_night": {
        "auto_exposure_method": "AEM_HISTOGRAM",
        "auto_exposure_min_brightness": 0.45,
        "auto_exposure_max_brightness": 1.10,
        "auto_exposure_bias": -0.55,
        "white_temp": 5400.0,
        "white_tint": 0.0,
        "color_saturation": (0.85, 0.88, 0.98, 1.0),
        "color_gain_highlights": (0.88, 0.94, 1.08, 1.0),
        "color_gain_shadows": (0.82, 0.88, 1.14, 1.0),
        "vignette_intensity": 0.24,
    },
    "ghats_dawn": {
        "auto_exposure_method": "AEM_HISTOGRAM",
        "auto_exposure_min_brightness": 0.75,
        "auto_exposure_max_brightness": 1.40,
        "auto_exposure_bias": 0.20,
        "white_temp": 6900.0,
        "white_tint": 0.0,
        "color_saturation": (1.04, 1.02, 1.02, 1.0),
        "color_gain_highlights": (1.08, 0.99, 0.94, 1.0),
        "color_gain_shadows": (0.88, 0.94, 1.10, 1.0),
        "vignette_intensity": 0.18,
    },
    "ghats_noon": {
        "auto_exposure_method": "AEM_HISTOGRAM",
        "auto_exposure_min_brightness": 0.85,
        "auto_exposure_max_brightness": 1.45,
        "auto_exposure_bias": 0.25,
        "white_temp": 6400.0,
        "white_tint": 0.0,
        "color_saturation": (1.04, 1.02, 1.00, 1.0),
        "color_gain_highlights": (1.00, 1.00, 1.00, 1.0),
        "color_gain_shadows": (0.96, 0.98, 1.03, 1.0),
        "vignette_intensity": 0.12,
    },
    "ghats_monsoon": {
        "auto_exposure_method": "AEM_HISTOGRAM",
        "auto_exposure_min_brightness": 0.70,
        "auto_exposure_max_brightness": 1.30,
        "auto_exposure_bias": 0.25,
        "white_temp": 5700.0,
        "white_tint": 0.0,
        "color_saturation": (0.96, 1.05, 1.02, 1.0),
        "color_gain_highlights": (0.94, 0.99, 1.06, 1.0),
        "color_gain_shadows": (0.86, 0.94, 1.06, 1.0),
        "vignette_intensity": 0.20,
    },
}


def apply_color_grading(unreal, ppv, preset_name: str) -> None:
    """Apply a named GRADING_PRESETS dict onto an unbound PostProcessVolume (idempotent)."""
    preset = GRADING_PRESETS[preset_name]
    ppv.set_editor_property("unbound", True)
    pps = ppv.get_editor_property("settings")
    for key, val in preset.items():
        if key == "auto_exposure_method":
            val = getattr(unreal.AutoExposureMethod, val)
        elif isinstance(val, tuple):
            val = unreal.Vector4(*val)
        pps.set_editor_property(f"override_{key}", True)
        pps.set_editor_property(key, val)
    ppv.set_editor_property("settings", pps)
    unreal.log(f"Applied color grading preset '{preset_name}' to {ppv.get_actor_label()}")


def apply_project_color_grading() -> None:
    """Update GhatsPostProcess and GaragePostProcess in place without rebuilding levels."""
    import unreal

    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    targets = [
        ("/Game/Maps/L_WesternGhats", "GhatsPostProcess", "ghats_golden_hour"),
        ("/Game/Maps/L_Garage", "GaragePostProcess", "garage_neutral"),
    ]
    for map_path, label, preset in targets:
        les.load_level(map_path)
        ppv = None
        for actor in eas.get_all_level_actors():
            if isinstance(actor, unreal.PostProcessVolume) and actor.get_actor_label() == label:
                ppv = actor
                break
        if ppv is None:
            ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0.0, 0.0, 0.0))
            ppv.set_actor_label(label)
        apply_color_grading(unreal, ppv, preset)
        les.save_current_level()


if __name__ == "__main__":
    apply_project_color_grading()
