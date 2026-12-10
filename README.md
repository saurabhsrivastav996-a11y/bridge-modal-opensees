# Dowling Hall Footbridge modal benchmark

A compact, reproducible **3D OpenSeesPy teaching benchmark** for modal analysis. Published dimensions, bridge form, and six mean modal-frequency targets are transcribed from the cited research. The bridge model remains an analyst-defined equivalent grillage, not a reconstruction of the as-built finite-element model or a validated safety model. Experimental mode-shape ordinates are not supplied, so this repository does not claim measured-to-model MAC validation.

## What is included

- 3D OpenSeesPy grillage with three longitudinal girders, transverse members, explicit lumped mass, support assumptions, and an eigenanalysis.
- Frequency and mode-shape CSV/JSON outputs and two figures from the end-to-end runner.
- Modulus sensitivity sweep; bounded scalar calibration against user-provided measured frequencies.
- Frequency-error and MAC utilities, with optional comparison script for measured mode shapes on the identical model node IDs.
- Focused standard-library unit tests for geometry/topology, MAC, input checks, and bounded optimization.
- A value brief and a learning note in [`docs/`](docs/).

## Evidence and sources

1. Peter Moser and Babak Moaveni, “Environmental effects on the identified natural frequencies of the Dowling Hall Footbridge,” *Mechanical Systems and Signal Processing*, 25(7), 2336–2357 (2011). [DOI: 10.1016/j.ymssp.2011.03.005](https://doi.org/10.1016/j.ymssp.2011.03.005). The [archived author PDF](https://web.archive.org/web/20110417160034id_/http://engineering.tufts.edu/cee/people/moaveni/publications/environmentalEffects.pdf) was inspected: pp. 4–5 report the overall dimensions and two-span continuous steel-frame form; Table 1, p. 12, reports the six mean identified frequencies included in [`data/reference_frequencies.csv`](data/reference_frequencies.csv).
2. Iman Behmanesh and Babak Moaveni, “Probabilistic identification of simulated damage on the Dowling Hall footbridge through Bayesian finite element model updating,” *Structural Control and Health Monitoring*, 22(3), 463–483 (2015). [DOI: 10.1002/stc.1684](https://doi.org/10.1002/stc.1684). Its abstract describes deck segmentation and added concrete-block mass in the study model; that is context, not a source for the dimensions or sections assumed below.
3. Peter Moser and Babak Moaveni, “Design and Deployment of a Continuous Monitoring System for the Dowling Hall Footbridge,” *Experimental Techniques*, 37, 15–26 (2013). [DOI: 10.1111/j.1747-1567.2011.00751.x](https://doi.org/10.1111/j.1747-1567.2011.00751.x). This documents the monitoring-system context.

The cited paper is the source for overall length (44 m), width (3.7 m), two-span continuous steel-frame description, and Table 1 mean frequency targets. The model has no as-built drawings or section schedule. Its three girder lines, equal-span discretization, support restraint details, equivalent member sections, deck line mass, and elastic material properties are analyst assumptions.

## Model assumptions

| Input | Default | Status |
|---|---:|---|
| Overall length / deck width | 44.0 m / 3.7 m | reported in Moser & Moaveni (2011), pp. 4–5 |
| Bridge form | Two-span continuous steel frame | source description; exact bearing details are not given |
| Longitudinal bays | 20 (10 per equal assumed span) | discretization and equal-span assumption |
| Girders | 3 elastic lines | simplified grillage idealization |
| Steel modulus / density | 200 GPa / 7850 kg/m³ | generic material assumptions |
| Girder area; `Iy`, `Iz`, `J` | 0.12 m²; 0.012, 0.004, 0.001 m⁴ | assumed equivalent section |
| Crossbeam area; `Iy`, `Iz`, `J` | 0.06 m²; 0.0018, 0.0007, 0.0003 m⁴ | assumed equivalent section |
| Deck line mass | 1250 kg/m | assumed; split equally among three lines |
| Supports | transverse/vertical translations restrained at both abutments and the center support; longitudinal translation restrained at left | idealized bearing assumptions for a continuous two-span model |
| Calibration parameter/bounds | global Young's-modulus multiplier; 0.1–100 by default | broad numerical search bounds, not a physical prior |

This reduced model omits detailed cross-sections, connections, composite behavior, as-built bearing conditions, and temperature dependence. Do not interpret its computed modes as measured bridge behavior.

## Setup and reproduction

Use 64-bit CPython 3.12 with OpenSeesPy 3.8.0.0 on Windows. The 3.7.0.3 package available to Python 3.11 imports `python312.dll` despite its initializer restricting imports to Python 3.11; the 3.8.0.0 wheel also imports `python312.dll` and fails on Python 3.14. A clean Python 3.12.13 environment with OpenSeesPy 3.8.0.0 successfully loaded the solver and generated the checked-in outputs.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/run_benchmark.py
python scripts/sensitivity.py
python scripts/compare_modes.py --reference-frequencies data/reference_frequencies.csv
python scripts/calibrate.py --reference data/reference_frequencies.csv
```

These commands reproduce `results/modal_results.csv`, `results/mode_shapes.csv`, `results/model_summary.json`, model and sensitivity plots, a source-frequency comparison plot/table, and a bounded calibration output. The checked-in `results/` files were generated by these scripts using the recorded default assumptions.

![Published mean frequencies compared with model frequencies](results/modal_comparison.png)

![Model eigenfrequencies](results/model_eigenfrequencies.png)

![First three normalized center-girder mode shapes](results/first_mode_shapes.png)

![Frequency sensitivity to modulus scale](results/sensitivity.png)

### Empirical comparison and bounded calibration

The bundled source-frequency table contains six Table 1 means for Jan 5–Apr 25, 2010. The source reports -14 to 39 °C over the period; those targets are means across varying conditions, not a single-temperature baseline. For bounded Young's-modulus calibration:

```powershell
python scripts/calibrate.py --reference data/reference_frequencies.csv --lower 0.1 --upper 100
```

Calibration requires at least one valid mode, and its result is meaningful only if the targets are verified measurements with matching mode order and comparable conditions.

Frequency comparison runs from the bundled data. Experimental MAC additionally requires measured vertical mode-shape samples corresponding exactly to the model's `node_id` values:

```powershell
python scripts/compare_modes.py --reference-frequencies data/reference_frequencies.csv --reference-shapes path\to\measured_shapes.csv
```

The paper provides mode-shape figures but not machine-readable ordinates for the model grid. Therefore no measured shapes are bundled, and the default comparison reports frequencies only. If measured shapes are available, the CSV columns are `mode,node_id,uz`; the script refuses partial or mismatched node sets rather than silently reporting a misleading MAC. It writes every reference-to-model pair and renders the full MAC matrix. Interpolate sparse sensor measurements to model coordinates using a documented method before comparison.

The comparison command writes `results/modal_comparison.png` with measured/model frequency overlays and, when reference shapes are supplied, a measured-to-model MAC matrix.

## References, assumptions, and interpretation

See [`docs/value-brief.md`](docs/value-brief.md) for value/limitations and [`docs/learning-note.md`](docs/learning-note.md) for interpretation guidance. The source-backed inputs are separately marked from modeling assumptions; frequency fit alone does not validate the simplified structure.
