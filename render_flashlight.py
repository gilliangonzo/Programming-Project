"""Offscreen flashlight review, using isolated settings and the real gameplay loop."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from panda3d.core import ClockObject, Filename, load_prc_file_data
from engine.game import Game
from entities.characters import Nick, Paul


def review(g, output):
    p = g.player
    g.clock.set_mode(ClockObject.M_non_real_time)
    g.clock.set_dt(1/120)
    for name, level, actor, pose in (
        ("01_l2_open_snow", 2, Nick, (4, 2, 90, -9)),
        ("02_wall_closeup", 2, Nick, (-11.40, -14.52, 90, -6)),
        ("03_l1_hallway", 1, Nick, (14, 9.5, 0, -7)),
        ("04_sprint_and_paul", 2, Paul, (2, 3, 83, -6)),
    ):
        actor().apply_to_player(p)
        g.play(level=level)
        x, y, h, pitch = pose
        p.body.set_pos_hpr(x, y, 0, h, 0, 0)
        p.pitch = pitch
        p.view.set_p(pitch)
        for _ in range(36):
            g.taskMgr.step()
        if name.startswith(("01","03")):
            g.toggle_stats()
            for _ in range(32):
                g.taskMgr.step()
            print(g.stats.node().get_text().splitlines()[-1])
            g.toggle_stats()
            start = perf_counter()
            for _ in range(300):
                g.taskMgr.step()
            ms = (perf_counter()-start)*1000/300
            geoms = sum(n.node().get_num_geoms() for n in p.hand.node.find_all_matches("**/+GeomNode")
                        if not n.is_hidden())
            print(f"L{level} {1000/ms:.1f} FPS {ms:.2f} ms, {geoms} hand Geoms, "
                  f"{g.lighting.active_count()} lights", g.state)
        if actor is Paul:
            for i in range(25):
                p.move(1/120, 0, 1, sprint=True, crouch=False)
                p.hand.update(1/120, p, 0, True, g.camLens)
                g.lighting.update(1/120, p.motion)
        for _ in range(4):
            g.graphicsEngine.render_frame()
        path = Filename.from_os_specific(str(output / (name + ".png")))
        assert g.win.save_screenshot(path)
        if name.startswith("02"):
            assert g.lighting.close > .7
    check_voltage(g)


def check_voltage(g):
    p, lights = g.player, g.lighting

    def readings():
        return (lights.flashlight.node().get_color().x, lights.cone.get_color_scale().w,
                p.hand.halo.get_color().w, p.hand.glass[0].get_emission().x)

    g.play(level=2)
    g.taskMgr.step()
    normal = readings()
    g.messenger.send("f")
    assert not any(readings())
    g.messenger.send("v")
    g.taskMgr.step()
    assert p.flash and all(a > b for a,b in zip(readings(),normal))
    for _ in range(40):
        g.taskMgr.step()
    p.charge = .08
    g.taskMgr.step()
    assert all(0 < a < b for a,b in zip(readings(),normal))
    print("PASS toggle, Paul's burst and low battery across spotlight, haze, halo and glass")


if __name__ == "__main__":
    load_prc_file_data("review","audio-library-name null\nsync-video false")
    root = Path(__file__).resolve().parent
    output = root / "_tmp_renders"
    output.mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp:
        game = Game(root, window_type="offscreen", settings_path=Path(tmp)/"review.json")
        try:
            review(game, output)
        finally:
            game.destroy()
