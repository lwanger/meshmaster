# 37: Push or pull on round surfaces

**Blocked by:** None

**Status:** needs-triage (added 2026-11-16; deferred)

A sphere, cylinder side or torus is made of many small flat faces, so pushing or pulling one of them
moves just that facet (as a block of its outline). Wanted instead: pick a face on a round surface and grow
or shrink the radius of the faces around it, so a sphere gets bigger or a cylinder thicker.

Possible ways: keep round shapes as exact solids (one spherical or cylindrical face, so an offset changes the
radius), or find the facets that belong to one round surface and offset them together.
