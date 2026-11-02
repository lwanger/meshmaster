import tomllib
from pathlib import Path

from meshmaster.about import about_info


def test_about_info_shows_name_version_and_license():
    info = about_info()
    pyproject = tomllib.loads(Path("pyproject.toml").read_text())

    assert info["name"] == "MeshMaster"
    assert info["version"] == pyproject["project"]["version"]
    assert info["license"] == "MIT"
