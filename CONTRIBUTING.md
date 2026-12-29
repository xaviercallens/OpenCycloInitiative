# 🤝 Contributing to OpenCyclo Initiative

Thank you for your interest in contributing to the OpenCyclo Initiative! This project spans hardware, software, fluid dynamics, and biology — we welcome expertise from all domains.

---

## 📋 Before You Start

1. **Read the spec:** Familiarize yourself with [`docs/technical_specifications.md`](docs/technical_specifications.md) and the garage pilot guide [`docs/OPENCYCLO V0.1-ALPHA THE GARAGE HACKER PILOT.md`](docs/OPENCYCLO%20V0.1-ALPHA%20THE%20GARAGE%20HACKER%20PILOT.md).
2. **Check the plan:** Review [`TODO.md`](TODO.md) and [`COMPONENT_MATRIX.md`](COMPONENT_MATRIX.md) to see what's in progress and what's blocked.
3. **Open an issue first** for any non-trivial change to discuss your approach.

---

## 🏗️ Repository Structure

| Directory | License | Contents |
|---|---|---|
| `hardware/cad/` | CERN-OHL-S v2 | CAD files (STEP, STL) |
| `software/opencyclo_os/` | MIT | Python control scripts |
| `physics/openfoam/` | MIT | CFD simulation cases |
| `wetware/protocols/` | OpenMTA | Biological SOPs |

---

## 🐍 Software Conventions

### Python Style
- **Python 3.10+** required
- Follow [PEP 8](https://peps.python.org/pep-0008/) with a line length of 100 characters
- Use type hints for all public function signatures
- Use `async`/`await` for I/O-bound operations
- Docstrings: Google style

### File Naming
- Python modules: `snake_case.py`
- Configuration: `config.py` (single source of truth for constants)
- Tests: `tests/test_<module_name>.py`

### Dependencies
- Pin all versions in `requirements.txt`
- Separate dev dependencies in `requirements-dev.txt`
- Minimize external dependencies — prefer stdlib where possible

### Testing
- Use `pytest` + `pytest-asyncio`
- Mock all hardware I/O in tests (GPIO, I2C, camera)
- Tests must pass without physical hardware connected

---

## ⚙️ Hardware Contributions

- All CAD files must be in **parameterized `.STEP` (AP214)** format
- Include `.STL` exports at 0.05mm chord deviation for 3D-printable parts
- Document material specs and machining notes in the file header or accompanying README
- **Do not use** proprietary formats (`.f3d`, `.sldprt`, etc.) as primary files
- Use **Git LFS** for all binary CAD files (this is configured in `.gitattributes`)

---

## 🌊 CFD Contributions

- OpenFOAM **v2312** is the target version
- Provide complete case directories that run with a single `./Allrun` script
- Include mesh quality metrics in your PR description
- Document any solver changes in `VALIDATION_REPORT.md`

---

## 🧫 Wetware / Protocol Contributions

- Follow the existing SOP numbering scheme (`SOP-1XX`)
- Include safety warnings where relevant (especially for pH shock procedures)
- Protocols should be written for operators **without advanced microbiology degrees**
- Reference strain culture collection IDs (UTEX, CCAP, SAG, etc.)

---

## 🔀 Pull Request Process

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature-name`
3. Make your changes
4. Ensure tests pass: `pytest`
5. Update `TODO.md` and `COMPONENT_MATRIX.md` if applicable
6. Submit a Pull Request with a clear description of what changed and why

---

## 📜 Licensing

By contributing, you agree that your contributions will be licensed under:
- **CERN-OHL-S v2** for hardware contributions
- **MIT** for software contributions
- **OpenMTA** for wetware/protocol contributions

---

## 🧭 What this project is, and what that means for a PR

This is an **exploratory design study**. Nothing in it has been built or run on
hardware, the tracked CAD files are empty stubs, there is no runnable CFD case,
and the v1.0.0 release notes were withdrawn in full. The 133 passing tests check
that the Python agrees with itself; they validate no physics.

Two consequences:

* **A refutation is a contribution.** Showing that a figure in this repository
  cannot be supported is as welcome as improving one. The project's credibility
  rests on saying honestly what does not work — which is why
  `RELEASE_v1.0.0.md` is kept as a record of what was claimed, rather than
  deleted.
* **Turn a withdrawn claim into a check.** `scripts/check_claims.py` runs 12
  checks in CI that stop retracted claims from coming back. If your PR withdraws
  a claim, add a check for it; otherwise the next contributor reinvents it.
  Run it before you push:

  ```bash
  python scripts/check_claims.py
  ```

Do not open a PR that claims a result the code in it does not produce.

## 📋 Which template to use

| What you have | Where it goes |
|---|---|
| A physical measurement — of anything | **Measurement result** issue. Nothing here has been measured; this is the most useful contribution available. A result that *contradicts* the design is worth more, not less. |
| A figure the code does not support, a stale document, two files that contradict each other | **Modelling disagreement** issue. Show the arithmetic, and say whether it can become a `check_claims.py` check. |
| A citation that cannot be resolved | **Modelling disagreement** issue. There are currently **zero DOIs** in this repository across 43 documents and 41 Python files. |
| Something broken in the code | **Bug report** issue. |
| A control-system fault, build instruction or procedure that could **injure an operator** | **Do not open a public issue.** Use the private route in [SECURITY.md](SECURITY.md). |
| Credentials or private data committed to the repository | Same private route — [SECURITY.md](SECURITY.md). |

## 🧪 Running the suites

The commands, with the test counts they produce, are in the
[Run it yourself](README.md#run-it-yourself) section of the README. `pytest`
from the repository root will not pick all three up — each suite needs its own
`PYTHONPATH`.

## 🔒 Branch protection on `main`

**None of this is enforced today.** The rules below are what this project
expects of a change to `main`; GitHub is not currently configured to require
any of them. Branch protection is a repository setting, and only the
repository owner (@xaviercallens) can turn it on. Until they do, treat the
list as convention, not as a control — the pull request process above is the
only thing standing between a change and `main`.

What is expected, and what is **not** yet in place:

| Expectation | Enforced today |
| --- | --- |
| Review required before a merge to `main` — at least one approval, and for the paths in [.github/CODEOWNERS](.github/CODEOWNERS) an approval from the code owner | **No** |
| Required status checks — `CI` (control system, digital twin, planetary simulator, hygiene) and `Claims Guard` must report before a merge is allowed | **No** |
| No direct pushes to `main` — every change arrives through a pull request | **No** |

[.github/CODEOWNERS](.github/CODEOWNERS) routes review requests to the owner
for OpenCyclo OS, the safety documents, the claims guard and the CI
workflows. It routes them. It does **not** require an approval unless branch
protection is configured with "Require review from Code Owners".

This matters more here than the wording suggests. `SAFETY.md` says that
nothing in this repository has run on hardware and that the `CO2Interlock` in
`ph_stat_co2.py` is not a safety device. The review expectation above is not
a substitute for either statement — it is a request that changes to that file
be seen by someone before they land, nothing stronger.
