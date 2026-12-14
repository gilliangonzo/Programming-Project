import logging

from direct.showbase.Audio3DManager import Audio3DManager
from panda3d.core import Filename


class Audio:
    def __init__(self, base, directory):
        self.sounds = {}
        self.paths = {}
        self.manager = None
        for name in ("footsteps", "yob_steps", "gingerbread_taps", "task_hum",
                     "exit_alarm", "jumpscare"):
            for suffix in (".ogg", ".wav"):
                path = directory / (name + suffix)
                if path.is_file():
                    self.paths[name] = Filename.from_os_specific(str(path)).get_fullpath()
                    break
        if self.paths and base.sfxManagerList:
            self.manager = Audio3DManager(base.sfxManagerList[0], base.camera, base.render)

    def play(self, name, source, loop=False):
        if not self.manager or name not in self.paths:
            return
        key = (name, source)
        try:
            if key not in self.sounds:
                sound = self.manager.loadSfx(self.paths[name])
                self.manager.attachSoundToObject(sound, source)
                sound.set_loop(loop)
                self.sounds[key] = sound
            self.sounds[key].play()
        except Exception as error:
            logging.warning("Skipping %s: %s", name, error)
            self.paths.pop(name, None)

    def stop(self, name=None):
        for (effect, _), sound in self.sounds.items():
            if name is None or effect == name:
                sound.stop()
