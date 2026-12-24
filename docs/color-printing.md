# Printing in color, and sharing a model in color

**File > Export...** writes four kinds of file. The **Format** you pick changes the options below it.

| Format | Use it for | Color | Size |
| --- | --- | --- | --- |
| STL, for one-color printing | any slicer | none | carries no unit, so check **Write sizes in** |
| 3MF, for color printing | Bambu Studio | each model's color | carries its own unit |
| GLB, for viewing and sharing | 3D viewers, web pages, presentations | color and opacity | carries its own unit |
| STL, as text | programs that need a text STL | none | carries no unit |

The box starts on STL the first time, and after that on the format you used last.

## Print in color with Bambu Studio

1. **Color the models.** Select them and choose **View > Set color...**. A model without a color is written light gray, and the Export box lists it as "light gray (no color set)".
2. **Group what belongs together.** Select the parts of one figure and group them. Each group arrives as one object, with its models as parts that stay lined up. Selected models in no group are joined as one more object.
3. **Export.** Select everything to print, choose **File > Export...**, and pick **3MF, for color printing**. The preview lists the colors and the size the file will open at.
4. **Open the file in Bambu Studio.** It shows an import window with your model in its colors. The note that the file "is not from Bambu Lab" is normal: it only means that the file holds no printer settings.
5. **Match the filaments.** Press **Next**. Each color is listed beside a filament. Pick your own filaments, or press **Complete All Filaments** to add one for each color, then **Confirm**.
6. **Choose your printer and slice** as usual.

### Good to know

- **One object or many.** With **Keep the parts together as one object** unchecked, every model is an object of its own that you can move by itself. The slicer also sets each one down on the bed, so a hat drops off the head it sat on.
- **Something that stands on something else** needs to be in the same group. Two groups, or a group and a loose base, are separate objects, and each is set down on the bed by itself.
- **Overlapping parts.** Where two parts share space, the slicer decides which color wins. To decide yourself, cut one part with a copy of the other first (Boolean, difference, with **Keep originals** checked).
- **Fewer colors print faster.** Every change of color takes time and wastes some filament. The import window can also reduce the number of colors.
- **Opacity is left out**, as a printer has no use for it.

### What has been tried

A 3MF from MeshMaster was opened in Bambu Studio 2.9.2 on Windows: the colors, the places of the parts and the size were right, and it sliced with five filaments. It has not been printed.

Other slicers have not been tried. From their source code in December 2026, OrcaSlicer reads the colors of separate objects, so uncheck **Keep the parts together as one object** if joined parts arrive in one color. PrusaSlicer 2.9.4 and Cura open the shapes and ignore the colors.

## Share a model in color

Pick **GLB, for viewing and sharing**. A GLB is a single file that many 3D viewers and web pages show in color, at its real size, with see-through models still see-through. Groups and names are kept. It is not meant for printing.

## From a script or the command line

```python
project.select_all()
project.export_3mf("figure.3mf")
project.export_3mf("pieces.3mf", together=False)
project.export_glb("figure.glb")
```

```
meshmaster figure.meshmaster --save figure.3mf --save figure.glb --quit
```

MeshMaster cannot open 3MF or GLB files. Keep the project (`.meshmaster`) to go on editing.
