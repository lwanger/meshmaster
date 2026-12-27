# Example: an AI designs a bicycle

This is a real session: three short prompts, three versions of one model. The assistant (Claude Opus 5.6) wrote MeshMaster scripts and ran them in an open MeshMaster window (**Tools > Let an assistant connect**), so the bicycle appeared part by part. It tried each step on a separate copy first, looked at its own renders and fixed what it saw. Nothing was modeled by hand. To set up your own assistant, see [Working with an AI](ai.md); another example, [a cartoon dog from photos](ai_example_louie.md), starts from pictures; the calls it used are in [Scripts](scripts.md).

This example was first made in November 2026. The first two prompts are the ones used then, run again from an empty project in December 2026 because MeshMaster can now do much more: colors, bending and tapering, tori and capsules, lettering and groups.

All files are in [examples/ai-bicycle](../examples/ai-bicycle).

![The finished bicycle](../examples/ai-bicycle/v3-bicycle.png)

## Prompt 1

> Claude, use meshmaster to design a new part. Make a bicycle model

The assistant chose a classic single-speed road bicycle at 1:10, in millimeters, with the proportions of a real one. The script is built from small helpers, such as `tube` (a bar between two points that can taper) and `ring` (a torus or tube standing like a wheel), and uses:

- **Tapering and bending** for the fork blades, which sweep forward to the axle, and bending for the drop handlebars, the brake hoods and the levers.
- **Arrays** for the 28 crossed spokes in each wheel and the arms of the chainring.
- **A little math** to set the chain links along the loop around both sprockets.
- **Text** for the name on the down tube.
- **Colors and groups**, so each part has its material's color and each section (wheels, frame, handlebars, saddle, drivetrain, pedals) can be hidden or moved by itself.

The first brake hoods ended in a ball and looked like mouse ears, so the assistant made them again as bent capsules.

**Version 1** ([bicycle_v1.py](../examples/ai-bicycle/bicycle_v1.py), [project](../examples/ai-bicycle/bicycle_v1.meshmaster)):

![Version 1](../examples/ai-bicycle/v1-bicycle.png)

## Prompt 2

> The seat and the pedals are blocky. Please refine those.

Only the saddle and the pedals were made again ([bicycle_v2.py](../examples/ai-bicycle/bicycle_v2.py), [project](../examples/ai-bicycle/bicycle_v2.meshmaster)); the rest was left alone.

- **Saddle:** a capsule, tapered toward the nose, flattened, bent to give it a dip, trimmed underneath, with a groove cut in the top.
- **Pedals:** open cages with small teeth, a tapered barrel and amber reflectors, in place of a block with rounded edges.

| | Version 1 | Version 2 |
| --- | --- | --- |
| Saddle | ![Version 1 saddle](../examples/ai-bicycle/v1-saddle.png) | ![Version 2 saddle](../examples/ai-bicycle/v2-saddle.png) |
| Pedals | ![Version 1 pedal](../examples/ai-bicycle/v1-pedal.png) | ![Version 2 pedal](../examples/ai-bicycle/v2-pedal.png) |

On the first try the old saddle was still there under the new one, and the teeth were long spikes. Both showed in the renders and were fixed before the change went into the window.

## Prompt 3

> The front of the seat is too pointed. Please fix that too

The tapered capsule had squeezed its round end into a point. The assistant started from a slimmer capsule and widened it instead, so the nose stays round ([bicycle_v3.py](../examples/ai-bicycle/bicycle_v3.py), [project](../examples/ai-bicycle/bicycle_v3.meshmaster)).

| Version 3 saddle | From above |
| --- | --- |
| ![Version 3 saddle](../examples/ai-bicycle/v3-saddle.png) | ![Version 3 saddle from above](../examples/ai-bicycle/v3-saddle-top.png) |

| Handlebars | Side view |
| --- | --- |
| ![The handlebars](../examples/ai-bicycle/v3-handlebars.png) | ![Side view](../examples/ai-bicycle/v3-side.png) |

## The files

- [bicycle_v3.meshmaster](../examples/ai-bicycle/bicycle_v3.meshmaster): the finished project, 249 models in seven groups.
- [bicycle_v3.glb](../examples/ai-bicycle/bicycle_v3.glb): the same in color, for Blender or a 3D viewer.
- [bicycle_v3.stl](../examples/ai-bicycle/bicycle_v3.stl): everything joined into one closed solid, 167 x 44 x 99 mm.

## Reproduce it

From the `examples/ai-bicycle` folder. Versions 2 and 3 each change the version before, so run them in order:

```
meshmaster --run bicycle_v1.py --save my_v1.meshmaster --quit
meshmaster my_v1.meshmaster --run bicycle_v2.py --save my_v2.meshmaster --quit
meshmaster my_v2.meshmaster --run bicycle_v3.py --save my_v3.meshmaster --quit
```

## Limits

- The wheels and pedals do not turn: the parts are drawn overlapping, and the STL is one solid.
- It has not been sliced or printed. At this size the spokes are 0.6 mm thick and the chain is thin, so they are likely to break or not print; scale the model up, or make them thicker, before you try.
- The STL is not made by the scripts above. Joining 249 models takes longer than the 60 seconds one script may run, so the sections were joined separately, one model at a time, and then to each other.

## Takeaways

- Renders are how the assistant "sees" the model; without them it would be guessing.
- A short reaction ("too pointed") is enough. A change request is a small script that remakes one part, so earlier work is kept.
- Scripts run in a restricted subset of Python (no imports, files only inside one folder), but read what an assistant wrote before trusting it. See [Safety](ai.md#safety).
