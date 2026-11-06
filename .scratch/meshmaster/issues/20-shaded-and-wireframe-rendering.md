# 20: Shaded and wireframe rendering

**What to build:** Switch the 3D view between shaded and wireframe rendering. The switch applies to the whole project by default, and can also apply to the selection, a single model, or a group.

**Blocked by:** 05

**Status:** done

- [x] A view toggle switches the whole project between shaded and wireframe. (Wire button at the top of the model list; tests/test_wireframe.py)
- [x] The toggle can apply to the selection, a single model, or a group instead. (Wire buttons per model and group; View > Toggle wireframe for selection, shortcut W; tests/test_selection_wireframe.py)
- [x] Rendering mode does not change the geometry, export, or printability results. (tests/test_wireframe.py)

## Open

- Whether the rendering mode is saved in the project file, or is a per-session view setting.
- How a mixed project looks when some models are shaded and others are wireframe.
- Where the toggle lives: View menu, toolbar, or both.
