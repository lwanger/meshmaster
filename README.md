# MeshMaster

MeshMaster is a small desktop editor for STL meshes, for getting models ready to 3D print.

## Running it

You need [uv](https://docs.astral.sh/uv/) and Python 3.14 (uv can install it for you). From the MeshMaster folder, run:

```
uv run meshmaster
```

The first run downloads the dependencies, which takes a minute. After that it starts straight away.

Other ways to start it:

```
uv run meshmaster saves/endcap.meshmaster   open a saved project
uv run meshmaster --demo                    start with a box, a sphere and a teapot
uv run meshmaster --help                    show all the options
```

## Files

- **Save and open** use MeshMaster projects, which end in `.meshmaster`. They keep the models, groups and their history.
- **Import STL** and **Export** work with ordinary `.stl` files. Export selection writes the selected models; Export each selected separately writes one file per model, and keeps a fully selected group together if you say so.

Closing the window, opening another project or starting a new one asks you to save first if there are unsaved changes.
