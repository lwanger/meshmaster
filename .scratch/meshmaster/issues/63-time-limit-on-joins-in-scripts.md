# 63: The script time limit should end a long join

**What to build:** When a script runs out of time, or **Stop** is pressed, a Boolean that is still working ends too.

**Blocked by:** None.

**Status:** done (added and built 2026-12-22)

**Why:** The time limit watched only the script's own lines. One call that joined a body with 46 overlapping balls ran for more than 3 minutes past the limit and could not be stopped.

- [x] Booleans in scripts, and text cut into or joined to a model by a script, run in a helper process that can be ended. The script then changes nothing.
- [x] The message says what was being done, and suggests fewer models at a time or a longer limit in Preferences.
- [x] The helper process is kept for the next Boolean, so only the first one waits for it to start. It goes away after 10 minutes with nothing to do.
- [x] Scripts run without a window use the limit from Preferences too.

## Possible follow-ups
- Fillets, chamfers and push or pull still run to their end before a script can be stopped.
- Join many models in small batches without being asked, which is much faster than one large join.
