# Floor 1 asset overrides

Place binary glTF files in `assets/models/` before launching. Use meters, bottom-center pivots and textures up to 1024×1024. Dimensions below are width × depth × height in game coordinates after glTF conversion. Keep the openings clear. Collision, hiding and task locations are defined separately by the floor blueprint. The game supplies switches, status lights, embers, valve, Christmas lights and first-person glove.

| Filename | Placement |
|---|---|
| gb_floor_4x4.glb | 4 × 4 tile, highest surface aligned to floor |
| gb_wall_4m.glb | 4 × 0.3 × 3.5 wall with trim |
| gb_doorway_4m.glb | Same wall with centered 1.4 × 2.4 opening |
| hiding_table.glb | 2.6 × 1 × 1.13, clear below 1.05 |
| wardrobe.glb | 1.2 × 0.9 × 2.2, open toward −Y |
| front_exit.glb | 1.4 × 0.3 × 2.4, barred face toward −Y |
| oven.glb | 0.9 × 0.8 × 1.04, front toward −Y |
| fuse_breaker.glb | 0.75 × 0.27 × 1.05, face toward −Y |
| christmas_tree.glb | 0.55 radius at base, about 2.7 tall |
| ornament.glb | 0.184 diameter, cap above |
| flashlight.glb | Handheld barrel along +Y, about 0.24 long |
| the_yob.glb | 1.95 tall, faces +Y |
| gingerbread_henchman.glb | 0.90 tall, faces +Y |

Enemy GLBs replace the procedural rigs. Custom skeletal animation playback is not configured.

For sound overrides, put a matching `.ogg` or `.wav` directly in `assets/audio/`. Names are listed in `systems/synth_audio.py`. Mono works best for positional sounds. Missing clips are synthesized in `assets/audio/_synth/`.
