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

    # World-space projection: XY for roads/floors/ground; X+Y combined with Z for vertical walls (no vertical streaks)
    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1450, -40)
    if vertical_walls:
        # Combine X+Y (horizontal perimeter) with Z (height) so every wall orientation gets crisp 2D variation
        wx = mask(wpos, True, False, False, False, -1240, 20)
        wy = mask(wpos, False, True, False, False, -1240, 80)
        wz = mask(wpos, False, False, True, False, -1240, 140)
        horiz = op(unreal.MaterialExpressionAdd, wx, wy, -1080, 40)
        wcoord = op(unreal.MaterialExpressionAppendVector, horiz, wz, -940, 40)
    else:
        wcoord = mask(wpos, True, True, False, False, -1220, -40)

    p_macro_s = scalar_param("MacroScaleCm", macro_scale_cm, -1040, -240)
    p_fine_s = scalar_param("FineScaleCm", fine_scale_cm, -1040, 200)
    p_col_var = scalar_param("ColorVarStrength", color_var, -620, -340)
    p_rgh_var = scalar_param("RoughnessVarStrength", roughness_var, -620, 320)
    p_base = vec_param("BaseColor", base_rgb, -620, -480)
    p_rgh_base = scalar_param("BaseRoughness", roughness, -620, 220)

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

    # Color variation: BaseColor * (1 + (macro - 0.5) * 2 * ColorVarStrength)
    m_centered = op(unreal.MaterialExpressionSubtract, m_avg, const(0.5, -280, -260), -140, -220)
    m_scaled = op(unreal.MaterialExpressionMultiply, m_centered, const(2.0, -140, -310), -20, -240)
    m_var = op(unreal.MaterialExpressionMultiply, m_scaled, p_col_var, 110, -260)
    m_mult = op(unreal.MaterialExpressionAdd, m_var, const(1.0, 110, -360), 230, -260)
    out_col = op(unreal.MaterialExpressionMultiply, p_base, m_mult, 360, -340)
    mel.connect_material_property(out_col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    # Metallic
    met = const(metallic, 230, 0)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    # Roughness variation from fine G channel + subtle macro blend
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
        if vertical_walls:
            # Map +U along (X+Y) and +V along -Z (top of image = top of wall) to match DirectX Y-down convention
            wx = mask(wpos, True, False, False, False, -1240, 340)
            wy = mask(wpos, False, True, False, False, -1240, 400)
            wz = mask(wpos, False, False, True, False, -1240, 460)
            horiz = op(unreal.MaterialExpressionAdd, wx, wy, -1080, 360)
            neg_z = op(unreal.MaterialExpressionMultiply, wz, const(-1.0, -1080, 490), -940, 470)
            nrm_coord = op(unreal.MaterialExpressionAppendVector, horiz, neg_z, -800, 400)
        else:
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
):
    """Create/rebuild an object-space triplanar DirectX normal-mapped PBR material (zero UV dependency)."""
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
    mat.set_editor_property("tangent_space_normal", False)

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
    p_rgh = scalar_param("BaseRoughness", roughness, -300, 60)
    p_nrm_s = scalar_param("NormalStrength", normal_strength, -300, 180)
    p_nrm_t = scalar_param("NormalTileCm", normal_tile_cm, -1240, 220)
    mel.connect_material_property(p_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(p_met, "", unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(p_rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Transform WorldPosition -> LocalPosition so texture stays locked to bike when riding/leaning
    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1480, 320)
    tpos = mel.create_material_expression(mat, unreal.MaterialExpressionTransformPosition, -1260, 320)
    tpos.set_editor_property("transform_source_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    tpos.set_editor_property("transform_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    mel.connect_material_expressions(wpos, "", tpos, "")
    lpos_t = op(unreal.MaterialExpressionDivide, tpos, p_nrm_t, -1040, 320)

    # Transform VertexNormalWS -> LocalNormal for smooth triplanar blend weights
    vn_ws = mel.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -1480, 560)
    ln = mel.create_material_expression(mat, unreal.MaterialExpressionTransform, -1260, 560)
    ln.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    ln.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
    mel.connect_material_expressions(vn_ws, "", ln, "")

    lx = mask(lpos_t, True, False, False, False, -840, 240)
    ly = mask(lpos_t, False, True, False, False, -840, 300)
    lz = mask(lpos_t, False, False, True, False, -840, 360)
    neg_lz = op(unreal.MaterialExpressionMultiply, lz, const(-1.0, -840, 420), -720, 400)

    uv_xy = op(unreal.MaterialExpressionAppendVector, lx, ly, -600, 200)
    uv_xz = op(unreal.MaterialExpressionAppendVector, lx, neg_lz, -600, 330)
    uv_yz = op(unreal.MaterialExpressionAppendVector, ly, neg_lz, -600, 460)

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

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat
