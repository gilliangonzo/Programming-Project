"""Periodic material fields. Panda owns all image storage and PNG I/O."""
from functools import lru_cache
from pathlib import Path
import numpy as np
from panda3d.core import Filename, PNMImage, Texture
from graphics.geometry import surface

CACHE = Path(__file__).resolve().parents[1] / "assets/textures/_proc"
PALETTE = dict(snow=(202,222,246), slate=(87,94,105), timber=(134,90,58),
               iron=(94,89,86), zinc=(115,118,119), bark=(82,58,43),
               fir=(40,74,63), grip=(66,69,76))


def fields(name, n=256):
    rng = np.random.default_rng(1984)
    y,x = np.mgrid[:n,:n]/n
    def cloud(w,h):
        a = rng.standard_normal((h,w))
        for axis,size in enumerate((h,w)):
            t = np.arange(n)*size/n
            k = t.astype(int)
            f = (t-k).reshape((-1,1) if not axis else (1,-1))
            a = a.take(k,axis)+(a.take((k+1)%size,axis)-a.take(k,axis))*f*f*(3-2*f)
        return a
    fbm = sum(cloud(i,i)/i**.5 for i in (4,8,16,32,64))
    grit = rng.standard_normal(x.shape)
    v = .19*fbm+.08*grit
    h = .4*fbm+.13*grit
    r = .69+v*.43
    m = 0
    if name == "snow":
        wave = np.sin(2*np.pi*(7*y+2*x)+fbm*2)
        v = .084*fbm+.046*grit+.045*wave
        h = .75*wave+.12*grit+.4*fbm
        r = .8-.57*(grit>1.65)+.11*fbm
    elif name == "slate":
        crack = cloud(9,15)+.35*cloud(35,42)
        h += .84*np.tanh(crack*4)
        v += .14*crack
        r = .31+.15*crack
    elif name in ("timber","bark"):
        grain = cloud(104,5)+cloud(52,9)
        gap = abs((x*5+.5)%1-.5)<.031
        if name=="bark":
            gap = grain < -1.3
        v += .126*grain-.6*gap
        h += .31*grain-1.8*gap
    elif name=="fir":
        needles = np.sin(2*np.pi*(43*x+abs(y-.5)*22)+fbm*11+cloud(22,37)*3)
        v += .19*needles
        h += .24*needles
        r = .97
    else:
        m = .68
        r = .44+.14*fbm
        if name=="grip":
            h = np.cos(2*np.pi*42*x)*np.cos(2*np.pi*42*y)
            v += .14*h
        if name=="zinc":
            h += 3*np.sin(2*np.pi*9*x)
            v += .056*h
    dy,dx = [(np.roll(h,-1,i)-np.roll(h,1,i))*.5 for i in (0,1)]
    normal = np.stack((-dx,dy,np.ones_like(x)),axis=2)
    normal /= np.linalg.norm(normal,axis=2,keepdims=True)
    yield (1+v[:,:,None])*PALETTE[name]
    yield (1+normal)*127.5
    yield np.stack(np.broadcast_arrays(np.ones_like(x),r,m),axis=2)*255


@lru_cache(None)
def finish(name):
    CACHE.mkdir(parents=True,exist_ok=True)
    paths = [Filename.from_os_specific(str(CACHE/f"{name}_{key}.png"))
             for key in ("albedo","normal","roughness")]
    if not all(path.exists() for path in paths):
        for path,pixels in zip(paths, fields(name)):
            image = PNMImage(256,256,3)
            for j,row in enumerate(pixels.clip(0,255).astype(np.uint8).tolist()):
                for i,color in enumerate(row):
                    image.set_xel_val(i,j,*color)
            if not image.write(path):
                raise OSError(str(path))
    maps = []
    for path in paths:
        tex = Texture(path.get_basename())
        tex.load(PNMImage(path))
        if not maps:
            tex.set_format(Texture.F_srgb)
        tex.set_minfilter(Texture.FT_linear_mipmap_linear)
        tex.set_anisotropic_degree(4)
        maps.append(tex)
    return surface(name,(1,1,1),1,metallic=1,texture=tuple(maps))
