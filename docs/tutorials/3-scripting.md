# Tutorial 3: Scripting

A script does the same things as the window, in Python. This tutorial builds a row of spheres with a loop, groups
them, makes a ring of copies, and then shows how to find out what else you can do. Open the **Script** tool (the `</>`
button on the tool rail). The full list of calls is in [docs/scripts.md](../scripts.md).

## 1. Your first script

Type this in the editor and press **Run**:

```python
plate = project.add_shape("box", size=(60, 40, 4), name="Plate")
project.set_view("fit")
```

A plate appears and the view fits it. A whole run is **one undo step**: press **Ctrl+Z** once and the plate is gone.

`project` is already there. It is the project you are working on, so every call starts with `project.`.

## 2. Try a line at a time

The box under the editor runs one line at a time. Type this there and press **Enter**:

```python
project.find()
```

The answer appears in the **Output** panel below the box. Now type:

```python
plate = project.find(name="Plate")[0]
plate.volume
```

The first line sets a variable, and the second line uses it. Variables from the last **Run** and from earlier lines
stay, so you can ask about them. This is like a calculator that remembers its values.

## 3. Use a loop

Clear the editor, and run this. It adds ten spheres in a row:

```python
pegs = []
for i in range(10):
    ball = project.add_shape("sphere", diameter=6, name=f"Ball {i + 1}")
    project.move_to(x=i * 8, y=0, z=5, on=ball)
    pegs.append(ball)
project.set_view("fit")
```

`move_to` places the middle of a model at the point you give. The `on=` keyword says which model to move. Without it,
the call would act on the selection.

## 4. Find models by name

`find` returns the models that match a name. `*` stands for any number of characters:

```python
balls = project.find(name="Ball *")
print(len(balls), "balls")
```

## 5. Group and move

Group the balls and move the group in one step:

```python
row = project.group(on="Ball *", name="Row")
project.translate(z=3, on=row)
```

The group is returned, so you can keep working with it.

## 6. Make a ring of copies

`array_around` makes copies of a model in a circle. Copy one ball, turning about the origin:

```python
ring = project.array_around("z", count=8, radius=20, about="origin", name="Ring", on="Ball 1")
```

Each copy is a separate model. `on="Ball 1"` says which ball to copy, and `about="origin"` turns the copies around the
origin of the project. To delete the whole ring, run `project.delete("Ring*")`.

## 7. Finding out more: the help tree

You do not need to remember every call. The **Script** tool has a help tree below the code:

- The calls are grouped by topic, such as Project and files, Making and deleting, Selection, Groups,
  Transformations and Copies. Each object (project, model, plane, group, selection) has its own branch with its
  calls and data.
- Each entry is marked as a **call** (something you run) or **data** (a value you read, such as `volume`).
- Click an entry to see its details: what it does, its parameters with their types, what it returns, and an example.

To find something quickly, type in the **filter** box above the tree. It matches **any word** in the help text, not
only the name. For example:

- type `copy` to find the calls that make copies;
- type `volume` to find the data that gives a model's volume;
- type `undo` to find undo and redo.

Pressing **Enter** in the filter keeps the focus in the filter, so you can type the next word.

## 8. Read the guide

The **Help** menu has **Scripting**, which opens the scripting guide in a window that stays open while you work. It
covers:

- how scripts run, and what a run does to undo;
- names, selecting with `on=`, and the objects a script works with;
- how to use the help tree and the filter;
- saving, importing and exporting scripts.

The `examples/scripts` folder in the MeshMaster folder has complete scripts to read and run. Start with `box_with_hole.py`.

## 9. Keep a script

Scripts live in the project. Press **Save** in the Script tool to keep this one with the project. To use it in
another project, choose **Scripts > Export script** to save a `.py` file, and **Scripts > Import script** to bring it
back.

## What you learned

- `project` is ready to use. Calls act on the selection unless you say `on=`.
- Loops, variables and `print` work as in any Python program.
- The one-line box and the Output panel let you ask questions about the project.
- The help tree and its filter show every call and data member, with examples.
- **Help > Scripting** has the full guide, and [docs/scripts.md](../scripts.md) has the reference.

Previous: [Tutorial 2, other shapes and measuring](2-combining-and-cutting.md).
