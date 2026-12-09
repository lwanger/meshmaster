# Example: make a model of a molecule

This is a real session: a molecule file, a one-line prompt, and a follow-up that puts the hydrogens in a group of their own. The assistant (Claude) turned each atom in the file into a sphere, sized and colored by its element, with model colors (**View > Set color…**, or `color=` in `project.set_appearance`). Other examples: [an AI designs a bicycle](ai_example.md), [a cartoon dog from photos](ai_example_louie.md) and [an AI asks before it builds a two-color block](ai_example_am_pm.md). To set up your own assistant, see [Working with an AI](ai.md).

All files are in [examples/ai-caffeine](../examples/ai-caffeine).

## Prompt 1

The prompt came with [caffeine_3d.sdf](../examples/ai-caffeine/caffeine_3d.sdf), caffeine's 3D structure from [PubChem](https://pubchem.ncbi.nlm.nih.gov/compound/2519): a list of the 24 atoms with their positions, then the bonds between them.

> Please create a space filling model of the caffeine molecule in the attached file.

A *space-filling* model shows each atom as a ball as big as the room the atom takes up, so the balls overlap. The prompt leaves the rest open, and the assistant chose:

- **Sizes:** each atom's van der Waals radius (Bondi's values: hydrogen 1.20 Å, carbon 1.70, nitrogen 1.55, oxygen 1.52).
- **Colors:** the CPK colors molecule viewers use: carbon gray, nitrogen blue, oxygen red, hydrogen white.
- **Scale:** 1 Å to 10 mm, so the molecule is about 10 cm across: easy to look at, and printable.
- **Names:** each sphere is named for its element and numbered ("carbon 3", "oxygen 1"), so the model list reads like the molecule. All 24 are in one group, **caffeine**.

![Caffeine, 24 atoms](../examples/ai-caffeine/prompt1-iso.png)

## Prompt 2

> Please add any missing Hydrogens and place them in a group so their visibility can be toggled easily.

PubChem's 3D structure already has all ten hydrogens (caffeine is C8H10N4O2), so the assistant checked each atom's bonds, found none missing, and said so. A model is in at most one group, so the hydrogens moved out of **caffeine** into a new group, **hydrogens**, leaving the 14 other atoms in **caffeine**. One click on the eye of the hydrogens row hides them all and shows the rings underneath.

| With the hydrogens | Without them |
| --- | --- |
| ![Caffeine from above](../examples/ai-caffeine/with-hydrogens.png) | ![Caffeine from above, hydrogens hidden](../examples/ai-caffeine/without-hydrogens.png) |

In the MeshMaster window, the model list shows the two groups, and each atom's swatch shows its color:

![The model in the MeshMaster window](../examples/ai-caffeine/window.png)

## Appendix: how it was made

**A first try from a 2D file.** The session started with a .mol file that was a flat 2D drawing of caffeine, as chemistry drawings often are. It had only the 14 heavy atoms, every bond about the same length, and no hydrogens. The assistant worked out the missing hydrogens from the bonds each atom makes (carbon 4, nitrogen 3, oxygen 2): one on a carbon in the five-sided ring, set in the ring's plane, and three on each of the three methyl groups, set around the methyl's bond at the tetrahedral angle. That model looked right, but the spacing was only as good as the drawing, so the person asked for PubChem's 3D structure and the example was run again from it. The screenshot above is from the first try; the 3D model looks almost the same.

**The script.** In the session, the assistant wrote a short Python program that read the molecule file and built the project. [caffeine.py](../examples/ai-caffeine/caffeine.py) does the same as a MeshMaster script, in two parts, one for each prompt. Scripts cannot read arbitrary files, so it carries the file's atoms and bonds itself. From the `examples/ai-caffeine` folder:

```
meshmaster --run caffeine.py --save caffeine.meshmaster --quit
```

The calls are few: `add_shape("sphere", diameter=..., segments=48)` for each atom, `move_to` to place it, `set_appearance(atom, color=(r, g, b))` to color it, and `group` for the groups.
