#!/usr/bin/env python3
"""Deliver entry.png to the make.fun output directory.

The picture itself sits beside this file as entry.png. Running the program
copies it, byte for byte, into $MAKEFUN_OUTPUT_DIR (default /output) under
the same name, and then proves the copy is good before reporting success:

  1. the source must start with the eight-byte PNG signature;
  2. the copy is staged in a temporary file in the output directory and
     moved into place with os.replace, so a half-written file is never
     visible at the final path;
  3. the delivered file is made world-readable (mode 0644) after the
     replace, because the grader runs as a different user and the
     temporary file's default mode (0600) would leave it unreadable;
  4. the delivered file is read back and its sha256 digest and size are
     compared with the source; any mismatch exits non-zero.

If the copy is interrupted before the staging file is moved into place,
the leftover entry.png.part is removed again, so the output directory
never keeps a partial staging file.

Exit codes: 0 means entry.png was delivered and verified; 1 means the
source was missing, did not start with the PNG signature, or the
delivered copy failed the digest/size comparison.

No network, no randomness, no clock: the same input always produces the
same output.
"""

import hashlib
import os
import sys
from pathlib import Path

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
CHUNK = 65536


def digest_and_size(path):
    """Return (sha256 hex digest, byte size) for the file at path."""
    hasher = hashlib.sha256()
    total = 0
    with open(path, "rb") as handle:
        while True:
            block = handle.read(CHUNK)
            if not block:
                break
            hasher.update(block)
            total += len(block)
    return hasher.hexdigest(), total


def main():
    source = Path(__file__).resolve().parent / "entry.png"
    if not source.is_file():
        print(f"error: {source} is missing", file=sys.stderr)
        return 1

    with open(source, "rb") as handle:
        magic = handle.read(len(PNG_SIGNATURE))
    if magic != PNG_SIGNATURE:
        print("error: entry.png does not start with the PNG signature", file=sys.stderr)
        return 1

    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "entry.png"
    staging = out_dir / "entry.png.part"

    try:
        with open(source, "rb") as src, open(staging, "wb") as dst:
            while True:
                block = src.read(CHUNK)
                if not block:
                    break
                dst.write(block)
            dst.flush()
            os.fsync(dst.fileno())
        os.replace(staging, target)
        os.chmod(target, 0o644)
    finally:
        # After a successful os.replace the staging path no longer
        # exists; if the copy failed part-way, remove the partial file.
        staging.unlink(missing_ok=True)

    want = digest_and_size(source)
    got = digest_and_size(target)
    if want != got:
        print(f"error: delivered file differs (source {want}, delivered {got})",
              file=sys.stderr)
        return 1

    print(f"delivered {target} ({got[1]} bytes, sha256 {got[0]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
