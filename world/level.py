import json
import logging
from collections import defaultdict

import gltf
from panda3d.core import BitMask32, NodePath

from graphics.geometry import box_mesh
from graphics.textures import surfaces
from systems.stealth import Hiding
from world.collision import CollisionWorld
from world.dressing import Dressing
from world.estate import finish_rooms, trim
from world.model_fit import fit_module
from world.traversal import Hazards, Hinge

MODULES = {
    "floor": "gb_floor_4x4.glb",
    "wall": "gb_wall_4m.glb",
    "doorway": "gb_doorway_4m.glb",
    "table": "hiding_table.glb",
}


MODULES.update(
    {
        key: key + ".glb"
        for key in (
            "wardrobe",
            "oven",
            "christmas_tree",
            "fuse_breaker",
            "front_exit",
            "ornament",
            "flashlight",
        )
    }
)


class Floor:
    def __init__(self, parent, blueprint_path, model_dir):
        self.spec = json.loads(blueprint_path.read_text(encoding="utf-8"))
        self.root = parent.attach_new_node("floor-1")
        self.visuals = self.root.attach_new_node("architecture")
        self.collision = CollisionWorld(self.root)
        self.surfaces = surfaces()
        self.models = {}
        for module, filename in MODULES.items():
            path = model_dir / filename
            if module == "wardrobe" and (model_dir / "gift_wardrobe.glb").is_file():
                path = model_dir / "gift_wardrobe.glb"
            if path.is_file():
                try:
                    model = NodePath(gltf.load_model(str(path)))
                    if (
                        module in ("floor", "wall", "doorway", "table")
                        or path.name == "gift_wardrobe.glb"
                    ):
                        model = fit_module(model, module, self.spec)
                    elif model.get_tight_bounds() is None:
                        raise ValueError("model has no geometry")
                    self.models[module] = model
                    print(f"Loaded {path.name}", flush=True)
                except (OSError, ValueError, RuntimeError, KeyError, IndexError) as error:
                    logging.getLogger(__name__).warning(
                        "Using procedural mesh for %s (%s)", filename, error
                    )
        self.floor_z = self.spec["coordinate_system"]["floor_z"]
        self.decor = Dressing(self)
        self.hiding = Hiding(self.root)
        self.props = {p["id"]: p for p in self.spec["props"]}
        self.batches = {r["id"]: self.root.attach_new_node(r["id"]) for r in self.spec["rooms"]}
        self.build_architecture()
        self.build_furniture()
        self.decor.rooms()
        finish_rooms(self)
        self.doors = [
            Hinge(self, d) for d in self.spec["doorways"] if "outside" not in d["connects"]
        ]
        self.hazards = Hazards(self)
        self.visuals.flatten_strong()
        self.visuals.set_collide_mask(BitMask32.all_off())

        for batch in self.batches.values():
            batch.clear_model_nodes()
            batch.flatten_strong()
            batch.set_collide_mask(BitMask32.all_off())

    def mount_frame(self, frame, x, y, heading, z, depth, roll):
        """Coordinates mark a wall centerline. Seat the back against its finished face."""
        frame.set_pos_hpr(x,y,z,heading,0,roll)
        frame.set_y(frame,-(self.spec["wall_thickness"] + depth)/2)

    def room_at(self, p):
        tile = self.spec["tile_size"]
        return self.tiles.get((p[0] // tile, p[1] // tile))

    def place_model(self, module, x, y, z, heading=0, parent=None):
        if module not in self.models:
            return False
        path = self.models[module].copy_to(parent or self.visuals)
        path.set_pos(x, y, z)
        path.set_h(heading)
        return True

    def solid(self, name, center, size, material, *, draw=True):
        self.collision.add_box(center, size)
        if draw:
            return box_mesh(self.visuals, name, center, size, self.surfaces[material])
        return None

    def build_architecture(self):
        tile = self.spec["tile_size"]
        ceiling = self.spec["ceiling_height"]
        z = self.floor_z
        tiles = self.tiles = {}
        edges = defaultdict(set)
        for room in self.spec["rooms"]:
            min_x, min_y = round(room["x"] / tile), round(room["y"] / tile)
            columns, rows = round(room["width"] / tile), round(room["depth"] / tile)
            cells = [
                (ix, iy)
                for iy in range(min_y, min_y + rows)
                for ix in range(min_x, min_x + columns)
            ]
            cells.extend((round(x / tile), round(y / tile)) for x, y in room["hall_tiles"])
            for ix, iy in cells:
                if (ix, iy) in tiles:
                    raise ValueError(f"Rooms overlap at tile {(ix, iy)}")
                tiles[ix, iy] = room["id"]
                for edge in (
                    (ix, iy, False),
                    (ix, iy + 1, False),
                    (ix, iy, True),
                    (ix + 1, iy, True),
                ):
                    edges[edge].add(room["id"])
        # An edge shared by two tiles of the same room remains open.
        for (ix, iy), owner in tiles.items():
            if tiles.get((ix + 1, iy)) == owner:
                del edges[ix + 1, iy, True]
            if tiles.get((ix, iy + 1)) == owner:
                del edges[ix, iy + 1, False]
            x, y = (ix + 0.5) * tile, (iy + 0.5) * tile
            imported = self.place_model("floor", x, y, z, parent=self.batches[owner])
            self.solid("floor-tile", (x, y, z - 0.1), (tile, tile, 0.2), "floor", draw=not imported)
            self.solid("ceiling", (x, y, z + ceiling + 0.1), (tile, tile, 0.2), "ceiling")

        doors = {}
        for door in self.spec["doorways"]:
            north_south = door["orientation"] == "north-south"
            ix = door["x"] / tile - (0 if north_south else 0.5)
            iy = door["y"] / tile - (0.5 if north_south else 0)
            key = (round(ix), round(iy), north_south)
            linked = set(door["connects"]) - {"outside"}
            if (ix, iy) != key[:2] or edges.get(key) != linked or key in doors:
                raise ValueError(f"Doorway {door['id']} must align to one shared wall segment")
            doors[key] = door
        for ix, iy, north_south in edges:
            x = (ix + (0 if north_south else 0.5)) * tile
            y = (iy + (0.5 if north_south else 0)) * tile
            adjacent = (ix - 1, iy) if north_south else (ix, iy - 1)
            owner = tiles.get((ix, iy)) or tiles[adjacent]
            self.build_wall(
                x, y, north_south, doors.get((ix, iy, north_south)), self.batches[owner]
            )

    def build_wall(self, x, y, north_south, door, batch):
        z = self.floor_z
        tile = self.spec["tile_size"]
        ceiling = self.spec["ceiling_height"]
        thick = self.spec["wall_thickness"]
        module = "doorway" if door else "wall"
        imported = self.place_model(module, x, y, z, 90 if north_south else 0, parent=batch)

        if imported:
            trim(self, x, y, north_south, door)
        else:
            self.decor.trim(x, y, north_south, door)

        def segment(name, offset, width, bottom, height, *, material="wall", draw=not imported):
            if north_south:
                center, size = (x, y + offset, z + bottom + height / 2), (thick, width, height)
            else:
                center, size = (x + offset, y, z + bottom + height / 2), (width, thick, height)
            return self.solid(name, center, size, material, draw=draw)

        if door is None:
            segment("wall", 0, tile, 0, ceiling)
            return
        opening = self.spec["doorway_size"]
        width, height = opening["width"], opening["height"]
        jamb_width = (tile - width) / 2
        offset = (width + jamb_width) / 2
        segment("door-jamb", -offset, jamb_width, 0, height)
        segment("door-jamb", offset, jamb_width, 0, height)
        segment("door-header", 0, tile, height, ceiling - height)
        if door.get("starts_locked"):
            segment("locked-front-door", 0, width, 0, height, draw=False)
            self.exit_panel = self.root.attach_new_node("barred-exit")
            self.exit_panel.set_pos(x, y, z)
            self.decor.exit(self.exit_panel)
            self.exit_bounds = self.collision.bounds[-1]

    def build_furniture(self):
        dimensions = self.spec["furniture_dimensions"]
        for zone in self.spec["hide_zones"]:
            x, y, z = (zone[axis] for axis in "xyz")
            size = dimensions[zone["type"]]
            width, depth = size["width"], size["depth"]
            anchor = self.root.attach_new_node(zone["id"])
            anchor.set_pos(x, y, z)
            self.hiding.add(anchor, zone["type"], size)
            if zone["type"] == "hiding_table":
                imported = self.place_model("table", 0, 0, 0, parent=anchor)
                clearance, top = size["clear_height"], size["top_height"]
                self.solid(
                    "table-top",
                    (x, y, z + (clearance + top) / 2),
                    (width, depth, top - clearance),
                    "wood",
                    draw=not imported,
                )
                leg = 0.10
                for px in (-1, 1):
                    for py in (-1, 1):
                        center = (
                            x + px * (width - leg) / 2,
                            y + py * (depth - leg) / 2,
                            z + clearance / 2,
                        )
                        self.solid(
                            "table-leg", center, (leg, leg, clearance), "wood", draw=not imported
                        )
            else:
                imported = self.place_model(
                    "wardrobe",
                    0,
                    0,
                    0,
                    180 if zone["access_facing"] == "north" else 0,
                    parent=anchor,
                )
                panel, height = 0.06, size["height"]
                closed_side = -1 if zone["access_facing"] == "north" else 1
                for direction in (-1, 1):
                    cx = x + direction * (width - panel) / 2
                    self.solid(
                        "wardrobe-side",
                        (cx, y, z + height / 2),
                        (panel, depth, height),
                        "wood",
                        draw=not imported,
                    )
                cy = y + closed_side * (depth - panel) / 2
                self.solid(
                    "wardrobe-back",
                    (x, cy, z + height / 2),
                    (width - 2 * panel, panel, height),
                    "wood",
                    draw=not imported,
                )
                self.solid(
                    "wardrobe-roof",
                    (x, y, z + height - panel / 2),
                    (width - 2 * panel, depth, panel),
                    "wood",
                    draw=not imported,
                )

            anchor.set_collide_mask(BitMask32.all_off())

        for prop in self.spec["props"]:
            x, y, z = (prop[axis] for axis in "xyz")
            kind = prop["id"]
            height = prop["height"]
            center = (x, y, z + height / 2 + (0.825 if kind == "fuse_breaker" else 0))
            size = (prop["width"], prop["depth"], height)
            self.solid(kind, center, size, "wood", draw=kind in ("counter", "hearth"))
            if kind == "shelf":
                for level in (0.1, 0.68, 1.26, 1.87):
                    box_mesh(
                        self.visuals,
                        "shelf",
                        (x, y, level),
                        (size[0], size[1], 0.06),
                        self.surfaces["wood"],
                    )
                for side in (-1, 1):
                    box_mesh(
                        self.visuals,
                        "upright",
                        (x + side * (size[0] / 2 - 0.04), y, height / 2),
                        (0.08, size[1], height),
                        self.surfaces["wood"],
                    )
