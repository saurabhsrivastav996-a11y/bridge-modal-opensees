from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmark.model import ModelConfig, solve_modal


def write_artifacts(result: dict, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    with (output / "modal_results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("mode", "frequency_hz"))
        writer.writerows((index, frequency) for index, frequency in enumerate(result["frequencies_hz"], 1))

    with (output / "mode_shapes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("mode", "node_id", "x_m", "y_m", "ux", "uy", "uz", "rx", "ry", "rz"))
        coordinates = {node_id: (x, y) for node_id, x, y, _ in result["nodes"]}
        for mode_number, shape in enumerate(result["mode_shapes"], 1):
            for node_id, components in shape.items():
                x, y = coordinates[node_id]
                writer.writerow((mode_number, node_id, x, y, *components))

    with (output / "model_summary.json").open("w", encoding="utf-8") as handle:
        config = result["config"]
        json.dump(
            {
                "model": "3D two-span elastic grillage; equivalent sections and supports are assumptions",
                "geometry_source": "Moser & Moaveni (2011), pp. 4-5: 44 m overall length, 3.7 m width, two-span continuous steel frame",
                "modal_reference_source": "Moser & Moaveni (2011), Table 1, p. 12",
                "configuration": config.__dict__,
                "node_count": len(result["nodes"]),
                "element_count": len(result["elements"]),
                "total_lumped_mass_kg": sum(result["mass_by_node_kg"].values()),
                "frequencies_hz": result["frequencies_hz"],
                "reference_frequency_comparison_included": False,
            },
            handle,
            indent=2,
        )

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError("Matplotlib is required to generate figures; install requirements.txt.") from exc
    frequencies = result["frequencies_hz"]
    fig, axis = plt.subplots(figsize=(8, 4.5))
    axis.bar(range(1, len(frequencies) + 1), frequencies, color="#286090")
    axis.set(title="Dowling Hall benchmark: model eigenfrequencies", xlabel="Mode", ylabel="Frequency (Hz)")
    axis.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(output / "model_eigenfrequencies.png", dpi=160)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(9, 3.5))
    xs = [node[1] for node in result["nodes"] if node[2] == config.width_m / 2.0]
    middle_nodes = [node[0] for node in result["nodes"] if node[2] == config.width_m / 2.0]
    for mode_number, shape in enumerate(result["mode_shapes"][:3], 1):
        values = [shape[node_id][2] for node_id in middle_nodes]
        peak = max((abs(value) for value in values), default=1.0) or 1.0
        axis.plot(xs, [value / peak for value in values], marker=".", label=f"Mode {mode_number}")
    axis.axhline(0.0, color="black", linewidth=0.6)
    axis.set(title="Normalized vertical mode shapes (center girder)", xlabel="Longitudinal coordinate (m)", ylabel="Normalized vertical displacement")
    axis.legend()
    axis.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(output / "first_mode_shapes.png", dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the assumption-explicit 3D bridge modal benchmark.")
    parser.add_argument("--output", type=Path, default=Path("results"))
    parser.add_argument("--modes", type=int, default=8)
    parser.add_argument("--length-m", type=float, default=44.0)
    parser.add_argument("--width-m", type=float, default=3.7)
    args = parser.parse_args()
    config = ModelConfig(length_m=args.length_m, width_m=args.width_m, eigenmodes=args.modes)
    result = solve_modal(config)
    write_artifacts(result, args.output)
    print(f"Wrote {len(result['frequencies_hz'])} model modes and figures to {args.output}")
    print(
        "Model frequencies are uncalibrated. Published reference frequencies are in "
        "data/reference_frequencies.csv; run scripts/compare_modes.py for comparison."
    )


if __name__ == "__main__":
    main()
