"""Stage selected hunks of a file so one commit carries one concern.

Several unrelated corrections landed in the same module during this pass, and
committing whole files would blur them together. This picks the hunks of a
file's working-tree diff whose body mentions a given marker and stages only
those.

Usage:
    python -m tools.stage_hunks <path> <marker> [<marker> ...]
"""
from __future__ import annotations

import subprocess
import sys


def hunks(path: str) -> tuple[list[str], list[list[str]]]:
    """Splits `git diff` output for one file into its header and its hunks."""
    diff = subprocess.run(
        ['git', 'diff', '-U0', '--', path],
        capture_output=True, text=True, check=True,
    ).stdout.splitlines(keepends=True)
    header: list[str] = []
    blocks: list[list[str]] = []
    for line in diff:
        if line.startswith('@@'):
            blocks.append([line])
        elif blocks:
            blocks[-1].append(line)
        else:
            header.append(line)
    return header, blocks


def main() -> int:
    """
    Stages only the hunks of a file that mention one of the given markers.

    :return: The process exit status
    :rtype: int
    """
    path, markers = sys.argv[1], sys.argv[2:]
    header, blocks = hunks(path)
    chosen = [b for b in blocks if any(m in ''.join(b) for m in markers)]
    if not chosen:
        print(f'no hunk of {path} matched {markers}', file=sys.stderr)
        return 1
    patch = ''.join(header) + ''.join(''.join(b) for b in chosen)
    subprocess.run(
        ['git', 'apply', '--cached', '--unidiff-zero', '-'],
        input=patch, text=True, check=True,
    )
    print(f'staged {len(chosen)}/{len(blocks)} hunk(s) of {path}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
