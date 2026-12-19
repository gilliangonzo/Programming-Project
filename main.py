from pathlib import Path

from engine.game import Game


def main():
    Game(Path(__file__).resolve().parent).run()


if __name__ == "__main__":
    main()
