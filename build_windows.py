"""Build the 64-bit Windows playtest with Python and PyInstaller installed."""
from importlib import metadata
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys

import panda3d
from systems.audio import Audio, DOWNLOADS
from engine.version import VERSION

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build" / "windows"
NAME = "Gingerbread House"
GAME = ROOT / "dist" / NAME


def make_bank():
    source = Audio(None, ROOT / "assets/audio")
    assert set(DOWNLOADS) <= source.downloads.keys()
    directory = BUILD / "audio"
    directory.mkdir(parents=True, exist_ok=True)
    files = {}

    def add(path):
        if path not in files:
            assert path.suffix == ".wav"
            files[path] = f"clip{len(files):03}.wav"
            shutil.copyfile(path, directory / files[path])
        return files[path]

    bank = {key: {k: add(v) for k,v in getattr(source,key).items()}
            for key in ("paths", "filtered", "behind_door")}
    bank["variants"] = {k: list(map(add, paths)) for k, paths in source.variants.items()}
    bank["steps"] = list(map(add, source.steps))
    bank["downloads"] = list(source.downloads)
    (directory / "bank.json").write_text(json.dumps(bank), encoding="utf8")
    return [(directory / name,"assets/audio") for name in [*files.values(), "bank.json"]]


def build():
    os.chdir(ROOT)
    data = make_bank()
    for folder, pattern in (("world","*.json"), ("assets/models","**/*.glb"),
                            ("assets/textures","**/*.png")):
        data.extend((file,file.parent) for file in Path(folder).glob(pattern))
    libs = Path(panda3d.__file__).parent
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir",
            "--windowed", "--noupx", "--name", NAME, "--specpath", str(BUILD),
            "--workpath", str(BUILD/"temp"), "--distpath", str(GAME.parent),
            "--collect-data", "simplepbr", "--hidden-import", "panda3d.direct",
            "--copy-metadata", "panda3d-simplepbr", "--copy-metadata", "panda3d-gltf"]
    for file, dest in data:
        args.extend(["--add-data", f"{file.resolve()};{dest}"])
    for lib in ("libpandagl.dll", "libp3openal_audio.dll", "libp3windisplay.dll"):
        args.extend(["--add-binary", f"{libs/lib};panda3d"])
    env = os.environ.copy()
    if (ROOT/"build/packager/PyInstaller").is_dir():
        env["PYTHONPATH"] = str(ROOT/"build/packager")
    subprocess.run(args+[str(ROOT/"windows_game.py")],check=True,env=env)
    licenses = GAME / "Licenses"
    licenses.mkdir(exist_ok=True)
    shutil.copyfile(Path(sys.base_prefix)/"LICENSE.txt",licenses/"Python.txt")
    for dist in ("panda3d","panda3d-gltf","panda3d-simplepbr","numpy"):
        distribution = metadata.distribution(dist)
        with (licenses/(dist+".txt")).open("w",encoding="utf8") as out:
            for file in distribution.files:
                if file.name.lower().startswith(("license","copying")):
                    out.write(str(file)+"\n"+file.locate().read_text(encoding="utf8",errors="replace")+"\n")
    shutil.copyfile("assets/audio/foley/SOURCES.md",licenses/"Audio.md")
    shutil.copyfile("PLAYTEST.txt",GAME/"READ ME.txt")
    shutil.copyfile("CHANGELOG.md",GAME/"Updates.md")
    subprocess.run([str(GAME/(NAME+".exe")), "--smoke-test"],cwd=GAME,check=True,timeout=240)
    (GAME/"VERSION.txt").write_text(VERSION+"\n",encoding="ascii")
    stem = f"Gingerbread-House-v{VERSION}-Windows-x64"
    archive = Path(shutil.make_archive(str(BUILD/stem),"zip",GAME.parent,NAME))
    destination = GAME.parent / archive.name
    archive.replace(destination)
    print(destination)


if __name__ == "__main__":
    build()
