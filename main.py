#!/usr/bin/env python3
"""Publish the bundled picture as this entry's deliverable.

The artwork for the entry is stored next to this script as ``entry.png``.
Executing the script places an exact copy of that file in the output
directory -- the directory named by the MAKEFUN_OUTPUT_DIR environment
variable, or /output when the variable is unset -- and only reports
success once the copy on disk has been proven identical to the original.

The safeguards, in the order they run:

* the source must exist and carry the eight-byte PNG signature;
* the source must fit the competition's one-mebibyte ceiling, and its
  IHDR header must not declare a side longer than 1024 pixels;
* the copy is first written to a scratch name inside the output
  directory and then renamed over the final name, so observers never
  see a truncated file at the destination;
* the renamed file is chmodded to 0644, because the scratch file is
  created with owner-only permissions while the grader reads the
  result under a different account;
* the published bytes are hashed and measured and must match the
  source exactly, otherwise the script fails.

A failed run removes the scratch file again. The script talks to no
network, reads no clock and uses no randomness, so repeated runs on
the same input behave identically. Exit status 0 means the picture
was delivered and verified; 1 means it was not.
"""

import hashlib
import os
import sys
from pathlib import Path

SIGNATURE = b"\x89PNG\r\n\x1a\n"
CEILING = 1024 * 1024
MAX_SIDE = 1024
BLOCK = 32768
SCRATCH_NAME = "entry.png.part"


def declared_size(data):
    """Return the (width, height) the PNG's IHDR chunk declares."""
    if len(data) < 24 or data[12:16] != b"IHDR":
        return None
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    return width, height


def load_picture(path):
    """Return the bytes of the PNG at *path*, or None when unusable."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        print(f"cannot read {path}: {exc}", file=sys.stderr)
        return None
    if not data.startswith(SIGNATURE):
        print(f"{path} lacks the PNG signature", file=sys.stderr)
        return None
    if len(data) > CEILING:
        print(f"{path} is {len(data)} bytes, over the {CEILING} limit",
              file=sys.stderr)
        return None
    size = declared_size(data)
    if size is None:
        print(f"{path} has no readable IHDR chunk", file=sys.stderr)
        return None
    if size[0] > MAX_SIDE or size[1] > MAX_SIDE:
        print(f"{path} declares {size[0]}x{size[1]}, over {MAX_SIDE} a side",
              file=sys.stderr)
        return None
    return data


def fingerprint(data):
    """Summarise *data* as a (sha256 hexdigest, length) pair."""
    return hashlib.sha256(data).hexdigest(), len(data)


def publish(data, directory):
    """Write *data* to directory/entry.png atomically; return the path."""
    directory.mkdir(parents=True, exist_ok=True)
    scratch = directory / SCRATCH_NAME
    final = directory / "entry.png"
    try:
        with open(scratch, "wb") as handle:
            for offset in range(0, len(data), BLOCK):
                handle.write(data[offset:offset + BLOCK])
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(scratch, final)
        os.chmod(final, 0o644)
    finally:
        scratch.unlink(missing_ok=True)
    return final


def main():
    here = Path(__file__).resolve().parent
    picture = load_picture(here / "entry.png")
    if picture is None:
        return 1

    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    target = publish(picture, out_dir)

    expected = fingerprint(picture)
    actual = fingerprint(target.read_bytes())
    if actual != expected:
        print(f"verification failed: wanted {expected}, got {actual}",
              file=sys.stderr)
        return 1

    print(f"entry.png delivered to {target} "
          f"({actual[1]} bytes, sha256 {actual[0]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
