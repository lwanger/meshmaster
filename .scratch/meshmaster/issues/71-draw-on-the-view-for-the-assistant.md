# 71: Draw on the view to show the assistant what to fix

**What to build:** Draw over the 3D view, the way sports commentators draw over a replay (a telestrator): circle a part, point an arrow at it, add a short note. The assistant sees the marks and knows which part of which model each one means.

**Blocked by:** None. Builds on 38 and 49 (the assistant and its prompt box).

**Status:** built and tried by Lendray, changes from that trial made (2026-12-24; added 2026-12-22)

**Why:** Asked for by Lendray after several rounds of describing in words what was wrong with a figure an assistant had made. "This bit here" is much easier to circle than to describe. It should help novices most, as they may not know what a part is called.

## The idea
- [x] A **Mark up** button, on the view or in the Assistant panel, with a pen, a circle and an arrow. While it is on, a drag draws and does not turn the view.
- [x] A short note can be typed beside a mark ("too thin", "should touch here").
- [x] Undo the last mark, and clear them all. Marks are not models: they are not exported and are not steps in the project's undo.
- [x] Sending a request sends the marks with it. The marks can be sent without any words.

## What the assistant gets
A picture alone would leave it guessing, so for each request:
- [x] The view as the person sees it, with the marks drawn on it, and the same view without them.
- [x] The camera: where it is, what it looks at, and which way is up. Today's `render_view` only draws the standard views, so it needs a way to draw this one again, to compare after the fix.
- [x] For each mark: its kind, its note, the models under it by name, and the points on their surfaces that it covers (for an arrow, the point at its tip).

It should work the same for the Assistant panel (both of its backends) and for an outside assistant connected to the window. An outside assistant needs a call to read the marks, and the person needs to be able to say "look at my marks".

## To decide
- When the view turns: marks stay with the view they were drawn in and hide until the view comes back, or they stick to the model. A suggestion: keep them with the view, as a circle drawn flat on the screen makes little sense from the side, and offer a click to go back to that view.
- Marks in several views in one request (front and side), each with its own picture.
- Whether marks go away once the request is sent, or stay so that the person can check them against the result.
- What a circle means when models are behind each other: the nearest only, or everything under it.
- Whether marks are saved in the project file. A suggestion: not at first.
- Photos: a photo on a plane that is in view would be in the picture that is sent. The person should be told before the first time.

Related: 69 (a simple mode for kids), 56 (speaking a request, which goes well with pointing).

## Comments

2026-12-24, how the open choices were settled when it was built (each is easy to change after trying it):
- Marks stay with the view they were drawn in and hide when it turns. **Show marks** goes back to it.
- Marks in several views go in one request, with a pair of pictures for each view.
- After sending, marks stay, paler, and are not sent twice. A request that fails or is stopped leaves them to send again.
- A circle gives every model under it, the ones in front first, and says which are hidden behind.
- Marks are not saved in the project file.
- With a photo in view, a line in the view says it will be sent, and the panel asks before the first time.
- The pictures and the points are made when the marks are sent, from the model as it is then.
- `render` takes a camera, so the assistant can draw the same view again.

2026-12-24, after Lendray tried it with a live Claude (it read the mark correctly and asked how far to lower the legs):
- The Mark up buttons show only while **Tools > Mark up** is ticked. It is off at first, and remembered.
- Marks are listed under **Marks** in the project list: edit a note, delete, hide, set the color, go to its view.
- Marks keep their numbers when others are deleted. A changed note makes a sent mark go again.
- New marks can be drawn in a chosen color, and the assistant is told each mark's color.
- Attaching files to a request was asked for too, as a separate item: see 49 (image drop).

2026-12-24, after Lendray's second trial:
- The Mark up button is only in the Assistant panel (it stood in the 3D view too). Tools > Mark up shows it but does not start drawing, so a drag still turns the view.
- While drawing, Shift-drag turns the view.
- Marks follow a zoom or a slide of the view. Each is carried at the depth of the model it was drawn on.
- Each view has its own set of marks in the project list. Views that differ only in zoom share one.
- Later the same day Lendray dropped the Tools > Mark up checkbox: the button is always in the Assistant panel. Its shortcut and setting went with it.
