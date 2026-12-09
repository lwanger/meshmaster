# Caffeine (C8H10N4O2) as a space-filling model: one sphere per atom, sized by its van der Waals radius and colored
# in the CPK colors molecule viewers use. The atoms are PubChem's 3D structure of caffeine (CID 2519,
# caffeine_3d.sdf). The two parts below are the steps for the two prompts (see docs/ai_example_caffeine.md).

# ---- Prompt 1: a space-filling model of the molecule in the file ----

project.set_unit("millimeter")
SCALE = 10.0  # millimeters per angstrom: the molecule comes out about 10 cm across

RADIUS = {"H": 1.20, "C": 1.70, "N": 1.55, "O": 1.52}  # Bondi van der Waals radii, in angstroms
COLOR = {"H": (255, 255, 255), "C": (144, 144, 144), "N": (48, 80, 248), "O": (255, 13, 13)}  # CPK, Jmol shades
NAME = {"H": "hydrogen", "C": "carbon", "N": "nitrogen", "O": "oxygen"}

# The atom block (element, x, y, z in angstroms) and bond block of caffeine_3d.sdf. Scripts cannot read files
# outside their own calls, so they are copied here.
ATOMS = [
    ("O", 0.4700, 2.5688, 0.0006), ("O", -3.1271, -0.4436, -0.0003), ("N", -0.9686, -1.3125, 0.0000),
    ("N", 2.2182, 0.1412, -0.0003), ("N", -1.3477, 1.0797, -0.0001), ("N", 1.4119, -1.9372, 0.0002),
    ("C", 0.8579, 0.2592, -0.0008), ("C", 0.3897, -1.0264, -0.0004), ("C", 0.0307, 1.4220, -0.0006),
    ("C", -1.9061, -0.2495, -0.0004), ("C", 2.5032, -1.1998, 0.0003), ("C", -1.4276, -2.6960, 0.0008),
    ("C", 3.1926, 1.2061, 0.0003), ("C", -2.2969, 2.1881, 0.0007), ("H", 3.5163, -1.5787, 0.0008),
    ("H", -1.0451, -3.1973, -0.8937), ("H", -2.5186, -2.7596, 0.0011), ("H", -1.0447, -3.1963, 0.8957),
    ("H", 4.1992, 0.7801, 0.0002), ("H", 3.0468, 1.8092, -0.8992), ("H", 3.0466, 1.8083, 0.9004),
    ("H", -1.8087, 3.1651, -0.0003), ("H", -2.9322, 2.1027, 0.8881), ("H", -2.9346, 2.1021, -0.8849),
]
BONDS = [  # atom, atom (numbered from 1, as in the file), and 1 for a single bond or 2 for a double
    (1, 9, 2), (2, 10, 2), (3, 8, 1), (3, 10, 1), (3, 12, 1), (4, 7, 1), (4, 11, 1), (4, 13, 1), (5, 9, 1),
    (5, 10, 1), (5, 14, 1), (6, 8, 1), (6, 11, 2), (7, 8, 2), (7, 9, 1), (11, 15, 1), (12, 16, 1), (12, 17, 1),
    (12, 18, 1), (13, 19, 1), (13, 20, 1), (13, 21, 1), (14, 22, 1), (14, 23, 1), (14, 24, 1),
]

counts = {}


def add_atom(element, place):
    counts[element] = counts.get(element, 0) + 1
    atom = project.add_shape("sphere", name=f"{NAME[element]} {counts[element]}",
                             diameter=2 * RADIUS[element] * SCALE, segments=48)
    project.move_to(place[0] * SCALE, place[1] * SCALE, place[2] * SCALE)
    project.set_appearance(atom, color=COLOR[element])
    return atom


atoms = [add_atom(element, (x, y, z)) for element, x, y, z in ATOMS]
project.group(atoms, name="caffeine")
project.select(None)
project.set_view("fit")
print(counts)

# ---- Prompt 2: add any missing hydrogens, and put the hydrogens in a group of their own ----

VALENCE = {"C": 4, "N": 3, "O": 2, "H": 1}  # the bonds each atom makes
bonded = [0 for _ in ATOMS]
for a, b, order in BONDS:
    bonded[a - 1] += order
    bonded[b - 1] += order
missing = sum(VALENCE[element] - bonded[i] for i, (element, x, y, z) in enumerate(ATOMS))
print("missing hydrogens:", missing)  # 0: PubChem's 3D structure has all ten
hydrogens = [atom for atom in atoms if atom.name.startswith("hydrogen")]
project.group(hydrogens, name="hydrogens")  # a model is in one group at most, so they leave "caffeine"
project.select(None)
