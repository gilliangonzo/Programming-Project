"""Reproduce the Level 2 art review at the game's default resolution."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from panda3d.core import Filename, load_prc_file_data, ClockObject
from engine.game import Game

if __name__ == "__main__":
    load_prc_file_data("review","audio-library-name null")
    root = Path(__file__).resolve().parent
    output = root/"_tmp_renders"
    output.mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp:
        g = Game(root,window_type="offscreen",settings_path=Path(tmp)/"review.json")
        g.play(level=2)
        g.clock.set_mode(ClockObject.M_non_real_time)
        g.clock.set_dt(1/120)
        for _ in range(25):
            g.taskMgr.step()
        start = perf_counter()
        for _ in range(300):
            g.taskMgr.step()
        print("spawn FPS",300/(perf_counter()-start))
        for name,pose in [
            ("01_spawn_view",None),
            ("02_shed_and_sign",(-.25,5.7,-10,-2.5)),
            ("03_pine_cluster",(-1,4,-8,9)),
            ("04_generator_and_gate",(-6,-2,-22,9))]:
            if pose:
                x,y,a,b = pose
                g.player.body.set_pos(x,y,0)
                g.player.body.look_at(a,b,0)
                g.player.view.set_p(5 if name.startswith("03") else -4)
            g.yard.update(3)
            for _ in range(6):
                g.graphicsEngine.render_frame()
            assert g.win.save_screenshot(Filename.from_os_specific(str(output/(name+".png"))))
        g.destroy()
