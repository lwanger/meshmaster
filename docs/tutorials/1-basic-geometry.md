# Tutorial 1: Getting around, and basic geometry

This tutorial first tours the window: the view, the tool rail and the menus. Then you use all of that to make a block
with a hole through it, move and turn it, and export it as an STL file for your slicer. It takes about fifteen minutes.

## 1. Set the unit

Every length in MeshMaster is in the project's unit. For a small part, millimeters are a good choice.

Open the **Tools** menu, choose **Project unit...**, and pick **millimeter**.

## 2. Move the view by hand

The view is the large area in the middle. Move it with the mouse:

- **Left-drag** turns the view around the model.
- **Right-drag** slides (pans) the view.
- **Scroll the wheel** zooms in and out.

Nothing you do to the view changes the model. Use **Reset view** from the **View** menu to go back to the start.

## 3. Use the view presets

The **View** menu has presets so you do not have to drag:

| Key | View |
|-----|------|
| 1 | Front |
| 2 | Right |
| 3 | Top |
| Ctrl+1, Ctrl+2, Ctrl+3 | Back, Left, Bottom |
| Home | Fit everything in the window |
| F | Fit the view to the selection only |

Try each one. Front, Right and Top look straight at the model from that side, so you can line up edges by eye.
Press **Home** to see everything again.

## 4. The tool rail

The tool rail is the column of buttons beside the view. Each button is a tool, and its key letter is shown
in the tooltip (hover to see it). Click a tool, or press its key, to use it. The tools you will use here are:

- **Select** (V): click a model to select it. Ctrl-click adds to the selection.
- **Move** (G), **Rotate** (R) and **Scale** (S): drag the handles on the model, or type exact values in the fields
  that appear on the right.
- **Add shape**: make boxes, spheres, cylinders, cones, tubes, tori, capsules and pyramids.
- **Measure** (M): click two faces or planes to see the distance between them.

Press **Esc** at any time to go back to **Select**.

## 5. Add a box from the tool rail

Click **Add shape** on the tool rail. Choose **Box** and type 40 for the width, 20 for the depth and 20 for the
height. Click **Add**.

The box appears in the model list on the left and is selected. Press **F** to fit the view to it.

## 6. Add a cylinder from the menu

The same shapes are in the **Add** menu. Choose **Add > Cylinder**, then type a diameter of 8 and a height of 30.
It is taller than the box, so it will poke out of both faces.

Press **Home** to see both models.

## 7. Cut a hole

First center the cylinder on the origin: select it in the list and press **C**.

Then select both models (click the box, then Ctrl-click the cylinder in the list). Choose **Tools > Boolean**, pick
**difference**, and use the box as the base. The cylinder is cut out of the box.

The result is one model with a hole through it. The box and cylinder are replaced by it, so the project stays tidy.

## 8. Move, turn and scale it

Select the holed block and press **G** to move it. Drag a handle, or type an exact value in the fields on the right,
for example 10 mm along X.

Press **R** to rotate it. Type 45 degrees around Z for an exact angle.

Press **S** to scale. Type 125 percent to make the part a quarter larger in every direction.

Undo any step with **Ctrl+Z**. Every change can be undone.

## 9. Check it and export

Open **Tools > Check watertight...** to make sure the surface is closed. A closed surface is needed for printing.

Select the model and choose **File > Export...**. Pick a file name and keep **binary** STL. The file is written in
millimeters, the project's unit, so your slicer will show the right size.

## What you learned

- The view moves with the mouse and with the presets in the **View** menu. The keys **F** and **Home** fit it.
- The tool rail and the menus do the same things. The rail has the tools and the keys; the menus have every command.
- A boolean difference cuts one model out of another.
- Moving, turning and scaling are the same for every model, and every change is undoable.

Next: [Tutorial 2, other shapes and measuring](2-combining-and-cutting.md).
