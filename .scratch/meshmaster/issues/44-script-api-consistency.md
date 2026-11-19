# 44 Script API: one consistent set of calls, typed and documented

Status: done. Decisions: old names removed, annotations and Google docstrings for all calls, done before tickets 42, 41, 43 and 39. A test (tests/test_api_docs.py) fails for any call without annotations or a documented Args and Returns.

## Why
Using scripts for real showed the calls were added one at a time and do not feel like one language:

- One thing, one name: `delete`, `delete_planes`, `delete_group`; `duplicate`, `duplicate_planes`, `duplicate_group`;
  `hide(model)`, `set_plane_hidden(plane, hidden)`, `set_planes_hidden(planes, hidden)`; `rename_model`, `rename_plane`,
  `rename_group`; `ungroup`, `ungroup_models`.
- Singular or plural: `set_wireframe(model, on)` and `hide(model)` take only one model, while `delete(models)` takes
  many. There is no way to hide `"peg*"` or a whole group.
- `on` means two things: the target (`translate(on=...)`) and a switch (`set_wireframe(model, on)`).
- `about` means a point in `rotate` and `"middle"`/`"origin"` in `array_around`.
- Targets come three ways: the selection (`translate`), a parameter (`hide(model)`) or `models=None` meaning the selection.
- Facts are attributes (`model.hidden`) but changed with calls (`hide`).
- Help types are guessed from parameter names; annotations and docstring Args/Returns do not exist yet.

## Proposal
1. **Verbs take items.** One call per verb, first parameter `items` (a model, plane, group, name, pattern or list; None
   = the selection): `delete`, `duplicate`, `hide`, `show`, `set_wireframe(items, wireframe)`, `rename(item, name)`,
   `ungroup`. The `*_planes`, `*_group` and `*_model` forms stay as hidden aliases (not in help) so existing scripts run.
2. **Same target rule everywhere**: `items=None` (selection) as the first parameter, with `on=` removed in favor of it,
   or `on=` kept only for calls that read the selection implicitly (transforms). One rule, stated in About scripts.
3. **One meaning per parameter name** across the API (`about`, `count`, `gap`, `name`, `keep`).
4. **Types**: PEP 484 annotations on every public call; the help reads them instead of a name table.
5. **Docs**: Google-style docstrings (summary, Args, Returns, Raises, Example) on every call; `docs/scripts.md` generated
   from them or checked against them, so the three stay in step.
6. A test that lints the API: every public call is annotated, has Args for every parameter and a Returns line.

## Decisions needed
- Break old names, or keep them as hidden aliases?
- Annotations plus Google docstrings for all ~90 calls (a long but mechanical job; can use a cheaper model for the writing)?
- Do this before tickets 42, 41, 43 and 39 (they add more calls), or after?
