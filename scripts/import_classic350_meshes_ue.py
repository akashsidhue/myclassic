"""Import Blender-generated Classic 350 FBX meshes, PBR materials, and 12 sockets into UE 5.4."""

import sys
from pathlib import Path

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
from surface_noise_ue import import_ao_map, import_normal_map, import_roughness_map, make_object_normal_material

# Part ID -> (FBX stem, optional tank material asset name)
PART_ASSET_MAP = {
    "exh_stock_peashooter": ("SM_Exh_StockPeashooter", None),
    "exh_red_rooster_polestar": ("SM_Exh_RedRooster", None),
    "exh_aew_te101": ("SM_Exh_AEW", None),
    "exh_short_bottle": ("SM_Exh_ShortBottle", None),
    "hb_stock_touring": ("SM_HB_StockTouring", None),
    "hb_ape_hanger_10": ("SM_HB_ApeHanger", None),
    "hb_cafe_clipon": ("SM_HB_CafeClubman", None),
    "seat_stock_split": ("SM_Seat_StockSplit", None),
    "seat_touring_tan": ("SM_Seat_TouringTan", None),
    "seat_single_bobber": ("SM_Seat_SingleBobber", None),
    "fw_spoke_19": ("SM_FW_Spoke19", None),
    "fw_alloy_black_19": ("SM_FW_AlloyBlack19", None),
    "rw_spoke_18": ("SM_RW_Spoke18", None),
    "rw_alloy_black_18": ("SM_RW_AlloyBlack18", None),
    "guard_butterfly_chrome": ("SM_Guard_ButterflyChrome", None),
    "guard_zanskar_touring": ("SM_Guard_ZanaTouring", None),
    "ws_touring_tall": ("SM_WS_TouringTall", None),
    "mir_stock_chrome": ("SM_Mir_StockChrome", None),
    "mir_barend_black": ("SM_Mir_BarEndBlack", None),
    "hl_stock_halogen": ("SM_HL_StockHalogen", None),
    "hl_led_grill_black": ("SM_HL_LedGrillBlack", None),
    "pan_ladakh_aluminum": ("SM_Pan_LadakhAluminum", None),
    "bash_brushed_aluminum": ("SM_Bash_Aluminum", None),
    "paint_halcyon_black": ("SM_Classic350_Tank", "M_Tank_HalcyonBlack"),
    "paint_signals_marsh_grey": ("SM_Classic350_Tank", "M_Tank_SignalsMarshGrey"),
    "paint_chrome_red": ("SM_Classic350_Tank", "M_Tank_ChromeRed"),
    "paint_stealth_black": ("SM_Classic350_Tank", "M_Tank_StealthBlack"),
}

# Socket locations in UE5 cm (+X forward, +Y right, +Z up; Blender +Y left flips to UE5 -Y)
SOCKETS_CM = {
    "socket_exhaust": (-18.0, 21.0, 24.0),
    "socket_handlebar": (28.0, 0.0, 99.0),
    "socket_seat": (-28.0, 0.0, 72.0),
    "socket_front_wheel": (69.5, 0.0, 34.0),
    "socket_rear_wheel": (-69.5, 0.0, 33.0),
    "socket_crash_guard": (29.0, 0.0, 44.0),
    "socket_windshield": (47.0, 0.0, 102.0),
    "socket_mirrors": (29.0, 0.0, 106.0),
    "socket_headlamp": (50.0, 0.0, 93.0),
    "socket_panniers": (-66.0, 0.0, 67.0),
    "socket_bash_plate": (18.0, 0.0, 19.0),
    "socket_tank": (16.0, 0.0, 84.0),
}


def _make_pbr_material(unreal, pkg: str, name: str, rgb, metallic: float, roughness: float, emissive=0.0, opacity=None):
    full = f"{pkg}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        unreal.EditorAssetLibrary.delete_asset(full)

    factory = unreal.MaterialFactoryNew()
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, pkg, unreal.Material, factory)
    mel = unreal.MaterialEditingLibrary

    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -100)
    col.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 60)
    met.set_editor_property("r", float(metallic))
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    rgh = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 160)
    rgh.set_editor_property("r", float(roughness))
    mel.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if emissive > 0.0:
        # Expose EmissiveScale scalar param so BikePawn MIDs toggle headlamp, signals & brake flare.
        em = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, 260)
        em.set_editor_property("constant", unreal.LinearColor(rgb[0] * emissive, rgb[1] * emissive, rgb[2] * emissive, 1.0))
        sc = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -420, 380)
        sc.set_editor_property("parameter_name", "EmissiveScale")
        sc.set_editor_property("default_value", 1.0)
        mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -180, 290)
        mel.connect_material_expressions(em, "", mul, "A")
        mel.connect_material_expressions(sc, "", mul, "B")
        mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    if opacity is not None:
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        op = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 360)
        op.set_editor_property("r", float(opacity))
        mel.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def _import_fbx(unreal, fbx_path: Path, dest_pkg: str):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(fbx_path))
    task.set_editor_property("destination_path", dest_pkg)
    task.set_editor_property("destination_name", fbx_path.stem)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)

    opts = unreal.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.static_mesh_import_data.set_editor_property("combine_meshes", True)
    opts.static_mesh_import_data.set_editor_property("auto_generate_collision", fbx_path.stem == "SM_Classic350_Base")
    opts.static_mesh_import_data.set_editor_property("convert_scene", True)
    opts.static_mesh_import_data.set_editor_property("force_front_x_axis", False)
    opts.static_mesh_import_data.set_editor_property("import_uniform_scale", 1.0)
    task.set_editor_property("options", opts)

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    return unreal.EditorAssetLibrary.load_asset(f"{dest_pkg}/{fbx_path.stem}")


def _assign_materials_by_slot(mesh, mats_by_slot: dict, fallback_mat):
    for idx, sm in enumerate(mesh.get_editor_property("static_materials")):
        slot_name = str(sm.get_editor_property("material_slot_name"))
        chosen = mats_by_slot.get(slot_name, fallback_mat)
        if chosen:
            mesh.set_material(idx, chosen)


def _ensure_sockets(unreal, base_mesh):
    for sname, loc in SOCKETS_CM.items():
        existing = base_mesh.find_socket(sname)
        if existing:
            sock = existing
        else:
            sock = unreal.StaticMeshSocket(outer=base_mesh)
            sock.set_editor_property("socket_name", sname)
            base_mesh.add_socket(sock)
        sock.set_editor_property("relative_location", unreal.Vector(loc[0], loc[1], loc[2]))


def import_all() -> None:
    import unreal

    root = Path(unreal.Paths.project_dir())
    fbx_dir = root / "Art" / "classic_350"
    mesh_pkg = "/Game/Bikes/classic_350/Meshes"
    mat_pkg = "/Game/Bikes/classic_350/Materials"
    unreal.EditorAssetLibrary.make_directory(mesh_pkg)
    unreal.EditorAssetLibrary.make_directory(mat_pkg)

    # Normal & roughness maps for seat leather, engine cast metal, and tank paint (chrome/mirrors untouched)
    bike_tex_pkg = "/Game/Bikes/classic_350/Textures"
    nrm_leather = import_normal_map(unreal, "Art/classic_350/T_Nrm_Leather.png", bike_tex_pkg, "T_Nrm_Leather")
    nrm_cast = import_normal_map(unreal, "Art/classic_350/T_Nrm_CastMetal.png", bike_tex_pkg, "T_Nrm_CastMetal")
    rgh_paint = import_roughness_map(unreal, "Art/classic_350/T_Rgh_Paint.png", bike_tex_pkg, "T_Rgh_Paint")
    rgh_leather = import_roughness_map(unreal, "Art/classic_350/T_Rgh_Leather.png", bike_tex_pkg, "T_Rgh_Leather")
    rgh_cast = import_roughness_map(unreal, "Art/classic_350/T_Rgh_CastMetal.png", bike_tex_pkg, "T_Rgh_CastMetal")
    ao_base = import_ao_map(unreal, "Art/classic_350/T_AO_Classic350_Base.png", bike_tex_pkg, "T_AO_Classic350_Base")

    # PBR Materials (self-only AO strictly on M_EngineBlack — exclusive to SM_Classic350_Base)
    m_frame = _make_pbr_material(unreal, mat_pkg, "M_Frame", (0.030, 0.032, 0.036), 0.40, 0.44)
    m_engine = make_object_normal_material(
        unreal, mat_pkg, "M_EngineBlack", nrm_cast, (0.042, 0.044, 0.048), 0.48, 0.48,
        normal_strength=0.75, normal_tile_cm=5.5,
        roughness_tex=rgh_cast, roughness_min=0.40, roughness_max=0.60, roughness_tile_cm=5.5,
        ao_tex=ao_base, ao_strength=1.0,
    )
    m_pipe = _make_pbr_material(unreal, mat_pkg, "M_ExhaustPipe", (0.036, 0.038, 0.042), 0.50, 0.40)
    m_abs = _make_pbr_material(unreal, mat_pkg, "M_AbsCarrier", (0.040, 0.042, 0.048), 0.65, 0.38)
    m_stitch = _make_pbr_material(unreal, mat_pkg, "M_Stitch", (0.78, 0.78, 0.80), 0.0, 0.75)
    m_chrome = _make_pbr_material(unreal, mat_pkg, "M_Chrome", (0.88, 0.89, 0.92), 0.98, 0.09)
    m_fender = _make_pbr_material(unreal, mat_pkg, "M_Fender", (0.032, 0.034, 0.038), 0.38, 0.34)
    m_tail = _make_pbr_material(unreal, mat_pkg, "M_TailRed", (0.85, 0.04, 0.04), 0.1, 0.22, emissive=2.5)
    m_tire = _make_pbr_material(unreal, mat_pkg, "M_Tire", (0.014, 0.014, 0.016), 0.0, 0.82)
    m_rotor = _make_pbr_material(unreal, mat_pkg, "M_RotorSteel", (0.56, 0.58, 0.62), 0.95, 0.24)
    m_sprocket = _make_pbr_material(unreal, mat_pkg, "M_Sprocket", (0.20, 0.20, 0.22), 0.88, 0.42)
    m_chain = _make_pbr_material(unreal, mat_pkg, "M_Chain", (0.10, 0.10, 0.11), 0.80, 0.48)
    m_refl_amber = _make_pbr_material(unreal, mat_pkg, "M_ReflectorAmber", (0.85, 0.36, 0.02), 0.10, 0.22)
    m_alloy = _make_pbr_material(unreal, mat_pkg, "M_BlackAlloy", (0.08, 0.085, 0.095), 0.82, 0.22)
    m_black = _make_pbr_material(unreal, mat_pkg, "M_BlackMetal", (0.06, 0.065, 0.075), 0.65, 0.40)
    m_alu = _make_pbr_material(unreal, mat_pkg, "M_Aluminum", (0.76, 0.78, 0.82), 0.94, 0.22)
    m_seat_blk = make_object_normal_material(
        unreal, mat_pkg, "M_SeatBlack", nrm_leather, (0.018, 0.018, 0.022), 0.0, 0.55,
        normal_strength=0.80, normal_tile_cm=6.5,
        roughness_tex=rgh_leather, roughness_min=0.45, roughness_max=0.65, roughness_tile_cm=6.5,
    )
    m_seat_tan = make_object_normal_material(
        unreal, mat_pkg, "M_SeatTan", nrm_leather, (0.28, 0.12, 0.045), 0.0, 0.55,
        normal_strength=0.80, normal_tile_cm=6.5,
        roughness_tex=rgh_leather, roughness_min=0.45, roughness_max=0.65, roughness_tile_cm=6.5,
    )
    m_amber = _make_pbr_material(unreal, mat_pkg, "M_Amber", (0.95, 0.45, 0.03), 0.05, 0.18, emissive=1.8)
    # Clear Fresnel windshield glass (0.06 head-on -> 0.38 grazing rim) so rider stays crisp behind screen.
    glass_full = f"{mat_pkg}/M_Glass"
    if unreal.EditorAssetLibrary.does_asset_exist(glass_full):
        unreal.EditorAssetLibrary.delete_asset(glass_full)
    m_glass = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_Glass", mat_pkg, unreal.Material, unreal.MaterialFactoryNew())
    m_glass.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m_glass.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)
    mel_g = unreal.MaterialEditingLibrary
    gc = mel_g.create_material_expression(m_glass, unreal.MaterialExpressionConstant3Vector, -300, -120)
    gc.set_editor_property("constant", unreal.LinearColor(0.32, 0.44, 0.54, 1.0))
    mel_g.connect_material_property(gc, "", unreal.MaterialProperty.MP_BASE_COLOR)
    gr = mel_g.create_material_expression(m_glass, unreal.MaterialExpressionConstant, -300, 20)
    gr.set_editor_property("r", 0.08)
    mel_g.connect_material_property(gr, "", unreal.MaterialProperty.MP_ROUGHNESS)
    fres = mel_g.create_material_expression(m_glass, unreal.MaterialExpressionFresnel, -420, 180)
    fres.set_editor_property("exponent", 4.0)
    fres.set_editor_property("base_reflect_fraction", 0.03)
    fa = mel_g.create_material_expression(m_glass, unreal.MaterialExpressionConstant, -420, 300)
    fa.set_editor_property("r", 0.05)
    fb = mel_g.create_material_expression(m_glass, unreal.MaterialExpressionConstant, -420, 360)
    fb.set_editor_property("r", 0.26)
    op_lerp = mel_g.create_material_expression(m_glass, unreal.MaterialExpressionLinearInterpolate, -180, 240)
    mel_g.connect_material_expressions(fa, "", op_lerp, "A")
    mel_g.connect_material_expressions(fb, "", op_lerp, "B")
    mel_g.connect_material_expressions(fres, "", op_lerp, "Alpha")
    mel_g.connect_material_property(op_lerp, "", unreal.MaterialProperty.MP_OPACITY)
    mel_g.recompile_material(m_glass)
    unreal.EditorAssetLibrary.save_loaded_asset(m_glass)
    m_lens_warm = _make_pbr_material(unreal, mat_pkg, "M_LensWarm", (1.0, 0.90, 0.70), 0.0, 0.12, emissive=2.8)
    m_lens_led = _make_pbr_material(unreal, mat_pkg, "M_LensLED", (0.90, 0.96, 1.0), 0.0, 0.08, emissive=4.0)
    m_mirror = _make_pbr_material(unreal, mat_pkg, "M_MirrorGlass", (0.82, 0.86, 0.90), 1.0, 0.04)
    m_dark_bore = _make_pbr_material(unreal, mat_pkg, "M_DarkBore", (0.005, 0.005, 0.006), 0.0, 0.95)
    # Rider gear PBR materials (deep espresso leather & dark indigo denim)
    m_jacket = make_object_normal_material(
        unreal, mat_pkg, "M_Jacket", nrm_leather, (0.016, 0.010, 0.007), 0.0, 0.78,
        normal_strength=0.45, normal_tile_cm=8.5,
        roughness_tex=rgh_leather, roughness_min=0.68, roughness_max=0.86, roughness_tile_cm=8.5,
    )
    m_jeans = _make_pbr_material(unreal, mat_pkg, "M_Jeans", (0.018, 0.028, 0.052), 0.0, 0.92)
    m_boots = _make_pbr_material(unreal, mat_pkg, "M_Boots", (0.032, 0.028, 0.026), 0.05, 0.58)
    m_gloves = _make_pbr_material(unreal, mat_pkg, "M_Gloves", (0.028, 0.026, 0.028), 0.0, 0.68)
    m_helmet = _make_pbr_material(unreal, mat_pkg, "M_Helmet", (0.042, 0.044, 0.048), 0.35, 0.22)
    m_stripe = _make_pbr_material(unreal, mat_pkg, "M_HelmetStripe", (0.88, 0.78, 0.56), 0.0, 0.35)
    m_visor = _make_pbr_material(unreal, mat_pkg, "M_Visor", (0.020, 0.024, 0.030), 0.85, 0.08)

    tank_mats = {
        "M_Tank_HalcyonBlack": make_object_normal_material(unreal, mat_pkg, "M_Tank_HalcyonBlack", None, (0.025, 0.03, 0.038), 0.42, 0.16, roughness_tex=rgh_paint, roughness_min=0.14, roughness_max=0.22, roughness_tile_cm=28.0),
        "M_Tank_SignalsMarshGrey": make_object_normal_material(unreal, mat_pkg, "M_Tank_SignalsMarshGrey", None, (0.19, 0.18, 0.135), 0.05, 0.42, roughness_tex=rgh_paint, roughness_min=0.38, roughness_max=0.48, roughness_tile_cm=28.0),
        "M_Tank_ChromeRed": make_object_normal_material(unreal, mat_pkg, "M_Tank_ChromeRed", None, (0.48, 0.02, 0.03), 0.80, 0.16, roughness_tex=rgh_paint, roughness_min=0.14, roughness_max=0.22, roughness_tile_cm=28.0),
        "M_Tank_StealthBlack": make_object_normal_material(unreal, mat_pkg, "M_Tank_StealthBlack", None, (0.04, 0.042, 0.048), 0.28, 0.28, roughness_tex=rgh_paint, roughness_min=0.24, roughness_max=0.34, roughness_tile_cm=28.0),
    }

    # Import bike FBX files fresh (skip environment studio mesh handled by polish_garage_ue.py)
    if unreal.EditorAssetLibrary.does_directory_exist(mesh_pkg):
        unreal.EditorAssetLibrary.delete_directory(mesh_pkg)
    unreal.EditorAssetLibrary.make_directory(mesh_pkg)
    meshes = {}
    for fbx in sorted(fbx_dir.glob("*.fbx")):
        if fbx.stem == "SM_GarageStudio":
            continue
        meshes[fbx.stem] = _import_fbx(unreal, fbx, mesh_pkg)

    base = meshes["SM_Classic350_Base"]
    _assign_materials_by_slot(
        base,
        {
            "Mat_Frame": m_frame,
            "Mat_EngineBlack": m_engine,
            "Mat_ExhaustPipe": m_pipe,
            "Mat_Chrome": m_chrome,
            "Mat_Fender": m_fender,
            "Mat_TailRed": m_tail,
            "Mat_Amber": m_amber,
            "Mat_ReflectorAmber": m_refl_amber,
            "Mat_Sprocket": m_sprocket,
            "Mat_Chain": m_chain,
        },
        m_frame,
    )
    _ensure_sockets(unreal, base)
    unreal.EditorAssetLibrary.save_loaded_asset(base)
    bb = base.get_bounding_box()
    length_cm = bb.max.x - bb.min.x
    unreal.log(f"Base bounds min=({bb.min.x:.1f},{bb.min.y:.1f},{bb.min.z:.1f}) max=({bb.max.x:.1f},{bb.max.y:.1f},{bb.max.z:.1f}) len={length_cm:.1f}cm")
    # After #33 fork split, SM_Classic350_Base spans ~158 cm (front fork adds ~52 cm).
    if not (145.0 < length_cm < 250.0):
        raise RuntimeError(f"Unexpected Classic 350 base length: {length_cm:.1f} cm (expected 145..250 cm)")

    # Assign per-mesh materials
    _assign_materials_by_slot(
        meshes["SM_Classic350_Tank"],
        {
            "Mat_Tank": tank_mats["M_Tank_HalcyonBlack"],
            "Mat_Rubber": m_tire,
            "Mat_AbsCarrier": m_abs,
            "Mat_Chrome": m_chrome,
        },
        tank_mats["M_Tank_HalcyonBlack"],
    )
    _assign_materials_by_slot(meshes["SM_Exh_StockPeashooter"], {"Mat_Exhaust": m_pipe, "Mat_DarkBore": m_dark_bore}, m_pipe)
    _assign_materials_by_slot(meshes["SM_Exh_RedRooster"], {"Mat_Exhaust": m_alu, "Mat_DarkBore": m_dark_bore}, m_alu)
    _assign_materials_by_slot(meshes["SM_Exh_AEW"], {"Mat_Exhaust": m_chrome, "Mat_DarkBore": m_dark_bore}, m_chrome)
    _assign_materials_by_slot(meshes["SM_Exh_ShortBottle"], {"Mat_Exhaust": m_black, "Mat_DarkBore": m_dark_bore}, m_black)
    _assign_materials_by_slot(meshes["SM_HB_StockTouring"], {"Mat_Bar": m_black, "Mat_Grip": m_tire, "Mat_Frame": m_frame, "Mat_Chrome": m_chrome}, m_black)
    _assign_materials_by_slot(meshes["SM_HB_ApeHanger"], {"Mat_Bar": m_chrome, "Mat_Grip": m_tire, "Mat_Frame": m_frame, "Mat_Chrome": m_chrome}, m_chrome)
    _assign_materials_by_slot(meshes["SM_HB_CafeClubman"], {"Mat_Bar": m_black, "Mat_Grip": m_tire, "Mat_Frame": m_frame, "Mat_Chrome": m_chrome}, m_black)
    _assign_materials_by_slot(meshes["SM_Seat_StockSplit"], {"Mat_Seat": m_seat_blk, "Mat_Stitch": m_stitch, "Mat_Frame": m_frame}, m_seat_blk)
    _assign_materials_by_slot(meshes["SM_Seat_TouringTan"], {"Mat_Seat": m_seat_tan, "Mat_Frame": m_frame}, m_seat_tan)
    _assign_materials_by_slot(meshes["SM_Seat_SingleBobber"], {"Mat_Seat": m_seat_blk, "Mat_Stitch": m_stitch, "Mat_Spring": m_black, "Mat_Frame": m_frame}, m_seat_blk)
    _assign_materials_by_slot(meshes["SM_FW_Spoke19"], {"Mat_Tire": m_tire, "Mat_WheelRim": m_chrome, "Mat_Rotor": m_rotor, "Mat_AbsCarrier": m_abs}, m_chrome)
    _assign_materials_by_slot(meshes["SM_RW_Spoke18"], {"Mat_Tire": m_tire, "Mat_WheelRim": m_chrome, "Mat_Rotor": m_rotor, "Mat_AbsCarrier": m_abs}, m_chrome)
    _assign_materials_by_slot(meshes["SM_FW_AlloyBlack19"], {"Mat_Tire": m_tire, "Mat_WheelRim": m_alloy, "Mat_Rotor": m_rotor, "Mat_AbsCarrier": m_abs}, m_alloy)
    _assign_materials_by_slot(meshes["SM_RW_AlloyBlack18"], {"Mat_Tire": m_tire, "Mat_WheelRim": m_alloy, "Mat_Rotor": m_rotor, "Mat_AbsCarrier": m_abs}, m_alloy)
    _assign_materials_by_slot(meshes["SM_Guard_ButterflyChrome"], {}, m_chrome)
    _assign_materials_by_slot(meshes["SM_Guard_ZanaTouring"], {}, m_black)
    _assign_materials_by_slot(meshes["SM_WS_TouringTall"], {"Mat_Glass": m_glass, "Mat_Chrome": m_chrome}, m_glass)
    _assign_materials_by_slot(meshes["SM_Mir_StockChrome"], {"Mat_BlackMetal": m_black, "Mat_MirrorGlass": m_mirror}, m_black)
    _assign_materials_by_slot(meshes["SM_Mir_BarEndBlack"], {"Mat_BlackMetal": m_black, "Mat_MirrorGlass": m_mirror}, m_black)
    _assign_materials_by_slot(meshes["SM_HL_StockHalogen"], {"Mat_BlackMetal": m_fender, "Mat_Chrome": m_chrome, "Mat_DarkBore": m_dark_bore, "Mat_Lens": m_lens_warm}, m_fender)
    _assign_materials_by_slot(meshes["SM_HL_LedGrillBlack"], {"Mat_BlackMetal": m_black, "Mat_DarkBore": m_dark_bore, "Mat_Lens": m_lens_led}, m_black)
    _assign_materials_by_slot(meshes["SM_Pan_LadakhAluminum"], {"Mat_Aluminum": m_alu, "Mat_BlackMetal": m_black}, m_alu)
    _assign_materials_by_slot(meshes["SM_Bash_Aluminum"], {}, m_alu)
    rider_slots = {
        "Mat_Jacket": m_jacket,
        "Mat_Jeans": m_jeans,
        "Mat_Boots": m_boots,
        "Mat_Gloves": m_gloves,
        "Mat_Helmet": m_helmet,
        "Mat_HelmetStripe": m_stripe,
        "Mat_Visor": m_visor,
    }
    for rider_stem in ("SM_Rider_Classic", "SM_Rider_Ape", "SM_Rider_Cafe"):
        _assign_materials_by_slot(meshes[rider_stem], rider_slots, m_jacket)

    for m in meshes.values():
        unreal.EditorAssetLibrary.save_loaded_asset(m)

    # Wire every DA_Part_* asset
    for pid, (mesh_stem, tank_mat_name) in PART_ASSET_MAP.items():
        part_asset = unreal.EditorAssetLibrary.load_asset(f"/Game/Bikes/classic_350/Parts/DA_Part_{pid}")
        if not part_asset:
            raise RuntimeError(f"Missing DA_Part_{pid}")
        part_asset.set_editor_property("mesh", meshes[mesh_stem])
        if tank_mat_name:
            part_asset.set_editor_property("material_override", tank_mats[tank_mat_name])
        unreal.EditorAssetLibrary.save_loaded_asset(part_asset)

    # Wire DA_classic_350 and BP_Classic350
    spec = unreal.EditorAssetLibrary.load_asset("/Game/Bikes/classic_350/DA_classic_350")
    spec.set_editor_property("base_mesh", base)
    unreal.EditorAssetLibrary.save_loaded_asset(spec)

    bp = unreal.EditorAssetLibrary.load_asset("/Game/Bikes/classic_350/BP_Classic350")
    cdo = unreal.get_default_object(bp.generated_class())
    cdo.get_editor_property("base_bike_mesh").set_static_mesh(base)
    cdo.get_editor_property("rider_mesh").set_static_mesh(meshes["SM_Rider_Classic"])
    cdo.set_editor_property("rider_mesh_stock", meshes["SM_Rider_Classic"])
    cdo.set_editor_property("rider_mesh_ape", meshes["SM_Rider_Ape"])
    cdo.set_editor_property("rider_mesh_cafe", meshes["SM_Rider_Cafe"])
    cdo.set_editor_property("ground_clearance_cm", 0.0)  # Wheels sit flush at Z=0
    cdo.get_editor_property("spring_arm").set_editor_property("target_arm_length", 310.0)
    cdo.get_editor_property("spring_arm").set_editor_property("socket_offset", unreal.Vector(0.0, 0.0, 72.0))
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)

    unreal.log(f"Imported {len(meshes)} meshes, wired {len(PART_ASSET_MAP)} parts and 12 sockets.")


if __name__ == "__main__":
    import_all()
