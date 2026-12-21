"""Colour management: bring any source image to sRGB, or refuse it.

Every stage works on 8-bit sRGB numbers and writes untagged PNGs (sRGB by
convention). to_srgb is the one place an embedded ICC profile is honoured:

  untagged RGB / grey / palette  -> sRGB by convention, image returned as is.
  profile equal to sRGB          -> image returned as is. Equality is MEASURED
      (a colour lattice through the profile moves <= EQUIV_MAX levels), never
      read from the name: v4 profiles store "sRGB" as UTF-16, some call it
      "uRGB", and a wide-gamut profile may carry the string.
  any other RGB / GRAY / CMYK profile matching the image mode -> converted.
  undefined colour (untagged CMYK, unreadable profile, profile for another
      colour space, unsupported mode) -> ColorProfileError. Never guessed.

Conversion: relative colorimetric with black point compensation, so in-gamut
colours are exact and out-of-gamut ones clip. LittleCMS runs unoptimised (its
fast 8-bit path is off by a level). Output is 8-bit RGB, untagged; alpha is
carried byte for byte. 16-bit grey is scaled (not clipped) to 8 bits first;
Pillow already decodes 16-bit RGB files as 8-bit.

PIL + numpy + stdlib only: also imported inside .venv-upscale.
"""
from __future__ import annotations

import functools
import io

import numpy as np
from PIL import Image, ImageCms

EQUIV_MAX = 1  # levels; corpus sRGB variants measure 0-1, its others 56 and 112
INTENT = ImageCms.Intent.RELATIVE_COLORIMETRIC
FLAGS = ImageCms.Flags.BLACKPOINTCOMPENSATION | ImageCms.Flags.NOOPTIMIZE
_SPACE_MODE = {"RGB": "RGB", "GRAY": "L", "CMYK": "CMYK"}
_GREY = ("1", "L", "LA", "La")
_RGB = ("RGB", "RGBA", "RGBa", "RGBX", "P", "PA")


class ColorProfileError(ValueError):
    """The image's colours are undefined; the message is safe to show."""


def _transform(icc):
    """(transform to sRGB, input mode, profile name) for ICC bytes."""
    try:
        prof = ImageCms.ImageCmsProfile(io.BytesIO(icc))
        space = prof.profile.xcolor_space.strip()
        name = (prof.profile.profile_description or "").strip() or "unnamed"
        mode = _SPACE_MODE.get(space)
        if mode is None:
            raise ColorProfileError(f"unsupported colour profile space {space!r}")
        return (ImageCms.buildTransform(prof, ImageCms.createProfile("sRGB"),
                                        mode, "RGB", INTENT, FLAGS), mode, name)
    except (ImageCms.PyCMSError, OSError, TypeError) as exc:
        raise ColorProfileError("unreadable colour profile") from exc


@functools.lru_cache(maxsize=64)
def _inspect(icc):
    """(input mode, profile name, sRGB-equivalent?) for ICC bytes."""
    tf, mode, name = _transform(icc)
    ramp = np.arange(256, dtype=np.uint8)
    if mode == "CMYK":
        return mode, name, False
    if mode == "L":
        probe = ramp[None, :]
        want = np.repeat(probe[..., None], 3, axis=2)
    else:
        g = np.linspace(0, 255, 33).round().astype(np.uint8)
        cube = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
        probe = want = np.concatenate([cube, np.repeat(ramp[:, None], 3, 1)])[None]
    got = np.asarray(ImageCms.applyTransform(Image.fromarray(probe), tf))
    diff = np.abs(got.astype(np.int16) - want.astype(np.int16)).max()
    return mode, name, bool(diff <= EQUIV_MAX)


def to_srgb(im):
    """(image, record). The input object itself when no pixel has to change.

    record: {"action": "none" | "equivalent" | "converted", "profile": name,
    "source_mode"}, plus "intent" and "bpc" when a profile was applied and
    "depth" when 16-bit grey was scaled.
    """
    icc = im.info.get("icc_profile")
    rec = {"action": "none", "profile": None, "source_mode": im.mode}
    if im.mode.startswith("I;16"):
        wide = np.asarray(im).astype(np.uint32)
        im = Image.fromarray(((wide + 128) // 257).astype(np.uint8))
        rec.update(action="converted", depth="16 to 8 bits")
    elif im.mode not in (*_GREY, *_RGB, "CMYK"):
        raise ColorProfileError(f"unsupported image mode {im.mode}")
    if not icc:
        if im.mode == "CMYK":
            raise ColorProfileError("CMYK image without a colour profile")
        return im, rec
    mode, rec["profile"], same = _inspect(icc)
    if (mode == "CMYK") != (im.mode == "CMYK") or (mode == "L" and im.mode not in _GREY):
        raise ColorProfileError(f"{mode} colour profile on a {im.mode} image")
    if same:
        if rec["action"] == "none":
            rec["action"] = "equivalent"
        return im, rec
    alpha = None
    if im.mode in ("RGBA", "RGBa", "LA", "La", "PA") or "transparency" in im.info:
        im = im.convert("RGBA" if mode == "RGB" else "LA")
        alpha = im.getchannel("A")
    out = ImageCms.applyTransform(im.convert(mode), _transform(icc)[0])
    if alpha is not None:
        out.putalpha(alpha)
    out.info = {}
    rec.update(action="converted", intent="relative-colorimetric", bpc=True)
    return out, rec


def srgb_file(src_path, tmp_path):
    """(path, record): src_path itself, or tmp_path holding the converted PNG."""
    with Image.open(src_path) as im:
        out, rec = to_srgb(im)
        if rec["action"] != "converted":
            return str(src_path), rec
        out.save(tmp_path, format="PNG")
    return str(tmp_path), rec
