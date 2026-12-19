"""Deterministic mono effects, with no external codecs or sample packs."""

import wave

import numpy as np

RATE = 24000
DURATIONS = {
    "ambience_drone": 12,
    "footstep_wood": 0.36,
    "flashlight_click": 0.14,
    "yob_step": 1.16,
    "gingerbread_step": 0.26,
    "ornament_shatter": 1.09,
    "heartbeat": 0.86,
    "task_tick": 0.2,
    "task_complete": 2.3,
    "jumpscare": 1.48,
    "exit_alarm": 4,
    "sabotage_arm": 0.44,
    "sabotage_zap": 1.32,
    "slide_scrape": 0.62,
    "vault_thud": 0.49,
    "door_slam": 0.55,
    "door_break": 0.95,
    "glass_crunch": 0.46,
    "door_creak": 0.48,
    "house_creak": 1.65,
    "gift_pulse": 1.5,
    "yob_jingle": 0.42,
    "gingerbread_screech": 0.65,
    "steam_vent": 0.73,
    "snow_step": .45,
    "stone_step": .26,
    "gate_grind": 2.6,
    "night_wind": 2.3,
    "distant_sleigh": 1.4,
    "yob_growl": .92,
    "paper_call": 1.32,
    "paper_release": 3.8,
    "heavy_boot": .52,
    "tape_transport": .86,
    "tape_hiss": 5.0,
    "tape_impact": 1.23,
    "yob_laugh": 4.25,
}


def synth(name):
    rng = np.random.default_rng(list(DURATIONS).index(name))
    t = np.arange(round(RATE * DURATIONS[name])) / RATE
    noise = rng.normal(size=len(t))

    def tone(freq):
        return np.sin(2 * np.pi * freq * t)

    def env(rate, delay=0):
        u = np.maximum(t - delay, 0)
        return (1 - np.exp(-1200 * u)) * np.exp(-rate * u)

    def bell(f):
        return tone(f) + 0.43 * tone(f * 2.013) + 0.19 * tone(f * 4.37)

    if name == "yob_laugh":
        # Voiced "ho" pulses with a descending pitch, a rough subharmonic
        # and breath resonating through the same moving vowel formants.
        s = np.zeros_like(t)
        for start, length, pitch, gain in (
            (.03,.56,116,.76),(.62,.45,103,1), (1.11,.65,89,.87),
            (1.96,.32,121,.88),(2.31,.34,104,.82),(2.72,.9,85,.92)
        ):
            mask = (t >= start) & (t < start+length)
            u = (t[mask]-start)/length
            breath = noise[mask]
            freq = pitch*(.8+.43*np.exp(-((u-.22)/.23)**2)-.27*u
                          +.028*np.sin(24*u)+.016*breath)
            phase = np.cumsum(freq)/RATE
            excitation = np.exp(-((phase%1-.26)/.11)**2)
            excitation *= .85+.23*np.cos(np.pi*phase)+.12*breath
            excitation += (.044+.47*np.exp(-((u-.092)/.068)**2))*breath
            vowel = np.zeros_like(u)
            for f,width,level in ((470,77,1),(815,99,.68),(2240,174,.23),(3130,251,.08)):
                angle = 2*np.pi*f*(.9+.26*np.sin(np.pi*u))/RATE
                damping = np.exp(-np.pi*width/RATE)
                prev = prev2 = 0.
                for j,k in enumerate(2*damping*np.cos(angle)):
                    prev2,prev = prev, excitation[j]+k*prev-damping**2*prev2
                    vowel[j] += level*prev*np.sin(angle[j])*width/100
            shape = (1-np.exp(-19*u))*np.sin(np.pi*u)**.68 * (1.34-.95*u)
            s[mask] = gain*shape*(np.tanh(vowel*.34)+.42*np.sin(2*np.pi*phase))
        for delay, gain in ((.074,.22),(.183,.21),(.31,.13),(.47,.092)):
            n = int(delay*RATE)
            s[n:] += gain*s[:-n]
    elif name == "tape_transport":
        s = (noise+.6*tone(170))*env(52)+.65*noise*env(63,.21)
        s += .3*tone(130+105*t)*env(4,.18)+.22*tone(812)*env(28,.51)
    elif name == "tape_hiss":
        s = np.diff(noise,prepend=0)*.44 + .23*tone(60)+.08*tone(120)
    elif name == "tape_impact":
        s = (tone(66)+.47*noise)*env(13)+.58*noise*env(43,.172)
        s += noise*(.26+.14*tone(23))*env(5,.19)+.3*tone(260)*env(12,.25)
    elif name == "ambience_drone":
        freq = np.fft.rfftfreq(len(t), 1 / RATE)
        wind = np.fft.irfft(np.fft.rfft(noise) * np.exp(-(((freq - 350) / 145) ** 2)))
        s = (
            0.44 * tone(43)
            + 0.28 * tone(43.5)
            + 0.14 * tone(87)
            + wind * (1 + 0.67 * tone(0.25))
            + 0.043 * tone(623.25) * tone(1 / 6)
        )
    elif name == "footstep_wood":
        s = (tone(106) + 0.49 * tone(211) + 0.38 * noise) * env(23) + 0.17 * tone(
            518 + 113 * t
        ) * env(15, 0.056)
    elif name == "flashlight_click":
        s = (noise + tone(1440)) * env(143) + (noise + tone(755)) * env(98, 0.046)
    elif name == "yob_step":
        s = (tone(57 + 35 * np.exp(-14 * t)) + 0.43 * tone(91) + 0.2 * noise) * env(
            6
        ) + 0.095 * np.tanh(bell(1583) + bell(1670)) * env(4, 0.084)
    elif name == "gingerbread_step":
        body = 0.7 * tone(195 - 75 * t) + 0.3 * tone(285 - 95 * t)
        body_envelope = (1 - np.exp(-t / 0.014)) * np.exp(-t / 0.058)
        frequencies = np.fft.rfftfreq(len(t), 1 / RATE)
        band = np.clip((frequencies - 400) / 100, 0, 1)
        band *= np.clip((900 - frequencies) / 130, 0, 1)
        squish = np.fft.irfft(np.fft.rfft(noise) * band, n=len(t))
        u = np.maximum(t - 0.024, 0)
        squish_envelope = (1 - np.exp(-u / 0.01)) * np.exp(-u / 0.031)
        s = body * body_envelope + 0.85 * squish * squish_envelope
    elif name == "ornament_shatter":
        s = np.diff(noise, prepend=0) * env(22)
        for _ in range(29):
            s += (
                0.33
                * tone(rng.uniform(1750, 9250))
                * env(rng.uniform(7, 26), rng.exponential(0.105))
            )
    elif name == "sabotage_arm":
        s = noise * env(78) + 0.48 * bell(677 + 280 * t) * env(12) + 0.67 * noise * env(106, 0.24)
    elif name == "sabotage_zap":
        crack = noise * (0.18 + (tone(42 - 16 * t) > 0.54)) * env(6)
        recoil = np.tanh(2 * tone(119 - 41 * t) + tone(181 - 59 * t) + 0.25 * noise)
        s = crack + 0.83 * tone(62 - 18 * t) * env(4) + 0.6 * recoil * env(3, 0.085)
    elif name == "slide_scrape":
        grain = np.convolve(noise, np.ones(12) / 12, mode="same")
        s = (grain * (1 + 0.27 * tone(32 - 18 * t)) + 0.11 * tone(280 - 134 * t)) * env(2.9)
    elif name == "vault_thud":
        s = noise * 0.16 * env(18) + (tone(87) + 0.46 * tone(159)) * env(13, 0.036)
    elif name == "door_creak":
        s = (0.23 * bell(315 + 54 * t + 3 * tone(7)) + 0.04 * noise) * env(4)
    elif name == "house_creak":
        grain = np.convolve(noise, np.ones(32) / 32, mode="same")
        strain = 0.32 * tone(112 + 19 * t) + 0.16 * tone(187 - 30 * t)
        s = (strain + grain * (0.4 + 0.25 * tone(21))) * (
            env(5, 0.12) + 0.65 * env(7, 0.55) + 0.33 * env(9, 0.93)
        )
    elif name in ("door_slam", "door_break"):
        s = (tone(76) + 0.64 * tone(143) + noise * 0.38) * env(12) + tone(206) * env(23, 0.039)
        if name == "door_break":
            s += 1.4 * tone(49) * env(5)
            for delay in rng.uniform(0.01, 0.31, 18):
                s += (0.67 * noise + tone(rng.uniform(520, 2300))) * env(93, delay)
    elif name == "glass_crunch":
        s = np.diff(noise, prepend=0) * env(46)
        for delay in rng.uniform(0, 0.21, 25):
            s += (noise * 0.46 + tone(rng.uniform(2600, 8800))) * env(55, delay)
    elif name == "heartbeat":
        s = tone(56) * env(18) + 0.68 * tone(67) * env(21, 0.205)
    elif name == "task_tick":
        s = (noise + tone(403)) * env(78) + 0.55 * tone(1770) * env(33, 0.042)
    elif name == "jumpscare":
        s = np.tanh(
            sum(tone(f - 13 * t) for f in (58, 94, 177, 188, 293, 815)) + 0.51 * noise
        ) * env(2.7)
    elif name == "gift_pulse":
        s = sum(
            (0.74 * bell(f) + 0.26 * bell(f * 1.012)) * env(5.8, i * 0.23)
            for i, f in enumerate((622, 440, 466))
        )
    elif name == "heavy_boot":
        floor = np.convolve(noise, np.ones(48)/48, mode="same")
        s = (tone(77 - 44*t) + .45*tone(122 - 43*t) + 2*floor)*env(11)
        s += .5*(tone(58) + floor)*env(14, .061)
    elif name in ("paper_call", "paper_release"):
        # Both melodies start with the same music-box pickup.
        notes = (659, 784, 988) if name == "paper_call" else (659, 784, 988, 1175, 1047, 784, 880, 988, 1319)
        s = sum((bell(f) + .28*tone(.501*f)) * env(4.1, delay)
                for f, delay in zip(notes, (0, .14, .29, .72, 1.04, 1.37, 1.66, 1.96, 2.44)))
        if name == "paper_release":
            s += .28*sum(tone(f) for f in (165, 247, 330, 392)) * np.sin(np.pi*t/3.8)**2
    elif name == "yob_growl":
        throat = tone(112 - 37*t + 1.8*tone(8))
        rasp = np.convolve(noise, np.ones(9) / 9, mode="same")
        s = np.tanh(2.3*throat + tone(165 - 51*t) + rasp) * (1 + .25*tone(19))
        s *= np.sin(np.pi*t / DURATIONS[name])**2
        s += .24 * (bell(397) + bell(415)) * env(6)
    elif name == "yob_jingle":
        s = sum(
            (bell(f) + 0.07 * noise) * env(22, delay)
            for f, delay in ((1127, 0.012), (1537, 0.068), (1292, 0.12))
        )
    elif name == "gingerbread_screech":
        sweep = tone(780 + 880 * t - 2400 * t**2 + 9 * tone(32))
        s = np.tanh(sweep + 0.6 * tone(1510 + 300 * t) + 0.35 * noise)
        s *= (1 - np.exp(-t * 150)) * np.exp(-t * 3.4)
    elif name == "stone_step":
        s = (.57*noise + tone(154) + .39*tone(512))*env(42) + .25*noise*env(49,.06)
    elif name == "gate_grind":
        scrape = np.convolve(noise, np.ones(7)/7, mode="same")
        s = (scrape + .16*tone(89) + .09*tone(347 + .9*t)) * (.7+.24*tone(6))
        s *= np.sin(np.pi*t/t[-1])
    elif name == "snow_step":
        s = np.convolve(noise, np.ones(11)/11, mode="same") * (env(19) + .4*env(26,.09))
    elif name == "night_wind":
        frequencies = np.fft.rfftfreq(len(t), 1 / RATE)
        band = np.exp(-((frequencies - 360) / 540) ** 2)
        gust = np.fft.irfft(np.fft.rfft(noise) * band, n=len(t))
        s = (gust + .1 * tone(108 + 9 * t)) * np.sin(np.pi * t / t[-1]) ** 1.6
    elif name == "distant_sleigh":
        s = sum(
            (tone(f) + .21 * tone(f * 1.72)) * env(10, delay)
            for f, delay in ((622, .08), (785, .31), (659, .38), (554, .62))
        )
    elif name == "steam_vent":
        hiss = np.diff(noise, prepend=0)
        s = (hiss + 0.4 * tone(1120 - 620 * t)) * (1 - np.exp(-t * 68)) * np.exp(-t * 4.8)
    else:
        notes = (
            (659, 988, 784) if name == "task_complete" else (659, 644, 988, 784, 740, 494, 622, 466)
        )
        s = sum(bell(f + 2.6 * tone(4.5)) * env(3.8, i * 0.42) for i, f in enumerate(notes))
    if name != "ambience_drone":
        s *= np.clip((t[-1] - t) * 40, 0, 1)
    return (s * (29500 / np.max(np.abs(s)))).astype("<i2")


def library(directory):
    cache = directory / "_synth"
    cache.mkdir(parents=True, exist_ok=True)
    legacy = {
        "footstep_wood": "footsteps",
        "yob_step": "yob_steps",
        "gingerbread_step": "gingerbread_taps",
    }
    for name in DURATIONS:
        custom = next(
            (
                p
                for key in (name, legacy.get(name, name))
                for ext in (".ogg", ".wav")
                if (p := directory / (key + ext)).is_file()
            ),
            None,
        )
        if custom:
            yield name, custom
            continue
        filename = "gingerbread_step-v2.wav" if name == "gingerbread_step" else name + ".wav"
        path = cache / filename
        if not path.exists():
            samples = synth(name)
            with wave.open(str(path), "wb") as wav:
                wav.setparams((1, 2, RATE, len(samples), "NONE", ""))
                wav.writeframes(samples.tobytes())
        yield name, path
