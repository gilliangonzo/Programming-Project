# Dark Santa — first-pass handoff

Files
- `dark_santa_modular.glb` — DEFAULT: the 18.4k-tri version (former LOD1; object names end in `_LOD1`). `dark_santa_modular_full.glb` — the 40.7k-tri full-detail version (original Yob armature + normal Santa + dark parts).
- `../source/dark_santa/the_yob_dark_santa.blend` — Blender project (original `the_yob.glb` / `the_yob.blend` untouched).
- `prev_*.png` — Workbench previews (bind pose, untextured body).

Modular objects (all skinned to the ORIGINAL armature, no bones added/renamed)
| Object | Bone weight |
|---|---|
| Mask, Eyes, Horn_L, Horn_R | head |
| Mantle | copied from nearest body verts (neck/chest/clavicles) |
| Chain, Bell | chest (Bell origin = hanging loop, tilted 30° at rest) |
| Beard_Clumps | beard |

Game logic: normal Santa = show `Yob_*`; dark Santa = also show the parts above and hide `Yob_Eyes`, `Yob_Glasses`, `Yob_Lenses`.

Verified in the exported GLB: node names above, 5 animations (idle, walk, chase, stun, attack), same skeleton, Y-up glTF export like the original.

Triangles: dark parts 23.5k; whole file 44.3k (normal + dark both visible; hero dark view is lower once the Yob_* face parts are hidden).

Update 2 (refinement)
- Mask removed. `Eyes` are now small ember emissives behind the original spectacle rims (hide `Yob_Eyes`/`Yob_Lenses` in dark mode).
- Horns rebuilt: smaller, matched, 26 growth rings, ivory -> stained -> charcoal tips via 4 materials, roots buried in the hat.
- Added `Mantle_Trim` (aged shearling rim), mantle scorch/deep-fold colour zones, beard clumps tinted white -> grime -> burnt, tarnished brass glasses.
- Triangles now: dark parts ~19.9k, hero view ~39.1k.
- Previews are EEVEE renders with real textures.

Update 3 (textures)
- Two 2048x2048 sets in `textures/` (basecolor, ORM = G roughness / B metal, normal; head set also emissive):
  - `DS_Head_*`: Horn_L/R (rings, striations, cracks, root grime, charcoal tips), Beard_Clumps (strands, grime->burnt tips), Eyes (ember iris, slit pupil, emissive).
  - `DS_Outfit_*`: Mantle (wool twill/nap, deep folds, stitched seam, scorched hem), Mantle_Trim (aged shearling), Chain + Bell (tarnished brass, scratches, verdigris, groove band).
- Generated procedurally (numpy) straight into the UV layouts, not Cycles bakes. UVs assigned in code; Horn_L/R share one UV region (identical mapping), Bell UV is mirror-symmetric.
- GLB embeds JPEG q90 (8.6 MB) with tangents like the original; PNG masters are in `textures/`.
- Eyes/Yob_Eyes: hide `Yob_Eyes` + `Yob_Lenses` for dark mode.

NOT done yet (honest list; items about the mask and flat colours are obsolete)
- LOD1 exists (`dark_santa_modular_lod1.glb`, 18.4k tris, dark parts only, object names suffixed `_LOD1`, same armature/5 clips/textures); its bell placement fix was not re-rendered, and the LOD was only visually checked in the bind pose and one attack frame.
- Bell crack: painted (soot, hairline cracks, chipped edge) on the front/+Y side; the bell UV is mirrored so the back also shows it, but it is hidden against the belly.
- Horn growth shape key / overlapping growth sections not built; horns are 25% larger than ideal and pass through the hat (root buried inside hat).
- Hands, boots, coat folds, scorched/frayed fabric not touched; beard clumps read as claws and need color/shape work.
- Not committed/pushed: git is not installed on PATH and `gh` is not logged in.

## QA (animations)
- Rendered idle/walk/chase/stun/attack with dark parts (qa_*.png). Horns, eyes, beard clumps follow the head with no detachment; attack lunge reads fine from the front.
- Fixed: Mantle/Mantle_Trim were weighted to head/hat, creating a tall spike behind the head in chase. Now weighted to neck/chest/clavicles only.
- Not checked: exact clipping numbers (chain/bell vs belly in deep hunch), Panda3D runtime.

## Scary pass (2026-12-20)
- Eyes: emission strength 2.5 -> 6 (glowing slit eyes read much stronger).
- Horns shrunk 20% about their root (both full and LOD1) - they were oversized.
- Blood staining painted into the outfit atlas (mantle, trim) and the head atlas (beard clumps, light scorch on horns); wet = lower roughness in ORM.
- Both GLBs re-exported: dark_santa_modular.glb (18,382 tris, default, objects suffixed _LOD1) and dark_santa_modular_full.glb (40,757 tris). All 5 clips kept.
- Previews: prev_scary_head.png, prev_scary_body.png (18k version, bind pose).
- Still NOT done: Panda3D runtime test, horn/hat clipping fully fixed, hands/boots/coat folds untouched.
## Purple pass (2026-12-20)
- Red wool (coat, hat, boots' trousers, cape) hue-shifted to deep purple. Skin, beard, fur trim, brass and leather untouched; eyes stay ember orange.
- New textures: textures/Yob_body_basecolor_purple.png, textures/Yob_head_basecolor_purple.png (hue-shifted copies of the originals; originals untouched), DS_Outfit_basecolor.png recoloured in place.
- Both GLBs re-exported (18,382 / 40,757 tris, 5 clips). Previews: prev_purple_head.png, prev_purple_body.png.
## Panda3D test (2026-12-20)
Tested with Panda3D 1.10.16 + panda3d-gltf 1.3.0 + simplepbr 0.13.1 (offscreen, Mesa D3D12 / GL 4.6).
- Both GLBs load, render with textures under simplepbr, and expose all 5 clips (idle 90f, walk 41f, chase 21f, stun 30f, attack 45f). The attack pose visibly differs from idle, so skinning plays. Model height measures 1.95 m (full) / 1.951 m (18k).
- FOUND: the Blender project has 8 leftover empty scenes, so the exporter writes empty glTF scenes and panda3d-gltf 1.3.0 crashes with KeyError 'nodes'. The original the_yob.glb has the same problem (4 empty scenes). Both dark_santa GLBs were post-processed to drop the empty scenes (only the TheYob scene remains). Re-exporting from Blender reintroduces them: delete the empty scenes first, or strip them again.
- Not tested: the real game's loader (no model-loading code exists in the repo yet), LOD swapping by distance, performance.