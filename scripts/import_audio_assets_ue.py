"""Import Art/audio/*.wav into /Game/Audio/ as looping/one-shot SoundWaves and wire BP_Classic350."""
from pathlib import Path
import unreal

AUDIO_PKG = "/Game/Audio"
LOOPING = {
    "SFX_Classic350_Low", "SFX_Classic350_Mid", "SFX_Classic350_High", "SFX_Classic350_Decel",
    "SFX_Exhaust_Stock", "SFX_Exhaust_Touring", "SFX_Exhaust_FreeFlow",
    "SFX_Tyre_Gravel", "SFX_Scrape_Loop", "SFX_Ambience_Night",
    "SFX_Wind_Placeholder", "SFX_Tyre_Tarmac_Placeholder", "SFX_Rain_Placeholder",
}


def main():
    root = Path(unreal.Paths.project_dir())
    src_dir = root / "Art" / "audio"
    unreal.EditorAssetLibrary.make_directory(AUDIO_PKG)
    at = unreal.AssetToolsHelpers.get_asset_tools()

    imported = {}
    for wav in sorted(src_dir.glob("*.wav")):
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", str(wav))
        task.set_editor_property("destination_path", AUDIO_PKG)
        task.set_editor_property("destination_name", wav.stem)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", True)
        at.import_asset_tasks([task])
        sw = unreal.EditorAssetLibrary.load_asset(f"{AUDIO_PKG}/{wav.stem}")
        if sw:
            sw.set_editor_property("looping", wav.stem in LOOPING)
            unreal.EditorAssetLibrary.save_loaded_asset(sw)
            imported[wav.stem] = sw
            unreal.log(f"Imported {wav.stem} looping={wav.stem in LOOPING}")

    unreal.log(f"AUDIO_IMPORT_DONE: {len(imported)} SoundWaves ready in {AUDIO_PKG}")


if __name__ == "__main__":
    main()
