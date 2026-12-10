from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmark.model import ModelConfig, solve_modal


PARAMETERS = (
    ("concrete_E_GPa", (20.0, 23.75, 27.5, 31.25, 35.0)),
    ("surface_mass_kg_m2", (0.0, 50.0, 150.0, 250.0, 350.0)),
    ("support_kz_N_m", (1.0e8, 1.0e9, 1.0e10, 1.0e11, 1.0e12)),
)


def config_for(parameter: str, value: float) -> ModelConfig:
    config = ModelConfig()
    if parameter == "concrete_E_GPa":
        return ModelConfig(deck_modulus_scale=value * 1.0e9 / config.deck_youngs_modulus_pa)
    if parameter == "surface_mass_kg_m2":
        return ModelConfig(cellular_deck_and_attachment_mass_kg_m2=value)
    if parameter == "support_kz_N_m":
        return ModelConfig(support_vertical_stiffness_n_m=value)
    raise ValueError(f"Unknown sensitivity parameter: {parameter}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sweep concrete modulus, deck surface mass, and support stiffness.")
    parser.add_argument("--output", type=Path, default=Path("results/sensitivity.csv"))
    args = parser.parse_args()

    baseline = solve_modal(ModelConfig(eigenmodes=6))
    baseline_frequencies = baseline["frequencies_hz"]
    rows = []
    for parameter, values in PARAMETERS:
        for value in values:
            result = solve_modal(config_for(parameter, value))
            for mode, frequency in enumerate(result["frequencies_hz"][:6], 1):
                relative_shift = frequency / baseline_frequencies[mode - 1] - 1.0
                rows.append((parameter, value, mode, frequency, relative_shift))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("parameter", "value", "mode", "frequency_hz", "relative_shift_from_baseline"))
        writer.writerows(rows)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError("Matplotlib is required to generate sensitivity figures.") from exc

    fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))
    for axis, (parameter, values) in zip(axes, PARAMETERS):
        for mode in range(1, 5):
            curve = [
                (value, shift * 100.0)
                for row_parameter, value, row_mode, _, shift in rows
                if row_parameter == parameter and row_mode == mode
            ]
            axis.plot([point[0] for point in curve], [point[1] for point in curve], marker="o", label=f"Mode {mode}")
        if parameter == "support_kz_N_m":
            axis.set_xscale("log")
        axis.axhline(0.0, color="#555", linewidth=0.8)
        axis.set(xlabel=parameter.replace("_", " "), ylabel="Frequency change from baseline (%)")
        axis.grid(alpha=0.25)
        axis.legend(fontsize=8)
    axes[0].set_title("Concrete shell modulus")
    axes[1].set_title("Nonstructural surface mass")
    axes[2].set_title("Vertical support stiffness")
    fig.suptitle("One-at-a-time sensitivity of the first four modes")
    fig.tight_layout()
    figure_path = args.output.with_name("sensitivity.png")
    fig.savefig(figure_path, dpi=160)
    plt.close(fig)
    print(f"Wrote three-parameter sensitivity data to {args.output} and figure to {figure_path}")


if __name__ == "__main__":
    main()
