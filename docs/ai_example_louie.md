# Example: an AI makes a cartoon model of a dog from photos

The prompt came with two photos, and the assistant (Claude) had to turn a real dog into a small, printable cartoon. It wrote a MeshMaster script, ran it from the command line, looked at its own renders from several sides and adjusted before handing it over. Another example, [an AI designs a bicycle](ai_example.md), shows how a follow-up request changes a model. To set up your own assistant, see [Working with an AI](ai.md).

All files are in [examples/ai-louie](../examples/ai-louie).

## The prompt

> Here are two pictures of my dog Louie. Use Meshmaster to make a cute, cartoony 3D model of Louie for me to 3D print.

| Photo 1 | Photo 2 |
| --- | --- |
| ![Louie, front](../examples/ai-louie/louie-photo-1.jpg) | ![Louie, looking up](../examples/ai-louie/louie-photo-2.jpg) |

## What the assistant did

- **Read the photos for what makes him Louie:** a black lab with a big head, floppy ears, brown eyes, a broad muzzle and a collar with a tag. It simplified these into cartoon shapes: a big round head, large eyes, long hanging ears.
- **Built it from stretched spheres.** Each part (body, chest, head, muzzle, nose, ears, legs, paws, tail, collar, tag) is a sphere resized to a different length, width and height, then joined with a union into one closed model. A small helper in the script makes each one.
- **Made it printable.** He sits on a thin oval base so he stands flat on the print bed, and every part overlaps its neighbors so nothing floats.
- **Checked its work with renders.** `project.describe()` confirms one closed model with its size and volume, and `project.render()` drew it from the front, sides and above. A few details changed after looking: the first eyes were hidden inside the head, so they were moved out and made bigger.

![Louie](../examples/ai-louie/louie-iso.png)

![Louie from four sides](../examples/ai-louie/louie-views.png)

![3D print of the Louie model](../examples/ai-louie/3d_print_small.jpg)

## The result

[louie.py](../examples/ai-louie/louie.py) is the script, and the model is [louie.stl](../examples/ai-louie/louie.stl) (also [louie.meshmaster](../examples/ai-louie/louie.meshmaster)). It is about 62 x 47 x 63 mm, one solid, in one color.

To rebuild it, from the `examples/ai-louie` folder:

```
meshmaster --run louie.py --save louie.stl --save louie.meshmaster --quit
```

## Limits

- It is one color, so the black coat, brown eyes and blue collar come from the filament you pick, or from paint.
- The collar and tag are thin features and may print faintly at this size.
- This is the first result. Further changes (a longer muzzle, a head tilt, an open mouth) were each a small edit to the script and a rerun.

## Addendum: Louie again, in color (December 22, 2026)

The same prompt, three weeks later, with two things changed: the assistant was Claude Opus 5.6, and MeshMaster could now give models colors (added in version 0.4.3).

![The new Louie: in color from the side and from the front, and the one-piece version for printing in a single color](../examples/ai-louie/louie-color.png)

This Louie sits with his mouth open and his tongue out. The script colors each part as it builds it with `project.set_appearance(model, color=...)`: black coat, amber eyes, pink tongue, blue collar and bone tag.

He is about 78 mm tall, and there are two versions to print:

- **In color** (left and middle): the coat, collar, eyes, pupils, eye highlights and tongue are separate pieces that fit together. STL files hold no color, so each piece is its own file and gets its color in the slicer.
- **In one color** (right): a single solid piece. The pupils are hollowed out so the eyes still show without paint.

The files are in [examples/ai-louie/color](../examples/ai-louie/color):

- One color: [louie_one_piece.stl](../examples/ai-louie/color/louie_one_piece.stl).
- In color: [coat](../examples/ai-louie/color/louie_coat.stl), [collar](../examples/ai-louie/color/louie_collar.stl), [eyes](../examples/ai-louie/color/louie_eyes.stl), [pupils](../examples/ai-louie/color/louie_pupils.stl), [eye highlights](../examples/ai-louie/color/louie_glints.stl) and [tongue](../examples/ai-louie/color/louie_tongue.stl). Load all six into the slicer together as one object, so they stay lined up, then give each its color.
- To change him: the project, [louie.meshmaster](../examples/ai-louie/color/louie.meshmaster), and the two scripts, [louie.py](../examples/ai-louie/color/louie.py) and [louie_pieces.py](../examples/ai-louie/color/louie_pieces.py).

Turn supports on: his chin, tongue and ear tips overhang. The eye highlights are only about 2 mm across, so they may be easier to paint.

To rebuild the project, from the `examples/ai-louie/color` folder (two steps, because MeshMaster stops a script after 30 seconds):

```
meshmaster --run louie.py --save step1.meshmaster --quit
meshmaster step1.meshmaster --run louie_pieces.py --save louie.meshmaster --quit
```
