from functools import lru_cache

import numpy as np
from panda3d.core import Texture

from graphics.geometry import surface


def texture_from_pixels(name, pixels, *, srgb=False, repeat=False):
    height, width, channels = pixels.shape
    texture = Texture(name)
    texture.setup_2d_texture(width, height, Texture.T_unsigned_byte,
                             Texture.F_rgba if channels == 4 else Texture.F_rgb)
    texture.set_ram_image_as(pixels[::-1].tobytes(), "RGBA" if channels == 4 else "RGB")
    if srgb:
        texture.set_format(Texture.F_srgb)
    wrap = Texture.WM_repeat if repeat else Texture.WM_clamp
    texture.set_wrap_u(wrap)
    texture.set_wrap_v(wrap)
    texture.set_minfilter(Texture.FT_linear_mipmap_linear if repeat else Texture.FT_linear)
    texture.set_magfilter(Texture.FT_linear)
    return texture


@lru_cache(maxsize=1)
def surfaces():
    rng = np.random.default_rng(401)
    y, x = np.mgrid[:512, :512] / 512
    grit = rng.normal(0, 1, x.shape)

    def cloud(w, h):
        samples = rng.standard_normal((h, w))
        # Periodic smooth interpolation also keeps opposite texture edges continuous.
        for axis, size in enumerate((h, w)):
            position = np.arange(512) * size / 512
            index = position.astype(int)
            t = position - index
            weight = (t * t * (3 - 2 * t)).reshape((512, 1) if axis == 0 else (1, 512))
            samples = (samples.take(index, axis) * (1 - weight)
                       + samples.take((index + 1) % size, axis) * weight)
        return samples

    def maps(name, rgb, height, rough, metal=0):
        dy, dx = np.gradient(height)
        normal = np.stack((-dx, dy, np.ones_like(x)), axis=-1)
        normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
        packed = np.stack(np.broadcast_arrays(np.ones_like(x), rough, metal), axis=-1)
        layers = (rgb, 127.5 * (normal + 1), 255 * packed)
        textures = tuple(
            texture_from_pixels(
                name + suffix, np.clip(layer, 0, 255).astype("uint8"), srgb=i == 0, repeat=True
            )
            for i, (suffix, layer) in enumerate(zip(("-base", "-normal", "-mr"), layers))
        )
        return surface(name, (1, 1, 1), 1, metallic=1, texture=textures)

    def tint(color, amount):
        return np.array(color) * amount[..., None]

    crumb = cloud(96, 96)
    warp = cloud(16, 16)
    row = (y + 0.003 * warp) * 7
    col = x * 4 + 0.5 * (np.floor(row) % 2) + 0.004 * crumb
    mortar = np.minimum(abs(row - np.round(row)), abs(col - np.round(col))) < 0.014
    cracks = (abs(warp + 0.14 * crumb) < 0.06) & (crumb < -0.25)
    relief = 0.13 * grit + 0.26 * crumb - 0.75 * mortar - 0.6 * cracks
    drips = 0.044 + 0.008 * cloud(23, 1) + 0.11 * np.maximum(0, cloud(48, 1)) ** 3 / 8
    ice = np.clip((np.minimum(0.29, drips) - y) * 300, 0, 1)
    ao = 0.29 + 0.71 * np.clip(np.minimum(y, 1 - y) * 6, 0, 1)
    wall = tint((120, 61, 35), 1 + relief + 0.09 * warp)
    wall = wall * (1 - ice[..., None]) + tint((224, 201, 158), ice * (1 + 0.045 * crumb))
    result = {
        "wall": maps(
            "wall",
            wall * ao[..., None],
            relief * (1 - 0.85 * ice) + ice * 2,
            0.9 - 0.54 * ice + 0.04 * grit,
        )
    }
    grain = cloud(8, 360) + 0.5 * cloud(28, 180)
    scratches = (cloud(5, 490) > 1.65) & (warp > 0)
    wood = 0.12 * grain + 0.05 * grit + 0.09 * warp + 0.38 * scratches
    result["wood"] = maps(
        "wood", tint((100, 56, 33), 1 + wood), wood - 1.2 * scratches, 0.64 + 0.09 * grain
    )
    board = y * 16
    joint = (x * 2 + np.floor(board) * 0.37) % 1
    nails = (abs(joint - 0.5) - 0.472) ** 2 + ((abs(board % 1 - 0.5) - 0.29) / 8) ** 2 < 0.000065
    groove = np.minimum(np.minimum(joint, 1 - joint) * 8, abs(board - np.round(board))) < 0.037
    tone = rng.uniform(0.73, 1.2, 16)[board.astype(int)]
    result["floor"] = maps(
        "floor",
        tint((110, 68, 44), tone + wood - 0.68 * groove - 0.55 * nails),
        wood - 1.6 * groove - 0.8 * nails,
        0.57 + 0.09 * grain + 0.24 * groove,
        nails * 0.85,
    )
    result["ceiling"] = surface("Ceiling", (0.075, 0.044, 0.032), 0.95)
    result["metal"] = surface("Iron", (0.095, 0.078, 0.071), 0.41, metallic=0.63)
    return result


def vignette_texture():
    side = 256
    y, x = np.mgrid[:side, :side] / (side - 1) * 2 - 1
    fade = np.clip((np.hypot(x, y) - 0.33) / 1.04, 0, 1)
    pixels = np.zeros((side, side, 4), dtype=np.uint8)
    pixels[..., :3] = 255
    pixels[..., 3] = (177 * fade * fade * (3 - 2 * fade)).astype(np.uint8)
    return texture_from_pixels("Vignette", pixels)
