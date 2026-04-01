#!/usr/bin/env python3
"""Copy the standalone mobile client into the Capacitor wrapper web directory."""

from __future__ import annotations

import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'mobile_client'
DST = ROOT / 'mobile_wrapper' / 'www'
SKIP = {'README.md'}


def main() -> None:
    if not SRC.exists():
        raise SystemExit(f'Source mobile client directory not found: {SRC}')
    if DST.exists():
        shutil.rmtree(DST)
    DST.mkdir(parents=True, exist_ok=True)

    for item in SRC.iterdir():
        if item.name in SKIP:
            continue
        target = DST / item.name
        if item.is_dir():
            shutil.copytree(item, target)
        else:
            shutil.copy2(item, target)

    print(f'Synced {SRC} -> {DST}')


if __name__ == '__main__':
    main()
