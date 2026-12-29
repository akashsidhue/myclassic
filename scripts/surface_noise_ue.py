"""Shared UE 5.4 helper: import T_SurfaceNoise.png and build world-space dual-scale PBR materials.

Zero expensive per-pixel Noise nodes: samples one seamless 512x512 RGBA linear texture in world space
(XY for horizontal road/floor/ground, XZ/YZ option for vertical walls) with exposed tuning parameters.
"""

from pathlib import Path

NOISE_PKG = "/Game/Environment/Textures"
NOISE_NAME = "T_SurfaceNoise"


def ensure_surface_noise_texture(unreal):
    """Idempotently import Art/env/T_SurfaceNoise.png as a linear tileable texture."""
    full = f"{NOISE_PKG}/{NOISE_NAME}"
    root = Path(unreal.Paths.project_dir())
    png_path = root / "Art" / "env" / f"{NOISE_NAME}.png"
    assert png_path.exists(), f"Missing {png_path}; run scripts/generate_surface_noise.py first."

    unreal.EditorAssetLibrary.make_directory(NOISE_PKG)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(png_path))
    task.set_editor_property("destination_path", NOISE_PKG)
    task.set_editor_property("destination_name", NOISE_NAME)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    tex = unreal.EditorAssetLibrary.load_asset(full)
    assert tex is not None, f"Failed to import {full}"
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_WRAP)
    unreal.EditorAssetLibrary.save_loaded_asset(tex)
    return tex


def import_normal_map(unreal, png_rel_path: str, dest_pkg: str, dest_name: str):
    """Idempotently import a DirectX RGB normal map (TC_NORMALMAP, sRGB=False, flip_green_channel=False)."""
    full = f"{dest_pkg}/{dest_name}"
    root = Path(unreal.Paths.project_dir())
    png_path = root / png_rel_path
    assert png_path.exists(), f"Missing {png_path}; run scripts/generate_normal_maps.py first."

    unreal.EditorAssetLibrary.make_directory(dest_pkg)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(png_path))
    task.set_editor_property("destination_path", dest_pkg)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    tex = unreal.EditorAssetLibrary.load_asset(full)
    assert tex is not None, f"Failed to import {full}"
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    tex.set_editor_property("flip_green_channel", False)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_WRAP)
    unreal.EditorAssetLibrary.save_loaded_asset(tex)
    return tex


def import_roughness_map(unreal, png_rel_path: str, dest_pkg: str, dest_name: str):
    """Idempotently import a grayscale roughness wear map (TC_MASKS, sRGB=False, TA_WRAP)."""
    full = f"{dest_pkg}/{dest_name}"
    root = Path(unreal.Paths.project_dir())
    png_path = root / png_rel_path
    assert png_path.exists(), f"Missing {png_path}; run scripts/generate_roughness_maps.py first."

    unreal.EditorAssetLibrary.make_directory(dest_pkg)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(png_path))
    task.set_editor_property("destination_path", dest_pkg)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    tex = unreal.EditorAssetLibrary.load_asset(full)
    assert tex is not None, f"Failed to import {full}"
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_WRAP)
    unreal.EditorAssetLibrary.save_loaded_asset(tex)
    return tex


def make_world_noise_material(
    unreal,
    pkg: str,
    name: str,
    noise_tex,
    base_rgb,
    metallic: float = 0.0,
    roughness: float = 0.78,
    macro_scale_cm: float = 950.0,
    fine_scale_cm: float = 165.0,
    color_var: float = 0.22,
    roughness_var: float = 0.14,
    normal_strength: float = 0.0,
    vertical_walls: bool = False,
    spline_mesh: bool = False,
    normal_tex=None,
    normal_tile_cm: float = 140.0,
    roughness_tex=None,
    roughness_min: float = 0.70,
    roughness_max: float = 0.90,
    roughness_tile_cm: float = 140.0,
    tyre_tracks: bool = False,
):
    """Create/rebuild a lightweight world-space dual-scale PBR material with exposed parameters."""
    full = f"{pkg}/{name}"
    mel = unreal.MaterialEditingLibrary
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        mat = unreal.EditorAssetLibrary.load_asset(full)
        mel.delete_all_material_expressions(mat)
    else:
        unreal.EditorAssetLibrary.make_directory(pkg)
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, pkg, unreal.Material, unreal.MaterialFactoryNew()
        )
    if spline_mesh:
        mat.set_editor_property("used_with_spline_meshes", True)

    def scalar_param(pname: str, val: float, x: int, y: int):
        p = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, x, y)
        p.set_editor_property("parameter_name", pname)
        p.set_editor_property("default_value", float(val))
        return p

    def vec_param(pname: str, rgb, x: int, y: int):
        p = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, x, y)
        p.set_editor_property("parameter_name", pname)
        p.set_editor_property("default_value", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        return p

    def const(val: float, x: int, y: int):
        c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, x, y)
        c.set_editor_property("r", float(val))
        return c

    def op(cls, a, b, x: int, y: int, pin_a="A", pin_b="B"):
        n = mel.create_material_expression(mat, cls, x, y)
        mel.connect_material_expressions(a, "", n, pin_a)
        mel.connect_material_expressions(b, "", n, pin_b)
        return n

    def mask(src, r: bool, g: bool, b: bool, a: bool, x: int, y: int):
        # Always set all 4 flags explicitly (UE5 defaults R/G on, which can break float1 AppendVector in SM6).
        m = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, x, y)
        m.set_editor_property("r", r)
        m.set_editor_property("g", g)
        m.set_editor_property("b", b)
        m.set_editor_property("a", a)
        mel.connect_material_expressions(src, "", m, "")
        return m

    # World-space projection: XY for roads/floors/ground; exact dominant-axis triplanar for walls + shoulder tops.
    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1450, -40)
    if vertical_walls:
        vn_w = mel.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -1450, 160)
        anx = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -1280, 140)
        mel.connect_material_expressions(mask(vn_w, True, False, False, False, -1360, 140), "", anx, "")
        any_ = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -1280, 200)
        mel.connect_material_expressions(mask(vn_w, False, True, False, False, -1360, 200), "", any_, "")
        anz = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -1280, 260)
        mel.connect_material_expressions(mask(vn_w, False, False, True, False, -1360, 260), "", anz, "")
        wx = mask(wpos, True, False, False, False, -1280, -20)
        wy = mask(wpos, False, True, False, False, -1280, 30)
        wz = mask(wpos, False, False, True, False, -1280, 80)
        # Dominant-axis triplanar using Clamp+Lerp (no fragile If pin names): YZ when |Nx|>|Ny|, XZ otherwise, XY on tops.
        def smooth_step_mask(a, b, x, y):
            diff = op(unreal.MaterialExpressionSubtract, a, b, x - 90, y)
            scaled = op(unreal.MaterialExpressionMultiply, diff, const(20.0, x - 90, y + 60), x, y)
            c = mel.create_material_expression(mat, unreal.MaterialExpressionClamp, x + 90, y)
            mel.connect_material_expressions(scaled, "", c, "")
            return c

        m_xy = smooth_step_mask(anx, any_, -1100, 120)
        wall_u = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -980, 30)
        mel.connect_material_expressions(wx, "", wall_u, "A")
        mel.connect_material_expressions(wy, "", wall_u, "B")
        mel.connect_material_expressions(m_xy, "", wall_u, "Alpha")
        m_top = smooth_step_mask(anz, const(0.65, -1190, 260), -1060, 240)
        tri_u = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -860, 30)
        mel.connect_material_expressions(wall_u, "", tri_u, "A")
        mel.connect_material_expressions(wx, "", tri_u, "B")
        mel.connect_material_expressions(m_top, "", tri_u, "Alpha")
        tri_v = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -860, 150)
        mel.connect_material_expressions(wz, "", tri_v, "A")
        mel.connect_material_expressions(wy, "", tri_v, "B")
        mel.connect_material_expressions(m_top, "", tri_v, "Alpha")
        wcoord = op(unreal.MaterialExpressionAppendVector, tri_u, tri_v, -740, 40)
    else:
        wcoord = mask(wpos, True, True, False, False, -1220, -40)

    p_macro_s = scalar_param("MacroScaleCm", macro_scale_cm, -1040, -240)
    p_fine_s = scalar_param("FineScaleCm", fine_scale_cm, -1040, 200)
    p_col_var = scalar_param("ColorVarStrength", color_var, -620, -340)
    p_base = vec_param("BaseColor", base_rgb, -620, -480)

    # Dual-scale UV sampling of ONE seamless linear RGBA noise texture (anti-tiling: 2nd macro tap at 0.37x offset)
    uv_macro = op(unreal.MaterialExpressionDivide, wcoord, p_macro_s, -820, -200)
    uv_macro2 = op(unreal.MaterialExpressionMultiply, uv_macro, const(0.37, -820, -90), -660, -110)
    uv_fine = op(unreal.MaterialExpressionDivide, wcoord, p_fine_s, -820, 180)

    def sample_noise(uv_node, x: int, y: int):
        s = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, x, y)
        s.set_editor_property("texture", noise_tex)
        s.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        mel.connect_material_expressions(uv_node, "", s, "UVs")
        return s

    s_macro = sample_noise(uv_macro, -520, -220)
    s_macro2 = sample_noise(uv_macro2, -520, -40)
    s_fine = sample_noise(uv_fine, -520, 180)

    # Blend macro R across two incommensurate scales to eliminate visible repeating patches
    m_avg = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -280, -160)
    mel.connect_material_expressions(s_macro, "R", m_avg, "A")
    mel.connect_material_expressions(s_macro2, "R", m_avg, "B")
    mel.connect_material_expressions(const(0.45, -360, -40), "", m_avg, "Alpha")

    # Color variation + subtle worn tyre-track albedo darkening along road ruts
    m_centered = op(unreal.MaterialExpressionSubtract, m_avg, const(0.5, -280, -260), -140, -220)
    m_scaled = op(unreal.MaterialExpressionMultiply, m_centered, const(2.0, -140, -310), -20, -240)
    m_var = op(unreal.MaterialExpressionMultiply, m_scaled, p_col_var, 110, -260)
    m_mult = op(unreal.MaterialExpressionAdd, m_var, const(1.0, 110, -360), 230, -260)
    rut_mask = None
    if tyre_tracks:
        # add_subdiv_box maps Deck V cleanly across [0, 1]; curves smoothly with USplineMeshComponent
        tc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -820, 740)
        t_across = mask(tc, False, True, False, False, -680, 740)
        d_center = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -280, 770)
        mel.connect_material_expressions(op(unreal.MaterialExpressionSubtract, t_across, const(0.5, -410, 850), -340, 820), "", d_center, "")
        d_lane = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -140, 770)
        mel.connect_material_expressions(op(unreal.MaterialExpressionSubtract, d_center, const(0.25, -280, 850), -210, 820), "", d_lane, "")
        d_rut = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, 0, 770)
        mel.connect_material_expressions(op(unreal.MaterialExpressionSubtract, d_lane, const(0.095, -140, 850), -70, 820), "", d_rut, "")
        rut_raw = op(unreal.MaterialExpressionSubtract, const(1.0, 0, 850), op(unreal.MaterialExpressionDivide, d_rut, const(0.072, 0, 910), 130, 820), 250, 790)
        rut_mask = mel.create_material_expression(mat, unreal.MaterialExpressionClamp, 370, 790)
        mel.connect_material_expressions(rut_raw, "", rut_mask, "")
        rut_dark = op(unreal.MaterialExpressionSubtract, const(1.0, 370, 880), op(unreal.MaterialExpressionMultiply, rut_mask, const(0.34, 370, 940), 490, 900), 600, 880)
        m_mult = op(unreal.MaterialExpressionMultiply, m_mult, rut_dark, 290, -260)
    out_col = op(unreal.MaterialExpressionMultiply, p_base, m_mult, 410, -340)
    mel.connect_material_property(out_col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    # Metallic
    met = const(metallic, 230, 0)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    # Roughness: dedicated TC_MASKS wear map (Lerp Min..Max + optional tyre tracks), or legacy fine G fallback
    if roughness_tex is not None:
        p_rmin = scalar_param("RoughnessMin", roughness_min, -420, 220)
        p_rmax = scalar_param("RoughnessMax", roughness_max, -420, 300)
        p_rtile = scalar_param("RoughnessTileCm", roughness_tile_cm, -1040, 320)
        uv_rgh = op(unreal.MaterialExpressionDivide, wcoord, p_rtile, -820, 310)
        sr = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -620, 280)
        sr.set_editor_property("texture", roughness_tex)
        sr.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        mel.connect_material_expressions(uv_rgh, "", sr, "UVs")
        rgh_lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -140, 250)
        mel.connect_material_expressions(p_rmin, "", rgh_lerp, "A")
        mel.connect_material_expressions(p_rmax, "", rgh_lerp, "B")
        mel.connect_material_expressions(sr, "R", rgh_lerp, "Alpha")
        rgh_final = rgh_lerp
        if tyre_tracks and rut_mask is not None:
            # Subtle worn tyre tracks (capped at -0.08 so dry asphalt stays >= 0.74 under grazing sun)
            rgh_final = op(unreal.MaterialExpressionSubtract, rgh_lerp, op(unreal.MaterialExpressionMultiply, rut_mask, const(0.08, 370, 880), 490, 810), 610, 300)
        rgh_clamp = mel.create_material_expression(mat, unreal.MaterialExpressionClamp, 740, 260)
        rgh_clamp.set_editor_property("min_default", 0.08)
        rgh_clamp.set_editor_property("max_default", 0.98)
        mel.connect_material_expressions(rgh_final, "", rgh_clamp, "")
        mel.connect_material_property(rgh_clamp, "", unreal.MaterialProperty.MP_ROUGHNESS)
    else:
        p_rgh_base = scalar_param("BaseRoughness", roughness, -620, 220)
        p_rgh_var = scalar_param("RoughnessVarStrength", roughness_var, -620, 320)
        f_centered = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -220, 210)
        mel.connect_material_expressions(s_fine, "G", f_centered, "A")
        mel.connect_material_expressions(const(0.5, -320, 290), "", f_centered, "B")
        f_scaled = op(unreal.MaterialExpressionMultiply, f_centered, const(2.0, -180, 310), -60, 250)
        f_var = op(unreal.MaterialExpressionMultiply, f_scaled, p_rgh_var, 80, 270)
        rgh_sum = op(unreal.MaterialExpressionAdd, p_rgh_base, f_var, 220, 240)
        rgh_clamp = mel.create_material_expression(mat, unreal.MaterialExpressionClamp, 360, 240)
        rgh_clamp.set_editor_property("min_default", 0.08)
        rgh_clamp.set_editor_property("max_default", 0.98)
        mel.connect_material_expressions(rgh_sum, "", rgh_clamp, "")
        mel.connect_material_property(rgh_clamp, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Normal map (world-space DirectX TC_NORMALMAP) or legacy T_SurfaceNoise slope fallback
    if normal_tex is not None:
        mat.set_editor_property("tangent_space_normal", False)
        p_nrm_s = scalar_param("NormalStrength", normal_strength, -620, 480)
        p_nrm_t = scalar_param("NormalTileCm", normal_tile_cm, -1040, 420)
        vn = mel.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -220, 620)
        nrm_coord = wcoord
        uv_nrm = op(unreal.MaterialExpressionDivide, nrm_coord, p_nrm_t, -620, 400)
        sn = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 410)
        sn.set_editor_property("texture", normal_tex)
        sn.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        mel.connect_material_expressions(uv_nrm, "", sn, "UVs")
        n_rg = mask(sn, True, True, False, False, -220, 380)
        n_x = mask(sn, True, False, False, False, -220, 460)
        n_y = mask(sn, False, True, False, False, -220, 520)
        if vertical_walls:
            # Tangent along +U=(X+Y) is (|Ny|, |Nx|, 0); vertical +V=-Z tilts along (0, 0, -1)
            vn_x = mask(vn, True, False, False, False, -60, 620)
            vn_y = mask(vn, False, True, False, False, -60, 680)
            abs_x = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, 60, 620)
            abs_y = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, 60, 680)
            mel.connect_material_expressions(vn_x, "", abs_x, "")
            mel.connect_material_expressions(vn_y, "", abs_y, "")
            px = op(unreal.MaterialExpressionMultiply, abs_y, n_x, 190, 580)
            py = op(unreal.MaterialExpressionMultiply, abs_x, n_x, 190, 650)
            pz = op(unreal.MaterialExpressionMultiply, n_y, const(-1.0, 60, 530), 190, 520)
            p_xy = op(unreal.MaterialExpressionAppendVector, px, py, 320, 610)
            p_vec = op(unreal.MaterialExpressionAppendVector, p_xy, pz, 440, 560)
        else:
            p_xy = op(unreal.MaterialExpressionMultiply, n_rg, const(1.0, -60, 380), 80, 400)
            p_vec = op(unreal.MaterialExpressionAppendVector, p_xy, const(0.0, 80, 480), 220, 430)
        p_scaled = op(unreal.MaterialExpressionMultiply, p_vec, p_nrm_s, 560, 490)
        n_sum = op(unreal.MaterialExpressionAdd, vn, p_scaled, 690, 520)
        n_norm = mel.create_material_expression(mat, unreal.MaterialExpressionNormalize, 820, 520)
        mel.connect_material_expressions(n_sum, "", n_norm, "")
        mel.connect_material_property(n_norm, "", unreal.MaterialProperty.MP_NORMAL)
    elif normal_strength > 0.0:
        p_nrm_s = scalar_param("NormalStrength", normal_strength, -220, 480)
        nx_c = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -220, 390)
        mel.connect_material_expressions(s_fine, "B", nx_c, "A")
        mel.connect_material_expressions(const(0.5, -340, 430), "", nx_c, "B")
        ny_c = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -220, 560)
        mel.connect_material_expressions(s_fine, "A", ny_c, "A")
        mel.connect_material_expressions(const(0.5, -340, 600), "", ny_c, "B")
        nx_s = op(unreal.MaterialExpressionMultiply, nx_c, p_nrm_s, -40, 420)
        ny_s = op(unreal.MaterialExpressionMultiply, ny_c, p_nrm_s, -40, 540)
        n_xy = op(unreal.MaterialExpressionAppendVector, nx_s, ny_s, 110, 460)
        n_xyz = op(unreal.MaterialExpressionAppendVector, n_xy, const(1.0, 110, 560), 240, 480)
        n_norm = mel.create_material_expression(mat, unreal.MaterialExpressionNormalize, 370, 480)
        mel.connect_material_expressions(n_xyz, "", n_norm, "")
        mel.connect_material_property(n_norm, "", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def import_ao_map(unreal, png_rel_path: str, dest_pkg: str, dest_name: str):
    """Idempotently import a baked linear AO map (TC_MASKS, sRGB=False, TA_CLAMP)."""
    full = f"{dest_pkg}/{dest_name}"
    root = Path(unreal.Paths.project_dir())
    png_path = root / png_rel_path
    assert png_path.exists(), f"Missing {png_path}; run scripts/bake_base_ao_blender.py first."

    unreal.EditorAssetLibrary.make_directory(dest_pkg)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(png_path))
    task.set_editor_property("destination_path", dest_pkg)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    tex = unreal.EditorAssetLibrary.load_asset(full)
    assert tex is not None, f"Failed to import {full}"
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    unreal.EditorAssetLibrary.save_loaded_asset(tex)
    return tex


def make_object_normal_material(
    unreal,
    pkg: str,
    name: str,
    normal_tex,
    base_rgb,
    metallic: float = 0.0,
    roughness: float = 0.78,
    normal_strength: float = 0.7,
    normal_tile_cm: float = 6.0,
    roughness_tex=None,
    roughness_min: float = 0.45,
    roughness_max: float = 0.65,
    roughness_tile_cm: float = 0.0,
    ao_tex=None,
    ao_strength: float = 1.0,
):
    """Create/rebuild an object-space triplanar PBR material (optional DirectX normal + TC_MASKS roughness)."""
    full = f"{pkg}/{name}"
    mel = unreal.MaterialEditingLibrary
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        mat = unreal.EditorAssetLibrary.load_asset(full)
        mel.delete_all_material_expressions(mat)
    else:
        unreal.EditorAssetLibrary.make_directory(pkg)
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, pkg, unreal.Material, unreal.MaterialFactoryNew()
        )
    # World-space output lets us perturb object-space normals cleanly with zero reliance on procedural bmesh UVs
    mat.set_editor_property("tangent_space_normal", normal_tex is None)

    def scalar_param(pname: str, val: float, x: int, y: int):
        p = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, x, y)
        p.set_editor_property("parameter_name", pname)
        p.set_editor_property("default_value", float(val))
        return p

    def vec_param(pname: str, rgb, x: int, y: int):
        p = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, x, y)
        p.set_editor_property("parameter_name", pname)
        p.set_editor_property("default_value", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        return p

    def const(val: float, x: int, y: int):
        c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, x, y)
        c.set_editor_property("r", float(val))
        return c

    def op(cls, a, b, x: int, y: int, pin_a="A", pin_b="B"):
        n = mel.create_material_expression(mat, cls, x, y)
        mel.connect_material_expressions(a, "", n, pin_a)
        mel.connect_material_expressions(b, "", n, pin_b)
        return n

    def mask(src, r: bool, g: bool, b: bool, a: bool, x: int, y: int):
        m = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, x, y)
        m.set_editor_property("r", r)
        m.set_editor_property("g", g)
        m.set_editor_property("b", b)
        m.set_editor_property("a", a)
        mel.connect_material_expressions(src, "", m, "")
        return m

    p_col = vec_param("BaseColor", base_rgb, -300, -180)
    p_met = scalar_param("Metallic", metallic, -300, -40)
    mel.connect_material_property(p_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(p_met, "", unreal.MaterialProperty.MP_METALLIC)

    # Transform WorldPosition -> LocalPosition so textures stay locked to bike when riding/leaning
    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1480, 320)
    tpos = mel.create_material_expression(mat, unreal.MaterialExpressionTransformPosition, -1260, 320)
    tpos.set_editor_property("transform_source_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    tpos.set_editor_property("transform_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    mel.connect_material_expressions(wpos, "", tpos, "")

    # Transform VertexNormalWS -> LocalNormal for smooth triplanar blend weights
    vn_ws = mel.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -1480, 560)
    ln = mel.create_material_expression(mat, unreal.MaterialExpressionTransform, -1260, 560)
    ln.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    ln.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
    mel.connect_material_expressions(vn_ws, "", ln, "")

    # Normalize triplanar weights |ln|^4
    ln_abs = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -1040, 560)
    mel.connect_material_expressions(ln, "", ln_abs, "")
    w_pow = op(unreal.MaterialExpressionPower, ln_abs, const(4.0, -1040, 640), -900, 580, "Base", "Exp")
    wx = mask(w_pow, True, False, False, False, -760, 560)
    wy = mask(w_pow, False, True, False, False, -760, 620)
    wz = mask(w_pow, False, False, True, False, -760, 680)
    wsum = op(unreal.MaterialExpressionAdd, op(unreal.MaterialExpressionAdd, wx, wy, -620, 580), wz, -490, 610)
    w_norm = op(unreal.MaterialExpressionDivide, w_pow, wsum, -360, 650)
    wnx = mask(w_norm, True, False, False, False, -210, 690)
    wny = mask(w_norm, False, True, False, False, -210, 740)
    wnz = mask(w_norm, False, False, True, False, -210, 790)

    def tri_uvs(tile_param, y_off: int):
        lp = op(unreal.MaterialExpressionDivide, tpos, tile_param, -1040, y_off)
        lx = mask(lp, True, False, False, False, -840, y_off - 40)
        ly = mask(lp, False, True, False, False, -840, y_off + 20)
        lz = mask(lp, False, False, True, False, -840, y_off + 80)
        neg_lz = op(unreal.MaterialExpressionMultiply, lz, const(-1.0, -840, y_off + 140), -720, y_off + 110)
        return (
            op(unreal.MaterialExpressionAppendVector, lx, ly, -600, y_off - 60),
            op(unreal.MaterialExpressionAppendVector, lx, neg_lz, -600, y_off + 40),
            op(unreal.MaterialExpressionAppendVector, ly, neg_lz, -600, y_off + 140),
        )

    # Roughness: dedicated TC_MASKS wear map (object-space triplanar Lerp Min..Max) or scalar fallback
    if roughness_tex is not None:
        r_tile = roughness_tile_cm if roughness_tile_cm > 0.0 else normal_tile_cm
        p_rmin = scalar_param("RoughnessMin", roughness_min, -300, -340)
        p_rmax = scalar_param("RoughnessMax", roughness_max, -300, -260)
        p_rtile = scalar_param("RoughnessTileCm", r_tile, -1240, -180)
        r_xy, r_xz, r_yz = tri_uvs(p_rtile, -180)

        def sample_r(uv, x, y):
            s = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, x, y)
            s.set_editor_property("texture", roughness_tex)
            s.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
            mel.connect_material_expressions(uv, "", s, "UVs")
            return s

        sr_xy = sample_r(r_xy, -440, -360)
        sr_xz = sample_r(r_xz, -440, -200)
        sr_yz = sample_r(r_yz, -440, -40)
        rb_xy = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -180, -320)
        mel.connect_material_expressions(sr_xy, "R", rb_xy, "A")
        mel.connect_material_expressions(wnz, "", rb_xy, "B")
        rb_xz = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -180, -200)
        mel.connect_material_expressions(sr_xz, "R", rb_xz, "A")
        mel.connect_material_expressions(wny, "", rb_xz, "B")
        rb_yz = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -180, -80)
        mel.connect_material_expressions(sr_yz, "R", rb_yz, "A")
        mel.connect_material_expressions(wnx, "", rb_yz, "B")
        r_mask = op(unreal.MaterialExpressionAdd, op(unreal.MaterialExpressionAdd, rb_xy, rb_xz, -20, -260), rb_yz, 120, -180)
        r_lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 280, -200)
        mel.connect_material_expressions(p_rmin, "", r_lerp, "A")
        mel.connect_material_expressions(p_rmax, "", r_lerp, "B")
        mel.connect_material_expressions(r_mask, "", r_lerp, "Alpha")
        mel.connect_material_property(r_lerp, "", unreal.MaterialProperty.MP_ROUGHNESS)
    else:
        p_rgh = scalar_param("BaseRoughness", roughness, -300, 60)
        mel.connect_material_property(p_rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if normal_tex is not None:
        p_nrm_s = scalar_param("NormalStrength", normal_strength, -300, 180)
        p_nrm_t = scalar_param("NormalTileCm", normal_tile_cm, -1240, 220)
        uv_xy, uv_xz, uv_yz = tri_uvs(p_nrm_t, 320)

        def sample_n(uv, x, y):
            s = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, x, y)
            s.set_editor_property("texture", normal_tex)
            s.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
            mel.connect_material_expressions(uv, "", s, "UVs")
            return s

        s_xy = sample_n(uv_xy, -440, 180)
        s_xz = sample_n(uv_xz, -440, 340)
        s_yz = sample_n(uv_yz, -440, 500)

        # Map each planar DirectX sample (nx, ny) back to local-space perturbation axes
        pxy = op(unreal.MaterialExpressionAppendVector, mask(s_xy, True, True, False, False, -240, 190), const(0.0, -240, 250), -80, 210)
        xz_x = mask(s_xz, True, False, False, False, -240, 330)
        xz_z = op(unreal.MaterialExpressionMultiply, mask(s_xz, False, True, False, False, -240, 390), const(-1.0, -240, 450), -110, 410)
        pxz = op(unreal.MaterialExpressionAppendVector, op(unreal.MaterialExpressionAppendVector, xz_x, const(0.0, -110, 330), 20, 340), xz_z, 150, 370)
        yz_y = mask(s_yz, True, False, False, False, -240, 520)
        yz_z = op(unreal.MaterialExpressionMultiply, mask(s_yz, False, True, False, False, -240, 580), const(-1.0, -240, 640), -110, 600)
        pyz = op(unreal.MaterialExpressionAppendVector, op(unreal.MaterialExpressionAppendVector, const(0.0, -110, 520), yz_y, 20, 530), yz_z, 150, 560)

        b_xy = op(unreal.MaterialExpressionMultiply, pxy, wnz, 300, 260)
        b_xz = op(unreal.MaterialExpressionMultiply, pxz, wny, 300, 390)
        b_yz = op(unreal.MaterialExpressionMultiply, pyz, wnx, 300, 520)
        b_sum = op(unreal.MaterialExpressionAdd, op(unreal.MaterialExpressionAdd, b_xy, b_xz, 440, 330), b_yz, 570, 400)
        b_scaled = op(unreal.MaterialExpressionMultiply, b_sum, p_nrm_s, 700, 400)
        ln_pert = op(unreal.MaterialExpressionAdd, ln, b_scaled, 830, 480)
        # Transform perturbed local normal back to world space
        wn_out = mel.create_material_expression(mat, unreal.MaterialExpressionTransform, 960, 480)
        wn_out.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
        wn_out.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        mel.connect_material_expressions(ln_pert, "", wn_out, "")
        wn_norm = mel.create_material_expression(mat, unreal.MaterialExpressionNormalize, 1100, 480)
        mel.connect_material_expressions(wn_out, "", wn_norm, "")
        mel.connect_material_property(wn_norm, "", unreal.MaterialProperty.MP_NORMAL)

    # Optional self-only baked AO wired strictly to MP_AMBIENT_OCCLUSION (never into BaseColor)
    if ao_tex is not None:
        p_ao_s = scalar_param("AOStrength", ao_strength, -300, -480)
        ao_s = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -520, -460)
        ao_s.set_editor_property("texture", ao_tex)
        ao_s.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        ao_lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -100, -460)
        mel.connect_material_expressions(const(1.0, -300, -560), "", ao_lerp, "A")
        mel.connect_material_expressions(ao_s, "R", ao_lerp, "B")
        mel.connect_material_expressions(p_ao_s, "", ao_lerp, "Alpha")
        mel.connect_material_property(ao_lerp, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def make_ghat_landscape_material(
    unreal,
    pkg: str,
    name: str,
    noise_tex,
    nrm_ground,
    nrm_rock,
    rgh_tex,
    macro_scale_cm: float = 2200.0,
    normal_tile_cm: float = 220.0,
    normal_strength: float = 0.85,
    grass_slope_min: float = 0.78,
    rock_slope_max: float = 0.60,
    roughness_min: float = 0.80,
    roughness_max: float = 0.95,
):
    """Slope-blended Western Ghats landscape material (grass / red laterite soil / basalt rock).

    Reuses T_SurfaceNoise, T_Nrm_Ground, T_Nrm_StoneWall, and T_Rgh_GroundStone (zero extra VRAM).
    """
    full = f"{pkg}/{name}"
    mel = unreal.MaterialEditingLibrary
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        mat = unreal.EditorAssetLibrary.load_asset(full)
        mel.delete_all_material_expressions(mat)
    else:
        unreal.EditorAssetLibrary.make_directory(pkg)
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, pkg, unreal.Material, unreal.MaterialFactoryNew()
        )
    mat.set_editor_property("tangent_space_normal", False)

    def sp(pname, val, x, y):
        p = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, x, y)
        p.set_editor_property("parameter_name", pname)
        p.set_editor_property("default_value", float(val))
        return p

    def vp(pname, rgb, x, y):
        p = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, x, y)
        p.set_editor_property("parameter_name", pname)
        p.set_editor_property("default_value", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        return p

    def const(val, x, y):
        c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, x, y)
        c.set_editor_property("r", float(val))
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

    def lerp3(a, b, alpha, x, y, pin_a="", pin_b=""):
        l = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, x, y)
        mel.connect_material_expressions(a, pin_a, l, "A")
        mel.connect_material_expressions(b, pin_b, l, "B")
        mel.connect_material_expressions(alpha, "", l, "Alpha")
        return l

    def clamp01(src, x, y):
        c = mel.create_material_expression(mat, unreal.MaterialExpressionClamp, x, y)
        mel.connect_material_expressions(src, "", c, "")
        return c

    # Exposed tuning parameters
    p_macro = sp("MacroScaleCm", macro_scale_cm, -1100, -320)
    p_tile = sp("NormalTileCm", normal_tile_cm, -1100, 260)
    p_nrm_s = sp("NormalStrength", normal_strength, -220, 560)
    p_gmin = sp("GrassSlopeMin", grass_slope_min, -780, -40)
    p_rmax_s = sp("RockSlopeMax", rock_slope_max, -780, 60)
    p_rmin = sp("RoughnessMin", roughness_min, -300, 260)
    p_rmax = sp("RoughnessMax", roughness_max, -300, 340)

    c_grass = vp("GrassColor", (0.048, 0.082, 0.028), -620, -420)
    c_soil = vp("LateriteColor", (0.24, 0.115, 0.056), -620, -280)
    c_rock = vp("RockColor", (0.082, 0.075, 0.066), -620, -140)

    # World-space XY coordinates + dual-scale anti-tiling macro breakup
    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1450, -60)
    wxy = mask(wpos, True, True, False, False, -1240, -60)
    uv_m1 = op(unreal.MaterialExpressionDivide, wxy, p_macro, -920, -260)
    uv_m2 = op(unreal.MaterialExpressionMultiply, uv_m1, const(0.37, -920, -160), -760, -180)
    uv_d = op(unreal.MaterialExpressionDivide, wxy, p_tile, -920, 260)

    def sample(tex, stype, uv, x, y):
        s = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, x, y)
        s.set_editor_property("texture", tex)
        s.set_editor_property("sampler_type", stype)
        mel.connect_material_expressions(uv, "", s, "UVs")
        return s

    s_m1 = sample(noise_tex, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_m1, -620, -560)
    s_m2 = sample(noise_tex, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_m2, -420, -560)
    m_avg = lerp3(s_m1, s_m2, const(0.45, -420, -460), -220, -540, "R", "R")

    # Organic slope breakup: N.Z + (macro - 0.5) * 0.18
    vn = mel.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -1240, 120)
    nz = mask(vn, False, False, True, False, -1040, 100)
    m_jit = op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionSubtract, m_avg, const(0.5, -220, -450), -60, -470), const(0.18, -60, -390), 80, -460)
    slope_val = op(unreal.MaterialExpressionAdd, nz, m_jit, -480, 0)

    # Soil mask (0 on rock/steep cliffs, 1 above rock_slope_max); grass mask (1 above grass_slope_min)
    rock_to_soil = clamp01(op(unreal.MaterialExpressionDivide, op(unreal.MaterialExpressionSubtract, slope_val, p_rmax_s, -340, 20), const(0.10, -340, 100), -200, 40), -60, 40)
    soil_to_grass = clamp01(op(unreal.MaterialExpressionDivide, op(unreal.MaterialExpressionSubtract, slope_val, p_gmin, -340, -100), const(0.12, -340, -40), -200, -80), -60, -80)

    # Blend BaseColor: Rock -> Laterite Soil -> Grass, with gentle macro shade modulation
    col_rs = lerp3(c_rock, c_soil, rock_to_soil, 110, -180)
    col_rsg = lerp3(col_rs, c_grass, soil_to_grass, 260, -240)
    col_mod = op(unreal.MaterialExpressionAdd, const(1.0, 260, -420), op(unreal.MaterialExpressionMultiply, op(unreal.MaterialExpressionSubtract, m_avg, const(0.5, 110, -480), 210, -460), const(0.62, 210, -380), 340, -440), 470, -400)
    out_col = op(unreal.MaterialExpressionMultiply, col_rsg, col_mod, 600, -280)
    mel.connect_material_property(out_col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    # Roughness from TC_MASKS wear map (0.80..0.95)
    sr = sample(rgh_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, uv_d, -620, 220)
    r_out = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -100, 280)
    mel.connect_material_expressions(p_rmin, "", r_out, "A")
    mel.connect_material_expressions(p_rmax, "", r_out, "B")
    mel.connect_material_expressions(sr, "R", r_out, "Alpha")
    mel.connect_material_property(r_out, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # World-space blended normal: rock relief on steep slopes, ground relief on soil/grass
    sn_g = sample(nrm_ground, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_d, -620, 400)
    sn_r = sample(nrm_rock, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_d, -620, 580)
    n_rg = lerp3(mask(sn_r, True, True, False, False, -380, 560), mask(sn_g, True, True, False, False, -380, 400), rock_to_soil, -180, 460)
    p_vec = op(unreal.MaterialExpressionAppendVector, n_rg, const(0.0, -40, 540), 100, 480)
    p_sc = op(unreal.MaterialExpressionMultiply, p_vec, p_nrm_s, 260, 500)
    n_out = mel.create_material_expression(mat, unreal.MaterialExpressionNormalize, 560, 500)
    mel.connect_material_expressions(op(unreal.MaterialExpressionAdd, vn, p_sc, 410, 500), "", n_out, "")
    mel.connect_material_property(n_out, "", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def make_foliage_material(
    unreal,
    pkg: str,
    name: str,
    base_rgb,
    roughness: float = 0.78,
    transmission_rgb=(0.58, 0.72, 0.14),
    transmission_strength: float = 0.85,
):
    """Create/rebuild a Two Sided Foliage leaf material in place with exposed transmission parameters."""
    full = f"{pkg}/{name}"
    mel = unreal.MaterialEditingLibrary
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        mat = unreal.EditorAssetLibrary.load_asset(full)
        mel.delete_all_material_expressions(mat)
    else:
        unreal.EditorAssetLibrary.make_directory(pkg)
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, pkg, unreal.Material, unreal.MaterialFactoryNew()
        )
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)

    col = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -320, -160)
    col.set_editor_property("parameter_name", "BaseColor")
    col.set_editor_property("default_value", unreal.LinearColor(base_rgb[0], base_rgb[1], base_rgb[2], 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, 0)
    met.set_editor_property("r", 0.0)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    rgh = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -320, 100)
    rgh.set_editor_property("parameter_name", "Roughness")
    rgh.set_editor_property("default_value", float(roughness))
    mel.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Warm yellow-green backlit transmission: TransmissionColor * TransmissionStrength -> MP_SUBSURFACE_COLOR
    tcol = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -460, 240)
    tcol.set_editor_property("parameter_name", "TransmissionColor")
    tcol.set_editor_property("default_value", unreal.LinearColor(transmission_rgb[0], transmission_rgb[1], transmission_rgb[2], 1.0))

    tstr = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -460, 380)
    tstr.set_editor_property("parameter_name", "TransmissionStrength")
    tstr.set_editor_property("default_value", float(transmission_strength))

    tmul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -180, 280)
    mel.connect_material_expressions(tcol, "", tmul, "A")
    mel.connect_material_expressions(tstr, "", tmul, "B")
    mel.connect_material_property(tmul, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

    # shortcut: UE 5.4 Python omits MP_WORLD_POSITION_OFFSET; wire WindStrength in Material Editor for G10 leaf sway.
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat
