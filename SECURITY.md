# Reporting a safety or security problem

This project publishes a design for a sealed polycarbonate vessel fed
compressed CO₂, a pH-control loop that doses acid gas into a culture, and a
control daemon that drives solenoids, pumps and heaters. A mistake in any of
those can injure someone who follows it. **Safety reports are handled here with
the same priority as security reports, and by the same private route.**

The interlocks in this software are **not a safety device**. That is stated in
[SAFETY.md](SAFETY.md) and it is the frame for everything below.

## Report privately if the problem could hurt someone before it is fixed

Use GitHub's private vulnerability reporting:
**[Report a vulnerability](https://github.com/xaviercallens/OpenCycloInitiative/security/advisories/new)**
(the Security tab → Report a vulnerability). That channel is private to the
maintainer until an advisory is published.

Please use the private route — not a public issue — for:

* **A control-system fault with a physical consequence.** A loop that doses in
  the wrong direction, an interlock that can be bypassed, a watchdog that does
  not fire, a state machine that can leave a valve, pump or heater energised.
  (The industrial pH loop was wired backwards once already, and nothing caught
  it, because there was no CI.)
* **A build instruction that is dangerous as written.** A pressure rating, a
  missing relief path, a ventilation assumption that does not hold for a gas
  that collects at floor level, an electrical fault that could energise a
  chassis.
* **A biosecurity problem** in the wetware SOPs — a pH-shock or disposal step
  that would release viable culture or produce a hazard in an occupied space.
* **An exposed network surface** on the telemetry API or the HUD that reaches
  actuators, and **credentials or private data** committed to this repository.

Include the file and line, what an operator would do if they followed it, and
what the consequence is. If you have measured something, include the raw figure
and how you measured it.

## What happens next

The maintainer will acknowledge the report and either correct the document or
withdraw the procedure. Withdrawal is a real outcome here and has happened: the
v1.0.0 release notes were withdrawn in full, and the record of *what was claimed*
is kept rather than deleted. Where a withdrawn claim can be expressed as a check,
it is added to `scripts/check_claims.py` so that it cannot quietly return.

There is no bug bounty. This is an unfunded exploratory project.

## Report publicly if it is a wrong number, not a hazard

A figure the code does not support, a stale document, a threshold asserted
without a citation — open a **public issue**. Those are not security problems and
this project wants them in the open; see the *modelling disagreement* template.

## Scope

In scope: everything in this repository — the CAD scripts, the control system,
the digital twin, the planetary model, the HUD and the wetware SOPs.

Out of scope: GitHub itself, and any build a third party has made from these
documents. **Nothing here has been built or validated by this project**, the
tracked CAD files are empty stubs, and the authors accept no liability — see
[SAFETY.md](SAFETY.md).
