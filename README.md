# MeshMaster

MeshMaster is a small desktop editor for STL meshes. Use it to make, combine, measure and clean up 3D models, then
export them as STL files for printing or other tools.

Meshmaster also supports using AI agents to create and modify models. See the documentation or help menu for more information.

The source code for this project can be found at: https://github.com/lwanger/meshmaster

Let me know what you think of this project by leaving comments in the Github project's discussion area (https://github.com/lwanger/meshmaster/discussions).

Note: Claude code was used extensively for coding the project.

## What it does

- **Shapes and planes.** Add boxes, spheres, cylinders, cones and pyramids, or cutting planes across X, Y and Z or
  parallel to a face.
- **Editing.** Move, rotate and scale models by dragging handles or typing exact values. Push or pull faces, chamfer
  or fillet edges, and split a face along two points.
- **Combining.** Boolean union, difference and intersection of models; split models with a plane; mirror across a
  plane; make arrays of copies, linear or around an axis.
- **Groups.** Group models, move them together, and ungroup them.
- **Measuring.** Measure the distance between two faces or planes, and check whether a model is watertight.
- **Scripts.** Write Python that makes the same changes the window does. See [Scripting](#scripting) below.
- **Units.** Each project has a unit (millimeter, centimeter or inch).

## Running it

You need [uv](https://docs.astral.sh/uv/) and Python 3.14 (uv can install it for you). From the MeshMaster folder, run:

```
uv run meshmaster
```

The first run downloads the dependencies, which takes a minute. After that it starts straight away.

Other ways to start it:

```
uv run meshmaster saves/endcap.meshmaster   open a saved project
uv run meshmaster --demo                    start with a box, a sphere and a cone
uv run meshmaster --help                    show all the options
```

Press **Ctrl+K** to find any command by part of its name. The **Help** menu has the keyboard shortcuts and the
scripting guide.

## Files

- **Save and open** use MeshMaster projects, which end in `.meshmaster`. They keep the models, groups, planes, scripts
  and history.
- **Import STL** and **Export** work with ordinary `.stl` files. Export selection writes the selected models; Export
  each selected separately writes one file per model, and keeps a fully selected group together if you say so.

Closing the window, opening another project or starting a new one asks you to save first if there are unsaved changes.

## Tutorials

Three walkthroughs, also under **Help > Tutorials** in the app:

- [Tutorial 1: getting around, and basic geometry](docs/tutorials/1-basic-geometry.md)
- [Tutorial 2: other shapes, cutting and measuring](docs/tutorials/2-combining-and-cutting.md)
- [Tutorial 3: scripting](docs/tutorials/3-scripting.md)

## Scripting

A script is Python that changes the project you are working on. Open the **Script** tool, or use the **Scripts** menu.
Scripts live in the project. To keep one as a file, use **Export script**; **Import script** brings one back.

```python
box = project.add_shape("box", size=(40, 20, 20), name="Block")
project.translate(x=10, on=box)
project.set_view("fit")
```

- [docs/scripting.md](docs/scripting.md) is the guide: how scripts run, names, selecting, the objects, and the help tree.
- [docs/scripts.md](docs/scripts.md) is the reference for every call.
- The **Help > Scripting** menu item shows the guide inside the app.
- The `examples/scripts` folder has complete scripts: `box_with_hole.py`, `pegged_split.py` and `spiral_stair.py`.
- [Example: an AI designs a bicycle](docs/ai_example.md) shows two prompts and the two versions of the model (files in `examples/ai-bicycle`), and [a cartoon dog from two photos](docs/ai_example_louie.md) (files in `examples/ai-louie`).

## Changes

See [CHANGELOG.md](CHANGELOG.md) for what changed in each version.

## Development

Run the tests with:

```
uv run pytest
```
