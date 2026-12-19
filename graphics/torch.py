"""Small, seamless PBR tiles for the first-person flashlight."""
from math import cos, sin, tau, sqrt
from pathlib import Path
from random import Random

from panda3d.core import Filename, PNMImage, Texture
from graphics.geometry import surface

CACHE = Path(__file__).resolve().parents[1] / "assets/textures/_proc"


def bake(kind, paths, n=256):
    rng = Random(764)
    color, normal, packed = (PNMImage(n, n, 3) for _ in range(3))
    scratches = PNMImage(n, n, 1)
    for _ in range(95):
        x, y = rng.randrange(n), rng.randrange(n)
        slope = rng.uniform(-.24, .24)
        for i in range(rng.randrange(3, 27)):
            scratches.set_gray((x+i) % n, round(y+i*slope) % n, rng.uniform(.25, 1))
    for j in range(n):
        for i in range(n):
            grain = rng.uniform(-.035, .035)
            x, y = tau*i/n, tau*j/n
            if kind == "gunmetal":
                wear = scratches.get_gray(i, j)
                v = .35 + grain + .026*sin(71*y) + .33*wear
                color.set_xel(i, j, v*.88, v*.96, v*1.06)
                rough, metal = .425 + grain - .065*wear, .8
                dx, dy = grain, .042*cos(71*y) + wear*.22
            elif kind == "knurl":
                a, b = (x+y)*14, (x-y)*14
                ridge = .5*(cos(a)+cos(b))
                v = .24 + grain + .1*ridge
                color.set_xel(i, j, v*.92, v, v*1.04)
                rough, metal = .58-.17*ridge, .29
                dx, dy = .46*(sin(a)+sin(b)), .46*(sin(b)-sin(a))
            else:
                thread = cos(32*x)*cos(24*y)
                v = .84 + .09*thread + grain + .034*cos(16*x)
                color.set_xel(i, j, v, v, v)
                rough, metal = .91 + .06*thread, 0
                dx, dy = .18*sin(32*x)*cos(24*y), -.18*cos(32*x)*sin(24*y)
            k = .5/sqrt(1+dx*dx+dy*dy)
            normal.set_xel(i, j, .5+k*dx, .5+k*dy, .5+k)
            packed.set_xel(i, j, 1, rough, metal)
    for image, path in zip((color, normal, packed), paths):
        if not image.write(path):
            raise OSError(str(path))


def material(kind, name):
    CACHE.mkdir(parents=True, exist_ok=True)
    paths = [Filename.from_os_specific(str(CACHE / f"torch_{kind}_{suffix}.png"))
             for suffix in ("albedo", "normal", "roughness_metallic")]
    if not all(path.exists() for path in paths):
        bake(kind, paths)
    maps = []
    for path in paths:
        tex = Texture(path.get_basename())
        tex.load(PNMImage(path))
        if not maps:
            tex.set_format(Texture.F_srgb)
        tex.set_minfilter(Texture.FT_linear_mipmap_linear)
        tex.set_anisotropic_degree(4)
        maps.append(tex)
    return surface(name, (1, 1, 1), 1, metallic=1, texture=tuple(maps))
