"""Rebuild data/patternscope.db from the gzip parts in data/dist/ (runs during the Render build).
Does nothing if the database already exists, unless --force is given.

    python -m tools.unpack_db
"""
import gzip
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DB = DATA / "patternscope.db"


def unpack(force=False):
    if DB.exists() and not force:
        print(f"{DB.name} already there: nothing to do")
        return
    parts = sorted((DATA / "dist").glob("patternscope.db.gz.part*"))
    if not parts:
        print("no packed database found in data/dist: the app will start empty")
        return
    raw = gzip.decompress(b"".join(p.read_bytes() for p in parts))
    DB.write_bytes(raw)
    print(f"{DB.name} rebuilt from {len(parts)} part(s): {len(raw) / 1e6:.0f} MB")


if __name__ == "__main__":
    unpack("--force" in sys.argv)
