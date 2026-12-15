# New asset assessment

The new downloads were inventoried, preferred interchange copies extracted, and original downloads retained unchanged. Full archive contents, texture dimensions, source counts, material connections and rig/action names are in `build/new-assets-inventory.json`, `build/new-assets-assessment.json` and `build/new-assessments/`.

| Family | Original triangles | Materials | Rig / animation |
|---|---:|---:|---|
| Daven | 89,202 | 29 | 65 bones; 1 action(s) |
| Emily | 519,710 | 26 | 33 bones; 1 action(s) |
| flamethrower | 7,594 | 0 | Static mesh |
| flashlight high poly | 71,400 | 5 | Constant object/camera tracks; no skeleton |
| green monster | 10,080 | 0 | Static mesh |
| Dungeon kit (39 FBX parts) | 2,438,274 across all variants | Per part | Static modular meshes |
| sci fi corridor | 535,850 | 10 | Camera action; no character rig |
| sci fi flashlight | 906 | 1 | Static mesh |
| sci fi handgun | 4,776 | 1 | Static mesh |
| sloth sword | 3,940 | 1 | Static mesh |
| zombie | 20,457 | 1 | Static mesh |

## Native inspection conversions

| Exhibit | LOD triangles | Exported vertices | Mesh RAM (MiB) |
|---|---|---|---|
| DAVEN | 6,000 / 12,000 / 18,000 | 8,679 / 15,950 / 21,542 | 0.45 / 0.85 / 1.21 |
| EMILY | 6,202 / 11,999 / 17,998 | 7,518 / 16,991 / 24,779 | 0.42 / 0.88 / 1.31 |
| GREEN SAGE | 2,999 / 6,000 / 10,080 | 2,158 / 5,907 / 9,630 | 0.16 / 0.36 / 0.60 |
| ZOMBIE - NEW | 5,999 / 11,999 / 20,457 | 4,490 / 8,102 / 13,071 | 0.32 / 0.61 / 1.02 |
| SCI-FI HANDGUN | 1,000 / 2,499 / 4,776 | 1,450 / 3,147 / 5,385 | 0.07 / 0.17 / 0.31 |
| FLAMETHROWER | 1,200 / 3,000 / 7,594 | 1,759 / 3,891 / 8,754 | 0.09 / 0.21 / 0.50 |
| SLOTH SWORD | 998 / 2,500 / 3,940 | 799 / 1,701 / 2,523 | 0.05 / 0.13 / 0.20 |
| SCI-FI FLASHLIGHT | 906 | 774 | 0.05 |
| CLASSIC FLASHLIGHT | 1,000 / 2,999 / 5,999 | 809 / 2,082 / 5,443 | 0.06 / 0.16 / 0.35 |

Each inspection exhibit uses one 512×512 RGB565 color map, one 512×512 native S/R normal map and one 256×256 approximate gloss mask: **1.125 MiB texture VRAM**. Transform/projection/lighting caches add 117 bytes per exported vertex. This is separate from the shared draw cache, framebuffer and PowerVR buffers.

## Runtime areas and props

- The sci-fi corridor is reduced from 535,850 source triangles to approximately 6,000 with baked normals. Its native dimensions are about 8 m wide, 46.5 m long and 5.14 m high.
- The dungeon is an assembled copy of the supplied wall, floor, arch and column modules, reduced to approximately 6,000 triangles. Its original stone textures and normal maps are used. The first arch needed a rotation correction before fitting the doorway.
- Each loaded imported room uses 512×512 color and 256×256 bump maps: **640 KiB** VRAM. The corridor shares the facility reflection lookup; stone omits that metallic reflection pass.
- Corridor NPCs use 256×256 color/bump maps and 128×128 gloss masks: **288 KiB each**. Daven and Emily are currently static evaluated previews; their 65-bone run and 33-bone idle/walk sources are retained. The facility zombies continue to use actual shared walk/attack playback.
- Handgun, flamethrower and sword use 256×256 color/bump sets (**256 KiB** per equipped item). The held flashlight uses 128×128 color/bump maps (**64 KiB**). Unequipped weapon meshes/textures remain on disc.
- Music is converted from the supplied MP3 to mono 22,050 Hz hardware AICA ADPCM. The encoded track occupies approximately 2.37 MiB system RAM; a 32 KiB stream buffer feeds AICA without a software MP3 decoder.

## Conversion findings

Emily’s hair contains many disconnected/export-seam vertices. A naive reduction stalled above 21K triangles and exceeded the combined room budget. Welding coincident vertices in a separate reduction copy at 0.1 mm in the normalized model permits approximately 6K/12K/18K LODs while retaining per-corner UVs; the detailed original is kept for baking.

Daven’s FBX includes opacity-only hair materials with white fallback colors and transparent eye helper meshes. The native copy uses a dark hair fallback, removes transparent eye helpers and rejects fully transparent hair polygons offline. This avoids covering his face with opaque white cards. Missing optional texture paths are recorded in `build/daven-missing-textures.json`. His current source run pose is static in the preview.

The green monster’s actual Max geometry was recovered: 10,080 triangles across body, eyes and mouth/teeth. Its old material points to an absent texture, so the native copy uses a generated speckled green finish. It remains a friendly, talkable keeper rather than an enemy. See `build/green-recovery.json`. The [open-source Max importer](https://github.com/nrgsille76/io_scene_max) is kept locally under its own license.

The small sci-fi flashlight is ASCII FBX, which the Blender FBX importer rejects. The project’s static fallback preserves its 464 source positions, polygon-corner normals and indexed UVs in OBJ form. The high-poly flashlight is also retained as a separate inspection exhibit.

The newly supplied zombie has no rig or animations. It is retained as an inspection model; the existing animated Zombie Monster remains the encounter enemy.

## Useful future downloads

One GLB or binary FBX plus textures is usually sufficient. Animated characters additionally need a matching rig and clips; OBJ is suitable for static props. Keep base color and normal maps, with roughness/metallic/AO/emission if available. One 1K–2K map set normally suffices for these Dreamcast bakes. Duplicate render-engine packages, native DCC files, videos and every map resolution are unnecessary. The dungeon FBX archive already includes its textures.
