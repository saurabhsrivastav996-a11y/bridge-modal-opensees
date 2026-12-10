from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmark.model import ModelConfig, solve_modal


LEVELS = (("coarse", 1), ("base", 2), ("refined", 4))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run gravity equilibrium and mesh-refinement checks.")
    parser.add_argument("--output", type=Path, default=Path("results"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    results = {}
    for label, refinement in LEVELS:
        results[label] = solve_modal(ModelConfig(eigenmodes=6, mesh_refinement=refinement))
        print(
            f"{label}: {refinement}x mesh, reaction error="
            f"{results[label]['equilibrium_relative_error']:.3e}"
        )

    finest = results["refined"]["frequencies_hz"]
    mesh_rows = []
    for label, refinement in LEVELS:
        for mode, frequency in enumerate(results[label]["frequencies_hz"], 1):
            fine_frequency = finest[mode - 1]
            mesh_rows.append(
                (label, refinement, mode, frequency, (frequency - fine_frequency) / fine_frequency)
            )
    with (args.output / "mesh_convergence.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("level", "refinement_factor", "mode", "frequency_hz", "relative_difference_vs_refined"))
        writer.writerows(mesh_rows)

    gravity_checks = {
        label: {
            "mesh_refinement_factor": refinement,
            "dead_load_n": results[label]["dead_load_n"],
            "vertical_support_reaction_n": results[label]["vertical_reaction_n"],
            "relative_equilibrium_error": results[label]["equilibrium_relative_error"],
            "max_vertical_deflection_m": results[label]["max_vertical_deflection_m"],
            "span_to_deflection_ratio": results[label]["span_to_deflection_ratio"],
        }
        for label, refinement in LEVELS
    }
    summary = {
        "gravity_checks": gravity_checks,
        "mesh_levels": [
            {"label": label, "longitudinal_split_factor": factor}
            for label, factor in LEVELS
        ],
        "mesh_method_limitations": (
            "Chord beam and shell element lengths are split longitudinally by factors 1, 2, and 4. "
            "The 2.44 m truss-panel layout, diagonals, verticals, and transverse framing stations are "
            "retained; this is a member/deck element discretization check, not a physical redesign. "
            "The mesh factors subdivide each existing bay in the longitudinal direction only."
        ),
        "frequencies_hz": {
            label: results[label]["frequencies_hz"] for label, _ in LEVELS
        },
        "relative_difference_vs_refined": {
            label: [
                (frequency - finest[index]) / finest[index]
                for index, frequency in enumerate(results[label]["frequencies_hz"])
            ]
            for label, _ in LEVELS
        },
    }
    with (args.output / "checks_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError("Matplotlib is required to generate the mesh-convergence figure.") from exc

    fig, axis = plt.subplots(figsize=(8, 4.5))
    for label, factor in LEVELS:
        values = [
            (mode, results[label]["frequencies_hz"][mode - 1])
            for mode in range(1, len(finest) + 1)
        ]
        axis.plot(
            [mode for mode, _ in values],
            [frequency for _, frequency in values],
            marker="o",
            label=f"{label} ({factor}×)",
        )
    axis.set(title="Frequency change under longitudinal element subdivision", xlabel="Mode", ylabel="Frequency (Hz)")
    axis.grid(axis="y", alpha=0.25)
    axis.legend()
    fig.tight_layout()
    figure_path = args.output / "mesh_convergence.png"
    fig.savefig(figure_path, dpi=160)
    plt.close(fig)
    print(f"Wrote gravity and mesh check results to {args.output}")


if __name__ == "__main__":
    main()
