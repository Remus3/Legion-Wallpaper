"""Minimal ICC profiles built from bytes, so no third-party profile is tracked.

Matrix RGB (any primaries + gamma), grey (gamma), and a 2-grid CMYK LUT. The
primaries are given as D50-adapted XYZ columns, the ICC storage form.
"""
from __future__ import annotations

import io
import struct

from PIL import ImageCms

# D50-adapted Display P3 / sRGB colorants (ICC registry values).
P3 = ((0.5151, 0.2412, -0.0011), (0.2920, 0.6922, 0.0419), (0.1571, 0.0666, 0.7841))
D50 = (0.9642, 1.0, 0.8249)


def _s15(v):
    return struct.pack(">i", round(v * 65536))


def _xyz(v):
    return b"XYZ " + bytes(4) + b"".join(_s15(c) for c in v)


def _gamma(g):
    return b"curv" + bytes(4) + struct.pack(">IH", 1, round(g * 256)) + bytes(2)


def _desc(name):
    raw = name.encode("ascii") + b"\0"
    body = b"desc" + bytes(4) + struct.pack(">I", len(raw)) + raw + bytes(78)
    return body + bytes(-len(body) % 4)


def _profile(space, pcs, tags, cls=b"mntr"):
    tags = [(b"cprt", b"text" + bytes(4) + b"none\0\0\0\0"),
            (b"wtpt", _xyz(D50)), *tags]
    pos, table, data = 128 + 4 + 12 * len(tags), b"", b""
    for sig, body in tags:
        table += sig + struct.pack(">II", pos + len(data), len(body))
        data += body
    head = bytearray(128)
    head[0:4] = struct.pack(">I", pos + len(data))
    head[8:12] = bytes([2, 0x40, 0, 0])
    head[12:16], head[16:20], head[20:24], head[36:40] = cls, space, pcs, b"acsp"
    head[24:36] = struct.pack(">6H", 2026, 1, 1, 0, 0, 0)
    head[68:80] = b"".join(_s15(c) for c in D50)
    return bytes(head) + struct.pack(">I", len(tags)) + table + data


def p3_icc(name="Display", gamma=2.2):
    r, g, b = P3
    return _profile(b"RGB ", b"XYZ ", [
        (b"desc", _desc(name)), (b"rXYZ", _xyz(r)), (b"gXYZ", _xyz(g)),
        (b"bXYZ", _xyz(b)), *[(t, _gamma(gamma)) for t in (b"rTRC", b"gTRC", b"bTRC")]])


def gray_icc(gamma=1.0):
    return _profile(b"GRAY", b"XYZ ", [(b"desc", _desc("Gray")), (b"kTRC", _gamma(gamma))])


def cmyk_icc():
    """A2B0 lut8, 2 grid points: L* falls with ink, C pulls a* negative."""
    ident = bytes(range(256))
    clut = bytearray()
    for i in range(16):
        c, m, y, k = (i >> 3) & 1, (i >> 2) & 1, (i >> 1) & 1, i & 1
        lum = max(0, 255 - 60 * (c + m + y) - 200 * k)
        clut += bytes([lum, 128 - 40 * c * (1 - k) + 40 * m * (1 - k),
                       128 + 50 * y * (1 - k) - 30 * c * (1 - k)])
    lut = (b"mft1" + bytes(4) + bytes([4, 3, 2, 0])
           + b"".join(_s15(v) for v in (1, 0, 0, 0, 1, 0, 0, 0, 1))
           + ident * 4 + bytes(clut) + ident * 3)
    lut += bytes(-len(lut) % 4)
    return _profile(b"CMYK", b"Lab ", [(b"desc", _desc("Ink")), (b"A2B0", lut)], b"prtr")


def srgb_v4_icc():
    """LittleCMS sRGB: a v4 profile, so its name is stored as UTF-16."""
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def managed(rgb_image, icc):
    """Reference render, by a separate LittleCMS call than the tool's."""
    return ImageCms.profileToProfile(
        rgb_image, ImageCms.ImageCmsProfile(io.BytesIO(icc)),
        ImageCms.createProfile("sRGB"), renderingIntent=1, outputMode="RGB")
