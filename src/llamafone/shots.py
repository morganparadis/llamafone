"""
A photo's picture before the game has saved it.

The game keeps a new photo in its own memory until the next save. Its "Make
Memory" action draws a photo into a PNG in the Screenshots folder, which
Llamafone can read (photos._make_copy). This finds that file and shrinks it,
in plain Python: the game has no image library. Nothing there is changed.
(The game also writes a file the moment a photo is taken, but that one shows
the camera's flash, not the photo.)
"""
import os
import struct
import time
import zlib

_TALL = 540                # the picture's height for the AI, about
_MAX_SIDE = 8000


def _chunks(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return
    pos = 8
    while pos + 12 <= len(data):
        n, kind = struct.unpack_from(">I4s", data, pos)
        yield kind, data[pos + 8:pos + 8 + n]
        pos += n + 12


def on_disk(root):
    """The PNGs in the game's folder in Documents. Screenshots has another
    name in some languages, so every folder next to it is looked at."""
    found = set()
    for d in os.scandir(root):
        if d.is_dir() and d.name.lower() not in ("mods", "saves", "tray", "cachestr", "onlinethumbnailcache"):
            found.update(f.path for f in os.scandir(d.path) if f.name.lower().endswith(".png"))
    return found


def finished(path):
    """False while the game is still writing it."""
    with open(path, "rb") as f:
        return [k for k, _b in _chunks(f.read())][-1:] == [b"IEND"]


def picture(path):
    """The same picture as a small PNG. Can take a
    few seconds; never call it on the game's thread."""
    with open(path, "rb") as f:
        data = f.read()
    head, packed = None, []
    for kind, body in _chunks(data):
        if kind == b"IHDR":
            head = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            packed.append(body)
    if head is None or head[2] != 8 or head[3] not in (2, 6) or head[6] or max(head[:2]) > _MAX_SIDE:
        return None
    w, h, bpp = head[0], head[1], 3 if head[3] == 2 else 4
    raw = zlib.decompress(b"".join(packed))
    step = max(1, h // _TALL)
    end, line = w * bpp, w * bpp + 1
    if len(raw) < line * h:
        return None
    before, rows = bytearray(end), []
    for y in range(h):
        kind, row = raw[y * line], bytearray(raw[y * line + 1:y * line + 1 + end])
        if kind == 1:
            for i in range(bpp, end):
                row[i] = (row[i] + row[i - bpp]) & 255
        elif kind == 2:
            row = bytearray([(a + b) & 255 for a, b in zip(row, before)])
        elif kind == 3:
            for i in range(end):
                row[i] = (row[i] + (((row[i - bpp] if i >= bpp else 0) + before[i]) >> 1)) & 255
        elif kind == 4:
            for ch in range(bpp):
                a = c = 0
                out = []
                add = out.append
                for v, b in zip(row[ch::bpp], before[ch::bpp]):
                    pa, pb = b - c, a - c
                    pc = pa + pb
                    if pa < 0: pa = -pa
                    if pb < 0: pb = -pb
                    if pc < 0: pc = -pc
                    a = (v + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
                    c = b
                    add(a)
                row[ch::bpp] = bytes(out)
        elif kind:
            return None
        before = row
        if y % step == 0:
            line_out = bytearray(3 * len(range(0, w, step)))
            for ch in range(3):
                line_out[ch::3] = row[ch::bpp * step]
            rows.append(b"\x00" + bytes(line_out))
        if y % 16 == 15:
            time.sleep(0.001)       # let the game have its turn

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    size = struct.pack(">IIBBBBB", (len(rows[0]) - 1) // 3, len(rows), 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", size) + chunk(b"IDAT", zlib.compress(b"".join(rows), 6)) + chunk(b"IEND", b"")
