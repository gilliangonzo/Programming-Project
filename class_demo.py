"""Run a repeatable classroom smoke test without opening a window or changing saves."""

from pathlib import Path
from tempfile import TemporaryDirectory

from panda3d.core import ClockObject, load_prc_file_data

from engine.game import Game
from verify import check_report_and_settings, check_wiring_shortcuts


def check_cookie(game):
    """Place one stunned guard in reach to test a missed input and a slow frame."""
    stage = game.round
    player = game.player
    guard = stage.enemies[1]
    guard.node.set_pos(
        player.body.get_pos() + player.body.get_quat().get_forward() * 1.2
    )
    guard.stun = 2
    player.hp = 1
    player.stamina = 0.3
    game.messenger.send("z")
    assert guard not in stage.active and stage.snack.root is not None
    game.messenger.send("z")
    assert stage.snack.bite is None, "An immediate second press should be ignored"
    stage.snack.update(0.4)
    game.messenger.send("z")
    stage.snack.update(0.5)
    assert player.hp == 1, "Only the second bite should restore health"
    stage.snack.update(0.85)
    assert player.hp == 2 and player.stamina == 1
    assert stage.snack.root is None
    print("PASS - pickup, accidental double press, two bites and cleanup")


def run_demo():
    """Exercise the actual game classes together using a temporary player profile."""
    check_wiring_shortcuts()
    check_report_and_settings()
    load_prc_file_data("demo", "audio-library-name null\nsync-video false")
    with TemporaryDirectory() as profile:
        game = Game(
            Path(__file__).resolve().parent,
            window_type="offscreen",
            settings_path=Path(profile) / "settings.json",
        )
        try:
            game.clock.set_mode(ClockObject.M_non_real_time)
            game.clock.set_dt(1 / 30)
            for level in (1, 2, 3):
                game.play(level=level)
                game.taskMgr.step()
                assert game.state == "PLAYING" and game.round.yob.visual.actor
                assert all(path.is_file() for path in game.round.audio.paths.values())
                print(f"PASS - level {level} loaded")
                if level == 1:
                    check_cookie(game)
        finally:
            game.destroy()


if __name__ == "__main__":
    run_demo()
