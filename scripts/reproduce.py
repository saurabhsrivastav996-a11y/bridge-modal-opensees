from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    commands = (
        (root / "scripts" / "run_benchmark.py",),
        (root / "scripts" / "sensitivity.py",),
        (
            root / "scripts" / "compare_modes.py",
            "--reference-frequencies",
            root / "data" / "reference_frequencies.csv",
        ),
        (
            root / "scripts" / "calibrate.py",
            "--reference",
            root / "data" / "reference_frequencies.csv",
        ),
    )
    for command in commands:
        subprocess.run(
            [sys.executable, *(str(argument) for argument in command)],
            cwd=root,
            check=True,
        )
    print("Reproduction completed. Frequency comparison is available; experimental MAC requires measured shapes.")


if __name__ == "__main__":
    main()
