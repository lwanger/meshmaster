"""CHANGELOG.md has an entry for the version being released."""
from pathlib import Path

from meshmaster import __version__

CHANGELOG = Path(__file__).resolve().parent.parent / "CHANGELOG.md"


def test_the_changelog_has_an_entry_for_the_current_version():
    text = CHANGELOG.read_text(encoding="utf-8")
    assert f"## [{__version__}] - " in text


def test_the_newest_entry_is_the_current_version():
    headings = [line for line in CHANGELOG.read_text(encoding="utf-8").splitlines() if line.startswith("## [")]
    headings = [h for h in headings if not h.startswith("## [Unreleased]")]  # work since the last version
    assert headings[0].startswith(f"## [{__version__}]")
