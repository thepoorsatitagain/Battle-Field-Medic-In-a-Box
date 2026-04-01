#!/usr/bin/env python3
"""Prepare the Capacitor wrapper for Android by syncing web assets and checking required files."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    ROOT / 'mobile_wrapper' / 'package.json',
    ROOT / 'mobile_wrapper' / 'capacitor.config.json',
    ROOT / 'mobile_wrapper' / 'assets' / 'icon-only.png',
    ROOT / 'mobile_wrapper' / 'assets' / 'splash.png',
]


def sync_web_assets() -> None:
    subprocess.run([sys.executable, str(ROOT / 'scripts' / 'sync_mobile_wrapper.py')], check=True)


def main() -> int:
    sync_web_assets()
    missing = [str(path.relative_to(ROOT)) for path in REQUIRED if not path.exists()]
    if missing:
        print('Missing required wrapper files:')
        for item in missing:
            print(f' - {item}')
        return 1

    print('Android wrapper prepared.')
    print('Next commands:')
    print('  cd mobile_wrapper')
    print('  npm install')
    print('  npx cap add android')
    print('  npx cap sync android')
    print('  npx cap open android')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
