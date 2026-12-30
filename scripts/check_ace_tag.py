"""Check a tag against the version this build reports, before cutting it.

    python scripts/check_ace_tag.py ace-v1.5

Exits 0 when they agree and 1 when they do not. Members install a tag by name,
and the version is the only thing an installed bot can say about itself.
"""

import sys
import tomllib
from pathlib import Path

PYPROJECT = Path(__file__).resolve().parent.parent / "pyproject.toml"


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python scripts/check_ace_tag.py <tag>")
        return 2

    tag = sys.argv[1]
    version = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["version"]
    _, _, ace_number = version.partition("+ace.")
    if ace_number and tag == f"ace-v{ace_number}":
        print(f"{tag} matches version {version}")
        return 0

    print(f"{tag!r} does not match version {version} in pyproject.toml")
    return 1


if __name__ == "__main__":
    sys.exit(main())
