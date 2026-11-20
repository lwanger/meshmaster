# Tutorial 1: Basic geometry

You will make a small block with a hole through it, move and turn it, and export it as an STL file for your slicer.
It takes about ten minutes and uses only the window.

## 1. Set the unit

Every length in MeshMaster is in the project's unit. For a small part, millimeters are a good choice.

Open the **Tools** menu and choose **Project unit...**, then pick **millimeter**.

## 2. Add a block

Open the **Add** menu and choose **Box**. Type 40 for the width, 20 for the depth and 20 for the height, then click **Add**.
The box appears in the list on the left, and it is selected.

To check its size, look at the fields on the right, or hover over it in the view. Press **F** to fit the view to the selection.

## 3. Add a hole

Add a **Cylinder** with a diameter of 8 and a height of 30. It is taller than the block, so it will poke out of both faces.

Now center the cylinder on the block. Select the cylinder in the list, then press **C** to center it on the origin.
Then select both the block and the cylinder (Ctrl-click in the list) and use **Boolean** from the **Tools** menu with the
**difference** operation. The cylinder is the part that gets removed, so pick the block as the base.

The result is one model with a hole through it. The block and cylinder are replaced by it, so the project stays tidy.

## 4. Move and turn it

Select the holed block and press **G** to move it. Drag a handle, or type exact values in the fields on the right: for
example, move it 10 mm along X.

Press **R** to rotate it. For an exact angle, type it in the fields on the right, such as 45 degrees around Z.

Undo any step with **Ctrl+Z**. Every change can be undone.

## 5. Scale it

Press **S** to scale. To scale by an exact amount, type 125 percent in the field on the right, which makes the part a
quarter larger in every direction.

## 6. Check it and export

Open **Tools > Check watertight...** to make sure the surface is closed. A closed surface is needed for printing.

To save the model, select it and choose **File > Export...**. Pick a file name and keep **binary** STL. The file is
written in millimeters, the project's unit, so your slicer will show the right size.

## What you learned

- The project unit applies to every length you type.
- A boolean difference cuts one model out of another.
- Moving, turning and scaling are the same for every model, and every one is undoable.
- Export writes the selected models in the project unit.

Next: [Tutorial 2, combining and cutting](2-combining-and-cutting.md).
