import json
import logging
from collections import defaultdict

import gltf
from panda3d.core import BitMask32, NodePath

from graphics.geometry import box_mesh
from graphics.textures import graybox_surfaces
from world.collision import CollisionWorld


MODULES = {
    "floor": "gb_floor_4x4.glb",
    "wall": "gb_wall_4m.glb",
    "doorway": "gb_doorway_4m.glb",
    "table": "hiding_table.glb",
}


class Floor:
    def __init__(self, parent, blueprint_path, model_dir):
        self.spec = json.loads(blueprint_path.read_text(encoding="utf-8"))
        self.root = parent.attach_new_node("floor-1")
        self.visuals = self.root.attach_new_node("architecture")
        self.collision = CollisionWorld(self.root)
        self.surfaces = graybox_surfaces()
        self.models = {}
        for module, filename in MODULES.items():
            path = model_dir / filename
            if path.is_file():
                try:
                    model = NodePath(gltf.load_model(str(path)))
                    bounds = model.get_tight_bounds()
                    if bounds is None:
                        raise ValueError("model has no geometry")
                    self.models[module] = (model, bounds[1].z if module == "floor" else 0)
                except (OSError, ValueError, RuntimeError, KeyError, IndexError) as error:
                    logging.warning("Using graybox for %s (%s)", filename, error)
        self.floor_z = self.spec["coordinate_system"]["floor_z"]
        self.build_architecture()
        self.build_furniture()
        self.visuals.set_collide_mask(BitMask32.all_off())

    def place_model(self, module, x, y, z, heading=0):
        if module not in self.models:
            return False
        template, surface_offset = self.models[module]
        path = template.copy_to(self.visuals)
        path.set_pos(x, y, z - surface_offset)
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
        tiles = {}
        edges = defaultdict(set)
        for room in self.spec["rooms"]:
            min_x, min_y = round(room["x"] / tile), round(room["y"] / tile)
            columns, rows = round(room["width"] / tile), round(room["depth"] / tile)
            for iy in range(min_y, min_y + rows):
                for ix in range(min_x, min_x + columns):
                    if (ix, iy) in tiles:
                        raise ValueError(f"Rooms overlap at tile {(ix, iy)}")
                    tiles[ix, iy] = room["id"]
                    for edge in ((ix, iy, False), (ix, iy + 1, False),
                                 (ix, iy, True), (ix + 1, iy, True)):
                        edges[edge].add(room["id"])
        # An edge shared by two tiles of the same room remains open.
        for (ix, iy), owner in tiles.items():
            if tiles.get((ix + 1, iy)) == owner:
                del edges[ix + 1, iy, True]
            if tiles.get((ix, iy + 1)) == owner:
                del edges[ix, iy + 1, False]
            x, y = (ix + .5) * tile, (iy + .5) * tile
            imported = self.place_model("floor", x, y, z)
            self.solid("floor-tile", (x, y, z - .1), (tile, tile, .2), "floor", draw=not imported)
            self.solid("ceiling", (x, y, z + ceiling + .1), (tile, tile, .2), "ceiling")

        doors = {}
        for door in self.spec["doorways"]:
            north_south = door["orientation"] == "north-south"
            ix = door["x"] / tile - (0 if north_south else .5)
            iy = door["y"] / tile - (.5 if north_south else 0)
            key = (round(ix), round(iy), north_south)
            linked = set(door["connects"]) - {"outside"}
            if (ix, iy) != key[:2] or edges.get(key) != linked or key in doors:
                raise ValueError(f"Doorway {door['id']} must align to one shared wall segment")
            doors[key] = door
        for ix, iy, north_south in edges:
            x = (ix + (0 if north_south else .5)) * tile
            y = (iy + (.5 if north_south else 0)) * tile
            self.build_wall(x, y, north_south, doors.get((ix, iy, north_south)))

    def build_wall(self, x, y, north_south, door):
        z = self.floor_z
        tile = self.spec["tile_size"]
        ceiling = self.spec["ceiling_height"]
        thick = self.spec["wall_thickness"]
        module = "doorway" if door else "wall"
        imported = self.place_model(module, x, y, z, 90 if north_south else 0)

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
            self.exit_panel = segment("locked-front-door", 0, width, 0, height, material="wood", draw=True)
            self.exit_bounds = self.collision.bounds[-1]

    def build_furniture(self):
        dimensions = self.spec["furniture_dimensions"]
        for zone in self.spec["hide_zones"]:
            x, y, z = (zone[axis] for axis in "xyz")
            size = dimensions[zone["type"]]
            width, depth = size["width"], size["depth"]
            if zone["type"] == "hiding_table":
                imported = self.place_model("table", x, y, z)
                clearance, top = size["clear_height"], size["top_height"]
                self.solid("table-top", (x, y, z + (clearance + top) / 2),
                           (width, depth, top - clearance), "wood", draw=not imported)
                leg = .10
                for px in (-1, 1):
                    for py in (-1, 1):
                        center = (x + px * (width - leg) / 2,
                                  y + py * (depth - leg) / 2, z + clearance / 2)
                        self.solid("table-leg", center, (leg, leg, clearance), "wood", draw=not imported)
            else:
                panel, height = .06, size["height"]
                closed_side = -1 if zone["access_facing"] == "north" else 1
                for direction in (-1, 1):
                    cx = x + direction * (width - panel) / 2
                    self.solid("wardrobe-side", (cx, y, z + height / 2),
                               (panel, depth, height), "wood")
                cy = y + closed_side * (depth - panel) / 2
                self.solid("wardrobe-back", (x, cy, z + height / 2),
                           (width - 2 * panel, panel, height), "wood")
                self.solid("wardrobe-roof", (x, y, z + height - panel / 2),
                           (width - 2 * panel, depth, panel), "wood")

        for prop in self.spec["props"]:
            x, y, z = (prop[axis] for axis in "xyz")
            if prop["id"] == "oven":
                width, depth = prop["width"], prop["depth"]
                self.solid("oven", (x, y, z + .52), (width, depth, 1.04), "metal")
                box_mesh(self.visuals, "oven-embers", (x, y + depth / 2, z + .58),
                         (width * .62, .018, .31), self.surfaces["ember"])
            elif prop["id"] == "christmas_tree":
                branch_width = prop["footprint_radius"] * 1.4
                self.solid("tree-trunk", (x, y, z + .55), (.22, .22, 1.1), "wood")
                for index in range(5):
                    span = branch_width * (1 - .15 * index)
                    self.solid("dead-branches", (x, y, z + .58 + .28 * index),
                               (span, span, .27), "tree")

        breaker = next(anchor for anchor in self.spec["task_anchors"] if anchor["id"] == "T2")
        x, y, z = (breaker[axis] for axis in "xyz")
        box_mesh(self.visuals, "fuse-breaker", (x, y + .47, z + 1.25),
                 (.37, .13, .43), self.surfaces["metal"])
