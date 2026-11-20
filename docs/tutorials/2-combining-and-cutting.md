# Tutorial 2: Other shapes, cutting and measuring

This tutorial uses a ring, a tube and a pyramid, so you can see shapes other than boxes and cylinders. You will cut
the ring, mirror and array the pieces, measure between faces, and read the volume and the number of triangles. Start a
new project and set the unit to millimeters.

## 1. A ring

Click **Add shape** on the tool rail. Choose **Torus**, set the ring diameter to 40 and the thickness to 6, and click
**Add**. A torus is a doughnut: the ring diameter is across the whole ring, and the thickness is the width of the tube.

Press **F** to fit the view. Turn the view with the mouse (left-drag) to see the ring from above and from the side.

## 2. A tube to cut with

Add a **Tube** from **Add shape**. Set the outer diameter to 30, the inner diameter to 18 and the height to 20.
Then press **Home**.

Move the tube so it passes through the ring: select it, press **G**, and type 20 for X. The tube now cuts through the side of the ring.

## 3. Cut the ring with the tube

Select the ring, then Ctrl-click the tube. Choose **Tools > Boolean** and pick **difference**, with the ring as the base.
The tube is removed from the ring, and you have one model with a notch in it.

Undo this step with **Ctrl+Z** and try **union** instead. Both models become one solid. Undo again to go back to the
two separate shapes.

## 4. Cut the ring in half with a plane

Choose **Add plane** from the **Add** menu, then **X**, and type 0. The plane goes straight through the middle of the ring.

Select the plane and then the ring, and choose **Tools > Split**. The ring is replaced by two halves. Select one half
and delete it.

## 5. Mirror the half back

Select the remaining half, then choose **Tools > Mirror** with the plane at X = 0. The copy appears on the other side of
the plane, so the ring is whole again and symmetric.

## 6. An array of pyramids

Click **Add shape**, choose **Pyramid** and set the sides to 4, the base to 10 and the height to 12. Click **Add**.

With the pyramid selected, choose **Tools > Array**. Set the count to 4 along X and 1 along Y and Z, and the gap to 10
along X. Each copy is a separate model that you can edit.

## 7. Measure between two faces

Choose **Measure** on the tool rail (or press M). Click one flat face of the pyramid, then a face of the ring or the
array's last copy. The measurement appears in the panel with the distance between the faces. Click a third face to
start again. Press **Esc** to stop measuring.

Measurements are not saved in the project. They disappear when you close it.

## 8. Read the volume and the triangles

Select a model. Under the model list, the facts card shows its size, its volume, the number of triangles and its surface.

- **Volume** is how much space the model fills. A closed model has a volume, and it is shown in cubic millimeters
  for a small model. The pyramid's base is a diamond inside the 10 by 10 box, about 50 mm², so with a height of 12 mm
  its volume is about 200 mm³ (base area times height, divided by three).
- **Triangles** is the number of flat triangles in the surface. MeshMaster counts triangles, not polygons, because
  an STL file is made of triangles. A larger number means a heavier file and a slower view.

Select several models to see the total volume and triangles of all of them.

The same numbers are in scripts (see [Tutorial 3](3-scripting.md)):
`project.polygon_count(model)` gives the triangles of one model, and `model.volume` gives its volume.

## 9. Check the result

Select the ring and check that it is watertight (**Tools > Check watertight...**). If it is not closed, a boolean may
have left a gap. Undo the last few steps and try again with the shapes overlapping a little more.

## What you learned

- The ring, tube and pyramid are built from the same shape menu as boxes and cylinders, with their own sizes.
- A boolean difference or union, a split and a mirror change models in the same way, and each is one undo step.
- The **Measure** tool gives distances between faces. The facts card gives volume and triangles.

Previous: [Tutorial 1, getting around and basic geometry](1-basic-geometry.md). Next: [Tutorial 3, scripting](3-scripting.md).
