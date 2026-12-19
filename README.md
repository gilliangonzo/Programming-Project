# Gingerbread House

Run the source game with Python on Windows after installing requirements.txt.

    python -m pip install -r requirements.txt
    python main.py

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
