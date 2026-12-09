# Scripting MeshMaster

A script is Python code that changes a project with the same calls the window uses. This page explains how scripts
work. The Script tool (the `</>` button on the tool rail) has a tree of every call, with its parameters, types and
an example; the file `docs/scripts.md` lists them all.

## Getting started

Open the **Script** tool, type, and press **Run**:

```python
box = project.add_shape("box", size=(40, 20, 20), name="Block")
project.translate(x=10, on=box)
project.set_view("fit")
```

- `project` is already there: the window gives every script the project you are working on. A script saved as
  a `.py` file starts with a short header that makes it.
- Every length is in the project's unit (millimeter, centimeter or inch). Angles are in degrees.
- A whole run is **one undo step**. If anything fails, nothing changes and the error says which line.

## One line at a time

The box under the editor runs one line. A value, such as `project.find()`, is shown in the **Output** panel below it.
Variables from the last **Run** and from earlier lines stay, so you can ask about them:

```python
middle = project.add_plane("x", 0)
print(middle.name)
```

Up and Down bring back earlier lines. Anything a script prints appears in the Output panel, which scrolls.

## Names

Wherever a call takes a model, plane or group, you can give its **name** as text:

```python
project.select("Block")
project.set_appearance("Block", wireframe=True)
```

A name can also be a **pattern**. `"peg*"` matches any text, `"peg ?"` one character, and a string with regular
expression characters (`.` `+` `(` `[` `|` and so on) is a regular expression: `"peg \d+"`, `"(left|right) arm"`.
The whole name must match. A call that takes several things accepts a pattern, a list, one item, or `None`. A call
that takes one thing needs the name to match exactly one.

- `project.find(name="peg*")` lists what matches; `project.get("Block")` gets exactly one.
- Names that are already taken get a number: asking for `"halves"` twice gives `"halves"` and `"halves 2"`.

## Selecting, or saying what to act on

Most calls act on the **selection**: select, then call. To say what to act on instead, give `on`: a model, plane or
group, a name or pattern, or a list of them. It is the same word everywhere:

- On calls that start with numbers or options it goes last, as a keyword (`translate`, `rotate`, `scale`, `move_to`,
  `array`, `mirror`, `boolean`, `split`, and others): `project.translate(x=5, on="peg*")`. The transforms put your
  selection back afterward.
- On calls whose whole job is to act on things (`select`, `delete`, `duplicate`, `set_appearance`, `group`,
  `ungroup`, `move_to_group`) it comes first, so you can leave the name off: `project.delete("peg*")`.

## What calls give back

Calls that make things give them back. Keep them in variables and pass them on:

```python
pieces = project.split("middle", on="Block")      # a list of the new models
halves = project.group(pieces, name="halves")     # the new group
copies = project.duplicate(halves)                # everything that was made
```

## The objects a script works with

A script talks to a few kinds of object. The help tree lists what each has: **calls** end in `()`, and **data** you
read is shown in *italics*.

| Object | Where it comes from | What it is |
| --- | --- | --- |
| `project` | given to every script | The whole project. Every call a script can make is on it. |
| model | `add_shape`, `find`, `get`, `duplicate`, ... | One mesh. Read it: `name`, `size`, `center`, `bounds`, `volume`, `triangle_count`, `hidden`, `visible`, `wireframe`, `color`, `opacity`, `mesh`. Change it with calls on `project`, for example `project.rename(model, "x")` or `project.set_appearance(model, wireframe=True)`. |
| plane | `add_plane`, `add_plane_at`, `find(kind="plane")` | A cutting plane. `name`, `origin`, `normal`, `hidden`, `section`. |
| group | `group`, `find(kind="group")` | A set of models. `name`, `members`, and `size`, `center`, `bounds` of all of them. |
| selection | `project.selection` and its relatives | What is selected now, as lists: `project.selection` (models), `project.plane_selection` (planes), `project.face_selection` (each face has `model` and `triangles`), `project.edge_selection` and `project.vertex_selection` (each has `model` and `index`). Set it with `project.select(...)`. |
| mesh | `model.mesh` | The triangles of a model: `mesh.vertices` (n by 3 numbers) and `mesh.triangles` (n by 3 vertex numbers), as numpy arrays. |

Models, planes and groups print as `<Model 'Block'>` and so on, and `print(project)` summarizes the project, so you
can look at things from the one-line box.

## Finding out what a call does: the help tree

Under the output panel of the Script tool is the help, as a tree: **project** (its calls in twelve sections, from
*Project and files* to *Measuring and checking*), then **model**, **plane** and **group**.

- **Click** a call or member to read its page: the call as you write it, what it does, each parameter with its type,
  default and meaning (**Args**), what it gives back (**Returns**), when it refuses (**Raises**), and often an
  **Example**.
- **Double-click** puts the call (up to its opening bracket) or the member into the code, where the cursor is.
- **Filter** by typing words in the box above the tree. Every word is looked for anywhere in a call's help, not only
  its name, so `hide` finds `set_appearance` and `pegs dovetail` finds `split`. Calls whose name matches come first,
  the tree opens to show them, and clearing the filter brings the whole tree back.
- Enter in the filter box stays in the box; it does not run the script.

## Saving, importing and exporting scripts

Scripts live **inside the project file**. They are not separate files unless you export them.

- **Save** in the Script tool keeps what is in the editor as a script of this project, under the name in the
  chooser at the top (**Save as...** asks for another name). The project is then marked changed; **File > Save**
  writes the project, scripts included. Opening the project brings its scripts back, and opening a project never
  runs them.
- **Run** runs what is in the editor, saved or not. A run is one undo step.
- The **Scripts** menu runs a stored script (**Run script**), starts one (**New script...**), opens one in the tool
  (**Edit script**) and removes one (**Delete script**).
- **Import script...** keeps a `.py` file in the project as a script and opens it in the tool. A header written by
  an export is left off.
- **Export script** writes a stored script to a `.py` file that runs on its own with `python file.py`. It starts with
  a short header that opens the project it was exported from; add `project.save(...)` at the end to keep the result.
  There is no undo from the command line.

The folder `examples/scripts` has scripts to import and try. `docs/scripts.md` has the full reference and how to run
scripts without the window.
