# Value brief

## What this benchmark provides

The repository contains a small, reproducible three-dimensional OpenSeesPy elastic grillage, modal extraction, frequency-sensitivity sweep, frequency-only bounded modulus calibration, and real-valued modal assurance criterion (MAC) utilities. It is intended as a teaching and workflow scaffold for bridge modal analysis, not a safety assessment.

## Evidence boundary

The archived published paper by Moser and Moaveni was extracted and inspected. It reports a 44 m overall length, 3.7 m width, and two-span continuous steel-frame bridge (pp. 4–5), and six mean identified frequencies in Table 1 (p. 12); the values and the Jan–Apr 2010 monitoring period are recorded in the source-attributed CSV. The model's three-line grillage, equal-span mesh, material/section properties, deck mass, and support restraint details remain analyst-selected demonstration assumptions—not bridge as-built data.

The checked-in project can compare and calibrate model frequencies against the cited mean targets. It does not claim the simplified model is validated: a frequency fit can conceal compensating stiffness/mass errors. Provide measured mode shapes on matching coordinates to evaluate experimental MAC; the paper's figures do not provide ordinates for the model grid.

With the checked-in defaults, the OpenSeesPy model's first six uncalibrated frequencies are 3.95, 5.41, 6.17, 7.39, 8.50, and 9.63 Hz. A bounded global-modulus fit selects a multiplier of 1.532 and leaves about 11.5% RMS relative frequency error; modes 5 and 6 remain about 20.2% and 13.0% low. This mismatch is visible in the generated comparison and calibration outputs and is evidence that this reduced grillage is only a benchmark scaffold, not validation.

## Intended value

- A transparent, editable starting point for OpenSeesPy modal studies.
- Physics-oriented invariant tests for geometry and MAC/calibration utilities.
- Reproducible scripts that save modal tables and plots when run in an installed environment.
- An explicit trail from published geometry/modal research to assumptions that still require primary-source verification.

## Limitations

The grillage is not a reconstruction of the bridge's documented as-built finite-element model. It omits detailed cross-section layout, composite action, joints, damping, temperature-dependent properties, and measured boundary conditions. The source-frequency data average records across changing environmental conditions; frequency-only calibration is illustrative and cannot establish as-built properties.
