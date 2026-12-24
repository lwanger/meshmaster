# 72: Tutorial mode: the assistant shows you how to do it

**What to build:** Ask how to do something ("how do I put a hole through this?") and be shown it in your own window, one step at a time, instead of having it done for you. The assistant points out each step with marks drawn on the view: a circle around the face to click, an arrow to the handle to drag, a short note beside it.

**Blocked by:** 71 (Mark up), whose marks it uses. Builds on 49 (the Assistant panel).

**Status:** needs-triage (added 2026-12-24; a roadmap idea, to discuss further, not to start yet)

**Why:** Asked for by Lendray while watching an assistant change a model in the open window: seeing it happen is a good way to learn how it is done.

## The idea
- [ ] A way to ask to be shown an operation rather than to have it done.
- [ ] The operation is shown in steps, in the window, on the model that is open.
- [ ] The assistant draws marks on the view to point out what each step is about.

## What is missing today
- Marks go one way: the person draws and the assistant reads. The assistant has no call to draw one. A mark is tied to a camera and to places on the screen, so it would need a way to say "circle this face" or "point at this place on the model" and have the mark worked out.
- Marks cover only the 3D view. Much of an operation is a tool in the rail, a field in a panel or a menu item, so pointing at those needs something new.
- An assistant changes the model with scripts, not with the tools a person uses. A tutorial has to choose the tool and show its panel as a person would.

## To discuss
- Whether the assistant does each step while the person watches, or the person does it and the tutorial waits until it is done. The second teaches more, and needs a way to tell that a step was done.
- Whether tutorials are made up by the assistant for any question, written in advance for the common operations (these would work without an assistant or a network), or both.
- Whether it works on the person's own model or on a practice one, and whether what it did is undone at the end.
- The pace: a Next button, a pause, going back a step.
- How the assistant's marks look different from the person's, and that they are never sent back as the person's own.

Related: 69 (simple modes for kids and beginners, who would gain the most; a tutorial must not point at something the mode hides), 56 (speaking a request), and the written tutorials in `docs/tutorials/`.
