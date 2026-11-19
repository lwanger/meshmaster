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

Most calls act on the **selection**: select, then call. Two ways to say it directly instead:

- `items` is the first parameter of calls whose whole job is to act on things (`select`, `delete`, `duplicate`,
  `set_appearance`, `group`, `ungroup`).
- `on=` goes last on calls that take numbers or options first (`translate`, `rotate`, `scale`, `move_to`, `array`,
  `mirror`, `boolean`, `split`, and others): `project.translate(x=5, on="peg*")`. The transforms put your selection
  back afterward.

## What calls give back

Calls that make things give them back. Keep them in variables and pass them on:

```python
pieces = project.split("middle", on="Block")      # a list of the new models
halves = project.group(pieces, name="halves")     # the new group
copies = project.duplicate(halves)                # everything that was made
```

## Reading facts

A model has `name`, `size`, `center`, `bounds`, `volume`, `triangle_count`, `hidden`, `visible` and `wireframe`.
A plane has `origin` and `normal`. A group has `members`, `size`, `center` and `bounds`. The help tree shows them in
*italics* under **model**, **plane** and **group**; calls end in `()`.

## Errors

A call that cannot be done raises an error in plain words ("The face cannot be moved that far") and changes nothing.
The Script tool shows it with the line number and puts the cursor there.

## Views

`project.set_view("fit")`, or `"top"`, `"front"` and so on, or the name of a view you saved, changes the camera once
the script has run.

## Where scripts live

Scripts are kept inside the project file and can be exported as `.py` files that run with `python script.py`. The
folder `examples/scripts` has some to try.
