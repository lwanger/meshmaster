# Example: an AI builds a caffeine molecule from a .mol file

This is a real session: a chemistry file, a one-line prompt, and a follow-up that puts the hydrogens in a group of their own. The assistant (Claude) turned the file's atoms into spheres, sized and colored each one by its element, and worked out where the hydrogens the file leaves out must go. It uses model colors (**View > Set color…**, or `color=` in `project.set_appearance`). Other examples: [an AI designs a bicycle](ai_example.md), [a cartoon dog from photos](ai_example_louie.md) and [an AI asks before it builds a two-color block](ai_example_am_pm.md). To set up your own assistant, see [Working with an AI](ai.md).

All files are in [examples/ai-caffeine](../examples/ai-caffeine).

## Prompt 1

The prompt came with [caffeine.mol](../examples/ai-caffeine/caffeine.mol), a standard molecule file (a list of atoms with their positions, then the bonds between them):

> Please create a space filling model of the caffeine molecule in the attached file.

The prompt asks for a *space-filling* model, the kind where each atom is a ball as big as the room the atom takes up, so the balls overlap. It leaves the rest open, and the assistant chose:

- **Sizes:** each atom's van der Waals radius (Bondi's values: hydrogen 1.20 Å, carbon 1.70, nitrogen 1.55, oxygen 1.52).
- **Colors:** the CPK colors molecule viewers use (carbon gray, nitrogen blue, oxygen red, hydrogen white).
- **Scale:** 1 Å to 10 mm, so the molecule is about 10 cm across: easy to look at, and printable.
- **Names:** each sphere is named for its element and numbered ("carbon 3", "oxygen 1"), so the model list reads like the molecule.

The file had a catch. It lists 14 atoms, but caffeine is C8H10N4O2: the file leaves out the 10 hydrogens, as chemistry drawings often do. A space-filling model without them looks wrong, so the assistant added them. Each atom makes a set number of bonds (carbon 4, nitrogen 3, oxygen 2), and whatever the file's bonds leave over are hydrogens. That gave one hydrogen on a carbon in the five-sided ring, set in the ring's plane and pointing away from the ring, and three on each of the three methyl groups, set around the methyl's bond at the tetrahedral angle.

## Prompt 2

> Please add any missing Hydrogens and place them in a group so their visibility can be toggled easily.

A model is in at most one group, so the assistant made two: **caffeine**, the 14 atoms from the file, and **hydrogens**, the 10 it added. One click on the eye of the hydrogens row hides them all, and shows the ring structure underneath.

| Iso | Top | Hydrogens hidden |
| --- | --- | --- |
| ![Caffeine](../examples/ai-caffeine/caffeine-iso.png) | ![Caffeine from above](../examples/ai-caffeine/caffeine-top.png) | ![Caffeine without its hydrogens](../examples/ai-caffeine/no-hydrogens-iso.png) |

## How it was made

In the session, the assistant wrote a short Python program that read the .mol file and built the project. [caffeine.py](../examples/ai-caffeine/caffeine.py) does the same as a MeshMaster script. Scripts cannot read arbitrary files, so it carries the file's atom and bond lists in the script itself. From the `examples/ai-caffeine` folder:

```
meshmaster --run caffeine.py --save caffeine.meshmaster --quit
```

The calls are few: `add_shape("sphere", diameter=..., segments=48)` for each atom, `move_to` to place it, `set_appearance(atom, color=(r, g, b))` to color it, and `group` for the two groups.

## Limits

- The .mol file is a flat 2D drawing with every bond drawn about the same length. Caffeine really is flat (only the methyl hydrogens stand out of the plane), so the shape is right, but the spacing between atoms is approximate. A 3D .mol file, such as the ones PubChem offers, would give true positions.
- The hydrogen rules cover what caffeine needs: one hydrogen on a ring atom and three on a methyl group. Other molecules need more cases (two hydrogens on an atom, hydrogens on nitrogen or oxygen).
- The spheres overlap but are separate models. To print it as one piece, union them first (Boolean tool); the union takes its color from the model chosen in **Color from**.

## Takeaways

- A chemistry file is a fine starting point: the atoms and bonds are all the assistant needs.
- Check what a file leaves out. Here the missing hydrogens would have made the model wrong, and the assistant added them and said so.
- Model colors and groups make a molecule readable: the color says which element an atom is, and a group puts a whole kind of atom behind one eye.
