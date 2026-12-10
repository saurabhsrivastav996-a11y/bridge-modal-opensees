from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmark.model import ModelConfig, solve_modal


def main() -> None:
    parser = argparse.ArgumentParser(description="Sweep the analyst-assumed elastic modulus.")
    parser.add_argument("--output", type=Path, default=Path("results/sensitivity.csv"))
    parser.add_argument("--scales", type=float, nargs="+", default=(0.8, 0.9, 1.0, 1.1, 1.2))
    args = parser.parse_args()
    rows = []
    for scale in args.scales:
        if scale <= 0:
            parser.error("All modulus scales must be positive.")
        result = solve_modal(ModelConfig(elastic_modulus_scale=scale))
        rows.extend((scale, index, frequency) for index, frequency in enumerate(result["frequencies_hz"], 1))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("elastic_modulus_scale", "mode", "frequency_hz"))
        writer.writerows(rows)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError("Matplotlib is required to generate sensitivity figures.") from exc
    fig, axis = plt.subplots(figsize=(8, 4.5))
    for mode in sorted({row[1] for row in rows}):
        values = [(row[0], row[2]) for row in rows if row[1] == mode]
        axis.plot([value[0] for value in values], [value[1] for value in values], marker="o", label=f"Mode {mode}")
    axis.set(title="Frequency sensitivity to modulus scale", xlabel="Young's modulus scale", ylabel="Frequency (Hz)")
    axis.grid(alpha=0.25)
    axis.legend()
    fig.tight_layout()
    figure_path = args.output.with_name("sensitivity.png")
    fig.savefig(figure_path, dpi=160)
    plt.close(fig)
    print(f"Wrote sensitivity data to {args.output} and figure to {figure_path}")


if __name__ == "__main__":
    main()
