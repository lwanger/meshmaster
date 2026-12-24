# Example: an AI makes a cartoon model of a dog from photos

The prompt came with two photos, and the assistant (Claude Opus 5.6) had to turn a real dog into a small, printable cartoon. It wrote MeshMaster scripts, ran them from the command line, looked at its own renders from several sides and adjusted before handing the model over. Another example, [an AI designs a bicycle](ai_example.md), shows how a follow-up request changes a model. To set up your own assistant, see [Working with an AI](ai.md).

All files are in [examples/ai-louie](../examples/ai-louie).

## The prompt

> Here are two pictures of my dog Louie. Use Meshmaster to make a cute, cartoony 3D model of Louie for me to 3D print.

| Photo 1 | Photo 2 |
| --- | --- |
| ![Louie, front](../examples/ai-louie/louie-photo-1.jpg) | ![Louie, looking up](../examples/ai-louie/louie-photo-2.jpg) |

## The result

![Louie: in color from the side and from the front, and the one-piece version for printing in a single color](../examples/ai-louie/louie.png)

Louie sits with his mouth open and his tongue out. He is about 66 x 57 x 78 mm, and there are two versions of him:

- **In color** (left and middle): the coat, collar, eyes, pupils, eye highlights and tongue are separate pieces that fit together.
- **In one color** (right): a single solid piece. The pupils are shallow dents with a raised highlight, so the eyes still show without paint.

The files:

- [louie.meshmaster](../examples/ai-louie/louie.meshmaster): the project, with both versions. The one-piece version is hidden, so the colors show.
- [louie.stl](../examples/ai-louie/louie.stl): the one-piece version, to print in one color.
- [louie.3mf](../examples/ai-louie/louie.3mf): the color version, to print in color. The six pieces open as one object, each with its color.

## What the assistant did

- **Read the photos for what makes him Louie:** a black Lab with a broad head, floppy ears, a wide blocky muzzle, amber eyes, and a blue collar with a bone-shaped tag. The smile and the tongue come from the second photo. It left the phone number off the tag.
- **Built him from stretched spheres.** A small helper in the script makes each one, tilts it and puts it in place. The collar, its ring and the tail use a torus, and the tag is a box and four cylinders.
- **Colored each part as it was made,** with `project.set_appearance(model, color=...)`.
- **Made him printable.** His underside is cut flat so he stands without a base, and the pieces for each color are cut to fit each other exactly.
- **Looked, and fixed what it saw.** From below, the tail turned out not to touch the body, so it was moved in and given a root. In one color the eyes were blank bumps, so the pupils became hollows. Those looked like empty sockets, so when Lendray asked, they were filled in to dents 0.8 mm deep.

## Printing him

For the color version, [Printing in color](color-printing.md) has the steps. The file has six colors. The coat is a very dark gray and the pupils black, so the pupils show on the screen; use one black filament for both and five filaments are enough.

Turn supports on: his chin, tongue and ear tips overhang. The eye highlights are only about 2 mm across, so they may be easier to paint. This model has not been printed yet, and the 3MF has not been opened in a slicer.

## Rebuilding him

From the `examples/ai-louie` folder:

```
meshmaster --run louie.py --run louie_join.py --run louie_pieces.py --save louie.meshmaster --quit
```

[louie.py](../examples/ai-louie/louie.py) shapes and colors the parts, [louie_join.py](../examples/ai-louie/louie_join.py) joins them, and [louie_pieces.py](../examples/ai-louie/louie_pieces.py) makes the two versions and writes the STL and 3MF files. There are three scripts because MeshMaster stops a script after 30 seconds (you can change that in **Edit > Preferences > Scripts**).
