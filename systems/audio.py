import logging
import wave
from random import uniform

import numpy as np
from panda3d.core import AudioManager, AudioSound, Datagram, Filename, MovieAudio

from systems.synth_audio import library

DOWNLOADS = {
    "ambience_drone": "freesound_community-creepy-ambien*.mp3",
    "footstep_wood": "dragon-studio-footsteps-on-wood*.mp3",
    "flashlight_click": "pantoman-flashlight-click*.mp3",
    "heartbeat": "soundreality-heart-beat*.mp3",
    "door_creak": "mixkit-creaky-door-open-195.wav",
    "door_slam": "mixkit-door-hard-shut-196.wav",
    "door_break": "mixkit-slamming-a-door-194.wav",
    "ornament_shatter": "mixkit-glass-break-with-hammer-thud*.wav",
    "slide_scrape": "sfxmint-chair-scrape-07.wav",
    "yob_step": "sfxmint-footsteps-single-21.wav",
    "jumpscare": "sfxmint-horror-stinger-74.wav",
}

# Target loudest 100 ms RMS in dBFS before listener distance and master volume.
LEVEL = {
    "ambience_drone": -30,
    "footstep_wood": -23,
    "flashlight_click": -25,
    "heartbeat": -24,
    "door_creak": -26,
    "door_slam": -17,
    "door_break": -15,
    "ornament_shatter": -19,
    "slide_scrape": -23,
    "yob_step": -17,
    "jumpscare": -12,
}


def loop_clip(samples, rate, heartbeat):
    # Crossfade tail into head, then wrap at adjacent samples in the original.
    # The heartbeat has a one-second pulse. Keep a whole number of beats.
    overlap = rate if heartbeat else 2 * rate
    trim = round(0.03 * rate) if heartbeat else round(0.06 * rate)
    samples = samples[trim:]
    if heartbeat:
        samples = samples[: len(samples) // rate * rate]
    else:
        samples = samples[:-trim]
    if len(samples) < 2 * overlap:
        raise ValueError("Recording too short to crossfade")
    blend = np.linspace(0, 1, overlap, dtype=np.float32)[:, None]
    if heartbeat:
        seam = samples[-overlap:] * (1 - blend) + samples[:overlap] * blend
    else:
        seam = samples[-overlap:] * np.sqrt(1 - blend) + samples[:overlap] * np.sqrt(blend)
    return np.concatenate((samples[overlap:-overlap], seam))


def single_steps(samples, rate):
    # Select distinct impacts by 5 ms energy, suppressing each impact's tail.
    block = rate // 200
    energy = np.mean(samples[: len(samples) // block * block].reshape(-1, block) ** 2, axis=1)
    for _ in range(4):
        peak = int(energy.argmax())
        if energy[peak] <= 0:
            raise ValueError("Missing step transient")
        start = max(0, peak * block - round(0.026 * rate))
        step = samples[start : start + round(0.14 * rate)].copy()
        attack, release = round(0.003 * rate), round(0.036 * rate)
        step[:attack, 0] *= np.linspace(0, 1, attack)
        step[-release:, 0] *= np.linspace(1, 0, release)
        energy[max(0, peak - 65) : peak + 66] = 0
        yield step


def prepare(name, source):
    cache = source.parent / "_cache"
    cache.mkdir(exist_ok=True)
    stamp = source.stat()
    key = f"{source.stem}-v1-{stamp.st_mtime_ns}-{stamp.st_size}"
    paths = [cache / f"{key}-{i + 1}.wav" for i in range(4 if name == "footstep_wood" else 1)]
    if all(path.is_file() for path in paths):
        return paths
    cursor = MovieAudio.get(Filename.from_os_specific(str(source.resolve()))).open()
    if not cursor or not 0 < cursor.length() < 180:
        raise ValueError("Invalid audio stream")
    rate = cursor.audio_rate()
    data = Datagram()
    cursor.read_samples(round(cursor.length() * rate), data)
    samples = np.frombuffer(data.get_message(), dtype="<i2").astype(np.float32)
    samples = samples.reshape(-1, cursor.audio_channels()) / 32768
    if name != "ambience_drone":
        samples = samples.mean(axis=1, keepdims=True)
    if name in ("heartbeat", "ambience_drone"):
        samples = loop_clip(samples, rate, name == "heartbeat")
    elif name == "flashlight_click":
        # Skip the quiet lead-in without cutting the switch transient.
        start = max(0, int(abs(samples[:, 0]).argmax()) - round(0.04 * rate))
        samples = samples[start:].copy()
        samples[: rate // 200, 0] *= np.linspace(0, 1, rate // 200)
    clips = single_steps(samples, rate) if name == "footstep_wood" else [samples]
    for path, clip in zip(paths, clips, strict=True):
        n = min(rate // 10, len(clip))
        power = np.cumsum(np.r_[0.0, (clip**2).mean(axis=1)], dtype=float)
        loudest = np.sqrt((power[n:] - power[:-n]).max() / n)
        if loudest <= 0:
            raise ValueError("Silent recording")
        gain = min(10 ** (LEVEL[name] / 20) / loudest, 0.89 / abs(clip).max())
        temp = path.with_suffix(".tmp")
        with wave.open(str(temp), "wb") as wav:
            wav.setparams((clip.shape[1], 2, rate, len(clip), "NONE", ""))
            wav.writeframes(np.rint(clip * (32767 * gain)).astype("<i2").tobytes())
        temp.replace(path)
    return paths


GAIN = {
    "ambience_drone": 0.26,
    "footstep_wood": 0.42,
    "gingerbread_step": 0.35,
    "gift_pulse": 0.22,
    "yob_jingle": 0.13,
    "gingerbread_screech": 0.60,
    "steam_vent": 0.49,
    "heartbeat": 0.48,
    "door_creak": 0.23,
    "house_creak": 0.18,
    "exit_alarm": 0.48,
    "flashlight_click": 0.37,
    "task_tick": 0.54,
    "jumpscare": 0.79,
}
STEP_PITCH = {
    "footstep_wood": (0.91, 1.1),
    "yob_step": (0.91, 1.1),
    "gingerbread_step": (0.92, 1.08),
}


DRIVER_ERRORS = (AttributeError, OSError, TypeError, RuntimeError, AssertionError, ValueError)


class Audio:
    def __init__(self, base, directory):
        self.base = base
        self.paths = dict(library(directory))
        self.downloads = {}
        self.steps = []
        self.step_index = 0
        for name, pattern in DOWNLOADS.items():
            source = next(iter(sorted(directory.glob(pattern))), None)
            if source is None:
                continue
            try:
                clips = prepare(name, source)
            except DRIVER_ERRORS as error:
                logging.getLogger(__name__).warning("Using fallback for %s: %s", source, error)
                continue
            self.downloads[name] = source
            self.paths[name] = clips[0]
            if name == "footstep_wood":
                self.steps = clips
        self.sounds = {}
        self.volumes = {}
        self.loop_keys = set()
        self.paused_loops = {}
        for fallback in (False, True):
            keys = sorted(name for name, path in self.paths.items()
                          if (path.parent.name == "_synth") == fallback)
            print(f"SFX {'_synth/' if fallback else 'custom'}: {', '.join(keys)}")
        self.pan = True
        self.sfx = 1.0

    def mix(self, name, source, sound, volume=1):
        gain = 1.0 if name in self.downloads else GAIN.get(name, 0.93)
        if source is not None:
            offset = source.get_pos(self.base.camera)
            d = offset.length()
            gain /= 1 + 0.048 * d * d
            if self.pan:
                try:
                    sound.set_balance(max(-1, min(1, offset.x / max(1, d))))
                except DRIVER_ERRORS:
                    self.pan = False
        sound.set_volume(gain * volume * (1 if name == "ambience_drone" else self.sfx))

    def play(self, name, source=None, loop=False, *, volume=1, pitch=None):
        if name not in self.paths or not self.base.sfxManagerList:
            return
        path = self.paths[name]
        if name == "footstep_wood" and self.steps:
            path = self.steps[self.step_index]
            self.step_index = (self.step_index + 1) % len(self.steps)
        key = (name, source, path)
        try:
            if key not in self.sounds:
                filename = Filename.from_os_specific(str(path))
                if loop:
                    # Keep loops in OpenAL buffers to avoid streaming seek gaps.
                    self.sounds[key] = self.base.sfxManagerList[0].get_sound(
                        filename, False, AudioManager.SM_sample
                    )
                else:
                    self.sounds[key] = self.base.loader.load_sfx(filename)
            sound = self.sounds[key]
            self.volumes[key] = volume
            sound.set_loop(loop)
            if loop:
                self.loop_keys.add(key)
            else:
                self.loop_keys.discard(key)
            if pitch is not None or name == 'yob_jingle':
                sound.set_play_rate(pitch or 1)
            elif name in STEP_PITCH:
                sound.set_play_rate(uniform(*STEP_PITCH[name]))
            self.mix(name, source, sound, volume)
            sound.play()
        except DRIVER_ERRORS as error:
            logging.getLogger(__name__).warning("Skipping %s: %s", name, error)
            self.paths.pop(name, None)
            self.sounds.pop(key, None)
            self.volumes.pop(key, None)
            self.loop_keys.discard(key)

    def set_sfx_volume(self, value):
        self.sfx = value
        self.update(refresh_all=True)

    def update(self, *, refresh_all=False):
        for key, sound in self.sounds.items():
            name, source, _ = key
            try:
                if (refresh_all or source is not None) and sound.status() == AudioSound.PLAYING:
                    self.mix(name, source, sound, self.volumes[key])
            except DRIVER_ERRORS:
                logging.getLogger(__name__).debug("Audio driver unavailable", exc_info=True)

    def duck_loops(self, fraction):
        for key, sound in self.sounds.items():
            name, source, _ = key
            try:
                if sound.get_loop():
                    self.mix(name, source, sound, self.volumes[key] * fraction)
            except DRIVER_ERRORS:
                logging.getLogger(__name__).debug("Audio driver unavailable", exc_info=True)

    def pause_loops(self):
        for key in self.loop_keys:
            if key in self.paused_loops:
                continue
            try:
                sound = self.sounds[key]
                self.paused_loops[key] = sound.get_time()
                sound.stop()
            except DRIVER_ERRORS:
                logging.getLogger(__name__).debug("Audio driver unavailable", exc_info=True)

    def resume_loops(self):
        for key, time in self.paused_loops.items():
            try:
                sound = self.sounds[key]
                sound.set_time(time)
                name, source, _ = key
                self.mix(name, source, sound, self.volumes[key])
                sound.play()
            except DRIVER_ERRORS:
                logging.getLogger(__name__).debug("Audio driver unavailable", exc_info=True)
        self.paused_loops.clear()

    def stop(self, name=None):
        for key in tuple(self.loop_keys):
            if name is None or key[0] == name:
                self.loop_keys.remove(key)
                self.paused_loops.pop(key, None)
        for (effect, _, _), sound in self.sounds.items():
            if name is None or effect == name:
                try:
                    sound.stop()
                except DRIVER_ERRORS:
                    logging.getLogger(__name__).debug("Audio driver unavailable", exc_info=True)
