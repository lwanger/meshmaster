# 58: Groups inside groups

**What to build:** Let a group hold other groups as well as models, to any depth, in the model list, the file and scripts. The case that asked for it: a protein, where each chain is a group and inside it are the chain's parts (by element, by residue, by domain), and a whole chain can be shown, hidden, selected or moved as one.

**Status:** needs-triage (added 2026-12-09).

## Notes
- Today a model is in at most one group, and groups hold only models (see CONTEXT.md, **Group**).
- Found while building 7O3W (6 chains, ~9,900 atoms). That model uses one model per element per chain, with one group per chain, because one model per atom would be ~9,900 rows. Nested groups would allow chain > element > atom, or chain > residue.
- To decide: whether selecting a group selects its subgroups (likely yes); whether the eye on a parent hides everything inside; how Group/Ungroup act on nested groups; what `project.group`, `ungroup` and `move_to_group` take in scripts; how the file stores the tree (keep older files opening).
