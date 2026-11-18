# 40: Scripts: return values, finding things, names, and more help

**What to build:** A script can find the models, planes and groups it needs, gets back what it makes, can name what it adds, and the help says what every call takes and returns. Raised by the user after trying to group and duplicate the two halves of the pegged split and finding no way to get at them.

**Blocked by:** 31 (done, phase 1)

**Status:** needs-triage (added 2026-11-18)

## Proposed design

**What a script can see.** `project` is the only name a script is given (plus Python's own, and anything it imports). It is a `Project`; `docs/scripts.md` and the help must say so on the first line.

**Return values.** Today `add_shape` returns the model, but `split`, `boolean`, `mirror`, `duplicate`, `group` and others return nothing, so a script cannot refer to what they made.
- A call that makes one thing returns it (`add_shape` returns the model, `add_plane` the plane, `group` the group).
- A call that can make several returns a **list** of what it added, even if there is one (`split`, `boolean`, `array`, `array_around`, `mirror`, `duplicate`).
- What a call makes is also the selection afterward, as in the window, so `project.selection` works too.
- The help says what each call returns.

**Finding things.**
- `project.models`, `project.planes`, `project.groups`: the lists (documented, read only).
- `project.find(kind=None, name=None, group=None, selected=None)` returns a list. `kind` is `"model"`, `"plane"` or `"group"` (default: models). `name` matches exactly, or as a pattern with `*` (`"Box*"`). `group` limits to the members of a group (by object or name). `selected=True` limits to the selection.
- `project.get(name)` returns the one item with that name (models first, then planes, then groups); raises if there is none or more than one.

**Names or objects.** Any call that takes a model, plane or group accepts either the object or its name as text (`project.select(["Box 1"])`, `project.group(["left", "right"], name="halves")`). Names are what the person sees in the model list, so that is the natural handle; the object is what a call returns.

**Acting on things without selecting them first.** Today every transform (`translate`, `rotate`, `scale`, `move_to`, `resize_to`, `mirror`, `array`, `duplicate`, `fillet`...) acts on the selection, as in the window, so a script has to `project.select([model])` first, and a model object has no `translate` of its own (it holds data, not calls). That is clumsy in a script and hides state. Proposal:
- Every call that acts on the selection takes `on=` (a model, plane or group, or its name, or a list of them): `project.translate(x=10, on="Box 1")`. Without `on=` it acts on the selection, as now. The selection afterwards is what the call acted on or made, as in the window.
- Models, planes and groups get **read-only facts** a script needs to decide things: `model.name`, `.size`, `.center`, `.bounds`, `.volume`, `.triangles`, `.hidden`; `plane.origin`, `.normal`; `group.members`. These are listed in the help ("What a model is").
- No `model.translate(...)` for now: one way to do each thing (`project.translate(on=model)`) keeps the help and the docs short.

**Selecting.** `project.select(...)` should take what a person would try, not only a list of models:
- one item or a list: `project.select(block)` and `project.select([block])` both work;
- `None` or `[]` selects nothing (`project.select([])` works today; `None` is an error);
- models, planes and groups, by object or by name, in one call: a group selects all its members, and planes select as planes (`project.select([block, "XY plane"])`), as a click does in the window;
- an item that is not there says so ("There is no model, plane or group named 'Blok'. Did you mean 'Block'?").
This is the pattern for all calls that take things: the same set of forms, one error message.

**Types in the help.** Each parameter shows its type and meaning, for example `select(items: model | plane | group | name | list of these | None)`, `translate(x: number = 0, y: number = 0, z: number = 0, on: items = selection)`, `boolean(operation: "union" | "difference" | "intersection", ...)`, with what is returned (`-> list of models`). The type text is written once, beside each call, and used by the help list, the docs and the error messages when an argument is the wrong kind ("select expects a model, plane, group or name, not a number").

**The view.** A script cannot move the camera today, because the camera belongs to the window, not the project. Proposal: `project.set_view(name)`, with the standard views (`"front"`, `"back"`, `"left"`, `"right"`, `"top"`, `"bottom"`, `"iso"`) and `"fit"` (frame everything), or a saved view's name. It records the request on the project (the same place the saved camera lives), and the window applies it when the run finishes. Without a window it does nothing and does not fail. `project.set_view("fit")` as the last line of a script then does what a person would do. Fit after run could also be a checkbox on the Script tool.

**Naming what is added.** Every call that adds geometry takes `name=` (and `names=` where it makes several: `split`, `array`, `mirror`, `duplicate`). A taken name gets a number, as in the window.

**Run one line.** In the Script tool, a one-line input under the code: type a call (`project.add_shape("box", name="base")`), press Enter, it runs as one undo step and the returned value is shown below it (the models' names, for a list of models). Up and Down recall earlier lines. Makes it quick to try a call before putting it in the script.

**Help.**
- A first entry, "About scripts", in the call list: what `project` is, what is and is not available, units, the selection, undo, names and objects, return values.
- Each call's entry shows its **parameters with what they mean, what it returns**, and a short example.
- docs/scripts.md gets the same, and a test keeps every call's "Returns:" line present.

## To build
- [ ] Returns and `name=` on every call that adds geometry, with tests; update the examples (the pegged split then groups and duplicates the halves by the returned list)
- [ ] `models`, `planes`, `groups`, `find`, `get`; names accepted for objects in every call that takes one; `on=` on the calls that act on the selection; the read-only facts on models, planes and groups
- [ ] `select` takes one item, a list, None, models, planes and groups, by object or name; one "nothing like that" message with a suggestion
- [ ] Types of parameters and return values written beside each call; used by the help, docs and wrong-kind errors
- [ ] `set_view` and fit after run
- [ ] One-line input with history in the Script tool
- [ ] Help: "About scripts" entry, "Returns" for every call, an example per call; `docs/scripts.md` in step

## Questions
- Should `add_shape` return a list too, for consistency (`[box] = project.add_shape(...)`)? Leaning no: one thing in, one thing out.
