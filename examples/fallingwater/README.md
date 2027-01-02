# Example: an AI models Fallingwater, twice

Fallingwater is the house that Frank Lloyd Wright designed in 1935 over a waterfall in Pennsylvania. Here the assistant (Claude Opus 5.6) modeled its outside from one photo, public floor plans and more photos it looked up. Then it made a second version with 3% of the triangles. This page compares the two.

Other examples are [a bicycle](../ai-bicycle/README.md), [a cartoon dog from two photos](../ai-louie/README.md) and [a cartoon figure of a person](../ai-phoebe/README.md). To set up your own assistant, see [Working with an AI](../../docs/ai.md).

Everything on this page is a picture of a MeshMaster model. None of them is a photograph.

| Original MeshMaster model: 601,306 triangles | Light MeshMaster model: 18,827 triangles |
| --- | --- |
| ![The original model turning from side to side](original-turning.gif) | ![The light model turning from side to side](light-turning.gif) |

## The same view, two ways

Left of the white line is the **original MeshMaster model** (not a photograph), and right of it is the **light MeshMaster model**, seen from the same place.

![Two MeshMaster models in one picture. Left: the original model. Right: the light model](side-by-side.jpg)

| | Original model | Light model |
| --- | --- | --- |
| Triangles | 601,306 | 18,827 |
| Project file | 13 MB | 0.4 MB, with the sky |
| Models | 101 | 19 |
| Stone walls | thousands of separate stones | stacked courses in three colors |
| Trees | separate leaves | see-through cones and lumps |
| Water | several shades, strand by strand | one color, and white for the falls |
| Small windows at the back | left out | added |

## Prompt 1: the original

> Please make a Meshmaster model of Fallingwater. Make it photo realistic looking (not cartoony) and get more pictures online if you need more references. Only the exterior is needed so don't worry about the interior and not planning to 3D print, so don't worry about water-tightness, overhangs or small features. Also, don't put a lot of detail into the landscaping and water. And put the landscaping in a different group so visibility can be toggled off.

![The original MeshMaster model, from below the falls](original.jpg)

![The original MeshMaster model from six sides](original-six-views.jpg)

## Prompt 2: the light version

> Let's reduce the polygon count a lot. [...] Make rocks, stones, land and tiles single color so they don't have to be individual tiles. Same with water. It can be a single color and not lots of separate objects. Trees can be made up of a small number of polygons (not individual leaves). They can be made transparent to allow seeing the architecture through them. Add the small rear windows and smooth the far stream bank.

Then came two experiments that add no triangles: two or three colors of stone, and a sky.

![The light MeshMaster model, from below the falls](light.jpg)

![The light MeshMaster model from six sides](light-six-views.jpg)

## What the assistant did

- **Took the layout from floor plans** and scaled it from one known size.
- **Worked out where the photo was taken from.** It matched points on the model to the same points in the photo, which gave the heights of the terraces, the chimney and the falls. Most points agree to within a few pixels.
- **Painted in the shade.** MeshMaster draws no shadows, so the undersides of the terraces have a darker color.
- **Kept what makes the house recognizable.** The light version has the same terraces, towers and window bars. Most of the savings are in the stones and the leaves.
- **Made the sky from pictures.** The sky is a picture that the script paints, cut into 16 panels that stand around the house on planes, with one more below. Look at it from inside the ring.

The model is a likeness, not a survey. The windows at the back were judged from photos, and the guest house up the hill is left out.

## The files

- [fallingwater_v1.meshmaster](fallingwater_v1.meshmaster): the original. Its file has no sky; the sky was added for the pictures on this page.
- [fallingwater_v3.meshmaster](fallingwater_v3.meshmaster): the light version.

In both, everything around the house is in the group **Landscaping**. Hide the group to see only the house. The models are for looking at, and are not made for printing.

To make turning pictures like the ones at the top, choose **File > Save turning picture...**.

## Rebuilding them

These are ordinary Python programs that use MeshMaster, not scripts for its Script panel. From the main folder of the repository:

```
uv run python examples/fallingwater/fallingwater_v1.py
uv run python examples/fallingwater/fallingwater_v3.py
```

The first takes about a minute. If a file with that name is there already, the new one gets a number.

- The original is made by [fallingwater_v1.py](fallingwater_v1.py) (the house) and [fallingwater_v1_landscape.py](fallingwater_v1_landscape.py).
- The light version is made by [fallingwater_v2.py](fallingwater_v2.py) (the simpler shapes, on the same plan) and [fallingwater_v3.py](fallingwater_v3.py) (the stone colors and the sky).

## Sources

The house is the work of Frank Lloyd Wright. It belongs to the Western Pennsylvania Conservancy, which has no part in this example. To visit, see [fallingwater.org](https://fallingwater.org/).

**Floor plans:** [Fallingwater: Interactive Floor Plans](https://projects.mcah.columbia.edu/fallingwater-2018/levels/index.html), Media Center for Art History, Columbia University.

**Photos** that the assistant looked at, on Wikimedia Commons. None of them is copied here or in the models:

| Photo | By | License |
| --- | --- | --- |
| [Front](https://commons.wikimedia.org/wiki/File:Fallingwater_front.jpg), [from the bridge](https://commons.wikimedia.org/wiki/File:Fallingwater_from_bridge.jpg), [rear](https://commons.wikimedia.org/wiki/File:Fallingwater_rear.jpg) | Ruhrfisch | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0) |
| [In winter](https://commons.wikimedia.org/wiki/File:Fallingwater_in_winter.jpg), [in winter 2](https://commons.wikimedia.org/wiki/File:Fallingwater_in_winter2.jpg) | Apostoloff | [GPL](https://www.gnu.org/licenses/gpl.html) |
| [Mill Run, PA](https://commons.wikimedia.org/wiki/File:Fallingwater,_Mill_Run,_PA.jpg) | Joshua G Chang | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| [From the northeast](https://commons.wikimedia.org/wiki/File:Fallingwater,_Stewart_Township,_Fayette_County,_Pennsylvania_-_20211018_-_02_-_view_from_the_northeast.jpg), [the driveway trellis](https://commons.wikimedia.org/wiki/File:Fallingwater,_Stewart_Township,_Fayette_County,_Pennsylvania_-_20211018_-_03_-_trellis-covered_driveway.jpg) | Andre Carrotflower | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| [From the entrance](https://commons.wikimedia.org/wiki/File:Falling_Water_view_from_entrance.jpg) | Jwfmorris | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| [From the driveway](https://commons.wikimedia.org/wiki/File:Fallingwater_from_the_driveway.jpg), [walkway cover](https://commons.wikimedia.org/wiki/File:Fallingwater_walkway_cover.jpg) | AaronBarlow | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| [Fallingwater3](https://commons.wikimedia.org/wiki/File:Fallingwater3.jpg) | lachrimae72 | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| [A443, 2016](https://commons.wikimedia.org/wiki/File:A443,_Fallingwater,_Stewart_Township,_Pennsylvania,_USA,_2016.jpg) | Brian W. Schaller | [Free Art License](https://artlibre.org/licence/lal/en) |
| [Entrance](https://commons.wikimedia.org/wiki/File:TAG_Fallingwater_Entrance.jpg) | Thomas Altfather Good | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| [Pathway](https://commons.wikimedia.org/wiki/File:FallingwaterPathway.jpg) | Surfsupusa | Public domain |
| [DSC05639](https://commons.wikimedia.org/wiki/File:Fallingwater_-_DSC05639.JPG) | Daderot | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| [The back](https://commons.wikimedia.org/wiki/File:View_of_the_back_of_Fallingwater_%2811454306574%29.jpg) | David Brossard | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0) |
| [Exterior 6](https://commons.wikimedia.org/wiki/File:Frank_Lloyd_Wright_-_Fallingwater_exterior_6.JPG) | Lykantrop | Copyrighted, free use |
| [National Historic Landmark](https://commons.wikimedia.org/wiki/File:Fallingwater_Nat%27l_Hist%27c_Landmark.jpg) | Amy K Posner | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| [Stairs from the dressing room to the terrace](https://commons.wikimedia.org/wiki/File:Fallingwater_-_Stairs_for_dressing_room_to_terrace_-_HABS_PA,26-OHPY.V,1-77.jpg) | Jack E. Boucher, Historic American Buildings Survey | Public domain |

The photo that came with the first prompt is not shown, because its photographer is not known.
