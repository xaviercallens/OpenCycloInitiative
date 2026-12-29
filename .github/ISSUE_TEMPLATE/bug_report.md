---
name: 🐛 Bug report
about: Something in the code or the documents is broken
title: '[BUG] '
labels: bug
assignees: ''
---

<!--
If the bug has a PHYSICAL consequence — a loop that doses the wrong way, an
interlock that can be bypassed, a watchdog that does not fire, anything that
could leave a valve, pump or heater energised — do NOT file it here. Use the
private route in SECURITY.md. Safety reports are handled with the same priority.
-->

## Which part

<!-- opencyclo_os (control system) / cyclo_twin (digital twin) /
cyclo_earth (planetary model) / hud / hardware CAD / wetware SOPs / docs / CI -->

## What happens

<!-- The actual behaviour. Paste the traceback or the output in full. -->

## What should happen, and why you think so

<!-- Point at the file, the docstring or the document that says otherwise. -->

## How to reproduce

```bash
# The exact commands, from a fresh clone.
```

**Python version:**
**NumPy version:** <!-- this project has had NumPy 1.x/2.x API breaks before -->
**OS:**

## Does a test cover it

<!-- 133 tests pass today and none of them caught this, presumably. If you can
say which test SHOULD have caught it, say so — that is often the real fix. -->

## Notes

<!-- Nothing in this project has been built or run on hardware. If your report
involves hardware, say what you connected it to; that is new information here. -->
