# Tutorial 2: Combining and cutting

This tutorial builds a small part from several operations: a plane to cut with, a split, a mirror, an array of copies
and a union that adds a base. Start a new project, set the unit to millimeters, and follow along.

## 1. A plate with pegs

Add a **Box** that is 60 wide, 40 deep and 4 high. Then add a **Cylinder** of diameter 6 and height 10.

Move the cylinder so it sits on top of the plate, near one corner: type 15 for X, 10 for Y and 7 for Z in the
**Move to** fields. The plate's top face is at Z = 2, so the peg's middle at 7 puts its bottom on the plate.
(Move to puts the middle of the selection at the values you type.)

Select the cylinder and the plate, then **Group** them (Ctrl-G) and name the group `base`.

## 2. Cut the plate in two with a plane

Add a plane across X at 0. Choose **Add plane** from the **Add** menu, then **X**, and type 0.

Select the plane, then the group, and choose **Split** from the **Tools** menu. The group is cut into two pieces, one on each
side of the plane, and the original is replaced by the two halves.

The two halves are named `Plate low` and `Plate high`. Select `Plate high` and delete it (Delete). You now have one half.

## 3. Mirror it back

Select the remaining half and choose **Mirror** with the plane at X = 0. The copy appears on the other side, across the
plane, so the part is symmetric.


## 4. An array of pegs

Select one peg (a cylinder) and choose **Array** from the **Tools** menu. Set the count to 4 along X and 1 along Y and
Z, and the gap to 10 along X. Each copy is a separate model, so you can still edit each one.

## 5. Add a base by union

Add a **Box** of 80 wide, 50 deep and 2 high, and use **Move to** to set its Z to -2.5. It then overlaps the plate by
a little, which the union needs. Select the base box and the plate group,
then choose **Boolean** with the **union** operation. Both models become one, so the base is part of the same solid.

## 6. Check the result

Select the final model and check that it is watertight (**Tools > Check watertight...**). If the union fails with a
message about models almost touching, undo, move the base a little further into the plate, and try again.

## What you learned

- Groups keep several models together so a split or move acts on all of them.
- A split replaces a model with its halves, and a mirror makes a copy across a plane.
- An array makes many separate copies with a gap between them.
- A union joins models into one solid. A difference cuts one from another.

Next: [Tutorial 3, scripting](3-scripting.md). Previous: [Tutorial 1, basic geometry](1-basic-geometry.md).
