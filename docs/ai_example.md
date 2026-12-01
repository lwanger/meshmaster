# Example: an AI designs a bicycle

This is a real session, start to finish: two prompts, two versions of one model. The assistant (Claude) wrote a MeshMaster script, ran it from the command line, looked at its own renders and fixed what it saw. No window was open and nothing was modeled by hand. To set up your own assistant, see [Working with an AI](ai.md); another example, [a cartoon dog from photos](ai_example_louie.md), starts from pictures; the calls it used are in [Scripts](scripts.md).

All files are in [examples/ai-bicycle](../examples/ai-bicycle).

## Prompt 1

> Claude, use meshmaster to design a new part. Make a bicycle model

The assistant picked a scale (1:10, in millimeters) and wrote small helpers in the script: `link` (a tube between two points), `across` (a bar along y), `wheel` and `join`. It built the wheels (tire, rim, spokes, hub), a diamond frame, fork and handlebars, saddle and drivetrain, and joined them into one closed model. After each run it called `project.describe()` (sizes, volumes, closed or not) and `project.render()` (iso, side and top views) to check the result. An early saddle made of three overlapping blobs looked like a bowling pin, so the assistant redid it before showing anything.

**Version 1** ([bicycle_v1.py](../examples/ai-bicycle/bicycle_v1.py), [STL](../examples/ai-bicycle/bicycle_v1.stl), [project](../examples/ai-bicycle/bicycle_v1.meshmaster)):

![Version 1](../examples/ai-bicycle/v1-iso.png)

The saddle is a flat box with a smaller box for the nose, and the pedals are plain boxes:

| Saddle | Pedals and drivetrain |
| --- | --- |
| ![Version 1 saddle](../examples/ai-bicycle/v1-saddle.png) | ![Version 1 drivetrain](../examples/ai-bicycle/v1-drivetrain.png) |

## Prompt 2

> The seat and the pedals are blocky. Please refine those.

Only the saddle and pedal code changed; the rest of the script was left alone.

- **Saddle:** a cone lying along x and resized (`resize_to` with `keep_proportions=False`) to a wide rear and narrow nose, plus a rounded rear, a small nose tip and two rails to the seat post.
- **Pedals:** the same boxes with every edge rounded (`select_all_edges` then `fillet(0.6)`), each on its own axle.

**Version 2** ([bicycle_v2.py](../examples/ai-bicycle/bicycle_v2.py), [STL](../examples/ai-bicycle/bicycle_v2.stl), [project](../examples/ai-bicycle/bicycle_v2.meshmaster)):

![Version 2](../examples/ai-bicycle/v2-iso.png)

| Saddle | Pedals and drivetrain |
| --- | --- |
| ![Version 2 saddle](../examples/ai-bicycle/v2-saddle.png) | ![Version 2 drivetrain](../examples/ai-bicycle/v2-drivetrain.png) |

Side view of version 2:

![Version 2 side](../examples/ai-bicycle/v2-side.png)

## Reproduce it

From the `examples/ai-bicycle` folder:

```
meshmaster --run bicycle_v2.py --save bicycle_v2.meshmaster --save bicycle_v2.stl --quit
```

Use `bicycle_v1.py` for the first version. Each run also writes its renders (`v1-*.png`, `v2-*.png`) to the current folder.

## Limits

Each version is one solid, so the wheels do not turn. Spokes, chain and stays are thin for a small print. The version 2 saddle nose is still a little bulbous.

## Takeaways

- Renders from `project.render()` are how the assistant "sees" the model; without them it would be guessing.
- A change request is a small edit to part of the script and a rerun, so earlier work is kept.
- Scripts run in a restricted subset of Python (no imports, files only inside one folder), but read what an assistant wrote before trusting it. See [Safety](ai.md#safety).
