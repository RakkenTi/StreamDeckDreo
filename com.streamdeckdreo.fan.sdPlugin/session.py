"""Store the Dreo session using Windows current-user data protection."""

import ctypes as c
import json
import logging
import os
from pathlib import Path

logging.disable(logging.CRITICAL)
base = Path(os.environ["LOCALAPPDATA"]) / "StreamDeckDreo"
account = base / "session.bin"


class Blob(c.Structure):
    _fields_ = [("size", c.c_uint32), ("data", c.c_void_p)]


def protect(raw, decrypt=False):
    buf = c.create_string_buffer(raw)
    src = Blob(len(raw), c.addressof(buf))
    dst = Blob()
    fn = (
        c.windll.crypt32.CryptUnprotectData
        if decrypt
        else c.windll.crypt32.CryptProtectData
    )
    if not fn(c.byref(src), None, None, None, None, 1, c.byref(dst)):
        raise c.WinError()
    try:
        return c.string_at(dst.data, dst.size)
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(dst.data))


def save(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    import tempfile

    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(protect(json.dumps(data).encode()))
    Path(f.name).replace(path)


def read(path):
    return json.loads(protect(path.read_bytes(), True))
