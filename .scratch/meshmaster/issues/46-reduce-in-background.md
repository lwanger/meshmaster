# 46: Reduce works in a background thread

**What to build:** Work out the Reduce preview (the reduction, the distance moved and the volume change) in a background
thread, so the window stays responsive while a large model is reduced. Today a 65,000-triangle model takes a second or
two for each recompute, and the window does not redraw during that time. Typing already waits for a pause (version
0.2.2), which hides most of it.

**Blocked by:** none. Ticket 45 is done.

**Status:** possible future task (added 2026-11-20); not scheduled.

## Notes
- Cancel a recompute that is still running when the values change again; show the last answer, or a working message,
  until the new one arrives.
- The reduction (VTK quadric decimation) takes about 0.2 s on 65,000 triangles; the distance measure and building the
  preview take most of the time. Measure again before deciding what to move.
- Do not touch the project from the thread: it works on copies of the meshes and hands back results to the window.
- The Reduce button should apply the answer the user sees; if a recompute is running, it waits for it or uses the latest.
- The same approach would help other slow previews if there are any (Array on many large copies, for example).

## Tests (first)
The window stays responsive (events are processed) during a recompute; a newer value cancels an older recompute; the
answer shown matches the values typed; applying while a recompute runs uses the values typed.
