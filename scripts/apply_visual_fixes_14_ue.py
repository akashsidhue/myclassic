"""Apply targeted visual fixes #7-#9, #11-#12, #14 without rebuilding unrelated BP assets."""
import sys
from pathlib import Path
import unreal

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
from surface_noise_ue import ensure_surface_noise_texture, import_normal_map, import_roughness_map, make_world_noise_material
from scatter_ghats_foliage_ue import scatter_ghats_foliage


def set_pbr(mat_path: str, rgb, metallic: float, roughness: float):
    eal = unreal.EditorAssetLibrary
    mel = unreal.MaterialEditingLibrary
    if not eal.does_asset_exist(mat_path):
        return
    mat = eal.load_asset(mat_path)
    mel.delete_all_material_expressions(mat)
    c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -100)
    c.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    m = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 40)
    m.set_editor_property("r", float(metallic))
    mel.connect_material_property(m, "", unreal.MaterialProperty.MP_METALLIC)
    r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 140)
    r.set_editor_property("r", float(roughness))
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)


def main():
    eal = unreal.EditorAssetLibrary
    mel = unreal.MaterialEditingLibrary
    bike_mats = "/Game/Bikes/classic_350/Materials"
    # #7: Crisp brushed cool-silver aluminum pannier (no olive/khaki tint!)
    set_pbr(f"{bike_mats}/M_Aluminum", (0.76, 0.78, 0.82), 0.94, 0.22)
    # #8: Bright cool brake rotor & richer dark gunmetal alloy wheel rim
    set_pbr(f"{bike_mats}/M_RotorSteel", (0.56, 0.58, 0.62), 0.95, 0.24)
    set_pbr(f"{bike_mats}/M_BlackAlloy", (0.08, 0.085, 0.095), 0.82, 0.22)

    # #9: Slightly stronger Fresnel rim opacity on M_Glass + re-import trimmed SM_WS_TouringTall
    glass_path = f"{bike_mats}/M_Glass"
    if eal.does_asset_exist(glass_path):
        mg = eal.load_asset(glass_path)
        mel.delete_all_material_expressions(mg)
        gc = mel.create_material_expression(mg, unreal.MaterialExpressionConstant3Vector, -300, -120)
        gc.set_editor_property("constant", unreal.LinearColor(0.32, 0.44, 0.54, 1.0))
        mel.connect_material_property(gc, "", unreal.MaterialProperty.MP_BASE_COLOR)
        gr = mel.create_material_expression(mg, unreal.MaterialExpressionConstant, -300, 20)
        gr.set_editor_property("r", 0.08)
        mel.connect_material_property(gr, "", unreal.MaterialProperty.MP_ROUGHNESS)
        fres = mel.create_material_expression(mg, unreal.MaterialExpressionFresnel, -420, 180)
        fres.set_editor_property("exponent", 4.0)
        fres.set_editor_property("base_reflect_fraction", 0.03)
        fa = mel.create_material_expression(mg, unreal.MaterialExpressionConstant, -420, 300)
        fa.set_editor_property("r", 0.05)
        fb = mel.create_material_expression(mg, unreal.MaterialExpressionConstant, -420, 360)
        fb.set_editor_property("r", 0.26)
        op_lerp = mel.create_material_expression(mg, unreal.MaterialExpressionLinearInterpolate, -180, 240)
        mel.connect_material_expressions(fa, "", op_lerp, "A")
        mel.connect_material_expressions(fb, "", op_lerp, "B")
        mel.connect_material_expressions(fres, "", op_lerp, "Alpha")
        mel.connect_material_property(op_lerp, "", unreal.MaterialProperty.MP_OPACITY)
        mel.recompile_material(mg)
        eal.save_loaded_asset(mg)

    ws_fbx = Path(unreal.Paths.project_dir()) / "Art" / "classic_350" / "SM_WS_TouringTall.fbx"
    if ws_fbx.exists():
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", str(ws_fbx))
        task.set_editor_property("destination_path", "/Game/Bikes/classic_350/Meshes")
        task.set_editor_property("destination_name", "SM_WS_TouringTall")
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
        ws_mesh = eal.load_asset("/Game/Bikes/classic_350/Meshes/SM_WS_TouringTall")
        if ws_mesh:
            m_glass = eal.load_asset(f"{bike_mats}/M_Glass")
            m_black = eal.load_asset(f"{bike_mats}/M_BlackMetal")
            for idx, sm in enumerate(ws_mesh.get_editor_property("static_materials")):
                sn = str(sm.get_editor_property("material_slot_name"))
                ws_mesh.set_material(idx, m_black if "Chrome" in sn else m_glass)
            eal.save_loaded_asset(ws_mesh)

    # #12 & #14: Richer dry asphalt sheen + weathered parapet stone blocks (keeping used_with_spline_meshes=True!)
    mat_pkg = "/Game/Environment/WesternGhats/Materials"
    nrm_pkg = "/Game/Environment/Textures"
    noise_tex = ensure_surface_noise_texture(unreal)
    nrm_asphalt = import_normal_map(unreal, "Art/env/T_Nrm_Asphalt.png", nrm_pkg, "T_Nrm_Asphalt")
    nrm_ground = import_normal_map(unreal, "Art/env/T_Nrm_Ground.png", nrm_pkg, "T_Nrm_Ground")
    nrm_stone = import_normal_map(unreal, "Art/env/T_Nrm_StoneWall.png", nrm_pkg, "T_Nrm_StoneWall")
    rgh_asphalt = import_roughness_map(unreal, "Art/env/T_Rgh_Asphalt.png", nrm_pkg, "T_Rgh_Asphalt")
    rgh_gs = import_roughness_map(unreal, "Art/env/T_Rgh_GroundStone.png", nrm_pkg, "T_Rgh_GroundStone")
    make_world_noise_material(
        unreal, mat_pkg, "M_Asphalt", noise_tex,
        base_rgb=(0.046, 0.048, 0.054), metallic=0.02, roughness=0.72,
        macro_scale_cm=1100.0, fine_scale_cm=110.0,
        color_var=0.46, roughness_var=0.24, normal_strength=0.68, spline_mesh=True,
        normal_tex=nrm_asphalt, normal_tile_cm=85.0,
        roughness_tex=rgh_asphalt, roughness_min=0.62, roughness_max=0.86, roughness_tile_cm=110.0,
        tyre_tracks=True,
    )
    make_world_noise_material(
        unreal, mat_pkg, "M_WhitePaint", noise_tex,
        base_rgb=(0.50, 0.48, 0.45), metallic=0.0, roughness=0.84,
        macro_scale_cm=600.0, fine_scale_cm=125.0,
        color_var=0.28, roughness_var=0.14, normal_strength=0.35, vertical_walls=True, spline_mesh=True,
        normal_tex=nrm_ground, normal_tile_cm=120.0,
    )
    make_world_noise_material(
        unreal, mat_pkg, "M_CurbDark", noise_tex,
        base_rgb=(0.22, 0.21, 0.20), metallic=0.0, roughness=0.86,
        macro_scale_cm=650.0, fine_scale_cm=115.0,
        color_var=0.34, roughness_var=0.16, normal_strength=0.42, vertical_walls=True, spline_mesh=True,
        normal_tex=nrm_stone, normal_tile_cm=140.0,
        roughness_tex=rgh_gs, roughness_min=0.80, roughness_max=0.95, roughness_tile_cm=140.0,
    )

    # #11: Lush Western Ghats hillside scatter!
    scatter_ghats_foliage()
    unreal.log("VISUAL_FIXES_14_COMPLETE")


if __name__ == "__main__":
    main()
