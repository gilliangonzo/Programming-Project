# Gingerbread House

Run the source game with Python on Windows after installing requirements.txt.

    python -m pip install -r requirements.txt
    python main.py

## Classroom demonstration

[Group report draft](GROUP_REPORT.md) · [Controls and win conditions](PLAYTEST.txt)

Run `python class_demo.py` for a short offscreen test, or `python main.py` for interactive play. A hosted Colab notebook can show a preview. Use a Windows computer for the interactive demo.

### Course concepts in the game

| Concept | Where to look | What to demonstrate |
|---|---|---|
| Conditionals | [Circuit.input](systems/circuit.py) | Mouse input, arrow keys, space and backspace take different branches. Out-of-range moves are ignored. |
| Loops | [Circuit.touch](systems/circuit.py) | Each step moves one contact closer to the target or exits on a fault. |
| Names and functions | [Snack.target and Snack.capture](systems/snack.py) | Target selection checks visibility. Capture changes the enemy list and creates the held model. |
| Classes | [Game](engine/game.py), [Round](systems/round.py), [Snack](systems/snack.py) | A level owns its snack interaction. The game routes Z to that instance. |
| Comments and readability | [Class demo](class_demo.py) | Function docstrings explain why the tests use isolated settings and simulated inputs. |

## Windows playtest build

Use 64-bit Python on Windows. The playtest was built with CPython 3.14 and PyInstaller 6.22.3.
From PowerShell in the project folder, install the build tools once.

    python -m pip install --target build/packager pyinstaller==6.22.3

## Releasing an update

Change VERSION in engine/version.py and describe the changes in CHANGELOG.md.
For example, use 0.1.2 for the next fix. Close the packaged game, then run
the following in the project folder.

    python build_windows.py

The build replaces dist/Gingerbread House and tests all three levels offscreen,
including the foyer escape. On success it prints the path of the new versioned
ZIP. Check VERSION.txt inside it before sharing. Older ZIPs may remain in dist.

For a manual update, players close the game, extract the new ZIP into a fresh
folder and run Gingerbread House.exe. Windows builds share settings and logs
under %LOCALAPPDATA%/Gingerbread House. An active run does not transfer.

For automatic updates through the itch app, use the same itch.io project and
Windows channel for every release. See [pushing builds with butler](https://itch.io/docs/butler/pushing.html)
and [itch app updates](https://itch.io/docs/itch/integrating/updates.html).
The build script only creates local files. Standalone ZIPs have no updater.
Test an extracted copy on a second Windows computer before a wider release.

## Sharing

Distribute the complete ZIP. Keep the _internal folder beside the executable.
The build is unsigned. Check the asset credits and redistribution permissions before sharing,
especially for the third-party sounds listed in assets/audio/foley/SOURCES.md.
Keep raw recordings, local settings and development files out of uploads.
See PLAYTEST.txt for controls and content notes.
