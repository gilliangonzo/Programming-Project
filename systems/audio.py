import logging
from math import exp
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
    "yob_growl": 0.36,
    "paper_call": .28,
    "paper_release": .38,
    "heavy_boot": .68,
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

# Keep the puzzle and the heartbeat intelligible even at peak danger.
CLEAR = {"heartbeat", "task_tick", "task_complete", "sabotage_zap", "jumpscare"}


def low_pass(path, cache):
    """Cache a zero-delay, low-pass copy for backends without live audio filters."""
    stamp = path.stat().st_mtime_ns
    target = cache / f"{path.stem}-low-{stamp}.wav"
    if target.is_file():
        return target
    with wave.open(str(path), "rb") as wav:
        if wav.getsampwidth() != 2:
            raise ValueError("Expected 16-bit PCM")
        params = wav.getparams()
        data = np.frombuffer(wav.readframes(params.nframes), "<i2").reshape(-1, params.nchannels)
    # Two symmetric box passes, about -3 dB at 300 Hz. Wrap at loop seams.
    half = max(1,round(params.framerate*.00053))
    for _ in range(2):
        padded = np.pad(data, ((half+1,half),(0,0)), mode="wrap")
        total = padded.cumsum(axis=0,dtype=np.float64)
        n = 2*half+1
        data = (total[n:]-total[:-n])/n
    cache.mkdir(exist_ok=True)
    temp = target.with_suffix(".tmp")
    with wave.open(str(temp),"wb") as wav:
        wav.setparams(params)
        wav.writeframes(np.rint(data).astype("<i2").tobytes())
    temp.replace(target)
    return target


class Audio:
    def __init__(self, base, directory):
        self.base = base
        if (directory/"bank.json").is_file():
            import json
            bank = json.loads((directory/"bank.json").read_text(encoding="utf8"))
            self.paths = {k: directory/v for k,v in bank["paths"].items()}
            self.downloads = {k: self.paths[k] for k in bank["downloads"]}
            self.steps = [directory/v for v in bank["steps"]]
            self.variants = {k: [directory/v for v in files] for k,files in bank["variants"].items()}
            self.filtered = {k: directory/v for k,v in bank["filtered"].items()}
            self.behind_door = {k: directory/v for k,v in bank["behind_door"].items()}
        else:
            self.prepare_sources(directory)
        self.variant_index = dict.fromkeys(self.variants, 0)
        self.dialogue_line = self.voice = None
        self.step_index = 0
        self.wet_keys = set()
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
        self.pressure = self.pulse = 0.

    def prepare_sources(self, directory):
        self.paths = dict(library(directory))
        foley = directory / "foley"
        self.variants = {name: tuple(sorted(foley.glob(name+"*.wav")))
                         for name in ("heavy_boot", "snow_step")}
        self.downloads = {}
        self.steps = []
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
        for name, clips in self.variants.items():
            if clips:
                self.paths[name] = clips[0]
        for clip in foley.glob("*.wav"):
            if not clip.stem.startswith(("snow_step", "heavy_boot")):
                self.paths[clip.stem] = clip
        from systems.winter_audio import install
        try:
            install(directory, self.paths)
        except (*DRIVER_ERRORS, wave.Error, EOFError, ValueError) as error:
            logging.getLogger(__name__).warning("Winter mix unavailable, keeping existing audio: %s", error)
        self.filtered = {}
        self.behind_door = {}
        for name in ("yob_step","yob_jingle","yob_growl","gingerbread_step","pant","knock"):
            try:
                self.behind_door[name] = low_pass(self.paths[name],directory/"_cache")
            except (*DRIVER_ERRORS, wave.Error, EOFError, KeyError):
                logging.getLogger(__name__).debug("Door filter unavailable for %s", name)
        for name in ("ambience_drone","exit_alarm","night_wind"):
            try:
                self.filtered[name] = low_pass(self.paths[name], directory / "_cache")
            except (*DRIVER_ERRORS, wave.Error, EOFError) as error:
                logging.getLogger(__name__).warning("Using volume fade for %s: %s", name, error)

    def mix(self, name, source, sound, volume=1, wet=False):
        gain = 1.0 if name in self.downloads else GAIN.get(name, 0.93)
        if name == "heartbeat":
            gain *= min(1, self.pressure*2.5)*(.67+.33*self.pressure)
            sound.set_play_rate(.98+.58*self.pressure)
        elif wet:
            gain *= .52*self.pressure
        elif name in self.filtered:
            gain *= 1-.98*self.pressure
        elif name not in CLEAR:
            gain *= 1-(.38 if name in ("heavy_boot","yob_step") else .78)*self.pressure
        if source is not None:
            offset = source.get_pos(self.base.camera)
            d = offset.length()
            gain /= 1 + 0.048 * d * d
            if d > 1 and hasattr(self.base, "floor") and self.base.floor.doors:
                floor = self.base.floor
                a, b = self.base.camera.get_pos(floor.root), source.get_pos(floor.root)
                if any(door.node != source and door.occludes(a, b) for door in floor.doors):
                    gain *= .32
            if self.pan:
                try:
                    sound.set_balance(max(-1, min(1, offset.x / max(1, d))))
                except DRIVER_ERRORS:
                    self.pan = False
        settings = getattr(self.base,"settings",{})
        bus = ("voice" if name.startswith("voice") else "music" if name.startswith("carol_")
               else "ambience" if name in ("ambience_drone","night_wind","house_creak","tape_hiss")
               else "scares" if name in ("jumpscare","snarl","gingerbread_screech") else "sfx")
        sound.set_volume(gain * volume * (self.sfx if bus=="sfx" else settings.get(bus,1)))

    def play(self, name, source=None, loop=False, *, volume=1, pitch=None):
        if name not in self.paths or not self.base.sfxManagerList:
            return
        path = self.paths[name]
        if source is not None and name in self.behind_door and hasattr(self.base,"floor"):
            floor = self.base.floor
            if floor.doors:
                a, b = self.base.camera.get_pos(floor.root),source.get_pos(floor.root)
                if any(door.node!=source and door.occludes(a,b) for door in floor.doors):
                    path = self.behind_door[name]
        if self.variants.get(name):
            clips = self.variants[name]
            index = self.variant_index[name]
            path = clips[index]
            self.variant_index[name] = (index + 1) % len(clips)
        if name == "footstep_wood" and self.steps:
            path = self.steps[self.step_index]
            self.step_index = (self.step_index + 1) % len(self.steps)
        self._play_clip(name,source,path,loop,volume,pitch,False)
        if name in self.filtered:
            self._play_clip(name,source,self.filtered[name],loop,volume,pitch,True)

    def _play_clip(self,name,source,path,loop,volume,pitch,wet):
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
            if pitch is not None or name in ('yob_jingle', 'task_tick'):
                sound.set_play_rate(pitch or 1)
            elif name in STEP_PITCH:
                sound.set_play_rate(uniform(*STEP_PITCH[name]))
            if wet:
                self.wet_keys.add(key)
            self.mix(name, source, sound, volume, wet)
            sound.play()
        except DRIVER_ERRORS as error:
            logging.getLogger(__name__).warning("Skipping %s: %s", name, error)
            if wet:
                self.filtered.pop(name,None)
                self.wet_keys.discard(key)
            else:
                self.paths.pop(name, None)
            self.sounds.pop(key, None)
            self.volumes.pop(key, None)
            self.loop_keys.discard(key)

    def dialogue(self, line, hero, dt):
        """Advance subtitle and speak only the letters crossing the reveal edge."""
        if line != self.dialogue_line:
            if self.voice:
                self.stop(self.voice)
            self.dialogue_line = line
            self.voice = None
            self.visible = line or ""
            if not line or "[" in line or " / " in line or line.startswith("Watch the three"):
                return
            speaker,sep,words = line.partition(': "')
            if not sep:
                speaker,words = ("Santa" if line.startswith('"') else hero),line
            # One tiny recorded vowel per speaker, with a stable pitch identity.
            sample, self.pitch = {
                "paul": (0, 1.06), "nick": (3, 1.14), "dennis": (1, .87),
                "seth": (6, 1.08), "sebastian": (2, 1.03), "santa": (5, .72),
                "neel": (4, .93),
            }.get(speaker.strip().lower(), (0, .95))
            self.voice = f"voice{sample}"
            self.prefix = speaker + ': "' if sep else ""
            self.words = words if sep else line
            self.visible = self.prefix
            self.letters = 0.
            self.rate = max(30, min(47, len(self.words)/1.65))
            self.cursor = 0
            self.wait = 0
        if not self.voice:
            return
        self.wait -= dt
        self.letters += dt*self.rate*getattr(self.base,"settings",{}).get("text_speed",1)
        end = min(len(self.words), 1+int(self.letters))
        if end <= self.cursor:
            return
        chunk = self.words[self.cursor:end]
        self.cursor = end
        self.visible = self.prefix + self.words[:end]
        char = next((c for c in chunk if c.isalnum()), None)
        if char and self.wait <= 0:
            tone = .91 if end >= len(self.words)-1 else (1., 1.025, .98, 1.045)[ord(char)%4]
            self.play(self.voice, volume=.32 if char.isupper() else .26,
                      pitch=self.pitch*tone)
            self.wait = .104 if self.voice=="voice5" else .073
        if any(c in ",.!?;:" for c in chunk):
            self.letters -= self.rate*.075
        if end == len(self.words):
            self.voice = None

    def set_sfx_volume(self, value):
        self.sfx = value
        self.update(refresh_all=True)

    def danger(self, target, dt):
        old = self.pressure
        rate = 8 if target > old else 4.4
        self.pressure = target+(old-target)*exp(-rate*dt)
        if abs(self.pressure-target)<.003:
            self.pressure = target
        if self.pressure and not old:
            self.pulse = 0
            self.play("heartbeat",loop=True)
        elif old and not self.pressure:
            self.stop("heartbeat")
        if self.pressure:
            self.pulse = (self.pulse+dt*(.98+.58*self.pressure))%1
        self.update(refresh_all=old!=self.pressure)
        return self.pressure

    def update(self, *, refresh_all=False):
        for key, sound in self.sounds.items():
            name, source, _ = key
            try:
                if (refresh_all or source is not None) and sound.status() == AudioSound.PLAYING:
                    self.mix(name, source, sound, self.volumes[key], key in self.wet_keys)
            except DRIVER_ERRORS:
                logging.getLogger(__name__).debug("Audio driver unavailable", exc_info=True)

    def duck_loops(self, fraction):
        for key, sound in self.sounds.items():
            name, source, _ = key
            try:
                if sound.get_loop():
                    self.mix(name, source, sound, self.volumes[key] * fraction, key in self.wet_keys)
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
                self.mix(name, source, sound, self.volumes[key], key in self.wet_keys)
                sound.play()
            except DRIVER_ERRORS:
                logging.getLogger(__name__).debug("Audio driver unavailable", exc_info=True)
        self.paused_loops.clear()

    def stop(self, name=None):
        if name is None:
            self.dialogue_line = self.voice = None
            self.pressure = 0.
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
