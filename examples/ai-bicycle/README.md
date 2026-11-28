# Case study: an AI designs a bicycle

An assistant (Claude) built this model by writing a MeshMaster script, running it from the command line, looking at its own renders, and fixing what it saw. No window was open and nothing was modeled by hand. See [docs/ai.md](../../docs/ai.md) for how to set this up.

![Bicycle](bicycle-iso.png)

## The prompts

1. "Claude, use meshmaster to design a new part. Make a bicycle model."
2. "The seat and the pedals are blocky. Please refine those."

That is the whole conversation.

## What happened

**Round 1.** The assistant picked a scale (1:10, millimeters) and wrote helper functions in the script (`link` for a tube between two points, `across` for a bar along y, `wheel`, `join`). It built wheels (tire, rim, spokes, hub), a diamond frame, fork and handlebars, saddle and drivetrain, then joined everything into one closed model. After each run it called `project.describe()` (sizes, volumes, closed or not) and `project.render()` (iso, side and top views) to check the result. The first saddle was three overlapping blobs and looked like a bowling pin, so it was redone.

**Round 2 (your feedback).** Saddle and pedals were blocky boxes.

| Before | After |
| --- | --- |
| Boxy saddle, block pedals | Tapered saddle with rails ([saddle.png](saddle.png)); filleted platform pedals on axles ([drivetrain.png](drivetrain.png)) |

The saddle is a flattened cone resized to a wide rear and narrow nose, plus a rear blob, a small nose blob and two rails. Pedals are boxes with all edges filleted (0.6 mm) and a pedal axle.

![Side view](bicycle-side.png)

## Files

- `bicycle.py`: the full script. Re-create the model with `meshmaster --run bicycle.py --save bicycle.meshmaster --save bicycle.stl --quit` (run from this folder).
- `bicycle.meshmaster`, `bicycle.stl`: the result (170 x 42.4 x 79.9 mm, one closed model).
- Pictures: `bicycle-iso.png`, `bicycle-side.png`, `saddle.png`, `drivetrain.png`.

## Limits

One solid, so the wheels do not turn. Spokes, chain and stays are thin for a small print. The saddle nose is still a little bulbous.

## Takeaways

- Renders from `project.render()` are how the assistant "saw" the model; without them it would be guessing.
- Fixing one area is a small edit to a helper or list in the script, then a rerun.
- The script sandbox (no imports, files confined to one folder) kept the run safe, but read what an assistant wrote before trusting it.
