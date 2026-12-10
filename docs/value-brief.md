# Value brief

## What this benchmark provides

The repository contains a small, reproducible three-dimensional OpenSeesPy elastic grillage, modal extraction, frequency-sensitivity sweep, frequency-only bounded modulus calibration, and real-valued modal assurance criterion (MAC) utilities. It is intended as a teaching and workflow scaffold for bridge modal analysis, not a safety assessment.

## Evidence boundary

The peer-reviewed paper by Moser and Moaveni documents an identified-frequency study of the Dowling Hall Footbridge. Its bibliographic record and DOI are verifiable, but the article's frequency table and mode-shape vectors were not available in the source material retrieved for this implementation. The model's dimensions, steel sections, deck mass, support idealization, and single-modulus calibration parameter are analyst-selected demonstration assumptions—not bridge as-built data.

Consequently, the checked-in project does not claim agreement with observed modes or report a calibrated bridge. Supply frequencies transcribed from the cited paper (with mode/order, environmental condition, and page/table citation) to run calibration; provide measured mode shapes on matching coordinates to evaluate experimental MAC. Do not treat model-to-model MAC as experimental validation.

## Intended value

- A transparent, editable starting point for OpenSeesPy modal studies.
- Physics-oriented invariant tests for geometry and MAC/calibration utilities.
- Reproducible scripts that save modal tables and plots when run in an installed environment.
- An explicit trail from published modal research to assumptions that still require primary-source verification.

## Limitations

The grillage is not a reconstruction of the bridge's documented as-built finite-element model. It omits detailed cross-section layout, composite action, cable/tower/arch behavior, joints, damping, temperature-dependent properties, and measured boundary conditions. No validation claim is supported until documented geometry and measured reference data are entered and independently reviewed.
