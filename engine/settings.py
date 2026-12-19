import json

from entities.characters import CHARACTER_CLASSES
import logging
from math import isfinite

PRESETS = {"LOW": (512, 0, 36, 6), "MEDIUM": (512, 0, 36, 12), "HIGH": (1024, 2, 38, 20)}
RANGES = {"sensitivity": (0.2, 2.5), "volume": (0, 1), "fov": (65, 95)}
DEFAULTS = {"sensitivity": 1.0, "volume": 1.0, "fov": 78, "quality": "MEDIUM", "fps": False}
RANGES.update(sfx=(0, 1), brightness=(0.5, 1.6))
RANGES.update(music=(0,1),voice=(0,1),ambience=(0,1),scares=(0,1),shake=(0,1),
              text_speed=(.75,1.8),text_size=(.85,1.2))
DEFAULTS.update(music=1.,voice=1.,ambience=1.,scares=1.,shake=1.,text_speed=1.,
                text_size=1.,invert=False,reduce_flash=False)
FRAME_MODES = ("UNCAPPED",) + tuple(f"{rate} FPS" for rate in (30,60,75,90,120,144,165,180,240,360))
DEFAULTS.update(vsync=False,frame_mode="UNCAPPED", selected_character="Paul", sfx=1.0, brightness=1.0, fullscreen=False)


def load(path):
    settings = DEFAULTS.copy()
    try:
        data = json.loads(path.read_text(encoding="utf8"))
    except (OSError, ValueError):
        return settings
    if isinstance(data, dict):
        if data.get("selected_character") == "Tnick":
            data["selected_character"] = "Nick"
        if data.get("selected_character") in [cls.name for cls in CHARACTER_CLASSES]:
            settings["selected_character"] = data["selected_character"]
        for key, (lo, hi) in RANGES.items():
            value = data.get(key)
            if type(value) in (int, float) and lo <= value <= hi and isfinite(value):
                settings[key] = value
        if data.get("quality") in tuple(PRESETS):
            settings["quality"] = data["quality"]
        if data.get("frame_mode") == "V-SYNC":
            settings["vsync"] = True
        elif data.get("frame_mode") in FRAME_MODES:
            settings["frame_mode"] = data["frame_mode"]
        for key in ("fps", "fullscreen", "vsync","invert","reduce_flash"):
            if isinstance(data.get(key), bool):
                settings[key] = data[key]
    return settings


def save(path, settings):
    try:
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf8")
        temp.replace(path)
    except OSError as error:
        logging.getLogger(__name__).warning("Could not save preferences: %s", error)
