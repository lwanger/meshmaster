# Tutorial 3: Scripting

A script does the same things as the window, in Python. This tutorial makes a row of pegs with a loop, groups them,
and then changes them with one line each. It uses the Script tool, and the full reference is in
[docs/scripts.md](../scripts.md).

## 1. Your first script

Open the **Script** tool (the `</>` button on the tool rail) and type:

```python
box = project.add_shape("box", size=(60, 40, 4), name="Plate")
project.set_view("fit")
```

Press **Run**. A plate appears, and the view fits it. Everything the script does is one undo step: press **Ctrl+Z**
once and the plate is gone.

## 2. Use a loop

Clear the editor and run this. It adds ten pegs in a row:

```python
pegs = []
for i in range(10):
    peg = project.add_shape("cylinder", diameter=5, height=10, name=f"Peg {i + 1}")
    project.move_to(x=i * 8, y=0, z=7, on=peg)
    pegs.append(peg)
project.set_view("fit")
```

`move_to` places the middle of a model at the point you give. The `on=` keyword says which model to move.

## 3. Name things and find them

Names make it easy to pick models later. `find` returns the models that match a name pattern. `*` stands for any
number of characters:

```python
pegs_found = project.find(name="Peg *")
print(len(pegs_found), "pegs")
```

Type that last line in the one-line box under the editor and the answer appears in the **Output** panel.

## 4. Act on a group of models

Group the pegs, then move the group in one step:

```python
row = project.group(on="Peg *", name="Row")
project.translate(z=3, on=row)
```

The group is the object you get back, so you can keep working with it.

## 5. Make copies and turn them

Use an array around an axis to make a ring of copies from one peg:

```python
ring = project.array_around("z", count=8, radius=20, about="origin", name="Ring", on="Peg 1")
```

Each copy is a separate model. `on="Peg 1"` says which peg to copy, and `about="origin"` turns the copies around the
origin of the project. To delete the ring, call `project.delete("Ring*")`.

## 6. Keep the script

Scripts live in the project. Give the script a name and **Save** it, so it is kept with the project. To use it on
another project, choose **Scripts > Export script** to save a `.py` file. Import it again with
**Scripts > Import script**.

## What you learned

- `project` is ready to use. Each call acts on the selection unless you say `on=`.
- Loops, variables and `print` work as in any Python program.
- A run is one undo step. A one-line box shows results and keeps variables from earlier runs.
- The reference lists every call: see [docs/scripts.md](../scripts.md).

Previous: [Tutorial 2, combining and cutting](2-combining-and-cutting.md).
