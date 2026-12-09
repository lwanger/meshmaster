# Caffeine (C8H10N4O2) as a space-filling model: one sphere per atom, sized by its van der Waals radius and colored
# in the CPK colors molecule viewers use. The atoms are from caffeine.mol (a flat 2D drawing that leaves out the
# hydrogens); the missing hydrogens are added and put in their own group, so one click on its eye hides them.
# See docs/ai_example_caffeine.md.

project.set_unit("millimeter")
SCALE = 10.0  # millimeters per angstrom: the molecule comes out about 10 cm across

RADIUS = {"H": 1.20, "C": 1.70, "N": 1.55, "O": 1.52}  # Bondi van der Waals radii, in angstroms
COLOR = {"H": (255, 255, 255), "C": (144, 144, 144), "N": (48, 80, 248), "O": (255, 13, 13)}  # CPK, Jmol shades
NAME = {"H": "hydrogen", "C": "carbon", "N": "nitrogen", "O": "oxygen"}
VALENCE = {"C": 4, "N": 3, "O": 2}  # bonds each atom makes; what the file's bonds leave over are hydrogens
CH = 1.09  # the length of a bond to a hydrogen, in angstroms

# The atom block and the bond block of caffeine.mol (scripts cannot read files outside their own calls).
ATOMS = [
    ("C", 5.1331, -0.3246), ("N", 4.7205, -1.5900), ("C", 5.5017, -2.6628), ("N", 4.7205, -3.7357),
    ("C", 3.4606, -3.3285), ("C", 3.4606, -1.9971), ("C", 2.3052, -1.3314), ("N", 1.1554, -1.9971),
    ("C", 0.0000, -1.3314), ("C", 1.1554, -3.3285), ("N", 2.3052, -3.9942), ("C", 2.3052, -5.3257),
    ("O", 0.0000, -3.9942), ("O", 2.3052, 0.0000),
]
BONDS = [  # atom, atom (numbered from 1, as in the file), and 1 for a single bond or 2 for a double
    (1, 2, 1), (2, 3, 1), (2, 6, 1), (3, 4, 2), (4, 5, 1), (5, 6, 2), (5, 11, 1), (6, 7, 1), (7, 8, 1),
    (7, 14, 2), (8, 9, 1), (8, 10, 1), (10, 11, 1), (10, 13, 2), (11, 12, 1),
]


def add(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]


def scaled(a, k):
    return [a[0] * k, a[1] * k, a[2] * k]


def unit(a):
    length = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2)
    return scaled(a, 1 / length)


atoms = [[element, [x, y, 0.0]] for element, x, y in ATOMS]
neighbors = [[] for _ in atoms]
bonded = [0 for _ in atoms]
for a, b, order in BONDS:
    neighbors[a - 1].append(b - 1)
    neighbors[b - 1].append(a - 1)
    bonded[a - 1] += order
    bonded[b - 1] += order

# The missing hydrogens. Each points away from the atom's other bonds: a ring carbon's one hydrogen lies in the
# ring's plane; a methyl group's three stand around its bond to the ring at the tetrahedral angle.
hydrogens = []
for index, (element, place) in enumerate(atoms):
    count = VALENCE[element] - bonded[index]
    if count == 0:
        continue
    away = [0.0, 0.0, 0.0]
    for other in neighbors[index]:
        away = add(away, scaled(unit(add(atoms[other][1], scaled(place, -1))), -1))
    away = unit(away)
    if count == 1:
        hydrogens.append(add(place, scaled(away, CH)))
    elif count == 3:
        side = unit([away[1], -away[0], 0.0])  # across the bond, in the plane
        up = [0.0, 0.0, 1.0]                   # out of the plane
        for degrees in (0, 120, 240):
            turn = math.radians(degrees)
            spread = add(scaled(side, math.cos(turn)), scaled(up, math.sin(turn)))
            direction = add(scaled(away, 1 / 3), scaled(spread, 2 * math.sqrt(2) / 3))
            hydrogens.append(add(place, scaled(direction, CH)))
    else:
        raise ValueError(f"no rule for {count} hydrogens on a {NAME[element]}")

counts = {}


def add_atom(element, place):
    counts[element] = counts.get(element, 0) + 1
    atom = project.add_shape("sphere", name=f"{NAME[element]} {counts[element]}",
                             diameter=2 * RADIUS[element] * SCALE, segments=48)
    project.move_to(*scaled(place, SCALE))
    project.set_appearance(atom, color=COLOR[element])
    return atom


heavy = [add_atom(element, place) for element, place in atoms]
light = [add_atom("H", place) for place in hydrogens]
project.group(heavy, name="caffeine")
project.group(light, name="hydrogens")
project.select(None)
project.set_view("fit")
print(counts)
