# Sector 9 model assessment

Measured locally with Blender 4.3.2; newer .blend files inspected with portable Blender 5.0.1. Original downloads were read/copied, never saved over. Counts describe source meshes before conversion, not evaluated subdivision surfaces. Full file-level measurements and animation names are in `build/model-assessments.json` and `build/assessments/`.

| Model | Original vertices | Polygons | Triangles | Materials |
|---|---:|---:|---:|---:|
| Hollowmourn | 390,044 | 712,466 | 712,466 | 1 |
| Lythos | 1,082,589 | 1,134,289 | 2,164,018 | 6 |
| Iron Stalker | 172,407 | 207,301 | 321,579 | 4 |
| Zombie Monster | 13,312 | 23,279 | 23,279 | 6 |
| Sun Knight | 395,813 | 791,846 | 791,846 | 1 |
| Gargoyle | 76,469 | 76,120 | 152,240 | 1 |
| Damaged Helmet | 14,556 | 15,452 | 15,452 | 1 |

Source-position counts are not always GPU vertex counts: UV seams, split normals, and material boundaries duplicate runtime vertices. For example Hollowmourn GLB has 390,044 imported vertices while its OBJ has 356,186.

## Per-model suitability and conversions

### Hollowmourn

One 4K base color and normal; 2K packed metallic/roughness and emission. Static sculpture; no rig or animation.

A baseline unconverted position/normal/UV mesh with uint32 indices would occupy approximately **20.06 MiB**, before textures, skinning data or rendering buffers. This is an estimate, not Blender process memory.

| LOD | Triangles | Exported vertices | Mesh RAM | Mesh + transform/light caches |
|---|---:|---:|---:|---:|
| 1 | 5,999 | 6,992 | 0.40 MiB | 1.18 MiB |
| 2 | 12,000 | 12,459 | 0.75 MiB | 2.14 MiB |
| 3 | 24,000 | 23,079 | 1.44 MiB | 4.01 MiB |

Selected-to-active high-to-low tangent normal baking for each LOD; original UVs and base color retained

### Lythos

Six materials; 4K UDIM sets: base color, normal, roughness, metallic, plus head emission. FBX has no connected textures; pipeline reconnects accompanying UDIMs. No armature or animation supplied. The fragmented conversion was replaced by a coherent 12K/18K/24K remeshed surface. Source Base Color is transferred through emission to avoid black diffuse bakes on fully metallic materials.

A baseline unconverted position/normal/UV mesh with uint32 indices would occupy approximately **57.80 MiB**, before textures, skinning data or rendering buffers. This is an estimate, not Blender process memory.

| LOD | Triangles | Exported vertices | Mesh RAM | Mesh + transform/light caches |
|---|---:|---:|---:|---:|
| 1 | 12,000 | 17,540 | 0.90 MiB | 2.86 MiB |
| 2 | 18,000 | 26,351 | 1.35 MiB | 4.29 MiB |
| 3 | 24,000 | 35,550 | 1.82 MiB | 5.78 MiB |

Coherent voxel-remeshed silhouette, high-to-low tangent normal bake, and material-independent base-color emission transfer. Original high geometry and maps preserved.

### Iron Stalker

Four FBX materials, multiple 4K base/normal/metal/roughness/emission maps and alpha. Blender source contains additional scene materials. 297-bone rig; IdleBreathing clip; Blender source also DefaultPose/InspectionPose. Dense rig is unsuitable unchanged; exhibit initially uses evaluated pose.

A baseline unconverted position/normal/UV mesh with uint32 indices would occupy approximately **8.94 MiB**, before textures, skinning data or rendering buffers. This is an estimate, not Blender process memory.

| LOD | Triangles | Exported vertices | Mesh RAM | Mesh + transform/light caches |
|---|---:|---:|---:|---:|
| 1 | 5,999 | 8,034 | 0.43 MiB | 1.32 MiB |
| 2 | 11,999 | 14,035 | 0.79 MiB | 2.36 MiB |
| 3 | 23,998 | 23,579 | 1.45 MiB | 4.08 MiB |

Selected-to-active high-to-low tangent normal baking for each LOD; new nonoverlapping base-color/normal atlas

### Zombie Monster

Six materials, 4K albedo/diffuse, normal, metallic/gloss, roughness, AO, specular and emission for six body/armor groups. 121-bone base rig; 14 animation FBXs. Walking and attack are now baked into 22 shared vertex poses (1,001,112 bytes) on a separate 3,000-triangle, 2,528-vertex encounter mesh (176,912 bytes). Both live enemies share these files and the inspection textures. The inspection LODs below remain unchanged.

A baseline unconverted position/normal/UV mesh with uint32 indices would occupy approximately **0.67 MiB**, before textures, skinning data or rendering buffers. This is an estimate, not Blender process memory.

| LOD | Triangles | Exported vertices | Mesh RAM | Mesh + transform/light caches |
|---|---:|---:|---:|---:|
| 1 | 6,000 | 4,266 | 0.31 MiB | 0.79 MiB |
| 2 | 11,999 | 7,748 | 0.60 MiB | 1.47 MiB |
| 3 | 23,279 | 14,224 | 1.14 MiB | 2.73 MiB |

Selected-to-active high-to-low tangent normal baking for each LOD; new nonoverlapping base-color/normal atlas

### Sun Knight

One FBX material; four 2K JPEG base color/normal/metallic/roughness maps. Blender scene contains an extra material/object. Static; no skeleton or animation.

A baseline unconverted position/normal/UV mesh with uint32 indices would occupy approximately **21.14 MiB**, before textures, skinning data or rendering buffers. This is an estimate, not Blender process memory.

| LOD | Triangles | Exported vertices | Mesh RAM | Mesh + transform/light caches |
|---|---:|---:|---:|---:|
| 1 | 6,000 | 6,119 | 0.37 MiB | 1.05 MiB |
| 2 | 12,000 | 10,514 | 0.69 MiB | 1.86 MiB |
| 3 | 24,000 | 18,388 | 1.29 MiB | 3.35 MiB |

Selected-to-active high-to-low tangent normal baking for each LOD; original UVs and base color retained

### Gargoyle

No supplied texture maps; OBJ has one placeholder material, STL none. Static sculpt, no UVs/rig/clips. New UV atlas and high-to-low geometric normal baking required.

A baseline unconverted position/normal/UV mesh with uint32 indices would occupy approximately **4.08 MiB**, before textures, skinning data or rendering buffers. This is an estimate, not Blender process memory.

| LOD | Triangles | Exported vertices | Mesh RAM | Mesh + transform/light caches |
|---|---:|---:|---:|---:|
| 1 | 5,999 | 3,945 | 0.30 MiB | 0.74 MiB |
| 2 | 12,000 | 7,278 | 0.59 MiB | 1.40 MiB |
| 3 | 24,000 | 13,732 | 1.15 MiB | 2.68 MiB |

Selected-to-active high-to-low tangent normal baking for each LOD; new nonoverlapping base-color/normal atlas

### Damaged Helmet

One material; five 2048x2048 images containing base color, normal, metallic/roughness, AO and emission maps. Static reference asset with no rig/animations; full image metadata is in build/helmet/assessment.json.

A baseline unconverted position/normal/UV mesh with uint32 indices would occupy approximately **0.62 MiB**, before textures, skinning data or rendering buffers. This is an estimate, not Blender process memory.

| LOD | Triangles | Exported vertices | Mesh RAM | Mesh + transform/light caches |
|---|---:|---:|---:|---:|
| 1 | 6,000 | 7,458 | 0.41 MiB | 1.24 MiB |
| 2 | 12,000 | 12,258 | 0.74 MiB | 2.11 MiB |
| 3 | 15,452 | 14,554 | 0.92 MiB | 2.54 MiB |

Selected-to-active high-to-low tangent normal baking for each LOD; original UVs and base color retained

## Texture and memory budget

One resident model: 512x512 RGB565 albedo (512 KiB), 512x512 native S/R bump (512 KiB), 256x256 RGB565 highlight mask (128 KiB): **1.125 MiB VRAM**. Base wall color+bump, environment lookup, font and glow add approximately 424 KiB; framebuffer, PowerVR object/tile buffers and vertex buffers consume further VRAM. Runtime overlay reads `pvr_mem_available()` rather than treating all 8 MiB as texture space.

Mesh files hold 32-byte split vertices and 32-byte indexed triangle/tangent records. Transform/lighting caches add approximately 117 bytes per vertex; the shared draw cache is approximately 3 MiB. The test build additionally holds four 640x480 RGB captures (~3.52 MiB), which are absent from the release. Only the current model/LOD resides in RAM and VRAM. The other models and LODs remain on disc.

Uncompressed 4K RGBA maps cost 64 MiB **each**, so none can be used unchanged in 8 MiB VRAM. Lythos alone has many UDIM tiles and requires severe atlas reduction. Original material maps are retained in project-local imports for higher-resolution experiments.

The archived Unity editor Library/PackageCache contains sample meshes, icons and editor caches. They are listed in the complete archive inventory but are not separate user-selected showcase models. Duplicate zombie files from the Unity project are recorded and identical hashes reuse measurements.

## Limits and licensing

Normal maps preserve lighting detail; silhouettes, holes, transparency, shadows, and displaced outlines still require geometry or other techniques. The first runtime uses a single tangent-space bump light, an optional approximate vertex-lit specular/rim pass, and room culling. It does not implement Xbox 360 shaders, PBR, normal-mapped specular or soft dynamic shadows.

Downloaded model redistribution rights were not established from the archives: keep this build private unless their source licenses permit sharing. Khronos Damaged Helmet retains the original authors and CC BY/CC BY-NC attribution in `ATTRIBUTIONS.md`.

## Technical sources

- [Sega System Architecture, bump algorithm pp.118–120](https://segaretro.org/images/7/78/DreamcastDevBoxSystemArchitecture.pdf#page=119)
- [KallistiOS official hardware bump example](https://github.com/KallistiOS/KallistiOS/blob/master/examples/dreamcast/pvr/bumpmap/bump.c)
- [PowerVR texture formats](https://dreamcast.wiki/Texture_Formats)
- [KallistiOS bump light packing](https://kos-docs.dreamcast.wiki/group__math__intrinsics.html)
