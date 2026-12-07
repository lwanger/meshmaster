# Example: an AI asks before it builds a two-color block

This is a real session: a short prompt that leaves a lot open, the questions the assistant (Claude) asked before building anything, the answers, a follow-up request that splits the block into two halves to print in different colors, and a last one that saves each half as its own file. The assistant worked in an open MeshMaster window (Tools > Let an assistant connect), so each change showed up as it was made. Other examples: [an AI designs a bicycle](ai_example.md) and [a cartoon dog from photos](ai_example_louie.md). To set up your own assistant, see [Working with an AI](ai.md).

All files are in [examples/ai-am-pm-block](../examples/ai-am-pm-block).

## Prompt 1

> Add a rectangle that is 3 inches wide, 2 inches deep and 1.5 inches tall. Add a hole 1/3 of the way from the left side. Add "AM" on the front and "PM" on the back and make text embedded.

The prompt gives the block's size and the words, but not the hole's size, depth or face, nor the size of the letters.

## The assistant's questions

The assistant skill tells the assistant to ask about anything a maker would need that the request leaves open, in one numbered message, with example answers and a recommendation for each. It asked:

> Before I build it, a few details are open. Answer by number, or say "use your suggestions" and I'll go with the first option on each.
>
> 1. **Hole shape and size.** Round, 1.5" across, a wide pocket that still leaves 0.25" walls front and back (my suggestion), or round and 0.5" across, or another size?
> 2. **Which face the hole goes into.** Down from the top, which prints with no overhang (my suggestion), or in from the front?
> 3. **How deep.** 1" deep, 2/3 of the height, leaving a 0.5" floor (my suggestion), or all the way through, or another depth?
> 4. **What "1/3 of the way from the left side" measures.** The hole's center 1" from the left edge (my suggestion), or the hole's left side 1" from the edge?
> 5. **Where the hole sits front to back.** Centered, 1" from the front (my suggestion), or a set distance from the front?
> 6. **Letter height.** 0.8" tall, a bit over half the 1.5" face (my suggestion), or 0.5"?
> 7. **How far the text is sunk.** 0.06" (about 1.5 mm), deep enough to read and to print cleanly (my suggestion), or 0.03" for a lighter engraving?
> 8. **Font.** Bold sans serif, which stays readable when printed small (my suggestion), or a serif such as IBM Plex Serif?
> 9. **Edges of the block.** Sharp (my suggestion), or a 0.04" chamfer all round?

## The answers

> 2, 3, 5, 6, 7 - yes
>
> 1. Round with 1.5 inch diameter 4. The second one

Questions 8 and 9 were left unanswered, so the assistant used its suggestions for them and said so.

## The block

- **Block:** 3" wide, 2" deep, 1.5" tall, with sharp edges.
- **Hole:** round, 1.5" across, down from the top, 1" deep with a 0.5" floor. Its left side is 1" from the left edge (answer 4), so its center is 1.75" from the left, and it is centered front to back.
- **Text:** bold sans serif "AM" on the front and "PM" on the back, 0.8" tall, sunk 0.06".

`project.describe()` reported one closed model, and the assistant looked at renders from the iso, top and back views before reporting.

| Iso | Top | Back |
| --- | --- | --- |
| ![The block](../examples/ai-am-pm-block/block-iso.png) | ![The block from above](../examples/ai-am-pm-block/block-top.png) | ![The back of the block](../examples/ai-am-pm-block/block-back.png) |

## Prompt 2

> Thanks. One other thing. Can you add a dovetail joint down the middle so I can 3D print the AM and PM sides in different colors? Maybe make the joints the height of the bottom part under the hole?

This request says where the split goes, the kind of joint and how high it is, so the assistant did not ask again. It picked the values that are easy to change (two dovetails, each 0.5" wide and 0.3" deep, with the default clearance) and reported them.

- **Split:** down the middle of the top face, giving a front **AM half** and a back **PM half**.
- **Dovetails:** two, on the PM half, only 0.5" high: the height of the floor under the hole. Above that the halves meet flat, so the hole's wall is smooth.
- **How it was made:** `project.split` runs a dovetail the whole length of a cut. To get short ones, the script splits a tall blank of the same width and depth with `joints={"kind": "dovetail", "count": 2, ...}`, keeps the bottom 0.5" of each piece, joins a plain half block on top, and cuts the finished block (hole and text included) to each of the two shapes.

Both halves are closed. The slots in the AM half are closed at the top and open at the bottom, so the AM half lowers onto the PM half's tabs, and both halves print flat on their bottoms.

| Together | From below | PM half |
| --- | --- | --- |
| ![The two halves](../examples/ai-am-pm-block/halves-iso.png) | ![The dovetails from below](../examples/ai-am-pm-block/halves-bottom.png) | ![The PM half](../examples/ai-am-pm-block/pm-half.png) |

## Prompt 3

> Perfect! Can you save it as two separate files so I can print it?

The assistant wrote one STL per half with `project.export_stl(..., on="AM half")`: [am_half.stl](../examples/ai-am-pm-block/am_half.stl) and [pm_half.stl](../examples/ai-am-pm-block/pm_half.stl). The project is in inches, but STL files carry no unit and slicers read the numbers as millimeters, so the files are written in millimeters (`unit="millimeter"`): the AM half is 76.2 x 25.4 x 38.1 mm. Each half already sits flat on its bottom, so neither needs turning in the slicer.

## Reproduce it

[am_pm_block.py](../examples/ai-am-pm-block/am_pm_block.py) holds all three steps. From the `examples/ai-am-pm-block` folder:

```
meshmaster --run am_pm_block.py --save am_pm_block.meshmaster --quit
```

The run also writes the renders and the two STL files.

## Limits

- The hole's center is under the seam, so each half holds part of the hole, and the dovetails sit under its floor.
- The clearance is the default 0.2 mm. A printer that prints tight may need more; change it in the `joints` dict and rerun.
- The halves have not been printed yet.

## Takeaways

- A short prompt is fine. The questions cost one reply and fix the things that would otherwise take several rounds of changes: here the hole's size, depth and position.
- Each question offers answers to pick from, so "2, 3, 5, 6, 7 - yes" is a complete reply.
- A question left unanswered gets the suggested answer, and the assistant says which it used.
- A follow-up that is already specific is built without more questions.
- Say what the files are for. "So I can print it" is why the STL files came out in millimeters, one per half.
