"""Version 3 of Fallingwater: version 2 with stone in several colors and a sky all around it. No more triangles.

Run from the repo folder:  .venv/Scripts/python examples/fallingwater/fallingwater_v3.py
Writes examples/fallingwater/fallingwater_v3.meshmaster (a number is added when that name is taken), and
sky.jpg, the picture of the sky. --stones 1, 2 or 3 chooses how many stone colors (3 if left out).
"""
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

import fallingwater_v2 as v2

STONES = {1: ("#b9af9f",), 2: ("#c4b9a7", "#a3998b"), 3: ("#c6bba9", "#a69d90", "#b5a183")}   # the third is a warm tan


SIDES, RADIUS = 16, 1100                # the sky is this many panels, this many feet from the middle of the house
LOW, HIGH = -620, 700                   # feet: from under the land to above the trees
MIDDLE = (28, 28)


def paint_sky(path, width=4096, height=784):
    """Paint a sky that goes all the way around: pale low down, blue above, with soft clouds. Worked out here, not
    a photo. Its left and right edges meet."""
    g = np.random.default_rng(1935)
    up = 1 - np.mgrid[0:height, 0:width][0] / height                # 0 at the bottom, 1 at the top
    cloud = np.zeros((height, width))
    for k in range(6):                                              # smooth random patches, large to small
        across, down = 8 * 2 ** k, 3 * 2 ** k
        dots = g.random((down, across))
        dots = np.hstack([dots[:, -4:], dots, dots[:, :4]]).astype(np.float32)   # goes around
        side = 4 * width // across
        big = Image.fromarray(dots).resize((width + 2 * side, height), Image.Resampling.BICUBIC)
        cloud += np.asarray(big)[:, side:side + width] / 1.8 ** k
    cloud = (cloud - cloud.mean()) / cloud.std()
    cloud = np.clip((cloud + .1) / 2, 0, 1) ** .9 * np.clip((up - .25) / .2, 0, 1) * .8
    t = np.clip((up - .05) / .8, 0, 1)[..., None] ** .8
    sky = np.array([222, 232, 236.]) * (1 - t) + np.array([104, 154, 202.]) * t
    sky = sky * (1 - cloud[..., None]) + np.array([250, 250, 248.]) * cloud[..., None]
    Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8)).save(path, quality=90)


def add_sky(project, path):
    """Stand the picture around the house in flat panels, like the inside of a drum. Look at it from inside."""
    F = v2.v1.FT
    whole = Image.open(path)
    step = whole.width // SIDES
    wide = 2 * RADIUS * np.tan(np.pi / SIDES)
    with tempfile.TemporaryDirectory() as folder:
        for k in range(SIDES):
            part = Path(folder) / f"sky{k}.png"
            whole.crop((k * step, 0, (k + 1) * step, whole.height)).save(part)
            plane = project.add_photo(str(part), view="front", width=wide * F, height=(HIGH - LOW) * F,
                                      name=f"sky {k + 1}", offset=0)
            turn = -360 * k / SIDES                                 # the next panel stands to the right of this one
            a = np.radians(turn)
            project.move_to(x=0, y=0, z=0, on=plane)
            project.rotate("z", turn, about="origin", on=plane)
            project.move_to(x=(MIDDLE[0] - RADIUS * np.sin(a)) * F, y=(MIDDLE[1] + RADIUS * np.cos(a)) * F,
                            z=(LOW + HIGH) / 2 * F, on=plane)
            project.set_photo(plane, locked=True)
        part = Path(folder) / "floor.png"                           # and below it, the color of the lowest sky
        Image.new("RGB", (8, 8), whole.getpixel((0, whole.height - 1))).save(part)
        floor = project.add_photo(str(part), view="top", width=2.1 * RADIUS * F, height=2.1 * RADIUS * F,
                                  name="sky floor", offset=0)
        project.move_to(x=MIDDLE[0] * F, y=MIDDLE[1] * F, z=(LOW + 12) * F, on=floor)   # it cuts through the panels, so no gap shows
        project.set_photo(floor, locked=True)
    project.select([])


if __name__ == "__main__":
    count = int(sys.argv[sys.argv.index("--stones") + 1]) if "--stones" in sys.argv else 3
    scene = v2.build(STONES[count])
    sky = v2.HERE / "sky.jpg"
    if not sky.exists(): paint_sky(sky)
    add_sky(scene.project, sky)
    v2.save(scene, "fallingwater_v3")
