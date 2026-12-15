# Sector 9 native verification

Testing used official Flycast 2.7 with stock 16 MiB RAM / 8 MiB VRAM. The application runs native SH-4 code and submits real PowerVR polygons and S/R bump textures. Captures come from KOS after GPU rendering.

## Passed checks

- 16 exhibits and 48 successful model/LOD capture selections. Single-LOD assets reuse that LOD for subsequent selections.
- Native bump/Gouraud, moving-light and wireframe comparisons.
- Original room collision, doorway crossing, close-up inspection and optional third pass.
- Two independently moving enemies: actual supplied walk/attack playback, melee damage, hits, kill, reload, four broken lights and flashlight illumination.
- Door transitions facility -> imported corridor -> dungeon -> facility. Daven, Emily and recovered sage render in native 3D; the keeper opens dialogue.
- Independent handgun, flamethrower, sword and flashlight meshes.
- Hardware ADPCM music starts, callback buffers advance, and the stream reports no errors. Automated checks verify stream progress rather than subjective listening quality.
- Interactive release CDI boots without test screenshot buffers.
- Two-session self-boot layout and all 238 packaged files verified byte-for-byte. ImgBurn/Padus accepts both tracks.

## Preserved detail and frame work

Sun Knight and Hollowmourn mesh and texture files match the previous project byte-for-byte (`build/preserved-assets.json`). Lythos is a coherent remesh/rebake from the original high-poly source; its old broken conversion and the pre-expansion encounter snapshot are retained.

These are individual native frame-work samples, not sustained hardware benchmarks. Camera centering and environment materials also changed. Model switches include disc I/O, so rolling FPS in screenshots can lag the current scene.

| Model | LOD | Previous work | Current work | Ratio |
|---|---:|---:|---:|---:|
| HOLLOWMOURN | 1 | 53.1 ms | 31.2 ms | 1.70x |
| HOLLOWMOURN | 2 | 83.4 ms | 50.8 ms | 1.64x |
| HOLLOWMOURN | 3 | 143.4 ms | 89.1 ms | 1.61x |
| SUN KNIGHT | 1 | 52.6 ms | 30.2 ms | 1.74x |
| SUN KNIGHT | 2 | 82.2 ms | 48.7 ms | 1.69x |
| SUN KNIGHT | 3 | 139.9 ms | 83.6 ms | 1.67x |

## All exhibit samples

| Exhibit | LOD 1 tris / work ms | LOD 2 tris / work ms | LOD 3 tris / work ms |
|---|---:|---:|---:|
| IRON STALKER | 5,999 / 33.8 | 11,999 / 54.5 | 23,998 / 92.6 |
| HOLLOWMOURN | 5,999 / 31.2 | 12,000 / 50.8 | 24,000 / 89.1 |
| SUN KNIGHT | 6,000 / 30.2 | 12,000 / 48.7 | 24,000 / 83.6 |
| ZOMBIE MONSTER | 6,000 / 28.6 | 11,999 / 46.1 | 23,279 / 78.3 |
| GARGOYLE | 5,999 / 27.9 | 12,000 / 44.7 | 24,000 / 78.0 |
| DAMAGED HELMET | 6,000 / 31.0 | 12,000 / 49.0 | 15,452 / 59.5 |
| LYTHOS | 12,000 / 56.1 | 18,000 / 79.9 | 24,000 / 104.0 |
| DAVEN | 6,000 / 31.9 | 12,000 / 55.2 | 18,000 / 75.7 |
| EMILY | 6,202 / 30.5 | 11,999 / 55.1 | 17,998 / 78.6 |
| GREEN SAGE | 2,999 / 15.8 | 6,000 / 26.3 | 10,080 / 37.1 |
| ZOMBIE - NEW | 5,999 / 28.2 | 11,999 / 45.1 | 20,457 / 65.6 |
| SCI-FI HANDGUN | 1,000 / 13.5 | 2,499 / 18.5 | 4,776 / 25.0 |
| FLAMETHROWER | 1,200 / 14.5 | 3,000 / 20.9 | 7,594 / 35.4 |
| SLOTH SWORD | 998 / 12.8 | 2,500 / 17.2 | 3,940 / 20.8 |
| SCI-FI FLASHLIGHT | 906 / 16.7 | 906 / 16.7 | 906 / 16.7 |
| CLASSIC FLASHLIGHT | 1,000 / 15.5 | 2,999 / 15.2 | 5,999 / 22.4 |

Encounter test: 19.0-27.0 emulated FPS across scripted scenes; 2 enemy attacks, 3 hits, 1 kill, 4 broken lights and 1 reload. Connected areas: 3 transitions, 1 conversation, 2 weapon changes.

Release startup: 20.1 emulated FPS, 1.85 MiB textures, 0.89 MiB free VRAM. Higher LODs and crowded/close-up scenes remain slow. Physical Dreamcast boot, audio and frame rate have not been tested for this release.

Daven and Emily are static pose previews with source rigs/clips retained. The original zombies have actual walk/attack playback. Lighting and metal reflections are fixed-function approximations, without modern PBR or Doom 3 shadow volumes.

## Release identity

CDI SHA-256: `3367eac56d68fda535e27e6e342d282cdd9fb68d925a98dc0769cce937060f9d`

ELF SHA-256: `ddaf0ac9ff5613c34533907169f9b72878d8ca33b8a69a7544981aa91f61a6b9`

Evidence: `test-state/verification.json`, `model-tour.json`, `encounter-verification.json`, `world-verification.json`, `release-boot.json`, plus `dist/disc-verification.json` and `burner-compatibility.json`. Connected-area screenshots: `test-state/world-01.png` through `world-11.png`.
