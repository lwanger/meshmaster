# 04: Load and export STL

**What to build:** Load an STL into the project with a chosen unit, and export the whole project in the project's unit.

**Blocked by:** 02

**Status:** done (every item built; closed 2026-11-16)

- [x] Loading asks which unit the STL is in and converts the model to the project's unit. (The unit is a parameter in the Project interface; the dialog comes with the GUI.)
- [x] Export writes binary STL by default, with a text option.
- [x] A load followed by an export reproduces the original geometry within tolerance.
