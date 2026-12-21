import ast

"""Run python verify.py for a windowless gameplay and rendering smoke test."""

import json
import struct
import sys
import wave
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from panda3d.core import ClockObject, Fog, Point3, GeomVertexReader, Shader, load_prc_file_data

from engine.game import Game
from engine.settings import PRESETS, load
from entities.gingerbread import Gingerbread
from entities.yob import Yob
from graphics.textures import surfaces
from systems.navigation import clear_view
from systems.synth_audio import DURATIONS, RATE, library
from world.level import MODULES, Floor


def check_mount(floor, frame, width, height, depth):
    # All four corners must meet solid wall within a centimetre of the backing.
    for x in (-width/2, width/2):
        for z in (-height/2, height/2):
            front, back = (floor.root.get_relative_point(frame, Point3(x, depth/2 + offset, z))
                           for offset in (-.01, .01))
            assert not clear_view(floor.collision.bounds, front, back), (frame, front)


def check_report_and_settings():
    from engine.settings import FRAME_MODES, save
    from systems.round import Round
    from types import SimpleNamespace

    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "preferences.json"
        prefs = load(path)
        assert prefs["frame_mode"] == "UNCAPPED" and not prefs["vsync"]
        for mode in FRAME_MODES:
            for sync in (True, False):
                prefs.update(frame_mode=mode, vsync=sync)
                save(path, prefs)
                assert load(path) == prefs
        path.write_text('{"frame_mode":"V-SYNC"}')
        assert load(path)["vsync"] and load(path)["frame_mode"] == "UNCAPPED"

    r = Round.__new__(Round)
    r.game = SimpleNamespace(completed_stats={})
    r.elapsed = 89
    r.sabotage = SimpleNamespace(count=1)
    r.tasks = SimpleNamespace(done=[1,2,3], anchors=[1,2,3])
    r.gift_recovered = False
    r.stuns = r.hits = r.slams = r.thrown = 0
    for level in (1,2):
        r.game.completed_stats[level] = r.level_stats()
    assert r.run_stats()["tasks"] == 9 and r.run_stats()["elapsed"] == 267
    for r.hits, grade in ((0,"S"),(1,"A"),(2,"B"),(4,"C"),(5,"D")):
        assert r.grade() == grade
    r.gift_recovered = True
    assert r.grade() == "S+"
    print("PASS: campaign report, grade thresholds and frame settings")


def check_vectors():
    """Flag right-hand Panda vectors, including the original dt * (spring + damping)."""
    root = Path(__file__).parent
    files = [*root.glob("*.py")]
    for directory in ("engine", "graphics", "entities", "systems", "ui", "world"):
        files.extend((root / directory).glob("*.py"))
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        for fn in (node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)):
            names = {"self.velocity", "self.offset", "self.color"}
            if path.stem in ("sabotage", "ornaments") and fn.name == "update":
                names.add("v")

            def vector(expr, names=names):
                if isinstance(expr, ast.Call):
                    return ast.unparse(expr.func).split(".")[-1] in {
                        "Vec2",
                        "Vec3",
                        "Vec4",
                        "Point3",
                        "get_pos",
                        "get_forward",
                        "normalized",
                        "xform",
                    }
                if isinstance(expr, ast.BinOp):
                    return vector(expr.left) or vector(expr.right)
                if isinstance(expr, ast.UnaryOp):
                    return vector(expr.operand)
                return isinstance(expr, (ast.Name, ast.Attribute)) and ast.unparse(expr) in names

            for node in ast.walk(fn):
                if isinstance(node, ast.Assign) and vector(node.value):
                    names.update(
                        ast.unparse(n)
                        for n in node.targets
                        if isinstance(n, (ast.Name, ast.Attribute))
                    )
            for node in ast.walk(fn):
                if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
                    assert not vector(node.right), (path, node.lineno, ast.unparse(node))
    print("PASS: scalar-left vector audit across", len(files), "Python files")


def check_wiring_shortcuts():
    from unittest.mock import patch
    from systems.circuit import Circuit, HOUSE, YARD

    # One legal route with spare contacts for every socket layout.
    shortcuts = (
        ("65AF", "KLGHID89", "4327C"),
        ("CBGF", "A50123", "498DI"),
        ("CDE", "IHGL", "KFA5012349"),
        ("87CH", "GLMNO", "JE943210"),
        ("106CIOUVWXY", "GHNT", "MSRQPJD7"),
        ("98EK", "7DCIOPVW", "601234A"),
        ("EFGM", "WVUOIC601234A", "PJKLRXYZTN"),
        ("DC6012345BHNTSY", "QKE8", "MLRXWVPO"),
    )
    for layout, routes in zip(HOUSE + YARD, shortcuts, strict=True):
        with patch("systems.circuit.choice", return_value=layout), patch("systems.circuit.randrange", return_value=0):
            board = Circuit(layout in YARD)
        for route in routes:
            assert not board.solved
            for step, char in enumerate(route):
                y, x = divmod(int(char, 36), board.size)
                board.input(("draw" if step else "start", (x, y)))
                assert not board.fault
        assert board.solved and board.used < len(board.cells)
    print("PASS: all eight wiring layouts allow unused tiles")


def check_assets():
    with TemporaryDirectory() as tmp:
        paths = dict(library(Path(tmp)))
        assert paths.keys() == DURATIONS.keys()
        for name, path in paths.items():
            with wave.open(str(path), "rb") as wav:
                assert wav.getframerate() == RATE and wav.getnframes() == round(
                    RATE * DURATIONS[name]
                )
                assert any(wav.readframes(wav.getnframes()))
        custom = Path(tmp) / "heartbeat.wav"
        custom.touch()
        assert dict(library(Path(tmp)))["heartbeat"] == custom
    for name in ("wall", "floor", "wood"):
        textures = surfaces()[name][1]
        assert len(textures) == 3
        assert all(
            tex.get_x_size() == tex.get_y_size() == 512 and tex.has_ram_image() for tex in textures
        )
    print(f"PASS: 9 PBR maps, {len(DURATIONS)} WAVs and custom audio override")


def check_models(g):
    # Check the real module fits. The triangle below is only a prop fixture.
    spec = g.floor.spec
    table = spec["furniture_dimensions"]["hiding_table"]
    half_tile = spec["tile_size"] / 2
    half_wall = spec["wall_thickness"] / 2
    ceiling = spec["ceiling_height"]
    expected = {
        "floor": ((-half_tile, -half_tile, -0.2), (half_tile, half_tile, 0)),
        "wall": ((-half_tile, -half_wall, 0), (half_tile, half_wall, ceiling)),
        "doorway": ((-half_tile, -half_wall, 0), (half_tile, half_wall, ceiling)),
        "table": (
            (-table["width"] / 2, -table["depth"] / 2, 0),
            (table["width"] / 2, table["depth"] / 2, table["top_height"]),
        ),
    }
    model_dir = Path(__file__).parent / "assets/models"
    for module, (low, high) in expected.items():
        if not (model_dir / MODULES[module]).is_file():
            continue
        model = g.floor.models[module]
        actual_low, actual_high = model.get_tight_bounds()
        assert dist(actual_low, low) < 1e-5 and dist(actual_high, high) < 1e-5
        if module == "table":
            clear = float("inf")
            for part in model.find_all_matches("**/+GeomNode"):
                matrix = part.get_mat(model)
                for geom in part.node().get_geoms():
                    vertices = GeomVertexReader(geom.get_vertex_data(), "vertex")
                    while not vertices.is_at_end():
                        p = matrix.xform_point(vertices.get_data3f())
                        if abs(p.x) < table["width"] / 4:
                            clear = min(clear, p.z)
            assert abs(clear - table["clear_height"]) < 1e-5

    # A tiny valid binary glTF with a single meter-wide triangle.
    binary = struct.pack("<9f", -0.5, 0, 0, 0.5, 0, 0, 0, 1, 0)
    data = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "materials": [{}],
        "meshes": [{"primitives": [{"material": 0, "attributes": {"POSITION": 0}}]}],
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": [{"buffer": 0, "byteLength": len(binary)}],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": 3,
                "type": "VEC3",
                "min": [-0.5, 0, 0],
                "max": [0.5, 1, 0],
            }
        ],
    }
    raw = json.dumps(data).encode()
    raw += b" " * (-len(raw) % 4)
    glb = (
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(raw) + len(binary), len(raw), b"JSON")
        + raw
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        props = MODULES.keys() - expected.keys()
        for name in (*(MODULES[prop] for prop in props), "the_yob.glb", "gingerbread_henchman.glb"):
            (directory / name).write_bytes(glb)
        from world.winter import Yard

        overrides = {"snowy_pine", "porch_lantern", "iron_gate", "crashed_sleigh"}
        for name in overrides:
            (directory / (name + ".glb")).write_bytes(glb)
        yard = Yard(g, directory)
        assert yard.models.keys() == overrides
        yard.root.remove_node()
        floor = Floor(g.render, Path(__file__).parent / "world/floor1_grid.json", directory)
        try:
            assert floor.models.keys() == props, floor.models.keys()
            for cls in (Gingerbread, Yob):
                enemy = cls(floor, directory, g.round.points)
                assert not hasattr(enemy, "rig") and enemy.node.get_tight_bounds()
        finally:
            floor.root.remove_node()
    print("PASS: installed module sizing, table clearance, prop and enemy GLB overrides")


def check_sabotage(g, counts):
    p, r = g.player, g.round
    wire = r.sabotage
    before = counts()
    for pos in [kit.get_pos().xy for kit in wire.kits]:
        p.body.set_pos(*pos, 0)
        r.update(0.01, False)
        r.update(0.01, True)
    assert wire.held == 2 and not wire.kits[2].is_hidden()

    def rig():
        p.body.set_pos(15.2, 6, 0)
        wire.interact(p, 0, False, False)
        for _ in range(23):
            wire.interact(p, 0.05, True, False)
        assert not wire.armed
        wire.interact(p, 0.05, True, False)
        assert len(wire.armed) == 1 and r.noise.events[-1][1] == 4

    rig()
    p.body.set_pos(16, 6, 0)
    p.eye = p.crouched_eye
    wire.update(0.01, p, 0)
    assert wire.armed
    p.eye = p.standing_eye
    wire.update(0.01, p, 0)
    assert not wire.armed and r.noise.events[-1][1] == 10
    for enemy, duration in ((r.yob, 4.5), (r.active[0], 9)):
        if not wire.held:
            p.body.set_pos(*wire.kits[2].get_pos().xy, 0)
            wire.interact(p, 0.01, True, True)
        rig()
        enemy.node.set_pos(16, 6, 0)
        assert wire.trigger(enemy) and enemy.stun == duration and not wire.armed
        for i in range(int(duration * 20)):
            assert not enemy.update(0.05, p, None, [], r.audio)
            wire.update(0.05, p, i * 0.05)
            assert enemy.node.get_x() == 16
        assert enemy.stun == 0 and enemy.rage == (6 if enemy is r.yob else 0)
    assert wire.count == 2
    g.floor.doors[0].reset()
    # Bait a moving boss through the door with an actual ornament impact.
    wire.held = 1
    rig()
    boss = r.yob
    boss.reset()
    boss.node.set_pos(16.75, 6, 0)
    p.body.set_pos(15, 6, 0)
    p.body.set_h(90)
    r.ornaments.held = 1
    g.toss()
    r.noise.events.clear()
    for _ in range(60):
        r.ornaments.update(0.02)
        if r.noise.events:
            break
    assert r.noise.events[-1][1] == 14
    for _ in range(100):
        boss.update(0.02, p, None, r.noise.events, r.audio)
        r.noise.events.clear()
        if wire.trigger(boss):
            break
    assert boss.stun == 4.5 and wire.count == 3
    assert r.thrown == 1
    g.toggle_pause()
    g.taskMgr.step()
    assert boss.stun == 4.5
    g.resume()
    wire.held = 1
    rig()
    g.main_menu()
    assert not wire.armed and wire.count == wire.held == 0
    assert g.floor.root.is_hidden()
    g.play()
    assert counts() == before
    assert all(not k.is_hidden() for k in wire.kits)
    print("PASS: 3 kits, carry cap, setup, crouch, snap, both stun durations, rage, pool reset")


def lure_guard(g):
    r, p = g.round, g.player
    p.body.set_pos_hpr(14, 5, 0, 0, 0, 0)
    r.ornaments.held = 0
    r.ornaments.items[0].hide()
    r.update(.01, False)
    assert r.yob.guard and not r.yob.door_clear and r.ornaments.nearby(p)
    # Even a stunned guard cannot be bypassed without breaking an ornament.
    p.body.set_pos(8.54, 2, 0)
    r.yob.stun = .01
    r.update(.01, False)
    assert not r.finished
    p.body.set_pos(14, 5, 0)
    r.noise.emit_noise((14, 5), 14, kind="task")
    r.noise.emit_noise((9, 2), 14, kind="task")
    r.update(.01, True)
    assert r.yob.state == "GUARD" and not r.yob.lure and r.ornaments.held
    g.toss()
    for _ in range(100):
        r.update(.05, False)
        if r.yob.door_clear:
            break
    assert r.yob.door_clear and not r.finished
    p.body.set_pos_hpr(10.5, 2, 0, 90, 0, 0)
    for _ in range(11):
        p.move(.05, 0, 1, sprint=True, crouch=False)
    assert dist(p.body.get_pos().xy, r.tasks.exit) < .65
    assert not g.floor.collision.blocked(*p.body.get_pos(), p.eye, p.radius)


def check_traversal(g, counts):
    f, p, r = g.floor, g.player, g.round
    g.play()
    g.advance_intro(3)
    base = counts()
    wire = r.sabotage
    door = f.doors[0]
    assert len(f.doors) == 18
    assert all(pt in r.yob.routes.links for pt in (d.center for d in f.doors))

    def move(sprint=False, low=False, forward=1, **keys):
        p.move(0.01, 0, forward, sprint=sprint, crouch=low, **keys)
        p.hand.update(0.01, p, 0, p.sprinting, g.camLens)

    assert all(d.closed and d.node.get_h() == d.base for d in f.doors)
    for d in f.doors:
        lo,hi = d.node.get_tight_bounds(f.root)
        assert dist(((lo.x+hi.x)/2,(lo.y+hi.y)/2), d.center) < .01
    # The closer holds for bodies on either approach, then seats the latch.
    for d in f.doors:
        for side in (-1, 1):
            q = list(d.center)
            q[d.axis] += side*(p.radius+.08)
            p.body.set_pos(*q,0)
            d.push(p.body.get_pos(),r.audio,running=side>0)
            for _ in range(45):
                d.update(.05,p,[])
            assert not d.closed and d in f.collision.leaves
            q[d.axis] -= side*3
            p.body.set_pos(*q,0)
            for _ in range(48):
                d.update(.05,p,[])
            assert d.closed and d not in f.collision.leaves
    r.reset()
    # His first patrol reaches the foyer without a task, noise or henchman alarm.
    for _ in range(225):
        r.update(.05, False)
        if r.yob.state == "CHASE":
            break
    assert not f.doors[1].closed and r.yob.state == "CHASE" and p.stomp
    assert not r.finished and not r.stage
    for side in (-1, 1):
        r.reset()
        p.body.set_pos_hpr(14, 8 + side*(p.radius+.08), 0, 180 if side > 0 else 0, 0, 0)
        r.update(.01, True)
        leaf = f.doors[1]
        assert leaf.closed and not leaf.duration
        move()
        r.update(.01, False)
        assert leaf.duration and leaf.swing * side < 0
        leaf.update(.35, p, [])
        assert not leaf.closed
        r.yob.node.set_pos(14, 8-side*.53, 0)
        r.update(.01, True)
        leaf.update(.18, p, r.active)
        assert leaf.closed and leaf.latched and r.yob.stun and p.shake
        assert abs(r.yob.node.get_y()-8) > .9
    r.reset()
    door.reset()
    wire.held = 1
    p.body.set_pos_hpr(14.9, 6, 0, -90, 0, 0)
    for _ in range(24):
        r.update(0.05, True)
    assert wire.armed and not door.closed and not door.duration and not r.ornaments.held
    move(True)
    stamina = p.stamina
    for i in range(62):
        move(True, i == 0)
        if not i:
            assert p.scrape and p.slide and abs(stamina - p.stamina - 0.22) < 1e-6
            r.noise.traversal(0.01, p, f.hazards, r.audio)
            assert r.noise.events[-1][1] == 9
            r.noise.events.clear()
        if i == 25:
            assert p.eye == 0.68 and abs(p.view.get_r()) > 4 and g.camLens.get_hfov() > p.fov + 10
        r.update(0.01, False)
    assert p.body.get_x() > 16.3 and wire.armed and p.recovery and not p.slide, (
        p.body.get_pos(),
        wire.armed,
        p.recovery,
        p.slide,
        wire.count,
    )
    p.reset()
    p.body.set_pos_hpr(4, 16.33, 0, 180, 0, 0)
    move(True)
    for i in range(63):
        move(True, i == 0, forward=0)
    assert p.crouched and not p.recovery and f.collision.blocked(*p.body.get_pos(), 1.75, p.radius)
    assert not f.collision.blocked(*p.body.get_pos(), p.eye + 0.10, p.radius)
    p.reset()
    for _ in range(14):
        move(True, glance=True)
    assert abs(p.view.get_h() - 155) < 0.01 and p.body.get_y() > 5.6
    for _ in range(16):
        move(turn=True, forward=0)
    assert abs(abs(p.body.get_h()) - 180) < 0.01 and abs(p.view.get_h()) < 0.01 and p.turn_cd > 0
    print("PASS: sprint slide, wire clearance, headroom, recovery, look-back and quick-turn")

    for table in p.tables:
        for side in (-1, 1):
            p.reset()
            p.body.set_pos_hpr(
                table["x"], table["y"] + side * 1.12, 0, 180 if side > 0 else 0, 0, 0
            )
            for i in range(42):
                move(vault=i == 0)
                assert not f.collision.blocked(*p.body.get_pos(), 1.75, p.radius)
                if i == 20:
                    assert p.body.get_z() > 1.15
            assert (
                p.landed
                and abs(p.stamina - 0.82) < 1e-6
                and f.room_at(p.body.get_pos()) == table["room"]
            )
            assert (p.body.get_y() - table["y"]) * side < -0.85
    r.noise.traversal(0.01, p, f.hazards, r.audio)
    assert r.noise.events[-1][1] == 8
    p.reset()
    p.body.set_pos_hpr(4, 15.85, 0, 180, 0, 0)
    f.collision.add_box((4, 13.77, 1), (0.4, 0.4, 2))
    move(vault=True)
    assert not p.vault and p.stamina == 1
    f.collision.remove_box(f.collision.bounds[-1])
    print("PASS: both table arcs in both directions and blocked landing rejection")

    for center in f.hazards.patches:
        for sprint, low, slide in (
            (False, False, False),
            (True, False, False),
            (False, True, False),
            (True, True, True),
        ):
            p.reset()
            p.body.set_pos(*center, 0)
            if slide:
                move(True)
            move(sprint, low)
            f.hazards.reset()
            r.noise.events.clear()
            for _ in range(2):
                f.hazards.update(0.01, p, r.noise, r.audio)
            assert [radius for _, radius in r.noise.events] == ([] if low and not slide else [11])
    print("PASS: four hazards, walk/sprint/slide, silent crouch and retrigger suppression")

    for menu in (False, True):
        r.reset()
        door.reset()
        p.body.set_pos(16.48, 6, 0)
        move(True)
        r.update(0.01, True)
        assert door.duration == 0.18
        door.update(0.16, p, [])
        assert not door.closed
        door.update(0.01, p, [])
        assert door.closed and f.collision.blocked(16, 6, 0, 1.75, p.radius)
        assert not clear_view(f.collision.bounds, (15, 6, 1), (17, 6, 1))
        p.body.set_pos(14.6, 6, 0)
        for enemy, frames, x in ((r.active[0], 80, 16.5), (r.yob, 44, 16.75)):
            enemy.reset()
            enemy.node.set_pos(x, 6, 0)
            enemy.node.look_at(15, 6, 0)
            assert not enemy.sees((14.6, 6), 1.65)
            enemy.state, enemy.target = "INVESTIGATE", (14.6, 6)
            for _ in range(frames - 1):
                enemy.update(0.05, p, None, [], r.audio)
                assert door.closed and enemy.node.get_x() == x
            enemy.update(0.05, p, None, [], r.audio)
            assert not door.closed
            if enemy is not r.yob:
                assert door.broken
                door.reset()
                door.start("SLAM")
                door.update(0.48, p, [])
        assert door.broken and door.node.is_hidden() and wire.wooden
        wire.update(0.02, p, 0)
        assert not wire.sparks[0][0].is_hidden()
        assert clear_view(f.collision.bounds, (15, 6, 1), (17, 6, 1))
        f.doors[1].reset()
        f.doors[1].start("CLOSE")
        f.doors[1].update(0.48, p, [])
        assert f.doors[1].closed
        if menu:
            g.main_menu()
            assert f.root.is_hidden()
            g.play()
        else:
            r.finish(r.yob)
            g.messenger.send("r")
            assert g.state=="JUMPSCARE"
            r.scare.update(r.scare.DURATION)
            g.messenger.send("r")
            g.advance_intro(3)
        assert counts() == base and all(
            d.closed and not d.broken and not d.node.is_hidden() for d in f.doors
        )
        assert all(s.is_hidden() for s, _ in wire.sparks)
    print("PASS: slam, LOS, 4s henchman breach, 2.18s breach, pooled splinters, R and menu resets")


def check_mansion(g):
    from systems.navigation import Routes

    f, p, r = g.floor, g.player, g.round
    spec = f.spec
    spawn = spec["player_spawn"]
    start = (spawn["x"], spawn["y"])
    for leaf in f.doors:
        leaf.reset()
    grid = Routes(f.collision, start, 0.95, p.radius)
    assert "wardrobe" in f.models and "table" in f.models
    assert len(f.tiles) == 72
    assert len(f.collision.bounds) == len(set(f.collision.bounds))
    assert len(f.doors) - len(f.batches) + 1 >= 2
    assert len(f.batches) == 9
    assert len({d.center for d in f.doors}) == len(f.doors)
    for room, batch in f.batches.items():
        assert (
            sum(room in d["connects"] for d in spec["doorways"] if "outside" not in d["connects"])
            >= 2
        )
        if "floor" in f.models:
            assert batch.find_all_matches("**/+GeomNode").get_num_paths() <= 4
    for ix, iy in f.tiles:
        assert any((ix * 4 + i, iy * 4 + j) in grid.links for i in (1, 2, 3) for j in (1, 2, 3))
    for entry in [
        spawn,
        spec["yob_spawn"],
        *spec["gingerbread_spawns"],
        *spec["patrol_waypoints"],
        *spec["task_anchors"],
    ]:
        point = entry["x"], entry["y"]
        assert f.room_at(point) and point in grid.links, entry
        assert not f.collision.blocked(*point, 0, 1.95, 0.55), entry
    for door in f.doors:
        assert door.center in grid.links and door.center in r.yob.routes.links
    assert (r.tasks.exit[0] + 0.5, r.tasks.exit[1]) in grid.links
    for x, y, *_ in [*spec["wire_kits"], *spec["ornaments"], *spec["hazards"]]:
        assert f.room_at((x, y)) and dist(grid.nearest((x, y)), (x, y)) < 0.2
        assert not f.collision.blocked(x, y, 0, 1.75, p.radius)
    print("PASS: flood fill", len(f.tiles), "tiles, all doors, tasks, spawns, pickups and patrols")
    for i, zone in enumerate(spec["hide_zones"]):
        x, y = zone["x"], zone["y"]
        assert (x, y) in grid.links
        table = zone["type"] == "hiding_table"
        if table:
            assert not clear_view(f.collision.bounds, (x, y, 0.85), (x, y, 1.6))
        else:
            assert not clear_view(f.collision.bounds, (x, y, 0.85), (x, y + 0.6, 0.85))
        for side in (1, -1) if table else (-1,):
            for slide in (False, True):
                p.reset()
                p.body.set_pos_hpr(x, y + side * 2, 0, 180 if side > 0 else 0, 0, 0)
                if slide:
                    p.move(0.01, 0, 1, sprint=True, crouch=False)
                for _ in range(62 if slide else 129):
                    p.move(0.01, 0, 1, sprint=slide, crouch=True)
                pos = p.body.get_pos()
                assert g.hiding.zone_at(pos) == i, (zone, pos)
                assert g.hiding.is_hidden(pos, crouched=p.crouched, flashlight_on=False)
                assert not g.hiding.is_hidden(pos, crouched=True, flashlight_on=True)
                assert not g.hiding.is_hidden(pos, crouched=False, flashlight_on=False)
                for enemy in r.enemies:
                    enemy.node.set_pos(x, y + side * 3, 0)
                    enemy.node.look_at(x, y, 0)
                    assert not enemy.sees(pos.xy, p.eye, False, True)
    # Watch the last visible frame before the player crosses the cover boundary.
    table = p.tables[-1]
    x, y = table["x"], table["y"]
    p.eye = p.crouched_eye
    p.flashlight_on = False
    for enemy in r.enemies:
        for distance in (2.2, 3.1):
            enemy.reset()
            enemy.node.set_pos(x, y - distance, 0)
            enemy.node.look_at(x, y, 0)
            p.body.set_pos(x, y - 0.65, 0)
            p.is_hidden = False
            enemy.update(0.01, p, None, [], r.audio)
            assert enemy.visible
            enemy.state = "CHASE"
            p.body.set_pos(x, y - 0.45, 0)
            p.is_hidden = True
            enemy.update(0.01, p, 0, [], r.audio)
            assert enemy.witnessed == (distance < 2.5)
            if distance > 2.5:
                assert enemy.state == "SEARCH"
                for _ in range(72):
                    assert not enemy.update(0.05, p, 0, [], r.audio)
                assert enemy.state == "PATROL"
    p.flashlight_on = True
    p.reset()
    for enemy in r.enemies:
        enemy.reset()
    print("PASS: all table approaches, wardrobe, slide and crouch, flashlight and enemy visibility")


def solve_station(tasks, player, task):
    tasks.update(.01, player, False)
    tasks.update(.01, player, True)
    assert tasks.active == task
    if task == "T2":
        tasks.update(.01, player, False, keys=(1,2,3))
        assert not tasks.steps("T2")
        for path in tasks.circuit.solution:
            stroke = [("start", path[0])] + [("draw", cell) for cell in path[1:]]
            tasks.update(.01, player, False, keys=stroke)
    elif task == "T1" and tasks.outdoors:
        for i in range(3):
            for _ in range((-tasks.pins[i]) % 4):
                tasks.update(.02,player,False,keys=(i+1,))
    elif task == "T3" and not tasks.outdoors:
        for _ in range(3):
            while tasks.playback:
                tasks.update(.05,player,False)
            tasks.update(.01,player,False,keys=tasks.sequence)
    else:
        for _ in range(3):
            tasks.update(.01,player,True)
            for _ in range(150):
                if tasks.target[0] <= tasks.needle <= tasks.target[1]:
                    break
                tasks.update(.01,player,True)
            tasks.update(0,player,task=="T3",keys=("space",))
    assert task in tasks.done


def finish_yard(g):
    assert g.state == "PLAYING" and g.level == 2 and not g.house.root.get_parent()
    p, r = g.player, g.round
    assert p.collision is g.yard.collision
    g.messenger.send("escape")
    assert g.state == "PAUSED"
    g.messenger.send("escape")
    assert g.state == "PLAYING"
    p.body.set_pos(-32,6,0)
    r.tasks.update(.05,p,True)
    assert not r.tasks.active
    for index, (task, x, y) in enumerate(
        [(a["id"], a["x"], a["y"]) for a in r.tasks.anchors], 1
    ):
        p.body.set_pos(x, y, 0)
        solve_station(r.tasks, p, task)
        r.update(0.05, False)
        assert r.stage == index
    assert r.tasks.unlocked
    p.body.set_pos(-35.4,2,0)
    r.update(.01,False)
    assert g.state == "ENDING"
    e = g.ending
    assert len(set((*e.friends,e.hero))) == 5 and e.hero == p.character.name
    for key in ("space","escape","r","e"):
        g.messenger.send(key)
        assert g.state=="ENDING" and e.phase=="capture"
    e.update(3)
    assert g.yard.exit_panel.get_y()==0
    e.update(5)
    assert e.cellar.get_parent()==g.render and e.boss.get_parent()==e.cellar
    g.graphicsEngine.render_frame()
    e.update(5.1)
    assert e.santa.visual.darkness == 0
    first = g.menus.objective.node().get_text()
    for _ in range(6):
        e.update(1/60)
    assert len(g.menus.objective.node().get_text()) > len(first)
    e.update(4.4)
    assert 0 < e.santa.visual.darkness < 1
    assert e.performance and not e.furnace.root.is_hidden()
    visual = e.santa.visual
    e.update(13+15.5-e.elapsed)
    assert e.boss.get_z() > .4 and not visual.parts["Horn_L"].is_hidden()
    half = visual.parts["Horn_L"].get_transform()
    e.update(13+20.04-e.elapsed)
    assert half != visual.parts["Horn_L"].get_transform()
    g.graphicsEngine.render_frame()
    e.update(13+27.5-e.elapsed)
    assert e.ink.quad is None and abs(e.boss.get_z()) < .01
    e.update(13+e.REVEAL+.01-e.elapsed)
    assert e.performance is None and e.furnace.root.is_hidden()
    e.update(e.CAPTURE-e.elapsed+.001)
    assert g.level==3 and g.state=="PLAYING" and g.floor is g.cellar
    assert not e.cellar.get_parent() and not g.yard.root.get_parent()
    r = g.round
    assert r.active==[r.yob] and r.yob.node.get_parent()==g.cellar.root
    visual = r.yob.visual
    assert visual.path.name == "dark_santa_modular_full.glb"
    assert all(visual.clips.values())
    assert visual.parts["Yob_Eyes"].is_hidden() and visual.parts["Yob_Lenses"].is_hidden()
    assert all(not visual.parts[name].is_hidden() for name in
               ("Horn_L", "Horn_R", "Eyes", "Chain", "Bell", "Mantle", "Beard_Clumps"))
    p.body.set_pos(0,24,0)
    r.tasks.update(.01,p,True)
    assert not r.tasks.active
    start = (0,5)
    for i,a in enumerate(r.tasks.anchors):
        point = (a["x"],a["y"]-.6)
        path = r.yob.routes.path(start,point)
        assert path and dist(path[-1],point)<.7
        p.body.set_pos(*point,0)
        solve_station(r.tasks,p,a["id"])
        r.update(.01,False)
        assert r.stage == i+1
        start = point
    assert r.tasks.unlocked and r.yob.walk > type(r.yob).walk
    assert r.yob.routes.path(start,(0,4))
    p.body.set_pos(0,4,0)
    r.update(.01,False)
    assert g.state=="ENDING" and e.phase=="escape"
    for key in ("space","escape","r"):
        g.messenger.send(key)
        assert g.state=="ENDING"
    e.update(5)
    assert e.deck.get_z()>1
    e.update(6)
    assert g.cellar.root.is_hidden() and e.road.root.get_parent()==g.render
    g.graphicsEngine.render_frame()
    e.update(7)
    assert g.state=="ENDING" and g.menus.file.seal.is_hidden()
    e.update(4)
    assert not g.menus.file.seal.is_hidden()
    e.update(2)
    assert not e.cellar.get_parent() and not g.cellar.root.is_hidden()
    assert g.state == "VICTORY"
    assert not g.ending.road.root.get_parent() and not g.yard.root.is_hidden()
    assert g.menus.title.node().get_text() == "Christmas Morning"


def check_horror(g):
    f, p, r = g.floor, g.player, g.round
    tasks, gift, boss = r.tasks, r.gift, r.yob
    g.play()
    g.advance_intro(3)
    anchors = {a["id"]: (a["x"], a["y"], a["z"]) for a in tasks.anchors}

    def update(held, dt=0.01):
        r.update(dt, held, g.task_keys)
        g.task_keys.clear()

    p.body.set_pos(*anchors["T2"])
    checklist = g.hud.objectives
    assert checklist.expanded and "0/3" in checklist.title.node().get_text()
    g.messenger.send("tab")
    assert checklist.list.is_hidden() and not checklist.title.is_hidden()
    g.messenger.send("tab")
    assert not checklist.list.is_hidden()
    update(True)
    assert tasks.active == "T2" and not r.ui.board.root.is_hidden()
    from systems.circuit import ARROWS
    for i, route in enumerate(tasks.circuit.solution):
        g.messenger.send(str(i+1))
        for start, end in zip(route, route[1:]):
            delta = (end[0]-start[0], end[1]-start[1])
            g.messenger.send(next(k for k,v in ARROWS.items() if v==delta))
        update(False)
        if i == 0:
            assert tasks.switches[0] and "(1/3)" in checklist.rows["T2"][1].node().get_text()
            g.messenger.send("escape")
            assert tasks.active is None and g.state == "PLAYING"
            update(True)
            assert tasks.switches[0]
    assert "T2" in tasks.done and r.stage == 1
    assert "1/3" in checklist.title.node().get_text() and not checklist.rows["T2"][2].is_hidden()

    p.body.set_pos(*anchors["T1"])
    tasks.update(0.03, p, True)
    tasks.update(0, p, False)
    assert r.noise.events[-1][1] == 14 and r.noise.events[-1].kind == "task"
    assert not tasks.saved.get("T1")
    for segment in range(1, 4):
        tasks.update(.01, p, True)
        for _ in range(130):
            if tasks.target[0] <= tasks.needle <= tasks.target[1]:
                break
            tasks.update(.01, p, True)
        tasks.update(0, p, False)
        assert tasks.saved["T1"] == segment
        if segment == 1:
            tasks.update(0.05, p, True)
            tasks.update(0, p, False)
            assert r.noise.events[-1][1] == 14 and tasks.saved["T1"] == 1

    p.body.set_pos(*anchors["T3"])
    tasks.update(0.05, p, True, keys=("space",))
    assert tasks.playback
    tasks.update(tasks.playback, p, False)
    tasks.update(.01,p,False,keys=(tasks.sequence[0]%3+1,))
    assert tasks.spark and r.noise.events[-1][1] == 12 and not tasks.saved.get("T3")
    p.body.set_pos(26, 7, 0)
    tasks.update(0.05, p, True)
    assert tasks.active is None
    p.body.set_pos(*anchors["T3"])
    tasks.update(0, p, False)
    solve_station(tasks,p,"T3")
    assert tasks.unlocked and not f.exit_panel.is_hidden() and len(tasks.done) == 3
    print("PASS: wiring, cancel, pressure and tree sequence, 14m/12m failures, exit at 3/3")

    assert f.room_at(gift.home[:2]) == "pantry"
    assert not f.collision.blocked(*gift.home, p.standing_eye, p.radius)
    p.body.set_pos(*gift.home)
    update(False)
    update(True)
    assert gift.carried and p.carrying_gift and not r.ui.gift.is_hidden()
    assert "carried" in checklist.rows["gift"][1].node().get_text()
    assert "3/3" in checklist.title.node().get_text() and not checklist.rows["exit"][0].is_hidden()
    for carried in (True, False):
        p.body.set_pos_hpr(12, 4, 0, 0, 0, 0)
        p.move(0.05, 0, 1, sprint=True, crouch=False)
        assert abs(p.speed - p.SPRINT_SPEED * (0.88 if carried else 1)) < 1e-4
        if carried:
            g.messenger.send("shift-g")
            assert not gift.carried and not p.carrying_gift and not gift.root.is_hidden()
    assert gift.recovered(p)
    update(False)
    assert not checklist.rows["gift"][2].is_hidden()
    assert "Recovered" in checklist.rows["gift"][1].node().get_text()
    g.messenger.send("tab")
    lure_guard(g)
    update(False)
    assert g.state == "ESCAPING"
    r.escape.update(r.escape.DURATION)
    finish_yard(g)
    assert g.state == "VICTORY" and r.gift_recovered and r.grade() == "S+"
    assert g.menus.gift_bonus.node().get_text() == "CURSED GIFT RECOVERED"
    g.messenger.send("r")
    assert g.level == 3
    g.play()
    assert checklist.expanded and "0/3" in checklist.title.node().get_text()
    assert checklist.rows["exit"][0].is_hidden() and checklist.rows["gift"][2].is_hidden()
    print("PASS: Tab checklist, switch count, escape, gift carriage, delivery and retry")

    # A floor pulse pulls the boss from just inside the advertised radius.
    gift.update(4.49, p)
    assert not r.noise.events
    gift.update(0.01, p)
    point, radius = r.noise.events[-1]
    assert radius == 16 and dist(point, gift.home[:2]) < 1e-5
    boss.node.set_pos(point[0], point[1] - 16.25, 0)
    boss.update(0, p, None, r.noise.events, r.audio)
    assert boss.state == "PATROL"
    boss.node.set_pos(24, 23, 0)
    assert dist(point, boss.node.get_pos().xy) < radius
    boss.update(0.01, p, None, r.noise.events, r.audio)
    assert boss.state == "INVESTIGATE" and boss.target == point
    r.noise.events.clear()
    boss.reset()
    boss.node.set_pos(24, 23, 0)
    p.body.set_pos(*gift.home)
    p.is_hidden = True
    gift.take(p)
    gift.update(gift.INTERVAL, p)
    boss.update(0.01, p, None, r.noise.events, r.audio)
    assert boss.state == "INVESTIGATE" and boss.target == point
    gift.drop(p)
    p.is_hidden = False
    r.noise.events.clear()
    boss.reset()

    for portrait, _ in f.decor.portraits:
        check_mount(f, portrait, .93, 1.34, .084)
    frame, eyes = f.decor.portraits[0]
    light = g.lighting.flashlight
    target = frame.get_pos(f.root)
    p.body.set_pos(target.x + 0.75, target.y - 2, 0)
    light.look_at(f.root, target)
    f.decor.track_portraits(light, False, 0.2)
    assert all(pupil.get_pos() != center for pupil, center in eyes)
    assert clear_view(f.collision.bounds, light.get_pos(f.root), target)
    f.decor.track_portraits(light, True, 0.01)
    assert all(pupil.get_pos() == center for pupil, center in eyes)
    light.set_h(light.get_h() + 180)
    f.decor.track_portraits(light, True, 0.2)
    assert all(pupil.get_pos() != center for pupil, center in eyes)
    g.lighting.fog.set_exp_density(0.1)
    g.messenger.send("r")
    g.advance_intro(3)
    assert all(pupil.get_pos() == center for pupil, center in eyes)
    assert g.lighting.fog.get_mode() == Fog.M_exponential_squared
    assert abs(g.lighting.fog.get_exp_density() - 0.028) < 1e-6
    assert "exp(pow(fog_distance" in g.render.get_shader().get_text(Shader.ST_fragment)
    assert gift.root.get_pos().almost_equal(gift.home) and not gift.carried
    assert not tasks.saved and not tasks.done and not tasks.unlocked and not r.gift_recovered
    for _ in range(6):
        p.hand.update(0.1, p, 0, False, g.camLens, chased=True)
    assert abs(g.camLens.get_hfov() - (p.fov + 6)) < 0.05
    g.camLens.set_fov(p.fov)
    print("PASS: gift pickup/drop, 12% sprint penalty, 16m lure, S+ extraction, portrait tracking and R reset")


def check_scare(g, enemy):
    r = g.round
    player = g.player
    assert g.state == "JUMPSCARE" and r.scare.enemy is enemy
    assert g.hud.live.is_hidden() and not player.hand.node.is_empty() and player.hand.node.is_hidden()
    assert r.tasks.active is None and not r.scare.stage.get_parent().is_empty()
    position = player.body.get_pos()
    assert abs(g.camLens.get_hfov() - r.scare.start_fov - 10) < 0.6
    for frame in range(1, 106):
        r.scare.update(1 / 60)
        assert player.body.get_pos() == position
        if frame < 105:
            assert g.state == "JUMPSCARE" and not g.camera.get_pos().is_nan()
        if frame == 30:
            if enemy is r.yob:
                assert enemy.visual.current == "attack" and r.scare.controls
            else:
                assert enemy.node.get_z() > 0.6
        if frame == 102:
            assert g.menus.veil.get_color().w > 0.85
        if frame in (8, 30, 78, 102):
            g.graphics_engine.render_frame()
    r.scare.update(1)
    assert g.state=="JUMPSCARE" and r.scare.feed.hero==player.character.name
    g.messenger.send("r")
    assert g.state=="JUMPSCARE"
    r.scare.update(5.4)
    g.graphics_engine.render_frame()
    r.scare.update(r.scare.DURATION-r.scare.elapsed)
    assert g.state == "GAME_OVER" and r.scare.enemy is None
    assert g.menus.incident.node().get_text() == player.character.get_incident_report(enemy.kind)
    assert r.scare.stage.get_parent().is_empty() and not r.scare.controls
    assert enemy.node.get_parent() == g.floor.root and g.camera.get_transform().is_identity()
    assert abs(g.camLens.get_hfov() - player.fov) < 0.001
    print(f"PASS: {enemy.kind} scare, surveillance, fade, camera and lighting cleanup")


def check_characters(g):
    from entities.characters import (
        CHARACTER_CLASSES,
        PlayableCharacter,
        create_character,
    )

    menu, selection = g.menus, g.selection
    names = ["Paul", "Seth", "Sebastian", "Nick", "Dennis"]
    assert [cls.name for cls in CHARACTER_CLASSES] == names
    styles = ["round", "round", "none", "none", "rectangle"]
    rules = [("modify_flashlight_drain", .8), ("modify_task_tolerance", 1.2),
             ("modify_noise_radius", .75), ("modify_throw_speed", 1.25),
             ("modify_carry_penalty", .05)]
    before = g.render.find_all_matches("**/+Light").get_num_paths()
    shells = set()
    menu.home_buttons[0]["command"]()
    for index, cls in enumerate(CHARACTER_CLASSES):
        c = create_character(names[index])
        assert isinstance(c, cls) and issubclass(cls, PlayableCharacter)
        method, expected = rules[index]
        assert method in cls.__dict__ and getattr(c, method)(1) == expected
        assert type(selection.character) is cls
        model = c.load_or_build_model(g.loader)
        low, high = model.get_tight_bounds()
        assert abs(low.z) < 1e-5 and abs(high.z - 1.72) < 1e-5
        assert model.find_all_matches("**/+GeomNode")
        if not c.glb_path.exists():
            assert not model.find("**/hair/**/oval*")
            hair = model.find("**/sculpted-hair-shell")
            assert hair and hair.get_parent().get_num_children() == 1
            shape = set()
            for name, minimum in (("coat-shell", 250), ("face-shell", 300),
                                  ("sculpted-hair-shell", 600)):
                geom = model.find("**/" + name).node().get_geom(0)
                data = geom.get_vertex_data()
                assert data.get_num_rows() > minimum
                vertices = GeomVertexReader(data, "vertex")
                normals = GeomVertexReader(data, "normal")
                colors = GeomVertexReader(data, "color")
                bounds = set()
                for _ in range(data.get_num_rows()):
                    normal = normals.get_data3()
                    assert abs(normal.length() - 1) < 1e-5
                    vertex = vertices.get_data3()
                    color = colors.get_data4()
                    bounds.add(tuple(round(float(x), 4) for x in vertex))
                    if name == "sculpted-hair-shell":
                        shape.add(round(color.x, 2))
                assert len(bounds) == data.get_num_rows()
                if name == "sculpted-hair-shell":
                    assert len(shape) > 10
                    shells.add(frozenset(bounds))
                # Every edge of a closed body/face shell belongs to two faces.
                if name != "sculpted-hair-shell":
                    edges = {}
                    tris = geom.get_primitive(0)
                    for i in range(0, tris.get_num_vertices(), 3):
                        a, b, third = (tris.get_vertex(i + offset) for offset in range(3))
                        for edge in (sorted((a, b)), sorted((b, third)), sorted((third, a))):
                            key = tuple(edge)
                            edges[key] = edges.get(key, 0) + 1
                    assert set(edges.values()) == {2}
            assert model.find("contact-shadow")
            assert not any(model.find("**/" + word + "*") for word in ("hat", "cap", "beanie", "goggles"))
            frames = model.find("**/glasses-*")
            assert (frames.get_name() if frames else "") == (
                "" if styles[index] == "none" else "glasses-" + styles[index])
            if frames:
                rims = frames.find_all_matches("rim")
                lenses = frames.find_all_matches("smoked-lens")
                assert rims.get_num_paths() == lenses.get_num_paths() == 2
                rows = 32 * 8 if styles[index] == "round" else 20 * 8
                assert all(rim.node().get_geom(0).get_vertex_data().get_num_rows() == rows
                           for rim in rims)
                assert all(abs(lens.get_material().get_base_color().w - .1) < 1e-6
                           and not lens.get_depth_write() for lens in lenses)
        model.remove_node()
        if not c.glb_path.exists():
            selection.update(2.34)
            assert not selection.parts["eyelids"].is_hidden()
        selection.update(.35)
        g.graphicsEngine.renderFrame()
        assert selection.stage.get_num_children() == 6
        g.messenger.send("arrow_right")
    assert len(shells) == sum(not cls().glb_path.exists() for cls in CHARACTER_CLASSES)
    g.messenger.send("escape")
    assert not selection.stage and not g.render.find("**/character-stage")
    assert g.render.find_all_matches("**/+Light").get_num_paths() == before
    for i in (1, 2, 3, 4, 0):
        menu.home_buttons[0]["command"]()
        selection.select(i)
        selection.start()
        assert load(g.settings_path)["selected_character"] == names[i]
        p, r = g.player, g.round
        assert p.character.name == names[i]
        assert not g.render.find("**/character-stage")
        assert (r.ornaments.held, r.sabotage.held) == (2 if i == 3 else 0, 1 if i == 1 else 0)
        for material, color in (("Hand", p.character.skin_color), ("Sleeve", p.character.primary_color)):
            actual = p.hand.node.find_material(material).get_base_color()
            assert dist(tuple(actual)[:3], color) < 1e-5
        assert abs(r.tasks.pressure_zone[1] - (.746 if i == 1 else .73)) < 1e-6
        g.advance_intro(3)
        g.messenger.send("r")
        assert g.state == "INTRO"
        g.play()
        assert g.state == "PLAYING" and names[i].upper() in g.hud.objectives.badge.node().get_text()
        assert not g.render.find("**/character-stage")
        g.main_menu()
        assert g.render.find_all_matches("**/+Light").get_num_paths() == before
    print("PASS: five watertight body/face shells, smooth normals, distinct hair/wire frames, modifiers and preview")


def check_chase_and_polish(g, counts):
    r, p, boss = g.round, g.player, g.round.yob
    g.play()
    g.advance_intro(3)
    baseline = counts()
    assert .92 < boss.chase_speed() / type(p).SPRINT_SPEED < .96
    assert boss.chase_speed() > 2.45 and boss.chase_speed() > p.WALK_SPEED
    boss.node.set_pos(13, 6, 0)
    boss.node.look_at(15, 6, 0)
    p.body.set_pos(15.5, 6, 0)
    for _ in range(6):
        assert not boss.update(.03, p, None, [], r.audio)
        assert boss.state != "CHASE"
    first = boss.node.get_pos()
    assert not boss.update(.03, p, None, [], r.audio)
    slower = (boss.node.get_pos() - first).length() / .03
    assert boss.walk < slower < boss.chase_speed()
    visual = boss.visual
    reference = visual.reference_speed("chase", boss.stride)
    assert abs(visual.actor.get_play_rate("chase") - slower / reference) < 1e-5
    last_pitch = visual.motion.get_p()
    assert not boss.update(.08, p, None, [], r.audio)
    assert visual.motion.get_p() < last_pitch < 0
    assert visual.motion.get_z() > 0 and visual.glint > 0
    assert p.shake == 0
    boss.footfall(p, r.audio)
    assert p.shake > 0
    boss.state = "INVESTIGATE"
    assert boss.movement_speed(.03) < 1
    position = p.body.get_pos()
    boss.footfall(p, r.audio)
    p.footstep_camera(.035)
    assert p.view.get_z() < p.eye and position == p.body.get_pos()
    p.footstep_camera(.4)
    assert not p.stomp and abs(p.view.get_z()-p.eye)<.001
    boss.state = "CHASE"
    for enemy in r.enemies:
        assert enemy.node.find("contact-shadow") == enemy.shadow

    # Let the actual frame callback process pause, impact, escape and retry.
    assert boss in r.active
    p.stamina = .20
    p.charge = .085
    p.body.set_pos(14, 5, 0)
    boss.node.set_pos(30, 18, 0)
    samples = []
    for i in range(20):
        r.update(.031, False)
        samples.append(r.light.get_color().x / r.color.x)
    assert .31 <= min(samples) < max(samples) < .92
    assert not r.breath.root.get_parent().is_empty()
    assert any(not puff.is_hidden() for puff in r.breath.puffs)

    r.tasks.active = "T1"
    g.messenger.send("escape")
    assert g.state == "PLAYING" and r.tasks.active is None
    g.messenger.send("escape")
    assert g.state == "PAUSED" and not g.menus.pages["PAUSED"].is_hidden()
    assert {key[0] for key in r.audio.paused_loops} == {"ambience_drone", "carol_1"}
    frozen = (r.elapsed, boss.clock, g.lighting.elapsed, p.charge, tuple(r.breath.age))
    for _ in range(3):
        g.task_mgr.step()
    assert (r.elapsed, boss.clock, g.lighting.elapsed, p.charge, tuple(r.breath.age)) == frozen
    assert all(visual.actor.get_play_rate(clip) == 0 for clip in visual.rates)
    g.settings_page()
    g.messenger.send("escape")
    assert g.state == "PAUSED" and not g.in_settings
    g.messenger.send("escape")
    assert g.state == "PLAYING" and not r.audio.paused_loops
    assert all(visual.actor.get_play_rate(clip) == rate for clip, rate in visual.rates.items())

    r.impact(.8)
    assert r.hitstop == .04 and g.camera.get_p() < 0
    mode = g.clock.get_mode()
    g.clock.set_mode(ClockObject.M_non_real_time)
    g.clock.set_dt(.01)
    try:
        for _ in range(4):
            g.task_mgr.step()
            assert r.elapsed == frozen[0]
        g.task_mgr.step()
        assert r.elapsed > frozen[0]
    finally:
        g.clock.set_mode(mode)

    for interrupt in ("retry", "menu", "complete"):
        r.tasks.done.update(a["id"] for a in r.tasks.anchors)
        r.tasks.unlock(r.tasks.exit)
        lure_guard(g)
        r.update(.01, False)
        assert g.state == "ESCAPING" and r.finished and not r.breath.root.get_parent()
        assert not g.floor.exit_panel.is_hidden() and g.floor.exit_panel.get_parent() == r.escape.hinge
        assert dist(r.escape.hinge.get_pos(g.floor.root).xy, r.tasks.exit) < .71
        start_x = g.camera.get_x(g.floor.root)
        elapsed, position = r.elapsed, p.body.get_pos()
        r.escape.update(2.35)
        g.graphicsEngine.render_frame()
        assert r.elapsed == elapsed and p.body.get_pos() == position
        assert r.escape.hinge.get_h() > 90 and not g.camera.get_transform().is_identity()
        assert r.tasks.exit[0] - 1.1 < g.camera.get_x(g.floor.root) < 9.5
        if interrupt == "complete":
            for timestamp in (3.65, 7.4, 11, 15.8, 17.8, 20.4, 24.6):
                r.escape.update(timestamp-r.escape.elapsed)
                g.graphicsEngine.render_frame()
                if timestamp == 15.8:
                    assert not boss.node.is_hidden() and boss.node.get_z() < 0
                    assert all(abs(lid.get_p()) > 90 for lid, _ in g.yard.lids)
                if timestamp > 18:
                    assert dist(boss.node.get_pos(), (-27,7,0)) < .01
            g.messenger.send("space")
            assert g.state=="ESCAPING"
            r.escape.update(1)
            assert not r.escape.stage
            assert all(lid.get_p() == 0 for lid, _ in g.yard.lids)
            finish_yard(g)
            assert g.state == "VICTORY" and not r.audio.loop_keys
            assert g.menus.stats[1].node().get_text() == f"{p.character.name} / {p.character.role}"
            assert set(g.completed_stats) == {1, 2}
            count = sum(len(stage.tasks.anchors) for stage in (g.indoor,g.outdoor,g.underground))
            assert g.menus.stats[2].node().get_text() == f"{count} / {count}"
            assert g.menus.gift_bonus.node().get_text() == "CURSED GIFT LEFT BEHIND"
        if interrupt == "menu":
            g.main_menu()
            assert g.state == "MENU" and g.floor.root.is_hidden()
            g.play()
        else:
            g.messenger.send("r")
            if interrupt == "retry":
                assert g.state == "ESCAPING"
                g.play()
        assert g.state == "PLAYING"
        if interrupt == "complete":
            assert g.level == 3
            g.play()
        assert counts() == baseline and not r.escape.stage and not r.breath.root.get_parent()
        assert g.floor.exit_panel.get_parent() == g.floor.root and not g.floor.exit_panel.is_hidden()
        assert dist(g.floor.exit_panel.get_pos(g.floor.root).xy, r.tasks.exit) < 1e-5
        assert g.camera.get_transform().is_identity() and r.light.get_color() == r.color
        assert p.stamina == p.charge == 1 and not r.hitstop and not r.punch
        assert {key[0] for key in r.audio.loop_keys} == {"ambience_drone", "carol_1"}
    print("PASS: measured Yob ramp and play rate, chase posture, battery, paused clocks/audio, "
          "40ms hitstop and escape completion/interruption with stable node counts")


def check_arrival_and_skills(g, counts):
    from entities.characters import CHARACTER_CLASSES

    r, p = g.round, g.player
    house = g.floor
    yard = g.yard
    assert yard.static.get_tight_bounds() and g.details.root.get_tight_bounds()
    assert yard.snow.get_parent() == yard.root
    for dx, dy in ((30, 0), (-30, 0), (0, 30), (0, -30)):
        x, y = yard.collision.slide(0, 2, 0, dx, dy, p.eye, p.radius)
        assert -36 < x < 8 and -20 < y < 24
    reports = set()
    for cls in CHARACTER_CLASSES:
        assert "activate_ability" in cls.__dict__
        friend = cls()
        friend.apply_to_player(p)
        g.play()
        baseline = counts()
        reports.update(friend.get_incident_report(k) for k in ("the_yob", "gingerbread_henchman"))
        frames = {key for key, node in g.details.prints.items() if node.get_parent()}
        assert frames == {c.name for c in CHARACTER_CLASSES if c is not cls}
        for name in frames:
            check_mount(g.house, g.details.prints[name], 1.14, 1.51, .06)
        for key in ("escape", "space", None):
            g.play(arrival=True)
            assert g.arrival.guest.get_name() == friend.name
            assert g.arrival.guest.get_parent() == yard.root
            if key:
                g.messenger.send(key)
                if key=="escape":
                    assert g.state=="PAUSED"
                    g.messenger.send("r")
                    assert g.state=="PAUSED"
                    g.resume()
                assert g.state=="INTRO"
                g.play()
            else:
                memory = g.arrival.memory
                assert len(set((friend.name,*memory.friends))) == 5
                g.advance_intro(4.38)
                assert not g.arrival.find.is_hidden() and not memory.playback.active
                g.advance_intro(14)
                assert memory.playback.active and memory.waiting and not memory.solved
                g.messenger.send(str(memory.sequence[0]%3+1))
                assert memory.error and not memory.pressed
                for k in memory.sequence:
                    g.messenger.send(str(k))
                assert r.tasks.steps("T3") == 1
                g.advance_intro(10)
                assert memory.waiting and memory.solved == 1
                g.messenger.send("q")
                assert memory.solved == 2 and r.ornaments.held
                g.advance_intro(g.arrival.FLASH+21.7-g.arrival.elapsed)
                assert abs(g.camera.get_r(g.render)) > 50
                assert g.camera.get_z(g.render) < .3
                assert any(key[0] == "tape_hiss" for key in r.audio.loop_keys)
                for t in (5, 6.65, 9, 12.2):
                    g.advance_intro(t + g.arrival.PORCH - 3.8 - g.arrival.elapsed)
                    assert memory.playback.quad.get_shader() == memory.playback.original
                    assert r.elapsed == 0 and p.hp == 2 and all(e.clock == 0 for e in r.enemies)
                    assert g.state == "INTRO"
                    if t == 5:
                        assert abs(g.arrival.hinge.get_h()) > 90
                    if t == 9:
                        assert not r.yob.node.is_hidden()
                        g.graphicsEngine.render_frame()
                g.advance_intro(.31)
            assert g.state == "PLAYING" and not g.arrival.stage and not yard.root.get_parent()
            assert counts() == baseline and g.camera.get_transform().is_identity()
            assert abs(g.camLens.get_hfov() - p.fov) < .001 and p.flashlight_on
            assert not r.yob.node.is_hidden() and house.exit_panel.get_parent() == house.root
        cookie = r.active[0]
        if friend.name == "Paul":
            p.charge = .1
            g.messenger.send("v")
            assert not p.cooldown and p.toast == "NO BATTERY"
            p.charge = 1
            g.toggle_flashlight()
            cookie.node.set_pos_hpr(14, 7, 0, 180, 0, 0)
        elif friend.name == "Seth":
            g.messenger.send("v")
            assert r.sabotage.armed and not r.sabotage.held
            g.replay()
            station = next(a for a in r.tasks.anchors if a["id"] == "T1")
            p.body.set_pos(station["x"], station["y"], 0)
        elif friend.name == "Dennis":
            p.stamina = .22
            p.carrying_gift = True
        g.messenger.send("v")
        assert p.cooldown == friend.ability_cooldown
        assert friend.ability_name in g.hud.status.node().get_text()
        if friend.name == "Paul":
            assert p.flashlight_on and cookie.stun == 2.2 and p.flash == .3 and abs(p.charge - .88) < .0001
        elif friend.name == "Seth":
            assert r.tasks.steps("T1") == 1 and not r.tasks.spark
        elif friend.name == "Sebastian":
            assert p.ghost == 5
            p.body.set_pos(*house.hazards.patches[0], 0)
            p.distance, p.step_radius = 1, 10
            r.update(.01, False)
            assert r.step == .78 and not any(house.hazards.cooldowns)
        elif friend.name == "Nick":
            p.view.set_p(-66)
            cookie.node.set_pos(14, 6, 0)
            g.toss()
            assert r.ornaments.powered and not p.power_pitch
            for _ in range(45):
                r.ornaments.update(.02, r.active)
            assert cookie.stun == 1.8 and r.noise.events[-1][1] == 22
        else:
            assert abs(p.stamina - .62) < .001 and p.wind == 6
            p.move(.02, 0, 1, sprint=True, crouch=False)
            assert p.speed > p.SPRINT_SPEED
        g.toggle_pause()
        remaining = p.cooldown
        g.task_mgr.step()
        assert p.cooldown == remaining
        g.resume()
        r.update(.02, False)
        assert 0 < p.cooldown < remaining
        g.messenger.send("r")
        assert not any((p.cooldown, p.wind, p.flash, p.power_pitch, p.ghost, p.toast_time))
        assert counts() == baseline
        g.main_menu()
        assert all(not node.get_parent() for node in g.details.prints.values())
    assert len(reports) == 10
    CHARACTER_CLASSES[0]().apply_to_player(p)
    print("PASS: enclosed yard, 4 arrival beats, mandatory cutscenes, 5 abilities, cooldown pause/reset, posters and reports")


def check_snow(g, grid):
    r, p, f = g.round, g.player, g.floor
    boss = r.yob
    assert len(f.hiding.pockets) == 14
    for center in f.hiding.pockets:
        assert center in grid.links and center in boss.routes.links, center
        assert 1.3 < f.pocket_heights[center] < 1.65
        assert f.hiding.snow_at((*center,0)) == center
        for a in spec_points(f.spec):
            assert dist(center,a) >= 2.4, (center,a)

    def aim(at, meters):
        boss.node.set_pos(at[0]-meters, at[1],0)
        boss.node.look_at(*at,0)

    point = (2,-3)
    for storm in (False, True):
        f.time = f.next_storm if storm else 0
        f.weather(.01,r)
        for lit,low,base in ((True,False,32),(False,False,24),(False,True,13)):
            radius = base * (.65 if storm else 1)
            aim(point,radius-.01)
            assert boss.sees(point,1.6,lit,low), (lit,low,storm)
            aim(point,radius+.05)
            assert not boss.sees(point,1.6,lit,low)
            boss.state = "CHASE"
            assert boss.sees(point,1.6,lit,low)
            boss.state = "PATROL"
    f.weather(8,r)
    p.body.set_pos(*point,0)
    aim(point,24)
    for _ in range(8):
        boss.update(.05,p,None,[],r.audio)
    assert 0 < boss.suspicion < 1 and boss.state != "CHASE"
    for _ in range(9):
        boss.update(.05,p,None,[],r.audio)
    assert boss.state == "CHASE"
    # Hold a fixed gap to test the warning, rush, and loss of sight independently of routing.
    for _ in range(50):
        aim(point, 7)
        boss.update(.05, p, None, [], r.audio)
        if boss.rush_timer > 0:
            break
    assert boss.rush_timer > boss.RUSH and boss.movement_speed(0) < p.SPRINT_SPEED
    for _ in range(10):
        aim(point, 7)
        boss.update(.05, p, None, [], r.audio)
    assert boss.movement_speed(0) > p.SPRINT_SPEED
    aim(point, 7)
    boss.node.set_h(boss.node.get_h() + 180)
    boss.update(.05, p, None, [], r.audio)
    assert boss.state == "SEARCH" and boss.rush_timer == 0
    boss.reset()
    hole = (-10,-1)
    def press():
        g.messenger.send("e")
        g.messenger.send("e-up")

    def dive():
        p.body.set_pos_hpr(-8,-1,0,90,0,0)
        p.sprinting = True
        press()
        assert g.dive.phase == "in" and not p.is_hidden
        g.dive.update(.38)
        assert g.dive.actor.get_parent() == f.root and g.dive.actor.get_z() > 0
        g.dive.update(.5)
        p.cover(f.hiding)
        assert p.is_hidden and g.dive.phase == "buried" and not p.flashlight_on
        assert not g.dive.mask.is_hidden() and not g.dive.actor.get_parent()

    p.body.set_pos(*hole,0)
    p.eye = p.crouched_eye
    g.toggle_flashlight()
    p.cover(f.hiding)
    assert not p.is_hidden
    g.toggle_flashlight()
    aim(hole, 8)
    boss.state = "CHASE"
    dive()
    assert boss.inspection == hole
    g.toggle_pause()
    assert g.dive.mask.is_hidden()
    g.resume()
    assert not g.dive.mask.is_hidden()
    press()
    assert g.dive.phase == "out" and not p.is_hidden
    g.dive.update(.7)
    assert not g.dive.phase and p.flashlight_on and g.dive.mask.is_hidden()
    assert dist(p.body.get_pos().xy,hole)>2 and g.camera.get_transform().is_identity()
    # Reusing the very same pile must not carry over a previous sighting.
    boss.node.set_h(boss.node.get_h() + 180)
    dive()
    assert boss.inspection is None
    for state in ("CHASE", "SEARCH", "INVESTIGATE", "PATROL"):
        aim(hole, .5)
        boss.state = state
        assert not boss.update(.02, p, hole, [], r.audio)
        assert not boss.visible and not boss.witnessed and boss.state != "CHASE"
    for d in (15,8,4):
        aim(hole,d)
        assert not boss.sees(hole,p.eye,False,True)
        assert boss.sees(hole,1.65,False,False)
        assert boss.sees(hole,p.eye,True,True)
    scout = r.enemies[1]
    scout.node.set_pos(-12,-1,0)
    scout.node.look_at(*hole,0)
    assert not scout.sees(hole,p.eye,False,True)
    press()
    g.dive.update(.7)
    aim(hole,8)
    boss.state = "PATROL"
    dive()
    boss.update(.02,p,hole,[],r.audio)
    assert boss.state == "INVESTIGATE" and boss.inspection == boss.target == hole
    assert boss.path and not boss.visible
    aim(hole,2)
    boss.update(.02,p,hole,[],r.audio)
    assert boss.witnessed and boss.state == "CHASE"
    g.messenger.send("r")
    assert not boss.suspicion and not boss.inspection and boss.target == boss.route[1]
    assert g.hud.frost.is_hidden() and not p.is_hidden and not p.pocket
    assert not g.dive.phase and g.dive.mask.is_hidden()
    print("PASS: 14 snow pockets, rush, unseen re-entry, witnessed dives and retry")


def spec_points(spec):
    for a in spec["doorways"] + spec["task_anchors"]:
        yield a["x"],a["y"]


def audit_campaign(g):
    from systems.navigation import Routes
    from systems.ledger import PAGES

    def vertices(path):
        return path.node().get_geom(0).get_vertex_data().get_num_rows()

    assert vertices(g.yard.snow) == 120 and vertices(g.lighting.dust) == 60
    for level in (1, 2):
        g.play(level=level)
        r, p, f = g.round, g.player, g.floor
        spec = f.spec
        for leaf in f.doors:
            leaf.reset()
        grid = Routes(f.collision, tuple(p.body.get_pos().xy), 1.75, p.radius)
        guide = g.ledger.guide
        g.messenger.send("b")
        assert guide.goal[:2] in [(a["x"], a["y"]) for a in r.tasks.anchors]
        guide.update(.1)
        assert not guide.beacon.is_hidden()
        g.messenger.send("n")
        assert guide.goal in g.ledger.missing()
        g.messenger.send("n")
        assert guide.beacon.is_hidden()
        if level == 1:
            assert len(spec["props"]) == 19 and len(spec["hide_zones"]) == 5
            assert len(spec["rooms"]) == 9 and len(f.tiles) == 72
        for i, (area, pos, title, _) in enumerate(PAGES):
            if area != level:
                continue
            p.body.set_pos(*grid.nearest(pos[:2]), 0)
            g.messenger.send("e")
            assert g.state == "NOTE" and g.ledger.title.node().get_text() == title, pos
            g.messenger.send("e-up")
            g.messenger.send("escape" if i % 2 else "e")
            g.messenger.send("e-up")
            assert g.state == "PLAYING" and not g.ledger.opened
            assert pos in g.ledger.found
        if level == 1:
            assert guide.rescue(r.yob) and r.yob.stun and not guide.rescue(r.yob)
            g.enter_yard()
            assert len(g.ledger.found) == 3 and g.ledger.spent
            g.play()
        if level == 2:
            for entry in [spec["yob_spawn"], *spec["gingerbread_spawns"],
                          *spec["patrol_waypoints"], *spec["task_anchors"]]:
                assert (entry["x"], entry["y"]) in grid.links, entry
            for x,y,*_ in [*spec["wire_kits"], *spec["ornaments"], spec["cursed_gift"], r.tasks.exit]:
                assert (x,y) in grid.links, (x,y)
            for x,y in spec["hiding"]:
                assert (x,y) in grid.links, (x,y)
                assert f.hiding.is_hidden((x,y,0), crouched=True, flashlight_on=False)
                r.yob.node.set_pos_hpr(x,y-1,0,0,0,0)
                assert not r.yob.sees((x,y),.85,False,True)
            check_snow(g,grid)
            print("PASS: five ledger pages, outdoor flood fill",len(grid.links),"samples, four shelters")
            r.finish(r.yob)
            r.scare.update(r.scare.DURATION)
            assert g.state == "GAME_OVER"
            g.messenger.send("r")
            assert g.level == 2 and not r.tasks.done and not g.house.root.get_parent()
        g.replay()
        if level == 2:
            assert 28 <= f.next_storm <= 38
            f.time = f.next_storm
            f.weather(.01, r)
            assert r.noise.mask < 1 and r.yob.vision == .65
        g.messenger.send("f3")
        mode = g.clock.get_mode()
        g.clock.set_mode(ClockObject.M_non_real_time)
        g.clock.set_dt(1/120)
        try:
            for _ in range(24):
                g.taskMgr.step()
            assert "FPS" in g.stats.node().get_text()
            g.messenger.send("f3")
            frames, updates = [], []
            for _ in range(300):
                start = perf_counter()
                g.taskMgr.step()
                frames.append((perf_counter()-start)*1000)
                updates.append(g.last_task_ms)
            ms = sum(frames)/len(frames)
        finally:
            g.clock.set_mode(mode)
        static = [f.static] if level == 2 else [f.visuals, *f.batches.values(), g.details.root]
        geoms = sum(n.node().get_num_geoms() for root in static
                    for n in root.find_all_matches("**/+GeomNode"))
        assert g.lighting.active_count() <= 4 and g.state == "PLAYING"
        print(f"L{level}: {1000/ms:.1f} FPS {ms:.2f} ms, P95 {sorted(frames)[284]:.2f} ms, Python {sum(updates)/len(updates):.2f} ms, "
              f"{geoms} static Geoms, {len(g.lighting.nearest)} pooled points, "
              f"{g.lighting.active_count()} lights")
        if level == 2:
            f.weather(8,r)
            assert not f.storm and r.yob.vision == 1
    for key in ("space", "escape"):
        g.play()
        g.round.finish(None)
        g.messenger.send(key)
        assert g.state=="ESCAPING"
        g.round.escape.update(g.round.escape.DURATION)
        finish_yard(g)
    print("PASS: outdoor death/retry, whiteout recovery, mandatory cutscenes, 60 dust and 120 snow")
    check_cellar(g)
    check_counterplay(g)


def check_counterplay(g):
    for level in (1,3):
        g.play(level=level)
        p,t = g.player,g.round.tasks
        anchor = next(a for a in t.anchors if a["id"]=="T3")
        p.body.set_pos(anchor["x"],anchor["y"],0)
        t.done.update(("T1","T2"))
        t.melody = [2,2,1,3,3]
        t.update(.01,p,True)
        for n in range(3,6):
            shown = []
            previous = None
            while t.playback>.18:
                t.update(.033,p,False)
                if t.lit and previous!=t.lit:
                    shown.append(t.lit)
                previous = t.lit
            assert shown==t.melody[:n]
            # Start on the last flash, at the transition, or afterwards.
            t.update((.01,t.playback,t.playback+.02)[n-3],p,False,keys=shown[:1])
            assert t.played == 1
            for k in shown[1:]:
                t.update(.1,p,False,keys=[k])
            assert t.steps("T3")==n-2
        assert t.unlocked
    print("PASS: both signal puzzles, repeated notes and last-flash responses")
    g.play(level=3)
    r = g.round
    for item in r.ornaments.items:
        pos = item.get_pos()
        assert not g.floor.collision.blocked(*pos.xy,0,1.7,p.radius)
        p.body.set_pos(*pos.xy,0)
        assert r.ornaments.nearby(p) == item
    for x,y,z in g.floor.spec["wire_kits"]:
        assert not g.floor.collision.blocked(x,y,0,1.7,p.radius)
    p.body.set_pos_hpr(0,5,0,0,0,0)
    r.yob.node.set_pos_hpr(0,8,0,180,0,0)
    r.ornaments.held = 1
    r.update(.05,False)
    assert r.audio.pressure>0 and any(k[0]=="heartbeat" for k in r.audio.loop_keys)
    g.messenger.send("q")
    for _ in range(24):
        r.update(.02,False)
        if r.yob.stun:
            break
    assert r.yob.stun>1.9 and r.yob.shocked
    for _ in range(36):
        r.update(.05,False)
    assert r.audio.pressure==0 and not any(k[0]=="heartbeat" for k in r.audio.loop_keys)
    g.play(level=3)
    # Throw through the west baffle. The glass should break on the wall.
    p.body.set_pos_hpr(-2.5,8,0,90,0,0)
    r.yob.node.set_pos(-5.5,8,0)
    r.ornaments.held = 1
    g.messenger.send("q")
    r.ornaments.update(.6,r.active)
    assert not r.yob.stun and r.noise.events[-1].kind=="ornament"
    assert r.ornaments.bursts[0][0].x > -4
    print("PASS: accessible cellar supplies, danger audio, direct stun and wall occlusion")


def check_cellar(g):
    g.play(level=3)
    r,p = g.round,g.player
    visual = r.yob.visual
    for state in ("walk","chase","idle"):
        visual.update(.1,state,2,1,3,2,immediate=True)
        for _ in range(4):
            g.taskMgr.step()
            ground = min(joint.get_z(r.yob.node)-sole for joint,sole in visual.soles)
            assert -.01 <= ground <= .045, ground
    valve = g.floor.valves[0]
    p.body.set_pos(0,14,0)
    valve.update(g,4.5,False)
    assert p.stamina == 1
    valve.update(g,4.5,True)
    assert not p.stamina and p.exhausted
    r.yob.node.set_pos(0,14,0)
    valve.update(g,4.6,True)
    assert r.yob.stun == 2.4
    r.finish(r.yob)
    r.scare.update(.46)
    g.graphicsEngine.render_frame()
    g.messenger.send("r")
    assert g.state=="JUMPSCARE"
    r.scare.update(r.scare.DURATION)
    assert g.state=="GAME_OVER"
    g.messenger.send("r")
    assert g.level==3 and not r.tasks.done and p.stamina==1 and not r.yob.stun
    assert r.yob.node.get_parent()==g.cellar.root
    assert valve.mode == 0 and valve.steam.is_hidden()
    print("PASS: cellar steam, Dark Santa stun, scare and checkpoint retry")


def check_title_input(g):
    from unittest.mock import Mock, patch

    m = g.menus
    assert m.tape.quad is not None and not m.tape.grain.is_hidden()
    m.enter(m.home_buttons[0], None)
    g.messenger.send("arrow_down")
    m.update(.3)
    assert abs(m.ribbon.get_z() - m.icons[m.home_buttons[1]].get_z()) < .005
    g.messenger.send("enter")
    assert m.current == "HELP"
    assert m.tape.quad is None and m.tape.grain.is_hidden()
    g.messenger.send("escape")
    g.messenger.send("w")
    g.messenger.send("enter")
    assert m.current == "SELECT" and g.selection.stage
    level = g.selection.level
    g.messenger.send("l")
    assert g.selection.level != level
    g.messenger.send("l")
    assert g.selection.level == 3
    g.messenger.send("l")
    g.messenger.send("escape")
    assert m.current == "MENU" and not g.selection.stage
    mouse = Mock()
    mouse.has_mouse.return_value = True
    mouse.get_mouse.return_value = (.18, 0)
    with patch.object(g, "interactive", True), patch.object(g, "mouseWatcherNode", mouse):
        for i in range(1, 16):
            g.winter.update(g.menu_time + i*.05)
        assert g.winter.alerted and g.winter.pan > .1
        mouse.get_mouse.return_value = (-.8, .5)
        for i in range(16, 45):
            g.winter.update(g.menu_time + i*.05)
        assert not g.winter.alerted and g.winter.pan < 0
    print("PASS: title navigation, level toggle, doorway reaction and recovery")


def verify(g):
    r, p, f = g.round, g.player, g.floor
    yob = r.yob
    visual = yob.visual
    assert visual and visual.actor and not hasattr(yob, "rig")
    assert visual.model.find_all_matches("**/+GeomNode").get_num_paths() == 5
    assert set(visual.clips.values()) == {"idle", "walk", "chase", "stun", "attack"}
    low, high = visual.raw_bounds
    assert abs((high.z - low.z) * visual.alignment.get_sz() - 1.95) < 1e-5
    assert abs(low.z + visual.model.get_z()) < 1e-5
    lenses = visual.model.find("**/Yob_Lenses/+GeomNode")
    eyes = visual.model.find("**/Yob_Eyes/+GeomNode")
    assert not lenses.is_empty() and not lenses.get_depth_write()
    assert lenses.get_tight_bounds(visual.model)[1].y > eyes.get_tight_bounds(visual.model)[1].y
    assert visual.alignment.get_h() == 0
    print(f"Yob model: {visual.path.resolve()}")
    print(f"Raw bounds: {tuple(low)} to {tuple(high)}; yaw: {visual.alignment.get_h():g} degrees")
    print(f"Animation clips: {', '.join(visual.animations)}")
    for state in ("walk", "chase", "stun", "attack", "idle"):
        visual.update(0.05, state, 1, 0.2, 1.5, 1.25)
        assert visual.current == state and 0 < visual.weights[state] < 1
        if state in ("walk", "chase"):
            assert abs(visual.actor.get_play_rate(state) - 1.2) < 1e-6
    chase = visual.clips["chase"]
    visual.clips["chase"] = None
    visual.update(0.05, "chase", 1, 0.2, 1.5, 1.25)
    assert visual.current == "walk" and visual.motion.get_p() < 0
    visual.clips["chase"] = chase
    visual.reset()
    for _ in range(4):
        g.taskMgr.step()
    spot = g.lighting.flashlight

    def counts():
        return tuple(
            root.find_all_matches("**").get_num_paths() for root in (g.render, g.render2d)
        ) + (
            g.render.find_all_matches("**/+Light").get_num_paths(),
            len(f.collision.bounds),
            f.collision.node.node().get_num_solids(),
        )

    check_models(g)
    check_mansion(g)
    assert f.decor.valve.get_x() == f.props["oven"]["x"]
    if hasattr(r.active[0], "rig"):
        assert r.active[0].rig.limbs[0].get_z() > 0.5
    assert g.state == "MENU"
    assert not g.winter.root.is_hidden() and f.root.is_hidden()
    assert all(font for font in g.menus.fonts)
    check_title_input(g)
    assert all(module in f.models for module in ("floor", "wall", "doorway", "table"))
    g.menus.home_buttons[1]["command"]()
    assert not g.menus.pages["HELP"].is_hidden()
    g.messenger.send("escape")
    assert g.menus.pages["HELP"].is_hidden() and not g.menus.pages["MENU"].is_hidden()
    g.menus.enter(g.menus.home_buttons[0], None)
    g.menus.update(0.1)
    assert g.menus.hover[g.menus.home_buttons[0]][1] > 0.5
    g.menus.leave(g.menus.home_buttons[0], None)
    g.settings_page()
    assert not g.menus.pages["SETTINGS"].is_hidden()
    g.menus.toggle("fullscreen")
    assert load(g.settings_path)["fullscreen"]
    g.menus.toggle("fullscreen")
    for key, value in (("sfx", 0.63), ("brightness", 1.12)):
        g.menus.sliders[key]["value"] = value
        g.menus.slide(key)
        assert load(g.settings_path)[key] == value
    assert abs(r.audio.sfx - 0.63) < 1e-5 and abs(g.lighting.pipeline.exposure - 0.8064) < 1e-5
    for q, (size, samples, far, limit) in PRESETS.items():
        g.menus.quality(q)
        g.taskMgr.step()
        assert spot.node().get_shadow_buffer_size()[0] == size
        assert (
            g.lighting.pipeline._filtermgr.buffers[0].get_fb_properties().get_multisamples()
            == samples
        )
        assert g.camLens.get_far() == far and r.sabotage.limit == limit
        assert [
            n
            for n in g.render.find_all_matches("**/+Light")
            if getattr(n.node(), "is_shadow_caster", lambda: False)()
        ] == [spot]
    g.menus.quality("MEDIUM")
    for key, v in (("sensitivity", 1.8), ("volume", 0.54), ("fov", 84)):
        g.menus.sliders[key]["value"] = v
        g.menus.slide(key)
        assert g.settings[key] == v
    g.menus.toggle()
    assert load(g.settings_path) == g.settings and g.settings["fps"] and p.fov == 84
    g.menus.toggle()
    g.change("fov", 78)
    g.apply_settings()
    assert g.menus.pages["SETTINGS"].is_hidden()
    check_characters(g)
    check_arrival_and_skills(g, counts)
    g.menus.home_buttons[0]["command"]()
    g.selection.start()
    assert g.winter.root.is_hidden() and f.root.is_hidden() and g.yard.root.get_parent()
    assert g.render.find("**/winter-title").is_empty()
    assert g.winter.snow.is_hidden() and all(flame.is_hidden() for flame in g.winter.flames)
    print("PASS: title, help, settings persistence, menu scene hidden on Play")
    g.advance_intro(4)
    g.messenger.send("space")
    g.play(arrival=True)
    g.advance_intro(g.arrival.FLASH+8.65)
    assert g.state == "INTRO" and g.arrival.memory.waiting
    tape = g.arrival.memory.playback
    assert tape.quad.get_shader() == tape.shader
    g.graphicsEngine.render_frame()
    g.messenger.send("space")
    assert g.state=="INTRO" and tape.quad.get_shader()==tape.shader
    g.play()
    assert tape.quad.get_shader() == tape.original
    assert not any(key[0]=="tape_hiss" for key in r.audio.loop_keys)
    assert g.state == "PLAYING"
    g.toggle_pause()
    g.taskMgr.step()
    assert g.state == "PAUSED" and r.elapsed == 0
    g.resume()
    print("PASS: saved settings, MSAA buffers, shadow presets, intro and pause")
    check_chase_and_polish(g, counts)
    check_sabotage(g, counts)

    def guard(frame, event, arg):
        if event == "call" and frame.f_globals.get("__name__") in (
            "graphics.geometry",
            "graphics.textures",
        ):
            raise AssertionError("Runtime graphics allocation: " + frame.f_code.co_name)

    previous = sys.getprofile()
    sys.setprofile(guard)
    try:
        check_traversal(g, counts)
    finally:
        sys.setprofile(previous)
    print("PASS: no mesh or texture builders called during traversal and resets")
    g.play()
    g.advance_intro(3)
    # Offscreen frames skip the input branch, including the spring and FOV update.
    dt = 1 / 60
    p.hand.update(dt, p, 0, False, g.camLens)
    p.look(32, -12)
    p.move(dt, 1, 1, sprint=True, crouch=False)
    p.hand.update(dt, p, 1, p.sprinting, g.camLens)
    assert p.hand.offset.length() > 0 and g.camLens.get_hfov() > 78
    for _ in range(90):
        p.move(dt, 0, 0, sprint=False, crouch=False)
        p.hand.update(dt, p, 0, p.sprinting, g.camLens)
    assert p.hand.offset.length() < 0.001
    p.reset()
    p.hand.reset()
    g.camLens.set_fov(78)
    print("PASS: flashlight spring, sprint FOV and settling after mouse movement")
    baseline = counts()
    casters = [
        n
        for n in g.render.find_all_matches("**/+Light")
        if getattr(n.node(), "is_shadow_caster", lambda: False)()
    ]
    assert casters == [spot]
    assert g.render.has_light(spot)
    for on in (False, True):
        g.messenger.send("f")
        assert g.render.has_light(spot) == on and p.flashlight_on == on
        assert g.lighting.dust.is_hidden() != on
    assert not clear_view(f.collision.bounds, (15, 5, 0.75), (17, 5, 1.65))
    assert not clear_view(f.collision.bounds, (15, 6, 0.75), (17, 6, 1.65))
    assert not clear_view(f.collision.bounds, (4, 14.75, 0.75), (4, 14.75, 1.65))
    print("PASS: one shadow caster, F, wall/door & table LOS")
    check_horror(g)
    r.finish(r.enemies[1])
    check_scare(g, r.enemies[1])
    g.main_menu()
    assert not g.winter.root.is_hidden() and r.scare.stage.get_parent().is_empty()
    g.play()
    g.advance_intro(3)
    assert counts() == baseline
    assert len(r.active) == 2 and not r.yob.node.is_hidden()
    cookie = r.active[0]
    assert [
        cookie.sight_range(a, b) for a, b in [(True, False), (False, False), (False, True)]
    ] == [10.5, 5.5, 3.5]
    cookie.node.set_pos(14.57, 5, 0)
    cookie.node.look_at(14, 5, 0)
    for _ in range(10):
        r.update(0.05, False)
    assert p.hp == 2
    last_seen = tuple(p.body.get_pos().xy)
    assert not cookie.update(0.05, p, None, r.noise.events, r.audio)
    assert cookie.state == "ALARM" and cookie.alarm_pause == 0.6
    assert r.noise.events[-1][1] == 22 and r.noise.events[-1].kind == "alarm"
    assert r.yob in r.active and r.yob.state == "INVESTIGATE" and r.yob.target == last_seen
    for _ in range(11):
        r.update(0.05, False)
        assert p.hp == 2
    r.update(0.05, False)
    assert p.hp == 1 and cookie.stun == 3 and p.burst == 1.4
    r.reset()
    cookie = r.active[0]
    p.safe_time = 24.99
    r.update(0.05, False)
    assert p.hp == 2
    cookie.state = "SEARCH"
    cookie.search = 0.01
    cookie.update(0.02, p, None, [], r.audio)
    assert cookie.state == "PATROL" and f.room_at(cookie.target) != f.room_at(cookie.node.get_pos())
    print("PASS: 0.55s detection, 0.6s alarm pause, 22m Yob dispatch, damage and recovery")
    r.update(0.01, True)
    assert r.ornaments.held == 1
    g.messenger.send("q")
    for _ in range(100):
        r.ornaments.update(0.02)
        if r.noise.events:
            break
    assert r.noise.events[-1][1] == 14 and r.ornaments.bursts
    cookie.node.set_pos(14, 9, 0)
    cookie.update(0.01, p, None, r.noise.events, r.audio)
    assert cookie.lure > 0
    print("PASS: pickup, throw, impact, 14m lure")
    for cycle in range(3):
        for index, (task, x, y) in enumerate(
            [(a["id"], a["x"], a["y"]) for a in r.tasks.anchors], 1
        ):
            p.body.set_pos(x, y, 0)
            solve_station(r.tasks, p, task)
            r.update(0.05, False)
            assert r.stage == index and len(r.active) == min(3, index + 1)
            if index == 1:
                assert dist(r.yob.node.get_pos().xy, (x, y)) >= 8
        assert r.tasks.unlocked and not f.exit_panel.is_hidden()
        if cycle == 0:
            p.body.set_pos(14, 5, 0)
            # Keep enemy progress independent of render speed during the benchmark.
            mode = g.clock.get_mode()
            g.clock.set_mode(ClockObject.M_non_real_time)
            g.clock.set_dt(1 / 120)
            try:
                for _ in range(24):
                    g.taskMgr.step()
                start = perf_counter()
                for _ in range(300):
                    g.taskMgr.step()
            finally:
                g.clock.set_mode(mode)
            fps = 300 / (perf_counter() - start)
            # Check the performance budget after all gameplay regressions have run.
            assert not r.finished
            print(
                g.win.gsg.driver_renderer,
                g.win.get_x_size(),
                g.win.get_y_size(),
                round(fps, 1),
                "FPS (300 offscreen frames)",
            )
        if cycle % 2:
            r.yob.node.set_pos(26, 9.5, 0)
            r.yob.node.look_at(*p.body.get_pos().xy, 0)
            r.yob.state = 'CHASE'
            r.update(0.01, False)
            assert r.finished
            check_scare(g, r.yob)
        else:
            lure_guard(g)
            r.update(0.01, False)
            assert r.finished and g.state == "ESCAPING"
            r.escape.update(r.escape.DURATION)
            finish_yard(g)
        assert g.state == ("GAME_OVER" if cycle % 2 else "VICTORY")
        g.lighting.toggle_flashlight()
        if cycle == 1:
            g.messenger.send("r")
        else:
            g.main_menu()
            assert g.state == "MENU"
            g.play()
        g.advance_intro(3)
        assert not r.finished and len(r.active) == 2 and not r.tasks.saved and not r.tasks.unlocked
        assert counts() == baseline, (baseline, counts())
        assert g.render.has_light(spot)
    print(
        "PASS: task escalation, unlock, escape, Yob kill and 3 resets with stable node/light/collision counts"
    )

    return fps


if __name__ == "__main__":
    check_report_and_settings()
    check_vectors()
    check_assets()
    check_wiring_shortcuts()
    load_prc_file_data("verify", "audio-library-name null\nsync-video false")
    temp = TemporaryDirectory()
    from unittest.mock import patch
    from graphics import geometry

    finish = geometry.finish
    pieces = 0

    def count_piece(parent, name, *args, **kwargs):
        global pieces
        if name != "ceiling" and any(node.name in ("architecture", "holiday details")
                                     for node in parent.get_ancestors()):
            pieces += 1
        return finish(parent, name, *args, **kwargs)

    with patch.object(geometry, "finish", count_piece):
        game = Game(
            Path(__file__).resolve().parent,
            window_type="offscreen",
            settings_path=Path(temp.name) / "user_settings.json",
        )
    print(f"L1 static prop/trim pieces before batching: {pieces} (previously 812)")
    if all(m in game.house.models for m in ("wall", "floor", "doorway")):
        assert pieces >= 2000
    try:
        chase_fps = verify(game)
        audit_campaign(game)
        assert chase_fps >= 60, chase_fps
    finally:
        game.destroy()
        temp.cleanup()
