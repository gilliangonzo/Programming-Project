# Floor 1 Gingerbread House

[Floor 1 grid](../world/floor1_grid.json) contains the numeric placements. Run with `python main.py` using Python 3.11+, Panda3D, `panda3d-simplepbr`, and `panda3d-gltf`.

## Top-down map

North is up. Each cell is 4.0 m × 4.0 m. The southwest corner is (0, 0), +X points east, +Y points north, and +Z points up.

```text
                                          +--------------------+--------------------+
                                          | Parlor / Dead Tree : Parlor / Dead Tree |
                                          | H5 T3 / patrol v   : patrol <           |
+--------------------+--------------------+---------D----------+---------D----------+--------------------+
| Entry Hall         | Dining Room        : Dining Room        | Kitchen / Oven     | Pantry / Breaker   |
L Spawn (S)          D H1                 : H2 / patrol >      D H3 T1 / patrol ^   D H4 T2              |
+--------------------+--------------------+--------------------+--------------------+--------------------+
```

- `D` marks a centered doorway. `L` is the locked Front Exit Door. Dotted lines and `:` mark open tile seams within a room.
- `S` is the player spawn at (2.6, 2.0), facing east.
- `H1` and `H2` are the long Dining Room hiding tables. `H3`, `H4`, and `H5` are the Kitchen, Pantry, and Parlor wardrobes.
- `T1` is the oven task, `T2` is the Fuse Breaker, and `T3` is the task at the flickering Christmas tree.
- The arrows trace The Yob’s patrol from Dining through Kitchen and Parlor and back to Dining. Players can use the turns and walls between doorways to break line of sight. The Pantry branches off the Kitchen.

## Locked measurements

- 1 unit = 1 meter. Floor tiles are 4.0 m square, the floor is at Z = 0, the ceiling underside is at Z = 3.5 m, and walls are 0.3 m thick.
- Doorways have 1.4 m W × 2.4 m H clear openings centered on 4.0 m wall segments. Doorway coordinates give the opening center at Z = 1.2 m. East-west openings span X and north-south openings span Y.
- The player has a 1.65 m standing eye height, a 0.85 m crouched eye height, and a 0.35 m capsule radius. Spawn and patrol coordinates are at floor level.
- The Yob patrols and hunts noise. At 1.95 m tall with a 0.55 m radius, he clears the doorway centerline by 0.15 m per side and 0.45 m overhead. Gingerbread Henchmen are fast swarmers, each 0.90 m tall with a 0.30 m radius.
- Hiding tables require ≥ 1.0 m clear underneath. Wardrobes measure 1.2 m W × 0.9 m D × 2.2 m H. Hide coordinates mark furniture footprint centers at floor level. Task anchors mark floor-level interaction positions.

## Blender shopping list

| Module | Instances | Dimensions and placement |
| --- | ---: | --- |
| Floor tile | 7 | 4.0 m × 4.0 m. Set the walkable surface at Z = 0. |
| Solid wall | 13 | 4.0 m long × 0.3 m thick × 3.5 m tall. |
| Doorway wall | 6 | Same outer dimensions as the solid wall with a 1.4 m × 2.4 m centered clear opening from floor level. Keep trim and hardware outside the clear opening. |
| Hiding table | 2 | 2.6 m along X × 1.0 m deep × 1.13 m tall. Keep 1.05 m clear underneath, with legs outside the 2.0 m × 0.8 m hide zone and access from the north. |
| Wardrobe | 3 | 1.2 m W × 0.9 m D × 2.2 m H. Put the opening on the width face. Face it north in Kitchen and Pantry and south in Parlor. |

Export each module as `.glb` in meter scale. Use a bottom-center origin, Apply All Transforms, and textures at most 1024 × 1024. Place one wall per drawn edge, shared by both rooms where applicable. Trim joins at wall corners and T-junctions so the wall geometry meets without duplicate faces.
