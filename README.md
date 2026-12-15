# Sector 9: Salvage â€” native Dreamcast

**R5 volcanic gargoyle, 2026-12-12:** the latest hardware lab replaces the striped gargoyle atlas with new high-to-low bakes and an original porous lava-rock material. Close-up tests 05–09 use a 1024×1024 native bump map with a matching memory budget; the museum uses a 512×512 version. Use **Play Sector 9 Hardware Tests** or `RUN-HARDWARE-TESTS.cmd`. See [HARDWARE-TESTS-R5.txt](HARDWARE-TESTS-R5.txt). The disc is `dist/hardware-lab-r5/sector9-hardware-lab-r5.cdi`. R4 and older discs remain preserved; physical-console verification is pending.

**Previous R4 update, 2026-12-12:** use **Play Sector 9 Hardware Tests** or `RUN-HARDWARE-TESTS.cmd` for the test menu. Test 15 is a walkable museum with sixteen fixed exhibits. R4 repairs Emilyâ€™s missing skin, adds an original gargoyle stone surface, makes tests 1â€“4/10 rotate, and adds castle culling, batching and procedural knight patrols. See [HARDWARE-TESTS.txt](HARDWARE-TESTS.txt). The new disc is `dist/hardware-lab-r4/sector9-hardware-lab-r4.cdi`; R3 and the original game remain preserved. Physical-console confirmation is pending.

Start with **RUN-SECTOR9.cmd**. This launches the self-booting CDI in the included Flycast 2.7. The application uses native SH-4 code, actual PowerVR polygons and hardware S/R normal mapping at 640Ã—480. It also runs with stock 16 MiB RAM / 8 MiB VRAM settings.

## Explore

The original facility, imported sci-fi corridor, and medieval dungeon are connected by loading doors. Approach either end of an area and press Left to open the door. Only the active area's imported geometry, materials and NPCs are resident. The original facility still contains two enemies using the supplied skeletal walk and attack clips. Daven and Emily are friendly static pose previews in the corridor; the recovered green monster is a friendly, talkable dungeon keeper. Their original rigs and animation files remain available for subsequent animation work.

| Flycast keyboard | Dreamcast controller | Exploration |
|---|---|---|
| I / K | Analog up/down | Walk forward/back |
| J / L | Analog left/right | Turn |
| F / V | L / R trigger | Strafe left/right |
| Up / Down arrow | D-pad up/down | Look up/down |
| Left arrow | D-pad left | Open loading door / talk |
| Right arrow | D-pad right | Cycle handgun, flamethrower, sword |
| X | A | Fire / attack |
| C | B | Flashlight on/off |
| S | X | Reload |
| D | Y | Normal mapping on/off; restart after death |
| Enter | Start | Inspect models / return to exploration |
| Tab | Emulator menu | Flycast settings |

In inspection mode: I/J/K/L rotate/zoom, arrows move the light, X toggles normal mapping, C toggles highlights, S changes exhibit, D changes LOD, F/V zoom. F+V+D toggles wireframe; F+V+Up/Down pans vertically. Sun Knight is the initial inspected exhibit. All seven previous exhibits remain, with nine new character/prop exhibits added. The original Zombie Monster supplies the walking enemies; the newly downloaded zombie is unrigged and currently an inspection exhibit.

The handgun uses hitscan shots, the flamethrower has a short-range stream effect, and the sword has a close-range attack. Lights can be shot out and the flashlight remains usable. This is an interactive rendering prototype with simple encounters and conversations.

## Preserved work and performance

The old zombie game and old Sector 9 project remain in their original directories. A further source/asset snapshot is saved in `snapshots/performance-and-encounter-2026-12-11.zip`.

Sun Knight and Hollowmourn mesh and texture files are unchanged. Performance improvements come from indexed shared-vertex lighting/projection, SH-4 FTRV matrix transforms, a persistent static room cache, early visibility rejection, fewer triangle copies and chunked GPU submission. Lythos was rebuilt as a coherent 12K/18K/24K surface and rebaked from the original high-poly model; its fragmented conversion is retained separately under `build/lythos`.

Walls use brushed metal, real bump textures and a view-dependent environment reflection pass. Imported stone uses its own albedo and normal maps. Lighting chooses a dominant local ceiling/flashlight source with attenuation; these fixed-function techniques do not include Doom 3 shadow volumes or modern physically based shaders. Music uses mono 22,050 Hz hardware AICA ADPCM; the main CPU copies encoded blocks rather than decoding MP3.

## Build and conversion

Prerequisites: Windows Python + Pillow, Docker Desktop with the existing `tlh-dreamcast-sdk:local` image, and the proven mkdcdisc tool in the original Dreamcast toolchain. `build.ps1` accepts `-SdkRoot` and `-Blender` overrides. It mounts this project for output and the old SDK read-only.

```powershell
./build.ps1            # Rebuild native test executables and release CDI
./build.ps1 -Test      # Also run the native comparison, model tour, encounter and area tests
./build.ps1 -Convert   # Recreate the shared zombie walk/attack poses before rebuilding
python convert_new_assets.py  # Stage and convert new asset copies; completed outputs are reused
python convert_new_assets.py --only daven dungeon --force
python prepare_new_assets.py  # Compile converted files into native textures/meshes/catalog
```

`blender_pipeline.py` imports FBX, GLB/glTF, OBJ, STL and Blender files, measures source geometry/materials/rigs, makes UV-preserving LODs and bakes high-poly details into tangent-space normals. `--weld-lod` repairs coincident export seams in a separate reduction copy; `--solid-remesh` repairs fragmented surfaces. Source Base Color is transferred through emission when baking, avoiding black diffuse bakes of metallic materials. `prepare.py` converts normals to native hemisphere S/R texels and colors to twiddled RGB565. `resources.h` shares the indexed renderer between independent room, NPC and weapon meshes.

The green keeper's original Max mesh was recovered using the locally stored open-source Max importer. Its absent historical material texture is replaced by a generated speckled green finish. The ASCII flashlight FBX is converted by `ascii_fbx_to_obj.py`. Original downloads are never saved over.

The `dist/sector9-native-source-and-assets.zip` bundle includes C source, conversion scripts and prepared disc assets. Extract it and use `build-native.ps1` to rebuild without importing or rebaking the original high-poly downloads. The existing SDK image and mkdcdisc tool remain prerequisites; `-SdkRoot` selects their folder. Full source-model rebaking additionally needs your retained downloads.

## What to download next

- Prefer one GLB, or one **binary FBX** with its texture folder. For external glTF, keep the `.gltf`, `.bin` and textures together.
- Moving characters need a compatible rigged base mesh plus idle/walk/run/attack clips. A T-pose or OBJ alone may have no bones.
- Base color and normal are the most useful maps. Roughness/metallic/AO/emission are useful extras. One 1Kâ€“2K texture set is usually enough; keep higher-resolution originals if already available for baking.
- Static props can use OBJ + MTL + textures. Native Max/Maya/C4D projects, duplicate render-engine packages, turntable videos and every texture resolution are usually unnecessary.
- The dungeon FBX package already includes textures; a second complete texture package is not required for this conversion.

## Testing and disc

`test_flycast.py` reads only its own verified emulator process. Screenshots are captured by KOS after actual PowerVR rendering. The model tour loads all catalog entries/LODs; the encounter test exercises movement, attacks, damage, reload, kills and broken lights; the area test opens loading doors, renders NPCs, talks to the keeper, changes weapons and checks audio stream progress. Release captures are absent from the shipped executable.

See `TEST-RESULTS.md`, `MODEL-ASSESSMENT.md` and `NEW-ASSETS.md` for measurements and limitations. Flycast frame timings are not physical Dreamcast benchmarks.

Burn `dist/sector9-salvage.cdi` as an image using the included proven ImgBurn + Padus plugin, a blank CD-R, a drive-supported 8x speed and Verify. AnyBurn does not support this CD Extra layout. The burner shortcut prepares the job and does not start writing automatically. A physical-console test of this new build remains outstanding.
