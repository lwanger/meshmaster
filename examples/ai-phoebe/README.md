# Example: an AI makes a cartoon figure of a person from photos

Faces are the hardest thing to get right, because everyone is an expert on them. Here the assistant (Claude Opus 5.6) turned photos of Phoebe into a small cartoon figure. It drafted each part on its own, drew it from several sides, fixed what it saw, and then followed the changes it was asked for. Two other examples are [a cartoon dog from two photos](../ai-louie/README.md) and [a bicycle](../ai-bicycle/README.md). To set up your own assistant, see [Working with an AI](../../docs/ai.md).

Phoebe gave her permission to use her photos here. All files are in this folder.

## Prompt 1

> We're going to do several different models all based on the woman pictured in the photos in the attached folder. Please do all of these in Meshmaster using the currently open window session that you should be able to connect to. The first version should be cartoony like we did with Louie.
>
> Let's review your plan and through process before executing, then make sure to show us what commands you're doing while you execute.

| Front | From above | Side | Back |
| --- | --- | --- | --- |
| ![Phoebe from the front](phoebe-photo-1.jpg) | ![Phoebe from above, looking up](phoebe-photo-2.jpg) | ![Phoebe from the side](phoebe-photo-3.jpg) | ![Phoebe from behind](phoebe-photo-4.jpg) |

The first figure was made in December 2026, before MeshMaster had Decrease.

## Prompt 2

> Let's redo the Phoebe example with all the latest features like reshape and decrease!

This page shows the figure from the second prompt, made from the same photos.

## The result

![Phoebe: in color from the side and from the front, and the one-piece version for printing in a single color](phoebe.png)

| Her face | From behind |
| --- | --- |
| ![Phoebe's face](phoebe-face.png) | ![Phoebe from behind](phoebe-back.png) |

Phoebe stands on a round base, in a pink turtleneck and a ribbed red cardigan, with part of a peeled orange in one hand and a segment of it in the other. She is about 48 x 47 x 105 mm, and there are two versions of her:

- **In color** (left and middle): 22 pieces that fit together, in 17 colors.
- **In one color** (right, drawn in gray here so the details show): a single solid piece. The pupils and the line of her smile are hollows, so they still show without paint.

The files:

- [phoebe.meshmaster](phoebe.meshmaster): the project, with both versions. The one-piece version is hidden, so the colors show.
- [phoebe.stl](phoebe.stl): the one-piece version, to print in one color.
- [phoebe.3mf](phoebe.3mf): the color version, to print in color. The pieces open as one object, each with its color.

## What the assistant was asked to change

The first version from prompt 2 followed the photos closely, but a likeness is more than measurements. The changes:

- Make the hair smoother, with less detail.
- Leave out the earrings.
- Show only the fruit of the orange and the segment, with nothing white: no pith, and no napkin under it.
- Make the base 25% taller.
- Try an open smile with teeth. It was tried twice, and the small closed smile was kept.

## What the assistant did

- **Measured the photos first,** as parts of the length of the face: how wide it is, how far down the eyes and the mouth sit, and how far the hair reaches to the sides.
- **Built rounded shapes and melted them together with [Decrease](../../docs/scripts.md).** The head, the hair, the hands and the cardigan each start as many simple shapes, and come out as one smooth surface.
- **Used a little blend for small things and a lot for soft ones.** The fingers stay separate with a blend of 0.4 mm. The hair has a blend of 1.6 mm, which turns its strands into broad, gentle waves.
- **Cut fine lines last.** Decrease fills narrow grooves, so the lines beside her mouth are cut after it.
- **Set the face on the skin where it really is.** The eyes, brows, lips and glasses are placed by reading how far forward the skin comes at each point.
- **Turned and tipped the head a little,** so that she does not stand stiffly.
- **Looked, and fixed what it saw.** The first eyelids made her look stern, so the eyes got almond-shaped openings. The first one-piece version smeared her lips and glasses, so its parts are joined exactly instead.

## Printing her

For the color version, [Printing in color](../../docs/color-printing.md) has the steps. Several colors are close to each other, such as the two grays of her hair and brows, so fewer filaments are enough.

Turn supports on: her chin, the ends of her hair, her arms and her hands overhang. The frame of her glasses is about 1 mm thick, so it is the most fragile part. This model has not been sliced or printed yet.

## Rebuilding her

From the `examples/ai-phoebe` folder:

```
meshmaster --run phoebe_01_head.py --run phoebe_02_face.py --run phoebe_03_hair.py --run phoebe_04_body.py --run phoebe_05_cardigan.py --run phoebe_06_sleeves.py --run phoebe_07_hands.py --run phoebe_08_buttons.py --run phoebe_09_pose.py --run phoebe_10_one_piece_head.py --run phoebe_11_one_piece_body.py --run phoebe_12_one_piece.py --run phoebe_13_color_head.py --run phoebe_14_color_body.py --run phoebe_15_files.py --save phoebe.meshmaster --quit
```

It takes about four minutes. There are 15 scripts because MeshMaster stops a script after 60 seconds (you can change that in **Edit > Preferences > Scripts**):

- Steps 1 to 8 shape and color the parts: [head](phoebe_01_head.py), [face](phoebe_02_face.py), [hair](phoebe_03_hair.py), [body](phoebe_04_body.py), [cardigan](phoebe_05_cardigan.py), [sleeves](phoebe_06_sleeves.py), [hands](phoebe_07_hands.py) and [buttons](phoebe_08_buttons.py).
- [Step 9](phoebe_09_pose.py) turns her head and thins out the triangles.
- Steps 10 to 12 make the version for one color: [the head](phoebe_10_one_piece_head.py), [the body](phoebe_11_one_piece_body.py), and [both joined](phoebe_12_one_piece.py).
- Steps 13 and 14 cut the color pieces to fit each other: [the head](phoebe_13_color_head.py) and [the body](phoebe_14_color_body.py).
- [Step 15](phoebe_15_files.py) writes the files.
