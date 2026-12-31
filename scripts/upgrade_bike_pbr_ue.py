"""Step 6: Upgrade Classic 350 hero PBR materials surgically (Clear Coat paint, tyre tread, leather, brushed aluminum).

Never deletes/reimports meshes — preserves Mat_Tank slot 0, all 27 mods, and transparent M_Glass. Safe to rerun.
"""
import sys
from pathlib import Path
import unreal

PROJECT_ROOT = Path(unreal.Paths.project_dir())
SCRIPTS_DIR = str(PROJECT_ROOT / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from surface_noise_ue import import_normal_map, import_roughness_map, make_object_normal_material

MAT_PKG = "/Game/Bikes/classic_350/Materials"
TEX_PKG = "/Game/Bikes/classic_350/Textures"


def _make_clearcoat_tank(name: str, rgb, metallic: float, rgh_min: float, rgh_max: float,
                         coat_amt: float, coat_rgh: float, rgh_tex):
    """Build an automotive Clear Coat metallic tank paint material preserving BaseColor & Roughness params."""
    eal = unreal.EditorAssetLibrary
    mel = unreal.MaterialEditingLibrary
    full = f"{MAT_PKG}/{name}"
    mat = eal.load_asset(full)
    if mat is None:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, MAT_PKG, unreal.Material, unreal.MaterialFactoryNew()
        )
    else:
        mel.delete_all_material_expressions(mat)

    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)

    def sp(pname, val, x, y):
        p = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, x, y)
        p.set_editor_property("parameter_name", pname)
        p.set_editor_property("default_value", float(val))
        return p

    def vp(pname, c, x, y):
        p = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, x, y)
        p.set_editor_property("parameter_name", pname)
        p.set_editor_property("default_value", unreal.LinearColor(c[0], c[1], c[2], 1.0))
        return p

    mel.connect_material_property(vp("BaseColor", rgb, -380, -220), "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(sp("Metallic", metallic, -380, -60), "", unreal.MaterialProperty.MP_METALLIC)

    # Subtle paint orange-peel / micro-wear roughness variation from T_Rgh_Paint
    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1040, 120)
    tpos = mel.create_material_expression(mat, unreal.MaterialExpressionTransformPosition, -860, 120)
    tpos.set_editor_property("transform_source_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    tpos.set_editor_property("transform_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    mel.connect_material_expressions(wpos, "", tpos, "")
    mask = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -700, 120)
    mask.set_editor_property("r", True)
    mask.set_editor_property("g", True)
    mask.set_editor_property("b", False)
    mask.set_editor_property("a", False)
    mel.connect_material_expressions(tpos, "", mask, "")
    div = mel.create_material_expression(mat, unreal.MaterialExpressionDivide, -560, 120)
    mel.connect_material_expressions(mask, "", div, "A")
    mel.connect_material_expressions(sp("RoughnessTileCm", 18.0, -700, 220), "", div, "B")
    sr = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 120)
    sr.set_editor_property("texture", rgh_tex)
    sr.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    mel.connect_material_expressions(div, "", sr, "UVs")
    r_lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -180, 120)
    mel.connect_material_expressions(sp("RoughnessMin", rgh_min, -380, 20), "", r_lerp, "A")
    mel.connect_material_expressions(sp("RoughnessMax", rgh_max, -380, 280), "", r_lerp, "B")
    mel.connect_material_expressions(sr, "R", r_lerp, "Alpha")
    mel.connect_material_property(r_lerp, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Clear coat layer (MP_CUSTOM_DATA0 = Clear Coat amount, MP_CUSTOM_DATA1 = Clear Coat roughness)
    cc_amt = getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA0", None)
    cc_rgh = getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA1", None)
    if cc_amt is not None and cc_rgh is not None:
        mel.connect_material_property(sp("ClearCoat", coat_amt, -180, 320), "", cc_amt)
        mel.connect_material_property(sp("ClearCoatRoughness", coat_rgh, -180, 420), "", cc_rgh)
        cc_ok = True
    else:
        cc_ok = False

    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    unreal.log(f"BIKE_PBR {name} clear_coat={cc_ok} amt={coat_amt} coat_rgh={coat_rgh}")


def main():
    eal = unreal.EditorAssetLibrary
    rgh_paint = eal.load_asset(f"{TEX_PKG}/T_Rgh_Paint") or import_roughness_map(unreal, "Art/classic_350/T_Rgh_Paint.png", TEX_PKG, "T_Rgh_Paint")
    nrm_leather = eal.load_asset(f"{TEX_PKG}/T_Nrm_Leather") or import_normal_map(unreal, "Art/classic_350/T_Nrm_Leather.png", TEX_PKG, "T_Nrm_Leather")
    rgh_leather = eal.load_asset(f"{TEX_PKG}/T_Rgh_Leather") or import_roughness_map(unreal, "Art/classic_350/T_Rgh_Leather.png", TEX_PKG, "T_Rgh_Leather")
    nrm_cast = eal.load_asset(f"{TEX_PKG}/T_Nrm_CastMetal") or import_normal_map(unreal, "Art/classic_350/T_Nrm_CastMetal.png", TEX_PKG, "T_Nrm_CastMetal")
    rgh_cast = eal.load_asset(f"{TEX_PKG}/T_Rgh_CastMetal") or import_roughness_map(unreal, "Art/classic_350/T_Rgh_CastMetal.png", TEX_PKG, "T_Rgh_CastMetal")
    nrm_tire = eal.load_asset("/Game/Environment/Textures/T_Nrm_Asphalt") or nrm_cast

    # 1. Automotive Clear Coat metallic factory paints (Stealth Black keeps detail & satin coat!)
    _make_clearcoat_tank("M_Tank_HalcyonBlack",      (0.016, 0.018, 0.022), 0.72, 0.16, 0.28, 1.0, 0.06, rgh_paint)
    _make_clearcoat_tank("M_Tank_ChromeRed",         (0.460, 0.026, 0.024), 0.62, 0.15, 0.26, 1.0, 0.05, rgh_paint)
    _make_clearcoat_tank("M_Tank_SignalsMarshGrey",  (0.300, 0.280, 0.205), 0.24, 0.30, 0.44, 0.75, 0.14, rgh_paint)
    _make_clearcoat_tank("M_Tank_StealthBlack",      (0.028, 0.030, 0.034), 0.32, 0.36, 0.50, 0.45, 0.24, rgh_paint)

    # 2. Richer grained leather seats (normal + wear roughness)
    make_object_normal_material(
        unreal, MAT_PKG, "M_SeatBlack", nrm_leather, (0.022, 0.022, 0.025), 0.0, 0.58,
        normal_strength=0.95, normal_tile_cm=4.5, roughness_tex=rgh_leather, roughness_min=0.46, roughness_max=0.68,
    )
    make_object_normal_material(
        unreal, MAT_PKG, "M_SeatTan", nrm_leather, (0.28, 0.115, 0.042), 0.0, 0.56,
        normal_strength=0.95, normal_tile_cm=4.5, roughness_tex=rgh_leather, roughness_min=0.44, roughness_max=0.66,
    )

    # 3. Matte textured rubber tyres (fine tread/grain normal, zero plastic shine)
    make_object_normal_material(
        unreal, MAT_PKG, "M_Tire", nrm_tire, (0.024, 0.025, 0.028), 0.0, 0.86,
        normal_strength=0.58, normal_tile_cm=3.2, roughness_tex=rgh_cast, roughness_min=0.76, roughness_max=0.92,
    )

    # 4. Crisp brushed aluminum panniers/exhaust & steel brake rotors
    make_object_normal_material(
        unreal, MAT_PKG, "M_Aluminum", nrm_cast, (0.76, 0.78, 0.82), 0.94, 0.22,
        normal_strength=0.22, normal_tile_cm=5.5, roughness_tex=rgh_cast, roughness_min=0.16, roughness_max=0.28,
    )
    make_object_normal_material(
        unreal, MAT_PKG, "M_RotorSteel", nrm_cast, (0.72, 0.74, 0.78), 0.96, 0.26,
        normal_strength=0.28, normal_tile_cm=4.0, roughness_tex=rgh_cast, roughness_min=0.20, roughness_max=0.34,
    )
    unreal.log("BIKE_PBR_DONE")


if __name__ == "__main__":
    main()
