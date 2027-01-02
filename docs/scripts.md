# Scripts

A script is a Python file that makes a series of changes to a project, with the same calls the window uses. Scripts are kept inside the project file, can be exported as standalone `.py` files, and run with `python script.py`.

## Writing a script

Inside the window a script is given a variable called `project`. Write calls on it:

```python
box = project.add_shape("box", size=(40, 20, 20))   # sizes are in the project's unit
project.select([box])
project.translate(x=10)
hole = project.add_shape("cylinder", diameter=8, height=30)
project.move_to(x=10, y=0, z=10)                     # through the middle of the box, poking out of both faces
project.select([box, hole])
project.boolean("difference")
```

- **Units.** Every length is in the project's unit (the `project.unit` setting: `"millimeter"`, `"centimeter"` or `"inch"`). Set it first with `project.set_unit("millimeter")`.
- **Selection.** Most calls act on the selection: select, then call. Calls that make something new select it. Or skip selecting: give `on=` (see below).
- **Returns.** Calls that make something give it back (a model, a plane, a group, or a list of the new models): keep it in a variable and pass it to the next call, for example `pieces = project.split(...)` then `project.group(pieces)`.
- **Where `project` comes from.** The window gives every script the variable `project`. A script exported as a `.py` file starts with a header that makes it.
- **Undo.** Each call is one undo step. A whole script run from the window is one step: Ctrl+Z takes back everything it did.
- **Errors.** A call that cannot be done raises `ValueError` with a reason in plain words (for example "The face cannot be moved that far"). Nothing is changed by the failed call. A script that fails part way is undone entirely when run from the window.
- **What a script may do.** Scripts run in a locked-down subset of Python, so that a script from someone else (in a project you open, a file you import, or written by an AI) cannot harm your computer. A script can use `project`, numbers, text, lists, loops, functions, `try`/`except`, the usual built-ins (`range`, `len`, `min`, `max`, `sum`, `sorted`, `round`, `print`, ...) and the math module (already there as math). It cannot `import`, define classes, use names or attributes that start with an underscore, call `open`, `exec`, `eval` or `getattr`, or reach the real project object. It can use files (`save`, `load_stl`, `export_stl`, `render`, `import_script`) only inside one folder: the folder of the saved project in the window, or the current folder with `--run`. A script is checked in full before it runs, and one that uses something forbidden changes nothing and says which line. A script that runs longer than 60 seconds (the `script_time_limit` setting; 0 turns it off) is stopped and changes nothing, and calls that would make an enormous amount (an `array` of more than 2000 copies, text of more than 1000 characters) are refused. In the window a script runs while a small box with a **Stop** button shows (the window cannot be used meanwhile); Stop ends it at its next line and changes nothing. The time limit and Stop also end a `boolean` (or cut or joined text) that is still working, however long it would have taken; the message then says what the script was doing. Join a few models at a time and then join the results: one call with dozens of overlapping models can take minutes. Other long calls into the mesh kernel, such as a fillet, still run to their end first, and a script can still use a lot of memory. This blocks the usual ways to do harm, but no restriction inside Python is a promise that no way exists: run only scripts you trust. For full Python, write a normal `.py` that imports meshmaster; that is your own code running, not a MeshMaster script.
- **Angles** are in degrees. **Axes** are `"x"`, `"y"` or `"z"`.

## Keeping, running and exporting

In the window, the **Scripts** menu has:
- **Run script**: choose one stored in the project. One undo step.
- **New script...** and **Edit script**: open the **Script** tool in the right panel (also on the tool rail). It has the code, **Save**, **Save as...**, **Run**, **Undo** and **Close**, and stays open while you work: run, look, undo, change, run again. A failed run says what went wrong and which line. Under the code is a box that runs one line (Enter; Up and Down bring back earlier lines), and shows the value of an expression such as `project.find()`. Below that is the help, as a tree: **project** (every call, in sections), **model**, **plane** and **group** (what a script can read from each); calls end in `()` and data is in italics. **Help > Scripting** opens the guide to how scripts work. Type any word in the filter (for example `hide` or `wireframe`) to find it anywhere in the help text, not only in names. Click a call to see its parameters with their types, what it returns and an example; double-click to put it in the code. What a script prints appears in the **Output** panel under the editor, which scrolls. **Delete script** removes a stored one.
- **Import script...**: keep a `.py` file in the project. The folder `examples/scripts` has some to try (a block with a hole, a spiral stair, a split with pegs).
- **Export script**: write a stored script as a standalone file.

Opening a project never runs its scripts.

An exported script begins with a short header that opens the project it was exported from (or starts a new one) and then has your calls:

```python
from meshmaster.project import Project

project = Project.open('C:/work/hollow_box.meshmaster')
...your calls...
project.save('result.meshmaster')   # add this to keep the result
```

Run it with `python make_base.py`, or `uv run python make_base.py` from the project folder, in an environment where `meshmaster` is installed. There is no undo from the command line. Importing an exported script leaves the header off.

From Python, without a window:

```python
from meshmaster.project import Project
project = Project.new()           # or Project.open(path)
project.add_script("make base", "project.add_shape('box')")
project.run_script("make base")
```

## From the command line

A plain script (no header) can be run by the program itself, which gives it `project`:

```
meshmaster part.meshmaster --run tweak.py --save result.stl --quit
```

- `--run FILE` runs a script file; repeat it to run several, in order, each as one undo step.
- `--run-stored NAME` runs a script kept in the opened project.
- `--save FILE` (repeat it to write several) writes the project (`.meshmaster`) or all its models as one file (`.stl`, or with their colors `.3mf` to print and `.glb` to view) after the scripts.
- `--quit` runs without a window and exits: 0 when done, 1 when a script failed, with the file, line and reason on the error output. Nothing is saved after a failure.

Without `--quit` the window opens with the scripts already run. A script that fails changes nothing, and opens in the Script tool with the error showing.

## Acting on named models: `on=`

`translate`, `rotate`, `scale`, `move_to`, `resize_to`, `array`, `array_around`, `mirror`, `boolean`, `export_stl`, `export_3mf` and `export_glb` take `on=`: a model, plane or group, a name, or a list of them. The call acts on those instead of the selection. The transforms put the selection back afterward; the calls that make copies leave the copies selected. Example: `project.translate(x=5, on=project.find(name="peg*"))`.

## Names

Wherever a script takes a model, plane or group, a name string works. A string that is exactly a name is that item. Otherwise it is a pattern: wildcards (`*` any text, `?` any one character) if it has none of the characters `. ^ $ + ( ) [ ] { } | \`, else a regular expression. A pattern must match the whole name, so `"peg"` does not find `"peg 2"`, but `"peg.*"` and `"peg*"` do. Calls that take several things (`find`, `select`, `on=`) accept patterns; calls that take one need the name to match exactly one item. A compiled `re.compile(...)` also works in `find`.

## Same words, same meaning

- `on` names what to act on: a model, plane or group, a name or pattern, or a list of them; `None` means the selection. On the calls that start with numbers or options (the transforms, `array`, `array_around`, `mirror`, `boolean`, `split`, `lay_flat`, `center_on_origin`, `export_stl`) it goes last, as `on=`. On the calls whose whole job is to act on things (`select`, `delete`, `duplicate`, `set_appearance`, `group`, `ungroup`, `move_to_group`) it comes first, so `delete("peg*")` works; `delete(on="peg*")` means the same.
- `about` is where a turn or scale, or an array's axis, is centered: `None` or `"middle"` (the middle of what is acted on), `"origin"` (0, 0, 0), or a point `(x, y, z)`.
- `name` names what a call makes; a number is added when the name is taken.
- `count` is how many in all, including the original. For `array` it is a number (along x) or `(x, y, z)`.

## Facts about models

A model (from `add_shape`, `find` and so on) has read-only facts: `name`, `size` (x, y, z extents), `center`, `bounds` (low corner, high corner), `volume`, `triangle_count`, `hidden` (`visible` is its opposite), `wireframe`, `color` (`(red, green, blue)`, or `None` for the usual color), `opacity`. Whether it is selected is a question for the project: `project.is_selected(model)`. A plane has `origin` plus `normal`. A group has `members`, and the same `size`, `center`, `bounds`. Printing any of them shows its kind and name.

## Calls

Each heading is a call on `project`.

## Project and files

### new
`Project.new()` : an empty project in the default unit.

### open
`Project.open(path)` : the project saved at `path`. Raises `ProjectFileError` when it cannot be read.

### save
`project.save(path)` : write the project (models, groups, planes, views, scripts, solids). Undo history is not saved.

### set_unit
`project.set_unit(unit)` : change the project's unit: `"millimeter"`, `"centimeter"` or `"inch"`.

### load_stl
`project.load_stl(path, unit)` : add and select the model in an STL file whose numbers are in `unit` (STL files carry no unit: ask, or say which you assumed). Returns the model. To start from an STL, run a script that calls this; the program opens only `.meshmaster` files.

### read_stl
`Project.read_stl(path)` : the mesh in an STL file as written, to pass to `add_stl_mesh`.

### add_stl_mesh
`project.add_stl_mesh(mesh, name, unit)` : add an already-read mesh whose numbers are in `unit`.

### export_stl
`project.export_stl(path, binary=True, unit=None)` : write the selected models (or all) as one STL.

### export_3mf
`project.export_3mf(path, together=True)` : write the selected models to one 3MF with their names and colors, for [printing in color](color-printing.md). Each group is one object with its models as parts, and the models in no group are one more; `together=False` makes every model an object of its own. The file says its own unit. A model without a color is light gray.

### export_glb
`project.export_glb(path)` : write the selected models to one GLB with their names, colors and opacity, for showing on a screen.

### export_selection_separately
`project.export_selection_separately(folder, binary=True, keep_groups=True, unit=None, file_type="stl", together=True)` : one file per selected model; `file_type` is `"stl"`, `"3mf"` or `"glb"`.

### export_files
`project.export_files(keep_groups=True)` : what `export_selection_separately` would write, without writing it.

## Stored scripts

### add_script
`project.add_script(name, source)` : keep a script in the project.

### remove_script
`project.remove_script(name)` : take a script out of the project.

### run_line
`project.run_line(line)` : run one line as one undo step. An expression gives back its value as text; a statement gives back `None`. This is what the one-line box in the Script tool uses.

### run_source
`project.run_source(source)` : run Python source text as one undo step, without storing it. `meshmaster.project.error_line(error)` says which line of the source a failure came from.

### run_script
`project.run_script(name)` : run a stored script as one undo step; a script that fails changes nothing.

### export_script
`project.export_script(name, path, project_path=None)` : write a stored script as a standalone `.py` file.

### import_script
`project.import_script(path, name=None)` : keep a `.py` file as a script; returns its name.

## Making models

### add_shape
`project.add_shape(kind, name=None, **sizes)` : add and select a shape, centered on x and y with its bottom on z=0. Returns the model. `name` names it (a number is added if the name is taken). Kinds and their sizes (all with defaults):
- `"box"`: `size=(x, y, z)`
- `"cylinder"`: `diameter`, `height`, `segments`
- `"cone"`: `diameter`, `height`, `segments`
- `"sphere"`: `diameter`, `segments` (how many flat pieces around, and half as many from top to bottom, so more `segments` makes it rounder both ways; from 16 to 128 of them)
- `"tube"`: `outer_diameter`, `inner_diameter`, `height`, `segments`
- `"torus"`: `ring_diameter` (across the ring, along the middle of the tube), `thickness`, `segments`
- `"capsule"`: `diameter`, `length`, `segments`
- `"pyramid"`: `sides`, `base`, `height`

### add_text
`project.add_text(text, font=None, size=10, depth=2, align="center", facing="front", position=(0, 0, 0), spin=0, line_spacing=1.5, radius=None, angle=None, curve="outward", on_face=None, offset=0, shift=(0, 0), operation=None, name=None)` : add lettering as a solid model and select it. Returns the model. The text can have several lines (`"\n"`) and markup: `**bold**`, `*italic*`, `***both***` (`\*` is a plain star). `size` is the height of capital letters, `depth` is how far the letters stand out; both are in the project's unit. `facing` is the view the text reads from (`"front"` by default, so it reads left to right in the Front view; also `"back"`, `"left"`, `"right"`, `"top"`, `"bottom"`); the letters stand out toward that view. `align` (`"left"`, `"center"`, `"right"`) sets how lines sit against each other and the origin. `position` is where the middle of the text goes across and up (for the direction it stands out, the back of the letters is at `position`, and they rise `depth` from there); `spin` turns it, in degrees, about the direction it faces. `font` is a bundled family by name (`"Lato"` (the default), `"Bricolage Grotesque"`, `"Lora"`, `"IBM Plex Serif"`, `"IBM Plex Mono"`, `"Erica One"`, `"Nothing You Could Do"`; case does not matter; `"Lora Bold"` is Lora with bold as the base style) or the path of a `.ttf` or `.otf` file. A style a family lacks shows in the nearest one. Curved text: give `radius` (the radius of the cylinder, at the back of the letters) or `angle` (the degrees of arc the text covers, which sets the radius from the text's length), not both. `curve="outward"` stands the letters on the outside of the cylinder (it lies behind the text, which reads from outside); `"inward"` on the inside (the cylinder lies in front of the text). Place on a face: `on_face` is a face (for example `project.face_selection[0]`); the text lies on it reading upright (up is the world's +Z along the face, +Y on a face that looks up or down), centered on the middle of the face's extent (so a notch in the face does not pull it aside), and the facing and position arguments are not used. `offset` is how far the back of the letters is from the face along its outward direction (0 stands them on it, negative sinks them in), `shift` is (across, up) from the face's center. `operation="join"` adds the text to the face's model (raised letters), `"cut"` cuts it from the model (sunk letters; use `offset=-depth` to sink them flush); the model keeps its name, color and group, and it is one undo step. Curved text is centered on `position`, whatever the alignment; to wrap a jar whose axis is Z at the origin, use `position=(0, -radius, z)` with `facing="front"`. Raise text by joining it to a model with `boolean("union")`, sink it by cutting it with `boolean("difference")`. Raises `ValueError` for empty text, a size, depth or line spacing that is not positive, an unknown font, align, facing, curve or operation, a radius or angle that does not fit (text that would wrap a full turn), an operation without `on_face`, a position given with `on_face`, a character the font lacks, or a glyph the geometry kernel cannot build.

### duplicate
`project.duplicate(on=None, name=None)` : copies of models, planes or groups (the selection by default). A group is copied as a new group of copies. Returns everything made, as a list (a new group last among the models); the copies are selected. `name` names the copies (the new group, if groups were given).


### delete
`project.delete(on=None)` : delete models, planes or groups (the selection by default). Deleting a group deletes its models.


## Selecting

### select
`project.select(on=None)` : select exactly these. Takes one item, a list, or `None` (nothing). Items can be models, planes or groups, or their names or patterns; a group selects its models.


### find
`project.find(kind="model", name=None, group=None, selected=None)` : a list of what matches. `kind` is `"model"`, `"plane"`, `"group"` or `"all"`; `name` is an exact name, a wildcard pattern (`"peg*"`, `"peg ?"`) or a regular expression (`"peg \d+"`, `"(left|right) arm"`); see Names below; `group` limits models to one group; `selected=True` keeps only the selected ones.

### get
`project.get(name)` : the one model, plane or group with this name. Raises an error that suggests close names if there is none, or if the name is not unique.

### is_selected
`project.is_selected(item)` : whether this model, plane or group (or its name) is selected. A group is selected when all its models are.

### rename
`project.rename(item, name)` : give a model, plane or group a new name. One undo step.

### select_all
`project.select_all()`

### invert_selection
`project.invert_selection()`



### select_face
`project.select_face(model, index, add=False)` : select the flat face that triangle `index` of the model belongs to.

### select_face_toward
`project.select_face_toward(model, side, add=False)` : select the largest flat face that points toward `side`: `"top"` (+z), `"bottom"`, `"front"` (-y), `"back"`, `"left"` (-x), `"right"`, or a direction `(x, y, z)`. Raises `ValueError` when no face points that way.

### select_all_edges
`project.select_all_edges(model)` : select every edge of the model's solid, ready for `fillet` or `chamfer`.

### select_edges_of_face
`project.select_edges_of_face(model, side, outer_only=False)` : select the edges around the largest face that points toward `side` (as in `select_face_toward`). `outer_only=True` takes just its outer outline, leaving the edges of holes in it: the outer rim of a tube's top, for a chamfer.

### select_edge_loop
`project.select_edge_loop(model, near=None, edge=None, around=None, add=False)` : select a whole loop of edges from one of them, such as the rim of a hole or the edge around its floor. The loop starts at the edge nearest the point `near=(x, y, z)` (or at edge number `edge`) and runs on from edge to edge wherever the next one carries straight on, stopping at any corner sharper than 30 degrees. A round hole made of flat strips is followed all the way around, and the edges up its wall are left. On a shape with sharp corners (a box) that is one edge: give `around="top"` (a side or a direction) to take the whole outline of the face beside the edge that points that way. `add=True` adds the loop to the selected edges.

```python
project.select_edge_loop(block, near=(0, 9.5, 15))   # the floor of a hole whose axis runs along x, 9.5 from its middle
project.chamfer(0.5)
```

### edge_loops
`project.edge_loops(model)` : the closed loops of edges of a model, largest first, to find one without knowing where its edges are. Each is a dict with `edge`, the number of one of its edges, to give as `select_edge_loop(model, edge=...)`; `edges`, how many it has; `center`; `size`, its extent along x, y, z; `length`; `axis`, the direction it faces when flat, else `None`; `diameter` when round, else `None`. Outlines with sharp corners, such as a box's top, are not listed.

### select_vertex
`project.select_vertex(model, index, add=False)`

### select_edge
`project.select_edge(model, index, add=False)` : select edge `index` of the model's exact solid. A box has 12 edges, numbered 0 to 11; to select them all use `select_all_edges`.

### selection
`project.selection` : the selected models.

### plane_selection
`project.plane_selection` : the selected planes.

### face_selection
`project.face_selection` : the selected faces, each as (model, triangle indices).

### edge_selection
`project.edge_selection` : the selected edges.

### vertex_selection
`project.vertex_selection` : the selected corners.

## Transforming the selection

### translate
`project.translate(x=0.0, y=0.0, z=0.0)` : move by a distance.

### move_to
`project.move_to(x=None, y=None, z=None)` : move so the middle of the selection's bounding box is at the given position, per axis.

### center_on_origin
`project.center_on_origin(x=True, y=True, z=True)`

### rotate
`project.rotate(axis="z", degrees=0.0, about=None)` : turn about an axis through `about` (the middle of the selection by default).

### scale
`project.scale(factor=None, x=None, y=None, z=None, about=None)` : scale by a factor, or per axis.

### resize_to
`project.resize_to(x=None, y=None, z=None, keep_proportions=True)` : scale so the bounding box measures the given size.

### lay_flat
`project.lay_flat(face=None, plane=None)` : turn a model so a face lies on the bottom or on a plane.

### bend
`project.bend(degrees, toward=None, axis=None, hold="start", part=None, add_triangles=True)` : bend the selected models into an arc, together. 90 degrees is a quarter circle. `toward` is the side it curves to (`"left"`, `"right"`, `"front"`, `"back"`, `"top"`, `"bottom"`, or a direction). A bend so sharp that the inside would fold into itself is refused, and the message says the most it can be.

### taper
`project.taper(factor, axis=None, hold="start", part=None, add_triangles=True, curve=None)` : make the far end narrower or wider: 0.5 is half as wide as the end that is held. With `hold="middle"` both ends get that size. `curve` is how the sides run: `"straight"`, `"smooth"` (starting and ending gently), `"bulge"` (rounded out) or `"hollow"` (like the bell of a trumpet).

### twist
`project.twist(degrees, axis=None, hold="start", part=None, add_triangles=True, curve=None)` : turn the far end against the one that is held. `curve="smooth"` starts and ends gently.

For all three, `axis` is the long way of the shape (`"x"`, `"y"` or `"z"`; the longest way when left out), `hold` is what stays where it is (`"start"`, which is the bottom, left or front end; `"end"`; or `"middle"`), and `part=(0.5, 1)` acts on only the upper half, carrying the rest along; a taper or twist of a part is `"smooth"` unless `curve` says otherwise, so that it blends into the rest. Long triangles are cut into shorter ones only where the curve needs them; `add_triangles=False` leaves the triangles as they are.

### transform_by
`project.transform_by(matrix)` : apply a 4 x 4 matrix.

### mirror
`project.mirror(axis=None, plane=None, name=None)` : add a mirrored copy of each selected model. Returns the copies.

### array
`project.array(count=(1, 1, 1), gap=(0.0, 0.0, 0.0), name=None)` : a grid of copies; `count` per axis, `gap` between them. Returns the new copies (not the originals). `name` names them.

### array_around
`project.array_around(axis="z", count=2, angle=360.0, radius=None, rise=0.0, about=None, name=None)` : copies turned about an axis (a ring, or a spiral with `rise`). Returns the new copies.

### array_layout
`project.array_layout(count=(1, 1, 1), gap=(0.0, 0.0, 0.0))` : where `array` would put its copies, changing nothing.

### array_around_layout
`project.array_around_layout(axis="z", count=2, angle=360.0, radius=None, rise=0.0, about=None)` : the same for `array_around`.


## Reducing triangles

### reduce_polygons
`project.reduce_polygons(on=None, keep=None, count=None, tolerance=None)` : fewer triangles for the models, keeping their shape; one undo step. Give `keep` (a fraction, such as 0.5, kept by each model) or `count` (the total for all the models, shared out in proportion to their triangles), not both; with neither it keeps half. `tolerance` is the most the surface may move, in the project unit; with none it has no limit. A closed model stays closed: a reduction that would open it is refused. Returns the models reduced. Raises `ValueError` when nothing is selected, when `keep` is not between 0 and 1, when a `count` is not less than the triangles together, or when the surface would move more than `tolerance`. Example: `project.reduce_polygons(keep=0.25, tolerance=0.1)`.

## Combining and cutting

### boolean
`project.boolean(operation, keep_originals=False, base=None, name=None, color_from=None)` : `"union"`, `"difference"` or `"intersection"` of the selected models. Returns the new model, named `name` if given. It takes the color and opacity of `color_from` (a selected model or its name); by default, of the base of a difference (the piece kept), otherwise of the first selected model.

### decrease
`project.decrease(blend=None, on=None, detail=None, name=None)` : fill the creases where shapes meet, so they flow into each other like clay (other programs call this a smooth union, or a fillet of inside edges); one undo step. Several models become one, and they may overlap. `blend` is how round the creases become, in the project unit; with none it is 3% of the longest side. Gaps and grooves narrower than about twice the blend are filled too, so cut fine lines afterward. `detail` is the size of the smallest shapes kept: smaller is finer and slower. The surface is made anew, so sharp outside edges are rounded by about one `detail`, and the exact faces that `push_pull`, `chamfer` and `fillet` need are dropped. Returns the model, in the first model's color and selected. Raises `ValueError` when nothing is selected, when `blend` or `detail` is not more than 0, when a model is not closed, or when `detail` is too fine for the size. Example: `project.decrease(blend=3, on=["Body", "Leg*"])`.

### split
`project.split(plane, on=None, keep="both", joints=None)` : cut models with a plane. `keep` is `"both"`, `"above"` or `"below"`. `joints` is `None`, `{"kind": "pegs", "count": 2, "diameter": ..., "length": ..., "clearance": ...}` or `{"kind": "dovetail", "count": 1, "width": ..., "depth": ..., "clearance": ...}` (several dovetails are spread evenly across the cut); missing values are chosen from the cut, and the default clearance is 0.2 mm. Returns the new pieces, named `<name> low` and `<name> high` (the original is replaced; pegs stick out of one piece into the other, so a piece can be longer than half). `plane` is a plane or its name, from `project.add_plane("x", 0)` (a plane across the x axis; `"y"`, `"z"` likewise). Models the plane did not cut are left alone; their names are in `project.last_skipped`.

## Shaping (exact solids)

### push_pull
`project.push_pull(face, distance)` : move a face along its outward normal. Positive pulls out, negative pushes in. `face` is an item of `project.face_selection`.

### chamfer
`project.chamfer(length)` : cut the selected edges flat.

### fillet
`project.fillet(radius)` : round the selected edges. Raises `ValueError` when the radius is too large, and says the largest that fits (the limit itself may be refused too: use a little less).

### split_face
`project.split_face(model, a, b)` : divide a face along the line between two points on its outline.

## Planes

### add_plane
`project.add_plane(axis, offset, name=None)` : a plane perpendicular to an axis. Returns the plane.

### add_plane_at
`project.add_plane_at(origin, normal, name=None)` : a plane through a point with a normal.

### add_plane_on_face
`project.add_plane_on_face(offset=0.0)` : a plane on the selected face.

### add_plane_parallel
`project.add_plane_parallel(offset=0.0)` : a plane parallel to the selected plane.

## Photos on planes

A plane can hold a photo, to model against as a backdrop. The middle of the photo is the plane's origin, so `translate`, `move_to`, `rotate` and `scale` (by one factor) with `on=` that plane move, turn and resize the photo. Photos are saved inside the project file, so anyone the project is sent to gets them too; no export carries them.

### add_photo
`project.add_photo(path, view="front", plane=None, width=None, height=None, opacity=1.0, name=None, offset=None)` : put a picture (JPEG, PNG, BMP, GIF, TIFF or WebP) on a new plane just behind the models as seen from `view` (`"front"`, `"back"`, `"left"`, `"right"`, `"top"` or `"bottom"`), upright, and as tall as the models unless a `width` or a `height` is given (both stretch it). `offset=` puts the new plane there along its axis instead. With `plane=` it goes on that plane. Returns the plane, which is selected.

### set_photo
`project.set_photo(plane, width=None, height=None, turn=None, opacity=None, locked=None)` : change the photo on a plane, keeping its middle where it is. With a `width` or a `height` the other follows; with both the photo is stretched. `turn` is degrees from upright, counterclockwise. `locked=True` keeps it from being moved, turned or resized, and clicks in the 3D view go through it.

### resize_photo
`project.resize_photo(plane, a, b, distance)` : resize the photo so that two points on it (a and b) are `distance` apart. Use it when the real distance between two things in the photo is known. The first point stays where it is.

### remove_photo
`project.remove_photo(plane)` : take the photo off the plane. The plane stays; `delete` removes both.





## Groups

### group
`project.group(on=None, name=None)` : put models (the selection by default) in a new group. Returns the group.


### group_of
`project.group_of(model)` : the group a model is in, or `None`.

### ungroup
`project.ungroup(on=None)` : dissolve groups, and take models out of the groups they are in. Models then belong to no group.


### move_to_group
`project.move_to_group(on, group)` : put models into an existing group, out of the groups they were in.


## Display

### set_appearance
`project.set_appearance(on=None, visible=None, wireframe=None, color=None, opacity=None)` : change how models, planes or groups are drawn. Only the settings given change: `visible=False` hides, `visible=True` shows, `wireframe=True` draws edges only, `color` gives models their own color, `opacity` (0 to 1) makes them see-through (these three not for planes). A color is `(red, green, blue)` from 0 to 255, `"#rrggbb"`, or a name such as `"red"`; `color="default"` goes back to the usual color. Color and opacity are saved in the project file, but no export (STL) carries them. A change of color or opacity is an undo step; showing, hiding and wireframe are not.

```python
project.set_appearance("oxygen*", color=(255, 13, 13))
project.set_appearance("bond*", color=(200, 200, 200), opacity=0.5)
```

### set_section
`project.set_section(plane, side)` : hide one side of a plane in the view (`"front"` or `"back"`).

### toggle_section
`project.toggle_section(plane)` : switch the section view on a plane on or off.

### flip_section
`project.flip_section(plane)` : show the other side.

## Looking and checking

### set_view
`project.set_view(name)` : set the camera: `"top"`, `"bottom"`, `"front"`, `"back"`, `"left"`, `"right"`, `"fit"` (every shown model), `"fit selection"`, or the name of a saved view. Only what is on screen changes. It is shown when the script has run without an error.

### describe
`project.describe()` : the project as plain data: unit, models (name, size, min, max, volume, triangles, closed, visible, group), groups, planes (with the photo on each, if any), scripts, the selected names and the selected faces (model, normal, center, area, size).

### render
`project.render(path, view="iso", size=(800, 600), models=None, photos=True, perspective=True, camera=None)` : write a PNG picture, drawn off screen with no window. `view` is `"iso"`, `"front"`, `"back"`, `"left"`, `"right"`, `"top"` or `"bottom"`, or `"sheet"` for four views (iso, front, top, right) in one picture, which checks a whole part at a glance; `models` limits what is drawn. Photos on planes are drawn too unless `photos=False`. `perspective=False` draws without perspective, which is best for comparing a model with a photo behind it. `camera` draws from exactly one place instead of from a `view`: a dict with `position`, `look_at`, `up` (each (x, y, z)) and, if wanted, `view_angle` in degrees.

### render_orbit
`project.render_orbit(path, axis="z", degrees=360.0, seconds=5.0, fps=12, clockwise=True, back_and_forth=False, loop=True, size=(600, 450), background="white", view="iso", models=None, photos=False, camera=None, centered=False)` : write an animated GIF in which the models turn. `seconds` is the time for one full rotation, so half a turn takes half as long. `back_and_forth=True` turns there and back again, and `loop=False` plays it once. A higher `fps` (frames a second) is smoother and makes a larger file. `background` is a color, or `None` for see-through. It starts from `view` (as for `render`, but not `"sheet"`), or from exactly `camera`, and then turns around the place that camera looks at. `centered=True` makes that view the middle of the turn: `degrees=90` then goes from 45 degrees on one side of it to 45 on the other. Photos on planes are left out unless `photos=True`.

### measurement
`project.measurement()` : angle and distances between the two selected faces or planes.

### is_watertight
`project.is_watertight(model)` : whether the model's surface is closed.

### polygon_count
`project.polygon_count(model)` : the triangle count.

### project_polygon_count
`project.project_polygon_count()` : the triangle count of all models.

### selection_extent
`project.selection_extent()` : the middle and size of the selection.

### undo
`project.undo()` : and `project.redo()`, `project.can_undo()`.
