"""Names for new things: the next free number, a copy's name, a name safe for a file."""
import re


def named_plane(plane, existing):
    """Give a new plane its default name, "Plane 2". Its shown name adds what it is, e.g. "Plane 2 (XZ at y = 10.00)"."""
    plane.base = f"Plane {next_number('Plane', existing)}"
    plane.renamed = False
    return plane


def unique_name(name, taken):
    """The name itself if no model has it, else "name 2", "name 3" and so on."""
    names = {m.name for m in taken}
    candidate, k = name, 2
    while candidate in names:
        candidate = f"{name} {k}"
        k += 1
    return candidate


def safe_filename(name):
    return re.sub(r'[\\/:*?"<>|]', "_", name)


def copy_name(name, taken):
    """A numbered name ("Sphere 1") gets the next number for its prefix; any other name gets " copy", then " copy 2" etc."""
    base = re.sub(r"( copy( \d+)?)+$", "", name)
    match = re.fullmatch(r"(.+) (\d+)", base)
    if match:
        return f"{match.group(1)} {next_number(match.group(1), taken)}"
    names = {m.name for m in taken}
    candidate, k = f"{base} copy", 2
    while candidate in names:
        candidate = f"{base} copy {k}"
        k += 1
    return candidate


def next_number(prefix, items):
    numbers = []
    for item in items:
        match = re.fullmatch(re.escape(prefix) + r" (\d+)(?: \(.*\))?", item.name)
        if match:
            numbers.append(int(match.group(1)))
    return max(numbers, default=0) + 1


def array_name(name, taken):
    """Name for an array copy: the source's name with the next number ("Sphere 3"). A name with no number
    counts on from 2 ("endcap 2"), since the source itself is the first."""
    match = re.fullmatch(r"(.+) (\d+)", name)
    base = match.group(1) if match else name
    return f"{base} {max(next_number(base, taken), 2)}"
