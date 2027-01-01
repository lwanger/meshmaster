# 60: Smooth the creases where shapes meet: smooth union and fill creases

**What to build:** Two tools that round the inward creases where shapes meet, both built on one signed distance field (SDF) engine: **Smooth union** blends shapes as they are joined, and **Fill creases** works on a finished model.

**Blocked by:** None.

**Status:** in review as **Decrease** (built 2026-12-30 on the branch `decrease-tool`, after Lendray asked for it for the cartoon dogs; added 2026-12-22)

**What was built:** one tool, `project.decrease(blend, on, detail, name)`, with a panel and a preview. It grows and shrinks the surface, the second method below. Given several models it joins them into one with the places where they meet filled, so it does the work of Smooth union too, and there is no separate Boolean option.

The rest of this ticket is the idea as it was written before the tool was made.

## Example: Louie
Louie (`examples/ai-louie/color/louie.py`) is a cartoon dog whose coat is mostly a union of stretched spheres. A sharp crease shows wherever two of them meet: muzzle to cheeks, brows to skull, legs to body. The goal is for the parts to flow into each other like clay.

## Proposal
An SDF stores how far each point in space is from the surface, negative inside and positive outside. Both tools sample it on a 3D grid and build a new mesh from the result.

- [ ] **Smooth union:** measure the distance to each shape and blend the distances where the shapes meet, so the creases never form. It could be a Boolean option with a blend size, such as `project.boolean("smooth_union", blend=3)`, with a slider in the Boolean panel later.
- [ ] **Fill creases:** grow the surface outward by a set distance, recompute the distances, then shrink it back by the same amount. Inward creases fill with a rounded fillet, and outward curves return almost to where they were. It needs only the finished mesh, so it also works on an imported STL.

## Known catches
- The whole surface is rebuilt on a grid, so sharp edges soften. On Louie, smooth the coat first, then add the collar, tag, eyes and flat base with normal Booleans.
- A finer grid costs time and memory: halving the spacing takes about eight times the memory.
- Fill creases also closes any gap narrower than about twice the distance. Louie's toe lines are cut 1.3 mm wide, so a distance above about 0.65 mm could close them, and his mouth could fill in too. Cut the toe lines after smoothing.

## Alternatives discussed
- **Fourier (spectral) smoothing:** not selective. A crease is spread over many frequencies, so removing it would also blur the nose, brows and toe lines, and could leave ripples.
- **Taubin smoothing:** a cheap version of the same idea, with the same limit. Possibly useful for light cleanup afterward.
- **Relaxing only the triangles near a crease:** leaves the rest of the model alone, but suits only small, soft creases. Fill creases is preferred.
- **Fillets:** `project.fillet` works on a solid made from the mesh, so a seam between faceted spheres is many short edges. A poor fit; see ticket 55.

## If it goes ahead
1. Build a first version of Smooth union for scripts only.
2. Try it on Louie's coat. Check the looks, the time it takes, and that the mesh is closed and printable.
3. If it holds up, add it to the Boolean panel, then build Fill creases on the same engine.

## To discuss
- Whether to build both tools, or Smooth union first and decide on Fill creases after.
- How to choose the grid spacing: automatic from the model's size and the blend, or set by the person.
- What a smoothed model loses: it would no longer have an exact solid, so tools that rely on one may not work on it.

## Comments

**2026-12-22: "Melt together", the version for novices.** Lendray likes this for the roadmap: smooth union in the window as one slider, from "just touching" to "melted", with a live preview, and the numbers tucked away. A preview needs a coarse grid while the slider moves and a fine one when it is let go.
