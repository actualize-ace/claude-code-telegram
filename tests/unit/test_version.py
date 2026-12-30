"""An ACE build says which ACE build it is.

Members install a tag, so the version the bot reports has to name that tag.
``ace-v1`` to ``ace-v1.4`` all reported 1.6.0 and could not be told apart.
"""

import re
import subprocess
import sys
from pathlib import Path

from src import __version__

REPO_ROOT = Path(__file__).resolve().parents[2]
CHECK = REPO_ROOT / "scripts" / "check_ace_tag.py"


def _check(tag: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CHECK), tag], capture_output=True, text=True, timeout=60
    )


def test_version_names_the_newest_ace_release_in_the_changelog():
    # Mutation: put 1.6.0 back in pyproject.toml, or add a newer changelog
    # heading without a new version.
    changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    newest = re.search(r"^## \[ace-v([\d.]+)\]", changelog, re.MULTILINE)

    assert newest is not None
    assert __version__.endswith(f"+ace.{newest.group(1)}")


def test_tag_check_accepts_the_tag_this_version_names():
    # Mutation: make the check always fail.
    result = _check("ace-v" + __version__.partition("+ace.")[2])

    assert result.returncode == 0, result.stdout + result.stderr


def test_tag_check_refuses_every_other_tag():
    # Mutation: make the check always pass, or compare with startswith.
    this_tag = "ace-v" + __version__.partition("+ace.")[2]

    for tag in ("ace-v1", "ace-v1.4", this_tag + "1", "v" + __version__, "", "ace-v"):
        result = _check(tag)
        assert result.returncode == 1, tag
        assert __version__ in result.stdout
