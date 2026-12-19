"""Offline-style mix, cached as short PCM clips on first use."""
import wave
from hashlib import sha256
from pathlib import Path

import numpy as np

RATE = 24000
def save(path, x):
    temp = path.with_suffix(".tmp")
    with wave.open(str(temp),"wb") as f:
        f.setparams((1,2,RATE,len(x),"NONE",""))
        f.writeframes(np.rint(x.clip(-.95,.95)*32767).astype("<i2").tobytes())
    temp.replace(path)


# Original performances of traditional tunes. MIDI note, length in beats.
CAROLS = (
    # Silent Night
    ((67,1.5),(69,.5),(67,1),(64,3))*2 +
    ((74,2),(74,1),(71,3),(72,2),(72,1),(67,3)),
    # Jingle Bells
    ((64,1),(64,1),(64,2))*2 +
    ((64,1),(67,1),(60,1),(62,1),(64,4),(65,1),(65,1),(65,1),(65,1),
     (65,1),(64,1),(64,1),(64,.5),(64,.5),(64,1),(62,1),(62,1),(64,1),(62,2),(67,2)),
    # Carol of the Bells / Shchedryk
    ((67,1),(66,.5),(67,.5),(64,1))*4 +
    ((71,1),(69,.5),(71,.5),(67,1))*2 +
    ((72,1),(71,.5),(72,.5),(69,1),(71,1),(69,.5),(71,.5),(67,1)),
)


def score(level):
    rng = np.random.default_rng(1984+level)
    unit = (.93,.72,.76)[level]
    length = round((sum(d for _,d in CAROLS[level])+6)*unit*RATE)
    x = np.zeros(length)
    t = np.arange(4*RATE)/RATE
    start = 0
    for i,(midi,duration) in enumerate(CAROLS[level]):
        hz = 440*2**((midi-69+(0,5,-5)[level])/12)
        # An uneven music-box governor, detuned tines and a lower shadow note.
        phase = 2*np.pi*hz*(t+.00087*np.sin(4*t+i)+.00009*np.sin(31*t))
        note = (np.sin(phase)+.41*np.sin(phase*1.008)+.26*np.sin(phase*2.71)*np.exp(-6*t)
                +(.12+.08*level)*np.sin(phase*.496))
        note *= (1-np.exp(-102*t))*np.exp(-2.36*t)*rng.uniform(.68,1)
        j = round((start*unit+.19+rng.uniform(-.023,.023))*RATE)
        x[j:j+len(t)] += note
        start += duration
    for delay,gain in ((.197,.26),(.414,.19),(.81,.13),(1.52,.08)):
        x += gain*np.roll(x,round(delay*RATE))
    time = np.arange(length)/RATE
    for frequency in (65.41,97.99,65.89):
        x += .086*np.sin(2*np.pi*round(frequency*length/RATE)*time*RATE/length)
    return .145*np.tanh(.86*x)*(1-.34*np.sin(4*np.pi*time*RATE/length)**8)


def install(directory,paths):
    cache = directory/"_cache"
    cache.mkdir(exist_ok=True)
    version = sha256(Path(__file__).read_bytes()).hexdigest()[:10]
    for level in range(3):
        name = f"carol_{level+1}"
        path = cache/f"{name}-{version}.wav"
        if not path.exists():
            save(path,score(level))
        paths[name] = path
