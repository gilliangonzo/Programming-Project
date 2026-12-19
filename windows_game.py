"""Windowed distribution entry point. Keep user files outside the install folder."""
import os
import sys
import traceback
from pathlib import Path


def run():
    root = Path(__file__).resolve().parent
    profile = Path(os.environ["LOCALAPPDATA"]) / "Gingerbread House"
    profile.mkdir(parents=True, exist_ok=True)
    test = "--smoke-test" in sys.argv
    with (profile / ("test.log" if test else "game.log")).open("w", encoding="utf8", buffering=1) as log:
        sys.stdout = sys.stderr = log
        try:
            from panda3d.core import Filename, load_prc_file_data
            plugins = Filename.from_os_specific(str(root / "panda3d"))
            load_prc_file_data("release", f"plugin-path {plugins}\nload-display pandagl\naudio-library-name p3openal_audio\n")
            from engine.game import Game
            game = Game(root, window_type="offscreen" if test else None,
                        settings_path=profile / ("test.json" if test else "settings.json"))
            if not test:
                game.run()
                return
            for level in (1, 2, 3):
                game.play(level=level)
                game.taskMgr.step()
                game.graphicsEngine.render_frame()
                audio = game.round.audio
                assert game.state == "PLAYING" and game.round.yob.visual.actor
                assert all(p.is_file() for p in audio.paths.values())
                assert f"carol_{level}" in audio.paths
                print("Level loaded", level, len(audio.paths))
                if level == 1:
                    # Exercise the exit in the packaged build, including stun recovery.
                    r = game.round
                    r.tasks.done = {anchor["id"] for anchor in r.tasks.anchors}
                    r.tasks.unlock((12,4))
                    r.ornaments.held = 0
                    r.update(.01,False)
                    assert r.ornaments.held and r.yob.guard
                    game.player.body.set_pos_hpr(12,2,0,90,0,0)
                    game.player.view.set_p(-8)
                    game.toss()
                    stunned = False
                    for _ in range(130):
                        r.update(.05,False)
                        stunned |= r.yob.stun > 0
                        if r.yob.door_clear:
                            break
                    assert stunned and r.yob.door_clear
                    game.player.body.set_pos(8.55,2,0)
                    r.update(.05,False)
                    assert game.state == "ESCAPING"
                    print("Foyer escape passed")
            game.destroy()
            print("PASS")
        except Exception:
            traceback.print_exc()
            if not test:
                import ctypes
                ctypes.windll.user32.MessageBoxW(0, f"Could not run Gingerbread House. See {log.name}", "Gingerbread House", 16)
            raise SystemExit(1)


if __name__ == "__main__":
    run()
