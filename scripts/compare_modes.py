from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmark.model import ModelConfig, solve_modal
from benchmark.modal import modal_assurance_matrix, validate_reference_modes


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare model frequencies and shapes with sourced test data.")
    parser.add_argument("--reference-frequencies", type=Path, required=True, help="CSV columns: mode,frequency_hz")
    parser.add_argument(
        "--reference-shapes",
        type=Path,
        help="Optional CSV columns: mode,node_id,uz; node IDs must map to model nodes",
    )
    parser.add_argument("--calibration", type=Path, help="Calibration output CSV with baseline/calibrated frequencies")
    parser.add_argument("--fe-mac", type=Path, help="Baseline-to-calibrated FE MAC CSV")
    parser.add_argument("--output", type=Path, default=Path("results/modal_comparison.csv"))
    args = parser.parse_args()

    with args.reference_frequencies.open(newline="", encoding="utf-8") as handle:
        frequency_rows = [
            (int(row["mode"]), float(row["frequency_hz"]))
            for row in csv.DictReader(handle)
        ]
    references = validate_reference_modes(frequency_rows)
    result = solve_modal(ModelConfig(eigenmodes=len(references)))
    calibrated_frequencies = None
    if args.calibration:
        with args.calibration.open(newline="", encoding="utf-8") as handle:
            calibrated_rows = {int(row["mode"]): float(row["calibrated_hz"]) for row in csv.DictReader(handle)}
        if set(calibrated_rows) != set(range(1, len(references) + 1)):
            raise ValueError("Calibration results must include exactly one row for every reference mode.")
        calibrated_frequencies = tuple(calibrated_rows[index] for index in range(1, len(references) + 1))
    mac_matrix = None
    if args.reference_shapes:
        reference_shapes = {}
        with args.reference_shapes.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                mode_number = int(row["mode"])
                node_id = int(row["node_id"])
                mode_shape = reference_shapes.setdefault(mode_number, {})
                if node_id in mode_shape:
                    raise ValueError(f"Duplicate node {node_id} in measured mode {mode_number}.")
                mode_shape[node_id] = float(row["uz"])

        virtual_node_ids = set(result["virtual_sensor_node_ids"])
        node_order = sorted(virtual_node_ids)
        if set(reference_shapes) != set(range(1, len(references) + 1)):
            raise ValueError("Measured shape data must include every reference mode exactly once.")
        reference_vectors = []
        for mode_number in range(1, len(references) + 1):
            ref_shape = reference_shapes[mode_number]
            if set(ref_shape) != virtual_node_ids:
                raise ValueError(
                    f"Reference mode {mode_number} node IDs do not match the virtual sensor set; "
                    "interpolate/align measured shapes to both deck-side lines at every model station."
                )
            reference_vectors.append(tuple(ref_shape[node_id] for node_id in node_order))
        model_vectors = [
            tuple(shape[node_id][2] for node_id in node_order)
            for shape in result["mode_shapes"]
        ]
        mac_matrix = modal_assurance_matrix(reference_vectors, model_vectors)
    fe_mac_matrix = None
    if args.fe_mac:
        values = {}
        with args.fe_mac.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                key = (int(row["baseline_mode"]), int(row["calibrated_mode"]))
                if key in values:
                    raise ValueError(f"Duplicate FE MAC pair {key}.")
                values[key] = float(row["mac"])
        expected_pairs = {
            (row, column)
            for row in range(1, len(references) + 1)
            for column in range(1, len(references) + 1)
        }
        if set(values) != expected_pairs:
            raise ValueError("FE MAC data must contain the complete baseline/calibrated mode matrix.")
        fe_mac_matrix = tuple(
            tuple(values[(row, column)] for column in range(1, len(references) + 1))
            for row in range(1, len(references) + 1)
        )
    comparison_rows = [
        (mode_number, references[mode_number - 1], result["frequencies_hz"][mode_number - 1])
        for mode_number in range(1, len(references) + 1)
    ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("reference_mode", "model_mode", "reference_hz", "model_hz", "relative_frequency_error", "mac"))
        for index, (reference_hz, model_hz) in enumerate(zip(references, result["frequencies_hz"])):
            if mac_matrix is None:
                writer.writerow((index + 1, index + 1, reference_hz, model_hz, (model_hz - reference_hz) / reference_hz, ""))
            else:
                for model_index, candidate_hz in enumerate(result["frequencies_hz"]):
                    relative_error = (candidate_hz - reference_hz) / reference_hz if model_index == index else ""
                    writer.writerow(
                        (index + 1, model_index + 1, reference_hz, candidate_hz, relative_error,
                         mac_matrix[index][model_index])
                    )
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError("Matplotlib is required to generate comparison figures.") from exc
    modes = [row[0] for row in comparison_rows]
    reference_values = [row[1] for row in comparison_rows]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    axes[0].fill_between(
        modes,
        [frequency * 0.92 for frequency in reference_values],
        [frequency * 1.08 for frequency in reference_values],
        color="#f4a261",
        alpha=0.16,
        label="±8% temperature envelope (task-specified)",
    )
    axes[0].fill_between(
        modes,
        [frequency * 0.96 for frequency in reference_values],
        [frequency * 1.04 for frequency in reference_values],
        color="#e76f51",
        alpha=0.20,
        label="±4% temperature envelope (task-specified)",
    )
    baseline_values = [row[2] for row in comparison_rows]
    width = 0.24 if calibrated_frequencies is not None else 0.34
    positions = list(range(len(modes)))
    axes[0].bar([position - width for position in positions], reference_values, width, label="Published")
    axes[0].bar(positions, baseline_values, width, label="Baseline FE")
    if calibrated_frequencies is not None:
        axes[0].bar([position + width for position in positions], calibrated_frequencies, width, label="Calibrated FE")
    axes[0].set(
        xlabel="Published mode index",
        ylabel="Frequency (Hz)",
        title="Published and model frequencies",
        xticks=positions,
        xticklabels=modes,
    )
    axes[0].legend(fontsize=8)
    display_mac = mac_matrix if mac_matrix is not None else fe_mac_matrix
    if display_mac is None:
        axes[1].text(0.5, 0.5, "FE MAC not supplied", ha="center", va="center")
        axes[1].set_axis_off()
    else:
        image = axes[1].imshow(display_mac, vmin=0.0, vmax=1.0, cmap="viridis", origin="lower", aspect="auto")
        axes[1].set(
            xlabel="Model mode" if mac_matrix is not None else "Calibrated FE mode",
            ylabel="Reference mode" if mac_matrix is not None else "Baseline FE mode",
            title=(
                "Measured-to-model MAC"
                if mac_matrix is not None
                else "FE baseline-to-calibrated MAC"
            ),
            xticks=range(len(references)),
            yticks=range(len(references)),
            xticklabels=range(1, len(references) + 1),
            yticklabels=range(1, len(references) + 1),
        )
        fig.colorbar(image, ax=axes[1], label="MAC")
    axes[0].grid(axis="y", alpha=0.25)
    fig.tight_layout()
    figure_path = args.output.with_name("modal_comparison.png")
    fig.savefig(figure_path, dpi=160)
    plt.close(fig)
    print(f"Wrote frequency comparison to {args.output}")
    if mac_matrix is None:
        print("No reference mode shapes were supplied; experimental MAC is unavailable.")
    else:
        print(f"Wrote full measured-to-model MAC matrix to {args.output}")
    print(f"Wrote comparison figure to {figure_path}")


if __name__ == "__main__":
    main()
