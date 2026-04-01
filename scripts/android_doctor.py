#!/usr/bin/env python3
"""Check whether the local machine has the basics needed for the Android wrapper path."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str


def run_version(cmd: list[str]) -> str:
    completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
    text = (completed.stdout or completed.stderr).strip()
    if completed.returncode != 0:
        raise RuntimeError(text or 'command failed')
    return text.splitlines()[0] if text else 'installed'


def command_check(label: str, command: str, args: list[str]) -> CheckResult:
    path = shutil.which(command)
    if not path:
        return CheckResult(label, False, f'{command} not found in PATH')
    try:
        version = run_version([path, *args])
        return CheckResult(label, True, version)
    except Exception as exc:  # pragma: no cover - platform dependent
        return CheckResult(label, False, str(exc))


def env_check(label: str, variable: str) -> CheckResult:
    value = os.environ.get(variable)
    if value:
        return CheckResult(label, True, value)
    return CheckResult(label, False, f'{variable} is not set')


def main() -> int:
    results = [
        command_check('Node.js', 'node', ['--version']),
        command_check('npm', 'npm', ['--version']),
        command_check('Java', 'java', ['-version']),
        env_check('Android SDK', 'ANDROID_HOME'),
    ]

    # ANDROID_SDK_ROOT is also common; treat it as a pass if present.
    if not results[-1].ok:
        alt = env_check('Android SDK', 'ANDROID_SDK_ROOT')
        if alt.ok:
            results[-1] = alt

    for result in results:
        status = 'OK ' if result.ok else 'MISS'
        print(f'[{status}] {result.name}: {result.detail}')

    missing = [r for r in results if not r.ok]
    if missing:
        print('\nAndroid wrapper prerequisites are incomplete.')
        return 1

    print('\nAndroid wrapper prerequisites look good.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
