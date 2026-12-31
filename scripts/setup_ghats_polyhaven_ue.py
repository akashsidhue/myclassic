"""Steps 3-5: Upgrade L_WesternGhats with CC0 Poly Haven PBR ground, real vegetation, rock cuttings, and fog.

Visuals only — zero physics, road spline, collision, or bike changes. Safe to rerun idempotently.
  - Imports 1K CC0 albedo (sRGB), DirectX normal (TC_NORMALMAP), roughness (TC_MASKS), and alpha masks (TC_MASKS).
  - Rebuilds M_Asphalt, M_LateriteShoulder (blended gravel + laterite + ragged grass edge), M_CurbDark (rock_face_03),
    and M_GhatGrass (3-layer slope/macro blend: grass_ground / red_laterite_soil_stones / rock_face_03).
  - Builds masked Two Sided Foliage materials (with wind sway if MP_WORLD_POSITION_OFFSET is exposed in UE Python).
  - Replaces the 23 roadside GhatTree_* meshes + GhatsFoliageScatter with real CC0 Poly Haven trees, shrubs, ferns,
    grass clusters, boulders, and dramatic hillside basalt rock cuttings.
  - Enhances golden-hour distant aerial haze & fog so layered hills and the valley drop separate cleanly.
"""
import math
import random
import sys
from pathlib import Path
import unreal

PROJECT_ROOT = Path(unreal.Paths.project_dir())
SCRIPTS_DIR = str(PROJECT_ROOT / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from generate_ghat_heightmap import ROAD_PTS_M, TAPRI_XY_M, _catmull_rom_samples, _nearest_road
from color_grading_ue import apply_color_grading

TEX_PKG = "/Game/Environment/WesternGhats/Textures/PH"
MAT_PKG = "/Game/Environment/WesternGhats/Materials"
MESH_PKG = "/Game/Environment/WesternGhats/Meshes"


def import_tex(rel_path: str, dest_name: str, kind: str = "color", wrap: bool = True):
    """Import a texture with exact UE 5.4 sRGB + compression settings."""
    full = f"{TEX_PKG}/{dest_name}"
    src = PROJECT_ROOT / rel_path
    assert src.exists(), f"Missing texture: {src}"
    eal = unreal.EditorAssetLibrary
    eal.make_directory(TEX_PKG)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(src))
    task.set_editor_property("destination_path", TEX_PKG)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = eal.load_asset(full)
    assert tex is not None, f"Failed to import {full}"
    if kind == "color":
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    elif kind == "normal":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("flip_green_channel", False)
    elif kind == "mask":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    addr = unreal.TextureAddress.TA_WRAP if wrap else unreal.TextureAddress.TA_CLAMP
    tex.set_editor_property("address_x", addr)
    tex.set_editor_property("address_y", addr)
    eal.save_loaded_asset(tex)
    return tex


def import_fbx(fbx_name: str):
    full = f"{MESH_PKG}/{fbx_name}"
    src = PROJECT_ROOT / "Art" / "western_ghats" / f"{fbx_name}.fbx"
    assert src.exists(), f"Missing FBX: {src}"
    eal = unreal.EditorAssetLibrary
    if eal.does_asset_exist(full):
        eal.delete_asset(full)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(src))
    task.set_editor_property("destination_path", MESH_PKG)
    task.set_editor_property("destination_name", fbx_name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    opts = unreal.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.static_mesh_import_data.set_editor_property("combine_meshes", True)
    opts.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
    opts.static_mesh_import_data.set_editor_property("convert_scene", True)
    opts.static_mesh_import_data.set_editor_property("force_front_x_axis", False)
    task.set_editor_property("options", opts)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = eal.load_asset(full)
    assert mesh is not None, f"Failed to import {full}"
    return mesh


def _get_or_clear_mat(name: str):
    eal = unreal.EditorAssetLibrary
    mel = unreal.MaterialEditingLibrary
    full = f"{MAT_PKG}/{name}"
    if eal.does_asset_exist(full):
        mat = eal.load_asset(full)
        mel.delete_all_material_expressions(mat)
    else:
        eal.make_directory(MAT_PKG)
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, MAT_PKG, unreal.Material, unreal.MaterialFactoryNew()
        )
    return mat


def _helpers(mat):
    mel = unreal.MaterialEditingLibrary

    def sp(n, v, x, y):
        p = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, x, y)
        p.set_editor_property("parameter_name", n)
        p.set_editor_property("default_value", float(v))
        return p

    def vp(n, rgb, x, y):
        p = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, x, y)
        p.set_editor_property("parameter_name", n)
        p.set_editor_property("default_value", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        return p

    def c1(v, x, y):
        c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, x, y)
        c.set_editor_property("r", float(v))
        return c

    def op(cls, a, b, x, y, pa="A", pb="B"):
        n = mel.create_material_expression(mat, cls, x, y)
        mel.connect_material_expressions(a, "", n, pa)
        mel.connect_material_expressions(b, "", n, pb)
        return n

    def mask(src, r, g, b, a, x, y):
        m = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, x, y)
        m.set_editor_property("r", r)
        m.set_editor_property("g", g)
        m.set_editor_property("b", b)
        m.set_editor_property("a", a)
        mel.connect_material_expressions(src, "", m, "")
        return m

    def lerp(a, b, alpha, x, y, pin_a="", pin_b=""):
        l = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, x, y)
        mel.connect_material_expressions(a, pin_a, l, "A")
        mel.connect_material_expressions(b, pin_b, l, "B")
        mel.connect_material_expressions(alpha, "", l, "Alpha")
        return l

    def tex(t, stype, uv, x, y):
        s = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, x, y)
        s.set_editor_property("texture", t)
        s.set_editor_property("sampler_type", stype)
        if uv is not None:
            mel.connect_material_expressions(uv, "", s, "UVs")
        return s

    def clamp01(src, x, y):
        cl = mel.create_material_expression(mat, unreal.MaterialExpressionClamp, x, y)
        mel.connect_material_expressions(src, "", cl, "")
        return cl

    return mel, sp, vp, c1, op, mask, lerp, tex, clamp01


def _try_connect_wind(mat, mel, c1, op, mask, amp_cm: float = 6.0, speed: float = 1.6, freq: float = 0.008):
    """Best-effort simple vertex-height wind sway via MP_WORLD_POSITION_OFFSET if exposed in UE 5.4 Python."""
    wpo_prop = getattr(unreal.MaterialProperty, "MP_WORLD_POSITION_OFFSET", None)
    if wpo_prop is None:
        return False
    try:
        t = mel.create_material_expression(mat, unreal.MaterialExpressionTime, -900, 620)
        wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -900, 740)
        wx = mask(wpos, True, False, False, False, -720, 700)
        wy = mask(wpos, False, True, False, False, -720, 760)
        # Height weight using vertex normal Z / local Z approximated via UV V (leaves sway more at tips)
        tc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -720, 860)
        uv_v = mask(tc, False, True, False, False, -560, 860)
        phase = op(
            unreal.MaterialExpressionAdd,
            op(unreal.MaterialExpressionMultiply, t, c1(speed, -740, 660), -580, 620),
            op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionAdd, wx, wy, -580, 720), c1(freq, -580, 800), -440, 720),
            -300, 660,
        )
        sin_n = mel.create_material_expression(mat, unreal.MaterialExpressionSine, -160, 660)
        mel.connect_material_expressions(phase, "", sin_n, "")
        sway = op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionMultiply, sin_n, c1(amp_cm, -160, 740), -20, 680), uv_v, 110, 720)
        wpo_xy = op(unreal.MaterialExpressionAppendVector, sway, op(unreal.MaterialExpressionMultiply, sway, c1(0.45, 110, 820), 230, 780), 350, 740)
        wpo = op(unreal.MaterialExpressionAppendVector, wpo_xy, c1(0.0, 350, 840), 470, 760)
        mel.connect_material_property(wpo, "", wpo_prop)
        return True
    except Exception as exc:
        unreal.log_warning(f"WIND_WPO_SKIP {mat.get_name()}: {exc}")
        return False


def make_pbr_foliage_mat(name: str, diff_t, nrm_t, rgh_t, alpha_t=None, tint=(1.0, 1.0, 1.0),
                         subsurface_rgb=(0.36, 0.50, 0.12), subsurface_str: float = 0.55,
                         two_sided_foliage: bool = True, wind_amp: float = 0.0,
                         rgh_min: float = 0.52, rgh_max: float = 0.88):
    mat = _get_or_clear_mat(name)
    mel, sp, vp, c1, op, mask, lerp, tex, _ = _helpers(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("tangent_space_normal", True)
    if two_sided_foliage:
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        mat.set_editor_property("two_sided", True)
    if alpha_t is not None:
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        mat.set_editor_property("opacity_mask_clip_value", 0.18)

    s_d = tex(diff_t, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, None, -540, -180)
    col = op(unreal.MaterialExpressionMultiply, s_d, vp("Tint", tint, -540, -340), -220, -200)
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(c1(0.0, -220, -40), "", unreal.MaterialProperty.MP_METALLIC)

    if rgh_t is not None:
        s_r = tex(rgh_t, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, None, -540, 80)
        r_out = lerp(c1(rgh_min, -320, 40), c1(rgh_max, -320, 140), mask(s_r, True, False, False, False, -320, 90), -140, 80)
        mel.connect_material_property(r_out, "", unreal.MaterialProperty.MP_ROUGHNESS)
    else:
        mel.connect_material_property(c1(0.75, -220, 80), "", unreal.MaterialProperty.MP_ROUGHNESS)

    if nrm_t is not None:
        s_n = tex(nrm_t, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, None, -540, 300)
        mel.connect_material_property(s_n, "", unreal.MaterialProperty.MP_NORMAL)

    if alpha_t is not None:
        s_a = tex(alpha_t, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, None, -540, 490)
        mel.connect_material_property(mask(s_a, True, False, False, False, -280, 490), "", unreal.MaterialProperty.MP_OPACITY_MASK)

    if two_sided_foliage:
        ss = op(unreal.MaterialExpressionMultiply, vp("TransmissionColor", subsurface_rgb, -460, 220), sp("TransmissionStrength", subsurface_str, -460, 350), -180, 260)
        mel.connect_material_property(ss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

    wind_ok = _try_connect_wind(mat, mel, c1, op, mask, amp_cm=wind_amp) if wind_amp > 0.0 else False
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log(f"MAT_PH {name} alpha={alpha_t is not None} foliage={two_sided_foliage} wind={wind_ok}")
    return mat


def make_ph_asphalt(diff_t, nrm_t, rgh_t, noise_t):
    """Real Poly Haven asphalt_02 (softened cracks, anti-tiled) + 0 mm painted dashes & white edge lines."""
    mat = _get_or_clear_mat("M_Asphalt")
    mel, sp, vp, c1, op, mask, lerp, tex, clamp01 = _helpers(mat)
    mat.set_editor_property("used_with_spline_meshes", True)
    mat.set_editor_property("tangent_space_normal", False)

    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1450, 0)
    wxy = mask(wpos, True, True, False, False, -1240, 0)
    p_tile = sp("TileCm", 520.0, -1240, -120)
    uv1 = op(unreal.MaterialExpressionDivide, wxy, p_tile, -1020, -40)
    uv2 = op(unreal.MaterialExpressionMultiply, uv1, c1(0.37, -1020, 80), -860, 60)
    uv_n = op(unreal.MaterialExpressionDivide, wxy, c1(640.0, -1240, 180), -1020, 180)
    s_n = tex(noise_t, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_n, -800, 180)
    n_r = mask(s_n, True, False, False, False, -600, 180)

    # Anti-tiled asphalt_02 softened 62% toward clean charcoal bitumen so cracks stay faint & realistic
    sd1 = tex(diff_t, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, uv1, -640, -240)
    sd2 = tex(diff_t, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, uv2, -640, -60)
    d_raw = lerp(sd1, sd2, c1(0.42, -440, -80), -300, -160)
    d_clean = vp("CleanAsphalt", (0.068, 0.070, 0.076), -440, -340)
    d_soft = lerp(d_clean, op(unreal.MaterialExpressionMultiply, d_raw, vp("Tint", (0.58, 0.56, 0.54), -300, -260), -160, -180), c1(0.38, -260, -320), -40, -220)
    # Macro tonal variation prevents any large-area grid repetition
    macro_var = op(unreal.MaterialExpressionAdd, c1(0.86, -40, -360), op(unreal.MaterialExpressionMultiply, n_r, c1(0.28, -40, -420), 90, -380), 210, -360)
    d_base = op(unreal.MaterialExpressionMultiply, d_soft, macro_var, 260, -240)

    # Subtle worn tyre ruts + flat 0 mm painted dashes (12 cm wide) & white edge lines (12 cm wide)
    tc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1020, 560)
    t_u = mask(tc, True, False, False, False, -860, 500)
    t_v = mask(tc, False, True, False, False, -860, 580)
    d_center = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -680, 580)
    mel.connect_material_expressions(op(unreal.MaterialExpressionSubtract, t_v, c1(0.5, -800, 650), -760, 610), "", d_center, "")
    d_lane = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -540, 580)
    mel.connect_material_expressions(op(unreal.MaterialExpressionSubtract, d_center, c1(0.25, -640, 650), -610, 610), "", d_lane, "")
    d_rut = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -400, 580)
    mel.connect_material_expressions(op(unreal.MaterialExpressionSubtract, d_lane, c1(0.095, -500, 650), -470, 610), "", d_rut, "")
    rut_mask = clamp01(op(unreal.MaterialExpressionSubtract, c1(1.0, -320, 650), op(unreal.MaterialExpressionDivide, d_rut, c1(0.072, -320, 710), -250, 580), -120, 580), 0, 580)
    rut_dark = op(unreal.MaterialExpressionSubtract, c1(1.0, 100, 650), op(unreal.MaterialExpressionMultiply, rut_mask, c1(0.22, 100, 710), 200, 620), 320, 620)
    d_rutted = op(unreal.MaterialExpressionMultiply, d_base, rut_dark, 410, -240)

    # Centre dash mask: |t_v - 0.5| < 0.008 (~12 cm wide), frac(t_u * 2.0) < 0.56 (2.8 m dash / 2.2 m gap)
    c_line = clamp01(op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionSubtract, c1(0.009, -560, 760), d_center, -440, 760), c1(380.0, -440, 820), -300, 760), -160, 760)
    fr = mel.create_material_expression(mat, unreal.MaterialExpressionFrac, -700, 860)
    mel.connect_material_expressions(op(unreal.MaterialExpressionMultiply, t_u, c1(2.0, -820, 900), -780, 860), "", fr, "")
    dash_on = clamp01(op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionSubtract, c1(0.56, -560, 860), fr, -440, 860), c1(60.0, -440, 920), -300, 860), -160, 860)
    wear = clamp01(op(unreal.MaterialExpressionAdd, c1(0.58, -440, 980), op(unreal.MaterialExpressionMultiply, n_r, c1(0.45, -440, 1040), -300, 980), -160, 980), -20, 980)
    yel_alpha = op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionMultiply, c_line, dash_on, 0, 810), wear, 140, 830)

    # White edge lines: ||t_v - 0.5| - 0.455| < 0.009 (~13 cm wide)
    d_edge = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -560, 1080)
    mel.connect_material_expressions(op(unreal.MaterialExpressionSubtract, d_center, c1(0.455, -660, 1120), -620, 1080), "", d_edge, "")
    e_line = clamp01(op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionSubtract, c1(0.009, -440, 1080), d_edge, -320, 1080), c1(380.0, -320, 1140), -180, 1080), -40, 1080)
    wht_alpha = op(unreal.MaterialExpressionMultiply, e_line, wear, 140, 1040)

    c_yel = lerp(d_rutted, vp("DashYellow", (0.64, 0.46, 0.10), 420, -60), yel_alpha, 560, -180)
    out_col = lerp(c_yel, vp("EdgeWhite", (0.58, 0.56, 0.52), 560, -40), wht_alpha, 700, -160)
    mel.connect_material_property(out_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(c1(0.02, 700, -40), "", unreal.MaterialProperty.MP_METALLIC)

    # Roughness parameters match GhatRoadActor::SetWetness dry endpoints (0.62f / 0.86f)
    # G15: Wetness (0=dry, 1=monsoon) + T_SurfaceNoise puddle mask drops puddles to ~0.06 mirror sheen!
    p_wet = sp("Wetness", 0.0, -320, 390)
    sr = tex(rgh_t, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, uv1, -640, 260)
    r_dry = lerp(sp("RoughnessMin", 0.62, -320, 200), sp("RoughnessMax", 0.86, -320, 280), mask(sr, True, False, False, False, -320, 340), -120, 240)
    r_rut = op(unreal.MaterialExpressionSubtract, r_dry, op(unreal.MaterialExpressionMultiply, rut_mask, c1(0.06, 140, 480), 260, 460), 100, 240)
    # Puddle mask: macro patches where n_r > 0.56 hold reflective rainwater sheets when Wetness > 0
    pud_raw = clamp01(op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionSubtract, n_r, c1(0.54, -440, 360), -300, 460), c1(4.2, -300, 520), -160, 460), -20, 460)
    pud_amt = op(unreal.MaterialExpressionMultiply, pud_raw, p_wet, 100, 390)
    r_wet_mix = lerp(r_rut, c1(0.06, 100, 320), pud_amt, 230, 300)
    r_clamp = mel.create_material_expression(mat, unreal.MaterialExpressionClamp, 370, 240)
    r_clamp.set_editor_property("min_default", 0.05)
    r_clamp.set_editor_property("max_default", 0.98)
    mel.connect_material_expressions(r_wet_mix, "", r_clamp, "")
    mel.connect_material_property(r_clamp, "", unreal.MaterialProperty.MP_ROUGHNESS)

    vn = mel.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -200, 420)
    sn = tex(nrm_t, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv1, -640, 400)
    n_xy = mask(sn, True, True, False, False, -380, 400)
    n_vec = op(unreal.MaterialExpressionAppendVector, n_xy, c1(0.0, -200, 480), -40, 400)
    n_sc = op(unreal.MaterialExpressionMultiply, n_vec, sp("NormalStrength", 0.34, -40, 480), 110, 420)
    n_out = mel.create_material_expression(mat, unreal.MaterialExpressionNormalize, 360, 420)
    mel.connect_material_expressions(op(unreal.MaterialExpressionAdd, vn, n_sc, 240, 420), "", n_out, "")
    mel.connect_material_property(n_out, "", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def make_ph_shoulder(grav_d, grav_n, grav_r, lat_d, lat_n, lat_r, grass_d, noise_t):
    """Real blended gravel -> red laterite -> ragged grass road shoulder (eliminates razor-sharp tan strip!)."""
    mat = _get_or_clear_mat("M_LateriteShoulder")
    mel, sp, vp, c1, op, mask, lerp, tex, clamp01 = _helpers(mat)
    mat.set_editor_property("used_with_spline_meshes", True)
    mat.set_editor_property("tangent_space_normal", False)

    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1380, -40)
    wxy = mask(wpos, True, True, False, False, -1180, -40)
    uv = op(unreal.MaterialExpressionDivide, wxy, sp("TileCm", 220.0, -1180, -160), -940, -40)
    uv_n = op(unreal.MaterialExpressionDivide, wxy, c1(580.0, -1180, 120), -940, 120)

    s_noise = tex(noise_t, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_n, -720, 120)
    n_r = mask(s_noise, True, False, False, False, -520, 120)

    sg = tex(grav_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, uv, -680, -340)
    sl = tex(lat_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, uv, -680, -160)
    sgr = tex(grass_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, uv, -680, 20)

    # Organic blend between gravel & red laterite soil
    lat_mask = clamp01(op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionSubtract, n_r, c1(0.28, -420, 220), -300, 160), c1(2.2, -300, 240), -180, 180), -40, 180)
    c_gl = lerp(sg, sl, lat_mask, 120, -240)
    # Ragged grassy patches creeping over shoulder outer edge using macro noise
    edge_mask = clamp01(op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionSubtract, n_r, c1(0.56, -420, 320), -300, 300), c1(3.0, -300, 360), -180, 300), -40, 300)
    c_final = lerp(c_gl, sgr, edge_mask, 280, -180)
    mel.connect_material_property(op(unreal.MaterialExpressionMultiply, c_final, vp("Tint", (0.86, 0.80, 0.74), 280, -320), 440, -220), "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(c1(0.0, 280, -40), "", unreal.MaterialProperty.MP_METALLIC)

    sr_g = tex(grav_r, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, uv, -680, 360)
    sr_l = tex(lat_r, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, uv, -680, 520)
    r_mix = lerp(mask(sr_g, True, False, False, False, -420, 380), mask(sr_l, True, False, False, False, -420, 520), lat_mask, -180, 440)
    mel.connect_material_property(lerp(c1(0.80, 0, 400), c1(0.95, 0, 480), r_mix, 180, 440), "", unreal.MaterialProperty.MP_ROUGHNESS)

    vn = mel.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -200, 720)
    sn_g = tex(grav_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv, -680, 680)
    sn_l = tex(lat_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv, -680, 840)
    n_rg = lerp(mask(sn_g, True, True, False, False, -420, 680), mask(sn_l, True, True, False, False, -420, 840), lat_mask, -200, 760)
    n_vec = op(unreal.MaterialExpressionAppendVector, n_rg, c1(0.0, -40, 820), 100, 760)
    n_out = mel.create_material_expression(mat, unreal.MaterialExpressionNormalize, 400, 740)
    mel.connect_material_expressions(op(unreal.MaterialExpressionAdd, vn, op(unreal.MaterialExpressionMultiply, n_vec, sp("NormalStrength", 0.90, 100, 840), 250, 780), 320, 760), "", n_out, "")
    mel.connect_material_property(n_out, "", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def make_ph_stone_wall(name: str, diff_t, nrm_t, rgh_t, spline_mesh: bool = False, ism: bool = False, tile_cm: float = 240.0, tint=(0.76, 0.72, 0.68)):
    mat = _get_or_clear_mat(name)
    mel, sp, vp, c1, op, mask, lerp, tex, _ = _helpers(mat)
    if spline_mesh:
        mat.set_editor_property("used_with_spline_meshes", True)
    if ism:
        mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("tangent_space_normal", False)
    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1200, 0)
    # Triplanar-friendly XZ/YZ sampling on vertical stone parapet blocks (zero vertical stripes!)
    wx = mask(wpos, True, False, False, False, -1040, -60)
    wy = mask(wpos, False, True, False, False, -1040, 0)
    wz = mask(wpos, False, False, True, False, -1040, 60)
    w_u = op(unreal.MaterialExpressionAdd, wx, wy, -920, -30)
    w_uv = op(unreal.MaterialExpressionAppendVector, w_u, wz, -810, 0)
    uv = op(unreal.MaterialExpressionDivide, w_uv, sp("TileCm", tile_cm, -810, -120), -700, 0)
    sd = tex(diff_t, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, uv, -540, -180)
    mel.connect_material_property(op(unreal.MaterialExpressionMultiply, sd, vp("Tint", tint, -540, -320), -200, -200), "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(c1(0.0, -200, -40), "", unreal.MaterialProperty.MP_METALLIC)
    sr = tex(rgh_t, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, uv, -540, 80)
    mel.connect_material_property(lerp(c1(0.80, -300, 40), c1(0.95, -300, 140), mask(sr, True, False, False, False, -300, 90), -100, 80), "", unreal.MaterialProperty.MP_ROUGHNESS)
    vn = mel.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -200, 380)
    sn = tex(nrm_t, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv, -540, 280)
    n_vec = op(unreal.MaterialExpressionAppendVector, mask(sn, True, True, False, False, -320, 280), c1(0.0, -200, 320), -40, 290)
    n_out = mel.create_material_expression(mat, unreal.MaterialExpressionNormalize, 280, 320)
    mel.connect_material_expressions(op(unreal.MaterialExpressionAdd, vn, op(unreal.MaterialExpressionMultiply, n_vec, sp("NormalStrength", 0.95, -40, 410), 120, 320), 200, 320), "", n_out, "")
    mel.connect_material_property(n_out, "", unreal.MaterialProperty.MP_NORMAL)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def make_ph_landscape(grass_d, grass_n, grass_r, lat_d, lat_n, lat_r, rock_d, rock_n, rock_r, noise_t):
    """3-layer real scanned PBR Western Ghats Landscape material (grass / red laterite / basalt rock)."""
    mat = _get_or_clear_mat("M_GhatGrass")
    mel, sp, vp, c1, op, mask, lerp, tex, clamp01 = _helpers(mat)
    mat.set_editor_property("tangent_space_normal", False)

    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1580, 0)
    wxy = mask(wpos, True, True, False, False, -1380, 0)
    uv_near = op(unreal.MaterialExpressionDivide, wxy, sp("DetailTileCm", 320.0, -1380, -120), -1140, -60)
    uv_far = op(unreal.MaterialExpressionDivide, wxy, sp("MacroTileCm", 2400.0, -1380, 120), -1140, 120)

    sm1 = tex(noise_t, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_far, -900, 120)
    sm2 = tex(noise_t, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, op(unreal.MaterialExpressionMultiply, uv_far, c1(0.37, -1040, 260), -980, 220), -720, 200)
    m_avg = lerp(sm1, sm2, c1(0.45, -720, 80), -500, 140, "R", "R")

    vn = mel.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -1380, 420)
    nz = mask(vn, False, False, True, False, -1180, 420)
    slope_j = op(unreal.MaterialExpressionAdd, nz, op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionSubtract, m_avg, c1(0.5, -500, 280), -360, 220), c1(0.22, -360, 320), -220, 240), -60, 340)

    rock_to_soil = clamp01(op(unreal.MaterialExpressionDivide, op(unreal.MaterialExpressionSubtract, slope_j, sp("RockSlopeMax", 0.62, -60, 440), 80, 380), c1(0.11, 80, 480), 220, 380), 340, 380)
    soil_to_grass = clamp01(op(unreal.MaterialExpressionDivide, op(unreal.MaterialExpressionSubtract, slope_j, sp("GrassSlopeMin", 0.72, -60, 260), 80, 260), c1(0.12, 80, 340), 220, 260), 340, 260)

    # Anti-tiling dual-scale rich Western Ghats emerald grass & red laterite albedo
    gd1 = tex(grass_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, uv_near, -900, -480)
    gd2 = tex(grass_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, op(unreal.MaterialExpressionMultiply, uv_near, c1(0.29, -1040, -340), -980, -340), -720, -380)
    g_col = op(unreal.MaterialExpressionMultiply, lerp(gd1, gd2, c1(0.42, -520, -420), -360, -440), vp("GrassTint", (0.28, 0.58, 0.20), -360, -560), -180, -440)

    ld1 = tex(lat_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, uv_near, -900, -240)
    l_col = op(unreal.MaterialExpressionMultiply, ld1, vp("LateriteTint", (0.86, 0.52, 0.36), -680, -240), -360, -240)

    rd1 = tex(rock_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, op(unreal.MaterialExpressionDivide, wxy, c1(420.0, -1140, -220), -980, -120), -720, -100)
    r_col = op(unreal.MaterialExpressionMultiply, rd1, vp("RockTint", (0.58, 0.54, 0.50), -520, -100), -360, -100)

    col_rs = lerp(r_col, l_col, rock_to_soil, 480, -180)
    col_rsg = lerp(col_rs, g_col, soil_to_grass, 640, -240)
    # Macro light/dark patch breakup across distant ridges
    shade = op(unreal.MaterialExpressionAdd, c1(1.0, 480, -440), op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionSubtract, m_avg, c1(0.5, 220, -440), 340, -440), c1(0.48, 340, -360), 480, -360), 620, -380)
    mel.connect_material_property(op(unreal.MaterialExpressionMultiply, col_rsg, shade, 780, -260), "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(c1(0.0, 640, -40), "", unreal.MaterialProperty.MP_METALLIC)

    # Blended roughness (0.82..0.96)
    gr = mask(tex(grass_r, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, uv_near, -900, 560), True, False, False, False, -660, 560)
    lr = mask(tex(lat_r, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, uv_near, -900, 680), True, False, False, False, -660, 680)
    rr = mask(tex(rock_r, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, uv_near, -900, 800), True, False, False, False, -660, 800)
    r_bl = lerp(lerp(rr, lr, rock_to_soil, 460, 640), gr, soil_to_grass, 620, 600)
    mel.connect_material_property(lerp(c1(0.80, 620, 720), c1(0.96, 620, 800), r_bl, 780, 620), "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Blended world-space DirectX normal
    gn = mask(tex(grass_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_near, -900, 960), True, True, False, False, -660, 960)
    rn = mask(tex(rock_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_near, -900, 1120), True, True, False, False, -660, 1120)
    n_rg = lerp(rn, gn, rock_to_soil, 480, 980)
    n_vec = op(unreal.MaterialExpressionAppendVector, n_rg, c1(0.0, 480, 1080), 620, 980)
    n_out = mel.create_material_expression(mat, unreal.MaterialExpressionNormalize, 920, 960)
    mel.connect_material_expressions(op(unreal.MaterialExpressionAdd, vn, op(unreal.MaterialExpressionMultiply, n_vec, sp("NormalStrength", 0.95, 620, 1080), 760, 980), 840, 960), "", n_out, "")
    mel.connect_material_property(n_out, "", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def _assign_all(mesh, mat):
    for i in range(len(mesh.get_editor_property("static_materials"))):
        mesh.set_material(i, mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)


def _assign_slots(mesh, mapping: dict):
    for i, sm in enumerate(mesh.get_editor_property("static_materials")):
        sname = str(sm.get_editor_property("material_slot_name")).split(".")[0]
        if sname in mapping:
            mesh.set_material(i, mapping[sname])
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)


def main():
    # 1. Import 1K CC0 Poly Haven ground PBR maps
    noise_t = unreal.EditorAssetLibrary.load_asset("/Game/Environment/Textures/T_SurfaceNoise")
    lat_d = import_tex("Art/env/polyhaven/red_laterite_soil_stones/red_laterite_soil_stones_diff_1k.jpg", "T_PH_Laterite_D", "color")
    lat_n = import_tex("Art/env/polyhaven/red_laterite_soil_stones/red_laterite_soil_stones_nor_dx_1k.jpg", "T_PH_Laterite_N", "normal")
    lat_r = import_tex("Art/env/polyhaven/red_laterite_soil_stones/red_laterite_soil_stones_rough_1k.jpg", "T_PH_Laterite_R", "mask")
    gr_d = import_tex("Art/env/polyhaven/grass_ground/grass_ground_diff_1k.jpg", "T_PH_GrassG_D", "color")
    gr_n = import_tex("Art/env/polyhaven/grass_ground/grass_ground_nor_dx_1k.jpg", "T_PH_GrassG_N", "normal")
    gr_r = import_tex("Art/env/polyhaven/grass_ground/grass_ground_rough_1k.jpg", "T_PH_GrassG_R", "mask")
    gv_d = import_tex("Art/env/polyhaven/gravel_road/gravel_road_diff_1k.jpg", "T_PH_Gravel_D", "color")
    gv_n = import_tex("Art/env/polyhaven/gravel_road/gravel_road_nor_dx_1k.jpg", "T_PH_Gravel_N", "normal")
    gv_r = import_tex("Art/env/polyhaven/gravel_road/gravel_road_rough_1k.jpg", "T_PH_Gravel_R", "mask")
    rk_d = import_tex("Art/env/polyhaven/rock_face_03/rock_face_03_diff_1k.jpg", "T_PH_RockF_D", "color")
    rk_n = import_tex("Art/env/polyhaven/rock_face_03/rock_face_03_nor_dx_1k.jpg", "T_PH_RockF_N", "normal")
    rk_r = import_tex("Art/env/polyhaven/rock_face_03/rock_face_03_rough_1k.jpg", "T_PH_RockF_R", "mask")
    as_d = import_tex("Art/env/polyhaven/asphalt_02/asphalt_02_diff_1k.jpg", "T_PH_Asphalt_D", "color")
    as_n = import_tex("Art/env/polyhaven/asphalt_02/asphalt_02_nor_dx_1k.jpg", "T_PH_Asphalt_N", "normal")
    as_r = import_tex("Art/env/polyhaven/asphalt_02/asphalt_02_rough_1k.jpg", "T_PH_Asphalt_R", "mask")

    # 2. Rebuild ground, road, shoulder, concrete barrier (Black & Yellow), and landscape materials
    m_asphalt = make_ph_asphalt(as_d, as_n, as_r, noise_t)
    m_shoulder = make_ph_shoulder(gv_d, gv_n, gv_r, lat_d, lat_n, lat_r, gr_d, noise_t)
    m_curb = make_ph_stone_wall("M_CurbDark", rk_d, rk_n, rk_r, spline_mesh=True, tile_cm=175.0, tint=(0.30, 0.31, 0.33))
    m_pyel = make_ph_stone_wall("M_ParapetYellow", rk_d, rk_n, rk_r, spline_mesh=True, tile_cm=175.0, tint=(0.76, 0.56, 0.10))
    m_pblk = make_ph_stone_wall("M_ParapetBlack", rk_d, rk_n, rk_r, spline_mesh=True, tile_cm=175.0, tint=(0.08, 0.085, 0.095))
    m_land = make_ph_landscape(gr_d, gr_n, gr_r, lat_d, lat_n, lat_r, rk_d, rk_n, rk_r, noise_t)

    # Re-import SM_GhatRoadSeg with complex collision + CPU access (myclassic-checks #23) and wire slots
    road_sm = unreal.EditorAssetLibrary.load_asset(f"{MESH_PKG}/SM_GhatRoadSeg")
    if road_sm is None or (PROJECT_ROOT / "Art" / "western_ghats" / "SM_GhatRoadSeg.fbx").exists():
        task_r = unreal.AssetImportTask()
        task_r.set_editor_property("filename", str(PROJECT_ROOT / "Art" / "western_ghats" / "SM_GhatRoadSeg.fbx"))
        task_r.set_editor_property("destination_path", MESH_PKG)
        task_r.set_editor_property("destination_name", "SM_GhatRoadSeg")
        task_r.set_editor_property("automated", True)
        task_r.set_editor_property("replace_existing", True)
        task_r.set_editor_property("save", True)
        opts_r = unreal.FbxImportUI()
        opts_r.set_editor_property("import_mesh", True)
        opts_r.set_editor_property("import_as_skeletal", False)
        opts_r.set_editor_property("import_materials", False)
        opts_r.set_editor_property("import_textures", False)
        opts_r.static_mesh_import_data.set_editor_property("combine_meshes", True)
        opts_r.static_mesh_import_data.set_editor_property("auto_generate_collision", True)
        opts_r.static_mesh_import_data.set_editor_property("convert_scene", True)
        opts_r.static_mesh_import_data.set_editor_property("force_front_x_axis", False)
        task_r.set_editor_property("options", opts_r)
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task_r])
        road_sm = unreal.EditorAssetLibrary.load_asset(f"{MESH_PKG}/SM_GhatRoadSeg")
    assert road_sm is not None, "SM_GhatRoadSeg missing!"
    road_sm.set_editor_property("allow_cpu_access", True)
    bs_r = road_sm.get_editor_property("body_setup")
    if bs_r:
        bs_r.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    _assign_slots(road_sm, {
        "Mat_Asphalt": m_asphalt,
        "Mat_Shoulder": m_shoulder,
        "Mat_CurbDark": m_curb,
        "Mat_ParapetYellow": m_pyel,
        "Mat_ParapetBlack": m_pblk,
    })
    unreal.EditorAssetLibrary.save_loaded_asset(road_sm)

    # 3. Import vegetation & rock PBR textures (diffuse + DX normal + rough + alpha)
    def load_model_mats(folder: str, prefix: str, has_alpha: bool = True, foliage: bool = True, wind: float = 4.0, tint=(1.0, 1.0, 1.0)):
        d = import_tex(f"Art/western_ghats/polyhaven/{folder}/textures/{folder}_diff_1k.jpg", f"{prefix}_D", "color", wrap=False)
        n = import_tex(f"Art/western_ghats/polyhaven/{folder}/ue_maps/{folder}_nor_dx_1k.jpg", f"{prefix}_N", "normal", wrap=False)
        r = import_tex(f"Art/western_ghats/polyhaven/{folder}/ue_maps/{folder}_rough_1k.jpg", f"{prefix}_R", "mask", wrap=False)
        a = import_tex(f"Art/western_ghats/polyhaven/{folder}/ue_maps/{folder}_alpha_1k.png", f"{prefix}_A", "mask", wrap=False) if has_alpha else None
        return d, n, r, a, make_pbr_foliage_mat(f"M_{prefix}", d, n, r, a, tint=tint, two_sided_foliage=foliage, wind_amp=wind)

    _, _, _, _, m_tree_leaf = load_model_mats("searsia_lucida", "PH_Tree", has_alpha=True, foliage=True, wind=5.5, tint=(0.48, 0.78, 0.34))
    td, tn, tr, _, _ = (
        unreal.EditorAssetLibrary.load_asset(f"{TEX_PKG}/PH_Tree_D"),
        unreal.EditorAssetLibrary.load_asset(f"{TEX_PKG}/PH_Tree_N"),
        unreal.EditorAssetLibrary.load_asset(f"{TEX_PKG}/PH_Tree_R"),
        None,
        None,
    )
    m_tree_bark = make_pbr_foliage_mat("M_PH_TreeBark", td, tn, tr, None, tint=(0.56, 0.48, 0.40), two_sided_foliage=False, wind_amp=0.0, rgh_min=0.78, rgh_max=0.95)
    _, _, _, _, m_shrub_a = load_model_mats("shrub_03", "PH_ShrubA", has_alpha=True, foliage=True, wind=3.5, tint=(0.54, 0.82, 0.38))
    _, _, _, _, m_shrub_b = load_model_mats("shrub_04", "PH_ShrubB", has_alpha=True, foliage=True, wind=3.2, tint=(0.48, 0.76, 0.34))
    _, _, _, _, m_fern = load_model_mats("fern_02", "PH_Fern", has_alpha=True, foliage=True, wind=4.2, tint=(0.56, 0.88, 0.34))
    _, _, _, _, m_grass = load_model_mats("grass_bermuda_01", "PH_Grass", has_alpha=True, foliage=True, wind=4.8, tint=(0.52, 0.82, 0.32))
    _, _, _, _, m_rcut = load_model_mats("rock_face_01", "PH_RockCut", has_alpha=False, foliage=False, wind=0.0, tint=(0.82, 0.76, 0.72))
    _, _, _, _, m_bldr = load_model_mats("rock_07", "PH_Boulder", has_alpha=False, foliage=False, wind=0.0, tint=(0.80, 0.76, 0.72))

    # 4. Import all 8 CC0 Poly Haven static meshes and wire materials
    sm_tree_a = import_fbx("SM_PH_TreeA")
    sm_tree_b = import_fbx("SM_PH_TreeB")
    sm_shrub_a = import_fbx("SM_PH_ShrubA")
    sm_shrub_b = import_fbx("SM_PH_ShrubB")
    sm_fern = import_fbx("SM_PH_Fern")
    sm_grass = import_fbx("SM_PH_Grass")
    sm_rcut = import_fbx("SM_PH_RockCutting")
    sm_bldr = import_fbx("SM_PH_Boulder")

    tree_map = {"searsia_lucida": m_tree_bark, "searsia_lucida_leaves": m_tree_leaf, "searsia_lucida_twigs": m_tree_leaf}
    _assign_slots(sm_tree_a, tree_map)
    _assign_slots(sm_tree_b, tree_map)
    _assign_all(sm_shrub_a, m_shrub_a)
    _assign_all(sm_shrub_b, m_shrub_b)
    _assign_all(sm_fern, m_fern)
    _assign_all(sm_grass, m_grass)
    _assign_all(sm_rcut, m_rcut)
    _assign_all(sm_bldr, m_bldr)

    # 5. Open L_WesternGhats, load World Partition actors, swap landscape mat, roadside trees, fog & dense scatter
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    les.load_level("/Game/Maps/L_WesternGhats")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    wp_lib = getattr(unreal, "WorldPartitionBlueprintLibrary", None)
    if wp_lib:
        try:
            descs = wp_lib.get_actor_descs()
            if descs:
                wp_lib.load_actors([d.guid for d in descs])
        except Exception as exc:
            unreal.log_warning(f"WP_LOAD: {exc}")

    # Assign new 3-layer PBR landscape material, destroy & respawn ALL blob SM_GhatTree actors
    # (UE 5.4 World Partition skips dirtying external actor packages on in-place set_static_mesh),
    # and apply golden-hour low sun + layered distant valley fog.
    to_replace = []
    for a in list(eas.get_all_level_actors()):
        if isinstance(a, unreal.LandscapeProxy):
            a.set_editor_property("landscape_material", m_land)
            a.modify()
        elif isinstance(a, unreal.StaticMeshActor):
            cur_sm = a.static_mesh_component.static_mesh if a.static_mesh_component else None
            cur_name = cur_sm.get_name() if cur_sm else ""
            lbl = a.get_actor_label()
            if "SM_GhatTree" in cur_name or (lbl.startswith("GhatTree_") and "TrunkCol" not in lbl):
                to_replace.append((a, lbl, a.get_actor_location(), a.get_actor_rotation()))
        elif isinstance(a, unreal.DirectionalLight):
            a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-13.5, yaw=-52.0), False)
            a.light_component.set_editor_property("light_color", unreal.Color(255, 214, 162, 255))
            a.light_component.set_editor_property("intensity", 9.5)
        elif isinstance(a, unreal.ExponentialHeightFog):
            fc = a.component
            fc.set_editor_property("fog_density", 0.0082)
            fc.set_editor_property("fog_height_falloff", 0.14)
            fc.set_editor_property("start_distance", 3600.0)
            fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.72, 0.58, 0.42, 1.0))
            fc.set_editor_property("enable_volumetric_fog", True)
            for prop, val in (
                ("volumetric_fog_scattering_distribution", 0.62),
                ("volumetric_fog_extinction_scale", 0.82),
                ("volumetric_fog_distance", 16000.0),
            ):
                try:
                    fc.set_editor_property(prop, val)
                except Exception:
                    pass
            try:
                fc.set_editor_property("volumetric_fog_albedo", unreal.Color(248, 224, 188, 255))
            except Exception:
                pass
        elif a.get_actor_label() == "RoadEndBarrier" and isinstance(a, unreal.StaticMeshActor):
            # Replace raw red cube with weathered concrete jersey barrier + B&Y hazard stripe material!
            a.static_mesh_component.set_world_scale3d(unreal.Vector(0.95, 10.6, 1.15))
            a.static_mesh_component.set_material(0, m_pyel)
            a.static_mesh_component.set_collision_profile_name("BlockAll")
        elif a.get_actor_label() == "ChaiTapriBulb" and isinstance(a, unreal.PointLight):
            a.light_component.set_editor_property("intensity", 48.0)
            a.light_component.set_editor_property("light_color", unreal.Color(255, 198, 108, 255))
            a.light_component.set_editor_property("attenuation_radius", 950.0)
        elif a.get_actor_label() == "GhatsPostProcess":
            apply_color_grading(unreal, a, "ghats_golden_hour")

    swapped_blobs = 0
    for old_a, lbl, loc, rot in to_replace:
        eas.destroy_actor(old_a)
        new_t = eas.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot)
        new_t.set_actor_label(lbl)
        idx = sum(ord(c) for c in lbl)
        new_t.static_mesh_component.set_static_mesh(sm_tree_a if idx % 2 == 0 else sm_tree_b)
        sc = 1.28 + (idx % 4) * 0.14
        new_t.static_mesh_component.set_world_scale3d(unreal.Vector(sc, sc, sc))
        new_t.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        swapped_blobs += 1
    unreal.log(f"SWAPPED_BLOB_TREES count={swapped_blobs}")

    # 6. Rebuild dense instanced scatter (real trees, bushes, ferns, ragged road-edge grass, boulders, rock cuttings!)
    for a in list(eas.get_all_level_actors()):
        if a and a.get_actor_label() == "GhatsFoliageScatter":
            eas.destroy_actor(a)

    scatter = eas.spawn_actor_from_class(unreal.Actor, unreal.Vector(0.0, 0.0, 0.0))
    scatter.set_actor_label("GhatsFoliageScatter")
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    root_handle = sds.k2_gather_subobject_data_for_instance(scatter)[0]

    def make_ism(mesh, cast_shadow: bool, cull_end_cm: float = 0.0):
        params = unreal.AddNewSubobjectParams(parent_handle=root_handle, new_class=unreal.InstancedStaticMeshComponent)
        nh, err = sds.add_new_subobject(params)
        if not unreal.SubobjectDataBlueprintFunctionLibrary.is_handle_valid(nh):
            raise RuntimeError(f"ISM add failed: {err}")
        comp = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(nh))
        comp.set_editor_property("static_mesh", mesh)
        comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        comp.set_editor_property("cast_shadow", cast_shadow)
        if cull_end_cm > 0.0:
            try:
                comp.set_editor_property("instance_start_cull_distance", cull_end_cm * 0.72)
                comp.set_editor_property("instance_end_cull_distance", cull_end_cm)
            except Exception:
                pass
        return comp

    road = next((a for a in eas.get_all_level_actors() if a.get_actor_label() == "WesternGhatsRoad"), None)
    ignore_list = [road] if road else []
    poly = _catmull_rom_samples(ROAD_PTS_M, per_seg=10)
    rng = random.Random(202605)

    def trace_z(wx_cm: float, wy_cm: float):
        hit = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(wx_cm, wy_cm, 24000.0), unreal.Vector(wx_cm, wy_cm, -14000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore_list, unreal.DrawDebugTrace.NONE, True,
        )
        if not hit:
            return None
        t = hit.to_tuple()
        return t[4].z if t[0] else None

    specs = [
        ("TreeA", sm_tree_a, True, 0.0, [
            (165, 9.5, 115.0, (1.10, 1.75)),
            (225, 115.0, 420.0, (1.65, 2.85)),
        ], -28.0),
        ("TreeB", sm_tree_b, True, 0.0, [
            (160, 9.0, 110.0, (1.10, 1.70)),
            (210, 110.0, 400.0, (1.55, 2.65)),
        ], -25.0),
        ("ShrubA", sm_shrub_a, True, 26000.0, [
            (260, 5.2, 72.0, (0.90, 1.65)),
            (200, 72.0, 260.0, (1.25, 2.35)),
        ], -16.0),
        ("ShrubB", sm_shrub_b, True, 24000.0, [
            (280, 4.9, 62.0, (0.85, 1.55)),
            (180, 62.0, 220.0, (1.20, 2.20)),
        ], -14.0),
        ("Fern", sm_fern, False, 18000.0, [
            (360, 4.55, 26.0, (0.80, 1.45)),
            (180, 26.0, 90.0, (1.00, 1.75)),
        ], -8.0),
        ("Grass", sm_grass, False, 15000.0, [
            # Dense ragged-edge tufts creeping over outer shoulder edge on both sides!
            (1800, 3.65, 8.8, (1.20, 2.15)),
            (850, 8.8, 48.0, (1.35, 2.40)),
        ], -3.0),
        ("Boulder", sm_bldr, True, 28000.0, [
            (140, 5.3, 65.0, (0.65, 1.85)),
            (100, 65.0, 280.0, (1.20, 3.10)),
        ], -24.0),
    ]

    totals = {}
    for label, mesh, shadows, cull, bands, z_sink in specs:
        ism = make_ism(mesh, shadows, cull_end_cm=cull)
        placed = 0
        for target_count, d_min, d_max, (s_min, s_max) in bands:
            bp = 0
            att = 0
            while bp < target_count and att < target_count * 7:
                att += 1
                rx = rng.uniform(-90.0, 560.0) if d_max > 180.0 else rng.uniform(-25.0, 495.0)
                base_pt = poly[min(len(poly) - 1, max(0, int((max(0.0, min(462.0, rx)) / 462.0) * (len(poly) - 1))))]
                side = rng.choice((-1.0, 1.0))
                ry = base_pt[1] + side * rng.uniform(d_min, d_max)
                dist, _, _ = _nearest_road(rx, ry, poly)
                if dist < d_min or math.hypot(rx - TAPRI_XY_M[0], ry - TAPRI_XY_M[1]) < 14.0:
                    continue
                gz = trace_z(rx * 100.0, ry * 100.0)
                if gz is None:
                    continue
                sc = rng.uniform(s_min, s_max)
                rot = unreal.Rotator(roll=0.0, pitch=0.0, yaw=rng.uniform(0.0, 360.0))
                ism.add_instance(unreal.Transform(unreal.Vector(rx * 100.0, ry * 100.0, gz + z_sink), rot, unreal.Vector(sc, sc, sc * rng.uniform(0.88, 1.14))), True)
                bp += 1
            placed += bp
        totals[label] = placed

    # 7. Place dramatic scanned Deccan basalt rock cuttings hugging the rising hillside (-Y side)
    ism_rc = make_ism(sm_rcut, True, cull_end_cm=0.0)
    rc_placed = 0
    for i in range(1, len(poly) - 2, 3):
        px, py, pz = poly[i]
        nx, ny, _ = poly[i + 1]
        if math.hypot(px - TAPRI_XY_M[0], py - TAPRI_XY_M[1]) < 22.0:
            continue
        yaw = math.degrees(math.atan2(ny - py, nx - px)) + rng.uniform(-12.0, 12.0)
        off_y = rng.uniform(14.8, 19.5)
        rx = px
        ry = py - off_y
        gz = trace_z(rx * 100.0, ry * 100.0)
        if gz is None:
            gz = pz * 100.0
        sc = rng.uniform(2.0, 3.0)
        ism_rc.add_instance(unreal.Transform(unreal.Vector(rx * 100.0, ry * 100.0, gz - 210.0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw), unreal.Vector(sc * 1.25, sc * 0.90, sc * rng.uniform(1.05, 1.38))), True)
        rc_placed += 1
    totals["RockCutting"] = rc_placed

    les.save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    rem_blob = sum(
        1 for a in eas.get_all_level_actors()
        if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component and a.static_mesh_component.static_mesh
        and "SM_GhatTree" in a.static_mesh_component.static_mesh.get_name()
    )
    unreal.log(f"PH_GHATS_DONE totals={totals} remaining_blob_trees={rem_blob}")
    assert rem_blob == 0, f"Still found {rem_blob} SM_GhatTree actors!"


if __name__ == "__main__":
    main()
