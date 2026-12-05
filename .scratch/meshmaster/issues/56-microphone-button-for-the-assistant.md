# 56: A microphone button in the Assistant panel

**What to build:** A microphone button next to the Assistant's request box that lets the person speak a modeling request. The spoken text lands in the box for them to check before they send it.

**Status:** needs-triage (added 2026-12-05).

## Plan: system voice typing first, Whisper later
**Step 1, system voice typing (small):** the button puts the cursor in the request box and starts the computer's own voice typing. It doesn't record anything itself.
- **Windows:** send Win+H (with `SendInput` through `ctypes`, no new dependency). Tested by hand on 2026-12-05: Win+H in the request box works well.
- **macOS:** start Dictation, for example through the standard Edit > Start Dictation action, or by asking the person to use their Dictation shortcut. Needs a check that it works in a Qt window.
- **Linux:** no built-in voice typing, so hide the button, or show a tip pointing to "Speaking a request" in `docs/ai.md`.
- The text never sends itself: the person reads it and presses Send. A misheard number would cost a whole request.

**Step 2, a choice of voice service (larger, later):** a setting in Edit > Preferences > Assistant, "Voice input: system voice typing / Whisper on this computer / ...".
- **Whisper on this computer:** record with QtMultimedia (`QMediaCaptureSession` + `QAudioInput` + `QMediaRecorder`), transcribe with `faster-whisper`, and put the text in the box. Install it as an optional extra (`uv sync --extra voice`). It needs a model download (about 75 MB to 1.5 GB) and takes a second or two per request. It's private and works offline.
- A prompt with MeshMaster words ("chamfer", "fillet", "M8", "dovetail") helps Whisper get them right.
- A cloud service could come later, behind an API key, the way the Anthropic key is kept.

## To do
- [ ] Step 1: a microphone button on the Assistant panel (`agent_panel.py`), Windows first, hidden where there is no system voice typing.
- [ ] Tests: the button focuses the request box and asks the platform layer to start voice typing (with the key-sending part replaced by a stand-in).
- [ ] Docs: update "Speaking a request" in `docs/ai.md` and Tutorial 4.
- [ ] Step 2 (separate ticket when started): the Whisper option and its setting.

## Related
Ticket 49 (prompt box in the app), ticket 54 (remember the assistant settings).
