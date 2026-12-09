# 57: A script that colors models by atom name

**What to build:** An example script (in `examples/`) that goes through the models in the model tree and gives each one the CPK color of the atom its name starts with, so a molecule built from spheres named "carbon 1", "oxygen 2", "H 3" and so on is colored in one run.

**Status:** needs-triage (added 2026-12-09).

## Notes
- Model colors are in place: `project.set_appearance(model, color=(r, g, b), opacity=...)`, and a model's `color` and `opacity` can be read.
- The CPK atom colors were first offered as presets in the Set color window, then taken out as too specific for the general picker (2026-12-09). They belong in this script instead.
- Match a model's name by its first word, both the element name and the symbol ("oxygen" and "O"); symbols by their capitals ("Cl", not "CL"). Leave models whose names match no atom as they are, and print which ones were skipped.
- Colors to start from (Jmol's CPK shades, 0 to 255): H (255, 255, 255), C (144, 144, 144), N (48, 80, 248), O (255, 13, 13), F (144, 224, 80), Cl (31, 240, 31), Br (166, 41, 41), I (148, 0, 148), S (255, 255, 48), P (255, 128, 0), He (217, 255, 255), B (255, 181, 181), Na (171, 92, 242), K (143, 64, 212), Mg (138, 255, 0), Ca (61, 255, 0), Si (240, 200, 160), Fe (224, 102, 51), Cu (200, 128, 51), Zn (125, 128, 176).
