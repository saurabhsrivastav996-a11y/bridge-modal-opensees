from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmark.modal import bounded_golden_section, mean_squared_relative_error, validate_reference_modes
from benchmark.model import ModelConfig, solve_modal


def read_reference(path: Path) -> tuple[float, ...]:
    rows = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            rows.append((int(row["mode"]), float(row["frequency_hz"])))
    return validate_reference_modes(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Fit a bounded Young's-modulus scale to measured modal frequencies.")
    parser.add_argument("--reference", type=Path, required=True, help="CSV columns: mode,frequency_hz")
    parser.add_argument("--lower", type=float, default=0.1)
    parser.add_argument("--upper", type=float, default=100.0)
    parser.add_argument("--output", type=Path, default=Path("results/calibration.csv"))
    args = parser.parse_args()
    references = read_reference(args.reference)
    if args.lower <= 0 or args.lower >= args.upper:
        parser.error("Bounds must satisfy 0 < lower < upper.")
    cache = {}

    def objective(scale: float) -> float:
        result = solve_modal(ModelConfig(eigenmodes=len(references), elastic_modulus_scale=scale))
        cache[scale] = result["frequencies_hz"]
        return mean_squared_relative_error(references, result["frequencies_hz"])

    scale, loss = bounded_golden_section(objective, args.lower, args.upper)
    fitted = cache.get(scale)
    if fitted is None:
        fitted = solve_modal(ModelConfig(eigenmodes=len(references), elastic_modulus_scale=scale))["frequencies_hz"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("mode", "reference_hz", "fitted_hz", "relative_error", "elastic_modulus_scale"))
        for index, (reference, candidate) in enumerate(zip(references, fitted), 1):
            writer.writerow((index, reference, candidate, (candidate - reference) / reference, scale))
    print(f"Bounded optimum E scale={scale:.6g}; mean squared relative error={loss:.6g}")
    print(f"Wrote fitted comparison to {args.output}; calibration is meaningful only for verified reference data.")


if __name__ == "__main__":
    main()
