# myclassic — Project Rules

- **Game name:** `myclassic` (UE5 module: `MyClassic`, open-source MIT, non-monetized).
- **Main objective:** Open-world Indian motorcycle riding with deep real-world modification (starting with Classic 350).
- **Always apply `/ponytail` (`full` default)** before any code changes: smallest complete change, zero bloat, reuse UE5 built-in systems before writing custom code, keep `shortcut:` comments honest, and include a check.
- **Always read `.agents/skills/myclassic-checks/SKILL.md`** before making changes, and add a new check there (plus `tests/validate_catalog.py` where automatable) **whenever we fix any bug**.
- **Open-world rules (UE5 native, zero reinvention):**
  - Build maps on UE5 **World Partition** + **Data Layers** + **One File Per Actor** + **HLOD** + **Nanite** + **Large World Coordinates** (default in UE5).
  - Always reference bike/part meshes, materials, and sounds via `TSoftObjectPtr` so streaming scales as the catalog grows.
  - Keep bikes & real-world aftermarket parts data-driven (`Data/*.json` → `UBikeSpecData` / `UBikePartData`).
  - Keep VRAM streaming adaptive (`r.Streaming.LimitPoolSizeToVRAM=1`) — target reference hardware: i7-12700H, RTX 4060 Laptop (8 GB), 16 GB RAM.
- **Assets & IP:** Track third-party CC0/CC-BY asset credits; never commit copyrighted logos, ripped meshes, or UE5 engine binaries.
