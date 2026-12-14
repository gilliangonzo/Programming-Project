"""Run python verify.py for a windowless gameplay and rendering smoke test."""

import json
import struct
import wave
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from panda3d.core import load_prc_file_data

from engine.game import Game
from entities.gingerbread import Gingerbread
from entities.yob import Yob
from graphics.textures import surfaces
from systems.navigation import clear_view
from systems.synth_audio import DURATIONS, RATE, library
from world.level import MODULES, Floor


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
    print("PASS: 9 PBR maps, 11 WAVs and custom audio override")


def check_models(g):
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
        for name in (*MODULES.values(), "the_yob.glb", "gingerbread_henchman.glb"):
            (directory / name).write_bytes(glb)
        floor = Floor(g.render, Path(__file__).parent / "world/floor1_grid.json", directory)
        try:
            assert floor.models.keys() == MODULES.keys(), floor.models.keys()
            for cls in (Gingerbread, Yob):
                enemy = cls(floor, directory, g.round.points)
                assert not hasattr(enemy, "rig") and enemy.node.get_tight_bounds()
        finally:
            floor.root.remove_node()
    print("PASS: temporary GLB overrides for architecture, props and enemies")


def verify(g):
    r, p, f = g.round, g.player, g.floor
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
    assert not clear_view(f.collision.bounds, (3, 1, 0.75), (5, 1, 1.65))
    assert clear_view(f.collision.bounds, (3, 2, 0.75), (5, 2, 1.65))
    assert not clear_view(f.collision.bounds, (6, 0.85, 0.75), (6, 0.85, 1.65))
    print("PASS: one shadow caster, F, wall/door & table LOS")
    assert len(r.active) == 1 and r.yob.node.is_hidden()
    cookie = r.active[0]
    assert [
        cookie.sight_range(a, b) for a, b in [(True, False), (False, False), (False, True)]
    ] == [10.5, 5.5, 3.5]
    cookie.node.set_pos(3.17, 2, 0)
    cookie.node.look_at(2.6, 2, 0)
    for _ in range(10):
        r.update(0.05, False)
    assert p.hp == 2
    r.update(0.05, False)
    assert p.hp == 1 and cookie.stun == 3 and p.burst == 1.4
    cookie.reset()
    p.safe_time = 24.99
    r.update(0.05, False)
    assert p.hp == 2
    cookie.state = "SEARCH"
    cookie.search = 0.01
    cookie.update(0.02, p, None, [], r.audio)
    assert cookie.state == "PATROL" and cookie.target[1] > 4
    print("PASS: 0.55s reaction, damage, recovery and anti-camping")
    r.update(0.01, True)
    assert r.ornaments.held == 1
    g.messenger.send("q")
    for _ in range(100):
        r.ornaments.update(0.02)
        if r.noise.events:
            break
    assert r.noise.events[-1][1] == 14 and r.ornaments.bursts
    cookie.update(0.01, p, None, r.noise.events, r.audio)
    assert cookie.lure > 0
    print("PASS: pickup, throw, impact, 14m lure")
    for cycle in range(3):
        for index, (task, x, y) in enumerate(
            [("T1", 15.2, 1.7), ("T2", 19, 2.9), ("T3", 11.8, 6)], 1
        ):
            p.body.set_pos(x, y, 0)
            for _ in range(20):
                r.tasks.update(0.05, p, True)
            r.tasks.update(0.05, p, False)
            assert abs(r.tasks.saved[task] - 1) < 1e-6
            for _ in range(39):
                r.tasks.update(0.05, p, True)
            r.update(0.05, True)
            assert r.stage == index and len(r.active) == min(3, index + 1)
            if index == 1:
                assert (
                    dist(r.yob.node.get_pos().xy, (x, y))
                    >= max(dist(w, (x, y)) for w in r.points) - 0.1
                )
        assert r.tasks.unlocked and f.exit_panel.is_hidden()
        if cycle == 0:
            p.body.set_pos(2.6, 2, 0)
            start = perf_counter()
            for _ in range(300):
                g.taskMgr.step()
            fps = 300 / (perf_counter() - start)
            assert not r.finished
            print(
                g.win.gsg.driver_renderer,
                g.win.get_x_size(),
                g.win.get_y_size(),
                round(fps, 1),
                "FPS (300 offscreen frames)",
            )
        if cycle % 2:
            r.yob.node.set_pos(11.8, 5.5, 0)
            r.update(0.01, False)
            assert r.finished
        else:
            p.body.set_pos(0.45, 2, 0)
            r.update(0.01, False)
            assert r.finished
        g.lighting.toggle_flashlight()
        g.messenger.send("r")
        assert not r.finished and len(r.active) == 1 and not r.tasks.saved and not r.tasks.unlocked
        assert counts() == baseline, (baseline, counts())
        assert g.render.has_light(spot)
    print(
        "PASS: all tasks resume, escalation, unlock, escape, Yob kill and 3 R resets with stable node/light/collision counts"
    )


if __name__ == "__main__":
    check_assets()
    load_prc_file_data("verify", "audio-library-name null\nsync-video false")
    game = Game(Path(__file__).resolve().parent, window_type="offscreen")
    try:
        verify(game)
    finally:
        game.destroy()
