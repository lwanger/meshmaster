# 24: Scripts: keep or drop?

**What to build:** Decide whether scripts stay in MeshMaster. Ticket 19 added scripts that are stored in the project and can be exported as standalone files. Scripts are the one part of the project that is Python code rather than geometry, so they need a decision: do people need to export them, or should the feature go?

**Blocked by:** None (decision first)

**Status:** done (decided: keep scripts, with export; see ticket 31)

- [x] Decide: keep scripts with export, keep scripts without export, or drop them. Decided: keep, with export.
- [x] If kept, say who writes scripts and where they run (the project only, or also a standalone file). Both: stored in the project and exported as standalone files.
- [x] If dropped, remove the menu items, the project field and the tests. Not applicable: scripts are kept.
