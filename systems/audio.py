import logging
from random import uniform

from panda3d.core import AudioSound, Filename

from systems.synth_audio import library

GAIN = {
    "ambience_drone": 0.26,
    "footstep_wood": 0.42,
    "heartbeat": 0.48,
    "exit_alarm": 0.48,
    "flashlight_click": 0.37,
    "task_tick": 0.54,
    "jumpscare": 0.79,
}
STEPS = {"footstep_wood", "yob_step", "gingerbread_step"}


DRIVER_ERRORS = (AttributeError, OSError, TypeError, RuntimeError, AssertionError, ValueError)


class Audio:
    def __init__(self, base, directory):
        self.base = base
        self.paths = dict(library(directory))
        self.sounds = {}
        self.pan = True

    def mix(self, name, source, sound):
        gain = GAIN.get(name, 0.93)
        if source is not None:
            offset = source.get_pos(self.base.camera)
            d = offset.length()
            gain /= 1 + 0.048 * d * d
            if self.pan:
                try:
                    sound.set_balance(max(-1, min(1, offset.x / max(1, d))))
                except DRIVER_ERRORS:
                    self.pan = False
        sound.set_volume(gain)

    def play(self, name, source=None, loop=False):
        if name not in self.paths or not self.base.sfxManagerList:
            return
        key = (name, source)
        try:
            if key not in self.sounds:
                self.sounds[key] = self.base.loader.load_sfx(
                    Filename.from_os_specific(str(self.paths[name]))
                )
            sound = self.sounds[key]
            sound.set_loop(loop)
            if name in STEPS:
                sound.set_play_rate(uniform(0.91, 1.1))
            self.mix(name, source, sound)
            sound.play()
        except DRIVER_ERRORS as error:
            logging.getLogger(__name__).warning("Skipping %s: %s", name, error)
            self.paths.pop(name, None)
            self.sounds.pop(key, None)

    def update(self):
        for (name, source), sound in self.sounds.items():
            try:
                if source is not None and sound.status() == AudioSound.PLAYING:
                    self.mix(name, source, sound)
            except DRIVER_ERRORS:
                logging.getLogger(__name__).debug("Audio driver unavailable", exc_info=True)

    def stop(self, name=None):
        for (effect, _), sound in self.sounds.items():
            if name is None or effect == name:
                try:
                    sound.stop()
                except DRIVER_ERRORS:
                    logging.getLogger(__name__).debug("Audio driver unavailable", exc_info=True)
