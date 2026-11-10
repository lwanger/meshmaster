# 07: Model list, selection, and hide and show

**What to build:** A list of every model in the project, with selection and hide and show. Operations act on the selection.

**Blocked by:** 04

**Status:** done

- [x] The list shows every model, and the selected ones are marked (tests/test_main_window.py).
- [x] Clicking a model's name selects only that model (tests/test_model_list_click.py).
- [x] Ctrl-A selects all models, and Ctrl-I inverts the selection.
- [x] Operations are greyed out when the selection is empty.
- [x] Hiding a model keeps its geometry and is saved in the project.
- [x] The selection is saved in the project file.

## Still open (GUI)

- The list shows every model with selection marked.
- Clicking a model selects only that model (the Project part is done; the click handling is GUI).
