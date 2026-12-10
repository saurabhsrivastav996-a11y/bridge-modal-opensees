from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmark.modal import modal_assurance_matrix, validate_reference_modes
from benchmark.model import ModelConfig, solve_modal


LOWER_BOUNDS = (20.0, 0.0, 8.0)
UPPER_BOUNDS = (35.0, 350.0, 12.0)


def read_reference(path: Path) -> tuple[float, ...]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = [(int(row["mode"]), float(row["frequency_hz"])) for row in csv.DictReader(handle)]
    return validate_reference_modes(rows)


def configuration(parameters: tuple[float, ...], eigenmodes: int) -> ModelConfig:
    concrete_gpa, surface_mass, log10_support_k = parameters
    baseline = ModelConfig()
    return ModelConfig(
        eigenmodes=eigenmodes,
        deck_modulus_scale=concrete_gpa * 1.0e9 / baseline.deck_youngs_modulus_pa,
        cellular_deck_and_attachment_mass_kg_m2=surface_mass,
        support_vertical_stiffness_n_m=10.0**log10_support_k,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fit bounded concrete modulus, surface mass, and vertical support stiffness."
    )
    parser.add_argument("--reference", type=Path, required=True, help="CSV columns: mode,frequency_hz")
    parser.add_argument("--output", type=Path, default=Path("results/calibration.csv"))
    args = parser.parse_args()

    try:
        from scipy.optimize import least_squares
    except ImportError as exc:
        raise RuntimeError("SciPy is required for bounded multi-parameter calibration.") from exc

    references = read_reference(args.reference)
    baseline_config = ModelConfig(eigenmodes=len(references))
    baseline = solve_modal(baseline_config)
    baseline_frequencies = baseline["frequencies_hz"]
    evaluations = 0

    def residual(parameters):
        nonlocal evaluations
        result = solve_modal(configuration(tuple(parameters), len(references)))
        evaluations += 1
        return [
            (candidate - reference) / reference
            for candidate, reference in zip(result["frequencies_hz"], references)
        ]

    fit = least_squares(
        residual,
        x0=(27.5, 50.0, 11.5),
        bounds=(LOWER_BOUNDS, UPPER_BOUNDS),
        x_scale=(7.5, 100.0, 2.0),
        max_nfev=40,
        ftol=1.0e-4,
        xtol=1.0e-4,
        gtol=1.0e-4,
    )
    fitted_config = configuration(tuple(fit.x), len(references))
    fitted = solve_modal(fitted_config)
    fitted_frequencies = fitted["frequencies_hz"]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            (
                "mode",
                "reference_hz",
                "baseline_hz",
                "baseline_relative_error",
                "calibrated_hz",
                "calibrated_relative_error",
            )
        )
        for mode, (reference, base, candidate) in enumerate(
            zip(references, baseline_frequencies, fitted_frequencies), 1
        ):
            writer.writerow(
                (mode, reference, base, (base - reference) / reference, candidate, (candidate - reference) / reference)
            )

    virtual_ids = baseline["virtual_sensor_node_ids"]
    baseline_vectors = [
        tuple(shape[node_id][2] for node_id in virtual_ids)
        for shape in baseline["mode_shapes"]
    ]
    fitted_vectors = [
        tuple(shape[node_id][2] for node_id in virtual_ids)
        for shape in fitted["mode_shapes"]
    ]
    mac = modal_assurance_matrix(baseline_vectors, fitted_vectors)
    mac_path = args.output.with_name("fe_mac.csv")
    with mac_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("baseline_mode", "calibrated_mode", "mac"))
        for baseline_mode, row in enumerate(mac, 1):
            for calibrated_mode, value in enumerate(row, 1):
                writer.writerow((baseline_mode, calibrated_mode, value))

    def rms(errors):
        return math.sqrt(sum(error * error for error in errors) / len(errors))

    summary = {
        "parameters": {
            "concrete_modulus_gpa": float(fit.x[0]),
            "equivalent_surface_mass_kg_m2": float(fit.x[1]),
            "vertical_support_stiffness_n_m": 10.0 ** float(fit.x[2]),
        },
        "parameter_bounds": {
            "concrete_modulus_gpa": [LOWER_BOUNDS[0], UPPER_BOUNDS[0]],
            "equivalent_surface_mass_kg_m2": [LOWER_BOUNDS[1], UPPER_BOUNDS[1]],
            "vertical_support_stiffness_n_m": [10.0**LOWER_BOUNDS[2], 10.0**UPPER_BOUNDS[2]],
        },
        "baseline_rms_relative_error": rms(
            [(candidate - reference) / reference for candidate, reference in zip(baseline_frequencies, references)]
        ),
        "calibrated_rms_relative_error": rms(fit.fun),
        "optimizer_success": bool(fit.success),
        "optimizer_message": fit.message,
        "objective_evaluations": evaluations,
        "mac_note": (
            "FE baseline-to-calibrated MAC uses vertical displacement at the same 38 virtual deck-side nodes; "
            "this is not experimental MAC."
        ),
    }
    summary_path = args.output.with_name("calibration_summary.json")
    with summary_path.open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    print(
        f"Bounded fit: Ec={fit.x[0]:.3f} GPa, surface mass={fit.x[1]:.2f} kg/m2, "
        f"support kz={10.0**fit.x[2]:.3g} N/m; "
        f"RMS relative error {summary['baseline_rms_relative_error']:.3%} -> "
        f"{summary['calibrated_rms_relative_error']:.3%}."
    )
    print(f"Wrote {args.output}, {mac_path}, and {summary_path}.")


if __name__ == "__main__":
    main()
