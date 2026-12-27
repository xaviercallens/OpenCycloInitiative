#!/usr/bin/env python3
"""
Guard against withdrawn claims returning.

On 2026-12-27 a set of documentation claims were withdrawn because the code
contradicted them: a CFD validation that passed with no runnable case, CAD
deliverables that are empty stubs, synthetic training labels drawn from
`random.uniform`, and a release announcing "Planetary Ready". Each was written
in good faith and each would be easy to write again.

This checks the specific assertions, structurally, rather than grepping for
phrases. That distinction matters: the corrected documents QUOTE the withdrawn
claims in their own withdrawal notices, so a phrase search would flag the
corrections themselves. These checks look at the status lines and table rows
that made the assertions, and at the warnings that replaced them.

Run it by hand from the repository root:

    python scripts/check_claims.py

Exit code 0 if every check passes, 1 otherwise. Called by
.github/workflows/claims-guard.yml.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

failures: list[str] = []
checks_run = 0


def read(rel: str) -> str | None:
    path = ROOT / rel
    if not path.is_file():
        failures.append(f"{rel}: missing (expected it to exist)")
        return None
    return path.read_text(encoding="utf-8")


def must_not_match(rel: str, pattern: str, why: str) -> None:
    """Fail if any line of the file matches the pattern."""
    global checks_run
    checks_run += 1
    text = read(rel)
    if text is None:
        return
    rx = re.compile(pattern)
    for number, line in enumerate(text.splitlines(), start=1):
        if rx.search(line):
            failures.append(f"{rel}:{number}: {why}\n    {line.strip()}")


def must_contain(rel: str, needle: str, why: str) -> None:
    """Fail if the warning that replaced a claim has gone."""
    global checks_run
    checks_run += 1
    text = read(rel)
    if text is None:
        return
    if needle not in text:
        failures.append(f"{rel}: {why} (expected to find {needle!r})")


# ── 1. The release must not announce a validation it does not have ──────────
# Checked on the Status line itself, so the corrections table that quotes
# "Status: Planetary Ready" as a withdrawn claim does not trip it.
must_not_match(
    "RELEASE_v1.0.0.md",
    r"^\s*\*\*Status:\*\*.*(Planetary Ready|Validation Complete|stable)",
    "the release Status line claims a validation this repository does not have",
)
must_not_match(
    "RELEASE_v1.0.0.md",
    r"^\s*\*\s*\*\*\[(INT|OQ)[^\]]*(Passed|Resolved)\]\*\*",
    "INT/OQ marked Passed or Resolved; five of the six OQs are open and "
    "INT-1/INT-2 were never run",
)

# ── 2. The CFD validation must not pass while no case can start ─────────────
must_not_match(
    "physics/openfoam/VALIDATION_REPORT.md",
    r"^\s*\*\*Status:\*\*\s*✅",
    "a section of the validation report is marked PASSED. No OpenFOAM case in "
    "this repository can start: snappyHexMeshDict wants constant/triSurface/"
    "vessel.stl, which does not exist, and 0/ has fields for only one of the "
    "two declared phases",
)
must_contain(
    "physics/openfoam/README.md",
    "NOT YET RUNNABLE",
    "the OpenFOAM README no longer says the case cannot run",
)

# ── 3. The CAD stubs must stay marked ───────────────────────────────────────
must_contain(
    "hardware/cad/README.md",
    "empty placeholders",
    "the CAD README no longer says the tracked .step/.stl files are stubs",
)
must_not_match(
    "hardware/cad/README.md",
    r"fabrication-ready",
    "the CAD README calls the stub geometry fabrication-ready",
)

# ── 4. Absorption efficiency ────────────────────────────────────────────────
# Any line asserting 100% absorption, as opposed to withdrawing the claim.
# The withdrawal reads: * **Not** "100% CO₂ absorption with zero ...".
must_not_match(
    "README.md",
    r"100\s*%\s*CO",
    "README claims 100% CO2 absorption. No absorber reaches 100%: nanobubbles "
    "raise the mass transfer coefficient, they do not repeal Henry's law",
)
must_not_match(
    "docs/technical_specifications.md",
    r"(?<!\*\*Not\*\* \")100\s*%\s*CO₂ absorption",
    "the specification asserts 100% CO2 absorption outside its withdrawal note",
)

# ── 5. The synthetic labels must stay gated ─────────────────────────────────
must_contain(
    "physics/cyclo_twin/synthetic_vision/render_vdb.py",
    "allow_fake_labels",
    "the synthetic YOLO label writer is no longer gated. Its boxes come from "
    "random.uniform and bear no relation to the rendered contaminants, so a "
    "training set must not be produced by accident",
)
must_contain(
    "physics/cyclo_twin/synthetic_vision/render_vdb.py",
    "NotImplementedError",
    "the synthetic label writer no longer refuses by default",
)

# ── 6. The component matrix must not contradict itself ──────────────────────
must_not_match(
    "COMPONENT_MATRIX.md",
    r"\|\s*INT-2\s*\|.*\|\s*✅\s*\|",
    "INT-2 is marked complete; it is blocked until a CFD run exists (OQ-4), "
    "and led_pwm_sync.py still calls its own coefficient a placeholder",
)
must_not_match(
    "COMPONENT_MATRIX.md",
    r"\|\s*OQ-1\s*\|.*RESOLVED",
    "OQ-1 is marked RESOLVED; the CAD generators produce empty stubs",
)


# ── 9. The 3,000 s-1 shear limit must not be asserted again ─────────────────
# OQ-5 was marked RESOLVED to 3,000 s-1 with no citation. No source exists in
# this repository and none was found for Chlorella vulgaris in this geometry.
# The unit is wrong as well as the number: s-1 is a RATE, while the documents
# describe it as a STRESS (Pa), and converting between them needs the local
# viscosity. Reported damage onset across microalgae spans orders of
# magnitude, and Chlorella is a green alga -- the group Wang & Lan (2018) rank
# as the MOST shear-tolerant -- so a threshold borrowed from another organism
# is not conservative: it may over-constrain the pump for no measured reason.
#
# These checks match the ORIGINAL phrasing, which the corrections do not
# reuse. They deliberately do not forbid the string "3,000", because each
# correction quotes the withdrawn claim in order to withdraw it, and a check
# that banned the number would ban saying what was wrong.
must_not_match(
    "docs/These documents synthesize all the engin.md",
    r"guaranteeing optimal cyclonic flow",
    "the geometry is again said to guarantee flow within the shear limit. No "
    "CFD run exists to show what this geometry produces, and the limit itself "
    "is uncited",
)
must_not_match(
    "docs/These documents synthesize all the engin.md",
    r"This limits turbulent shear rate",
    "the pump flow limit is again justified by the 3,000 s-1 figure. The "
    "limit may be right for other reasons -- pump duty, cavitation, power "
    "draw -- but nothing measured says it protects the cells",
)
must_contain(
    "docs/These documents synthesize all the engin.md",
    "shear limit is withdrawn",
    "the withdrawal of the 3,000 s-1 shear limit has gone from the "
    "engineering synthesis document",
)
must_not_match(
    "docs/technical_specifications.md",
    r"shear rate \(\) inside the pump impeller",
    "the empty validation criterion is back: the symbol and the value were "
    "both lost from this sentence, leaving a threshold that cannot be met or "
    "failed while the consequence stayed asserted",
)
must_contain(
    "docs/technical_specifications.md",
    "shear limit is withdrawn",
    "the withdrawal of the 3,000 s-1 shear limit has gone from the technical "
    "specifications",
)
must_contain(
    "docs/technical_specifications.md",
    "Kolmogorov length",
    "the Kolmogorov-length diagnostic that replaced the uncited threshold is "
    "no longer named, leaving the criterion with nothing in its place",
)

if failures:
    print(f"❌ {len(failures)} of {checks_run} claim checks failed:\n")
    for failure in failures:
        print(f"  {failure}")
    print(
        "\nIf a claim here has become true, the fix is to make the evidence "
        "available\nand then relax the check deliberately in this file -- not "
        "to remove the check."
    )
    sys.exit(1)

print(f"✅ all {checks_run} claim checks passed")
sys.exit(0)
