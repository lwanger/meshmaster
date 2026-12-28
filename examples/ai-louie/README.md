# Example: an AI makes a cartoon model of a dog from photos

The prompt came with two photos, and the assistant (Claude Opus 5.6) had to turn a real dog into a small, printable cartoon. It drafted each stage on a separate copy, looked at its own renders from several sides, fixed what it saw, and then ran the scripts in an open MeshMaster window (**Tools > Let an assistant connect**). Another example, [an AI designs a bicycle](../ai-bicycle/README.md), shows how follow-up requests change a model. To set up your own assistant, see [Working with an AI](../../docs/ai.md).

This example was made again in December 2026, from the same photos and prompt, because MeshMaster can now taper and bend shapes.

All files are in this folder.

## Prompt 1

> Here are two pictures of my dog Louie. Use Meshmaster to make a cute, cartoony 3D model of Louie for me to 3D print.

| Photo 1 | Photo 2 |
| --- | --- |
| ![Louie, front](louie-photo-1.jpg) | ![Louie, looking up](louie-photo-2.jpg) |

The first result had a second, yellow tag behind the bone, as in photo 1.

## Prompt 2

> Get rid of the yellow tag

The assistant removed it and moved the bone tag back 1.1 mm, so that it still rests on his chest and prints as part of him.

## The result

![Louie: in color from the side and from the front, and the one-piece version for printing in a single color](louie.png)

| His face | From behind |
| --- | --- |
| ![Louie's face](louie-head.png) | ![Louie from behind](louie-back.png) |

Louie sits with his head to one side, looking up, with his mouth open and his tongue out. He is about 61 x 69 x 83 mm, and there are two versions of him:

- **In color** (left and middle): twelve pieces that fit together, in eight colors.
- **In one color** (right, drawn in gray here so the details show): a single solid piece. The pupils are shallow dents with raised highlights, so the eyes still show without paint.

The files:

- [louie.meshmaster](louie.meshmaster): the project, with both versions. The one-piece version is hidden, so the colors show.
- [louie.stl](louie.stl): the one-piece version, to print in one color.
- [louie.3mf](louie.3mf): the color version, to print in color. The pieces open as one object, each with its color.

## What the assistant did

- **Measured the photos first.** In photo 1 the muzzle is two thirds as wide as the head, the eyes sit about 30% of the way down, and the ears hang from high on the sides. The amber eyes, the blue collar and the bone tag come from photo 1; the raised head, the open mouth and the tongue come from photo 2.
- **Built him from stretched, tapered and bent shapes.** The ears are flat eggs, narrowed and bent so they hang. The tail and the tongue are bent capsules, and the legs and the neck are tapered ones.
- **Made one side and mirrored it,** then turned the whole head up and to one side.
- **Put his name on the tag** in place of the phone number.
- **Looked, and fixed what it saw.** The first eyelids made him look sleepy, so they were raised. The nostrils stuck out, and two teeth looked like tusks and would have broken off, so the nostrils were sunk and the teeth left out. The tag hung in the air, so it was moved back to touch him.
- **Made him printable.** His underside is cut flat, so he stands without a base. The pieces for each color are cut to fit each other exactly.

## Printing him

For the color version, [Printing in color](../../docs/color-printing.md) has the steps. The file has eight colors. The coat is a very dark gray, and the nose, the pupils and the buckle are black, so they show on the screen; use one black filament for both and seven filaments are enough. The name is raised, so you can also print the tag in one color and paint it.

Turn supports on: his chin, tongue, ears and tail overhang. The eye highlights are about 1 to 3 mm across and the ring on the tag is 1.5 mm thick, so they are the most fragile parts. This model has not been sliced or printed yet.

## Rebuilding him

From the `examples/ai-louie` folder:

```
meshmaster --run louie.py --run louie_join.py --run louie_one_piece.py --run louie_pieces.py --save louie.meshmaster --quit
```

[louie.py](louie.py) shapes and colors the parts, [louie_join.py](louie_join.py) joins them, [louie_one_piece.py](louie_one_piece.py) makes the version for one color and its STL file, and [louie_pieces.py](louie_pieces.py) cuts the color pieces to fit and writes the 3MF file. It takes a minute or two. There are four scripts because MeshMaster stops a script after 60 seconds (you can change that in **Edit > Preferences > Scripts**).
