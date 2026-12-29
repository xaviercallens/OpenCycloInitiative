---
name: 🔢 Modelling disagreement
about: A figure the code does not support, a stale document, or two parts of the repo that contradict each other
title: '[DISAGREEMENT] '
labels: bug
assignees: ''
---

<!--
This repository is exploratory and it already contradicts itself in places it
knows about (see "Known inconsistencies" in the README -- TODO.md still asserts
a shear limit the release notes withdrew, and RELEASE_v1.0.0.md says there is no
v1.0.0 tag when there is). Finding another one is a contribution, not a
complaint.

If the problem is a HAZARD rather than a wrong number — a build instruction that
could injure someone who followed it — do not file it here. Use the private
route in SECURITY.md.
-->

## What disagrees with what

<!-- Two files, a document and the code, a figure and its citation, or a claim
and the arithmetic. Give the file and line for each side. -->

**Side A:** `path/to/file.py:LINE` —
**Side B:** `path/to/other.md:LINE` —

## The arithmetic

<!-- Show the working. This is the part that makes the issue actionable: a
disagreement stated without numbers usually turns out to be a misreading. -->

## How to reproduce it

```bash
# A command whose output shows the problem, if there is one.
```

**What it prints:**
**What the document says:**

## Which one do you think is right, and why

<!-- You do not have to know. "Both look wrong to me and here is why" is a
useful issue. So is "A is right and B is stale". -->

## What would settle it

<!-- A measurement, a citation, a derivation, or a decision the maintainer has
to make. If it needs a measurement, say which — and consider opening a
measurement-result issue instead once you have it. -->

## Can it be turned into a check

<!-- scripts/check_claims.py runs 12 checks in CI that stop withdrawn claims
from coming back. If your finding is a claim the code contradicts, can it become
check 13? That is what keeps it fixed. -->
