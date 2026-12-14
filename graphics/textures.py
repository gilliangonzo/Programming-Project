from io import BytesIO

import numpy as np
from PIL import Image
from panda3d.core import PNMImage, StringStream, Texture

from graphics.geometry import surface


def texture_from_pixels(name, pixels, *, srgb=False, repeat=False):
    with BytesIO() as buffer:
        Image.fromarray(pixels).save(buffer, format="PNG")
        image = PNMImage()
        if not image.read(StringStream(buffer.getvalue())):
            raise ValueError(f"Could not decode texture {name}")
    texture = Texture(name)
    texture.load(image)
    if srgb:
        texture.set_format(Texture.F_srgb)
    wrap = Texture.WM_repeat if repeat else Texture.WM_clamp
    texture.set_wrap_u(wrap)
    texture.set_wrap_v(wrap)
    texture.set_minfilter(Texture.FT_linear_mipmap_linear if repeat else Texture.FT_linear)
    texture.set_magfilter(Texture.FT_linear)
    return texture


def graybox_surfaces():
    size = 256
    rng = np.random.default_rng(401)
    y, x = np.mgrid[:size, :size] / size
    noise = rng.normal(0, 3.6, (size, size))
    seam = np.minimum((y * 4) % 1, (-y * 4) % 1)
    grain = np.sin(2 * np.pi * (y * 36 + .35 * np.sin(2 * np.pi * x)))
    boards = np.take([-3, 5, -5, 3], (y * 4).astype(int))
    baked = noise + grain * 4 + boards - (seam < .032) * 24
    frost = noise + 5 * np.sin(2 * np.pi * (x + 2*y)) + (noise > 5) * 17

    def baked_surface(name, base, detail, roughness):
        rgb = np.clip(np.asarray(base) + detail[..., None], 0, 255).astype(np.uint8)
        texture = texture_from_pixels(name, rgb, srgb=True, repeat=True)
        return surface(name, (1, 1, 1), roughness, texture=texture)

    return {
        "floor": baked_surface("Baked floor", (105, 65, 44), baked, .91),
        "wall": baked_surface("Frosted walls", (114, 102, 96), frost, .87),
        "wood": baked_surface("Dark wood", (112, 66, 46), baked, .79),
        "ceiling": surface("Ceiling", (.16, .125, .105), .97),
        "metal": surface("Oven", (.16, .115, .085), .54, metallic=.4),
        "tree": surface("Dead needles", (.095, .115, .078), .91),
        "ember": surface("Embers", (.28, .065, .014), .82, emission=(.65, .17, .03)),
    }


def vignette_texture():
    side = 256
    y, x = np.mgrid[:side, :side] / (side - 1) * 2 - 1
    fade = np.clip((np.hypot(x, y) - .33) / 1.04, 0, 1)
    pixels = np.zeros((side, side, 4), dtype=np.uint8)
    pixels[..., 3] = (96 * fade * fade * (3 - 2 * fade)).astype(np.uint8)
    return texture_from_pixels("Vignette", pixels)
