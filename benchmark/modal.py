"""Modal comparison and bounded one-parameter calibration helpers."""

from __future__ import annotations

from math import isfinite
from typing import Iterable, Sequence, Tuple


def modal_assurance(reference: Sequence[float], candidate: Sequence[float]) -> float:
    """Compute real-valued MAC for equally sized, non-zero mode vectors."""
    if len(reference) != len(candidate) or not reference:
        raise ValueError("Mode vectors must have equal, non-zero length.")
    if not all(isfinite(value) for value in (*reference, *candidate)):
        raise ValueError("Mode vectors must contain finite values.")
    numerator = sum(left * right for left, right in zip(reference, candidate)) ** 2
    reference_norm = sum(value * value for value in reference)
    candidate_norm = sum(value * value for value in candidate)
    if reference_norm == 0.0 or candidate_norm == 0.0:
        raise ValueError("MAC is undefined for a zero vector.")
    return numerator / (reference_norm * candidate_norm)


def modal_assurance_matrix(
    reference_modes: Sequence[Sequence[float]],
    candidate_modes: Sequence[Sequence[float]],
) -> Tuple[Tuple[float, ...], ...]:
    """Return MAC for every reference/candidate mode pair."""
    if not reference_modes or not candidate_modes:
        raise ValueError("Both mode-shape collections must be non-empty.")
    return tuple(
        tuple(modal_assurance(reference, candidate) for candidate in candidate_modes)
        for reference in reference_modes
    )


def classify_modes(mode_shapes, virtual_node_ids) -> Tuple[dict, ...]:
    """Classify FE modes from deck-side vertical motion and global lateral energy."""
    if not virtual_node_ids or len(virtual_node_ids) % 2:
        raise ValueError("Virtual sample nodes must contain left/right pairs.")
    classifications = []
    for mode_number, shape in enumerate(mode_shapes, 1):
        left = [shape[node_id][2] for node_id in virtual_node_ids[::2]]
        right = [shape[node_id][2] for node_id in virtual_node_ids[1::2]]
        in_phase = sum((a + b) ** 2 for a, b in zip(left, right))
        out_of_phase = sum((a - b) ** 2 for a, b in zip(left, right))
        vertical_energy = in_phase + out_of_phase
        lateral_energy = sum(shape[node_id][1] ** 2 for node_id in virtual_node_ids)
        total_energy = vertical_energy + lateral_energy
        if total_energy == 0:
            raise ValueError(f"Mode {mode_number} has no sampled translational motion.")
        if lateral_energy > vertical_energy:
            label = "lateral"
        elif out_of_phase > in_phase:
            label = "torsional"
        else:
            label = "vertical bending"
        classifications.append(
            {
                "mode": mode_number,
                "classification": label,
                "vertical_in_phase_energy_fraction": in_phase / total_energy,
                "vertical_out_of_phase_energy_fraction": out_of_phase / total_energy,
                "lateral_energy_fraction": lateral_energy / total_energy,
            }
        )
    return tuple(classifications)


def relative_frequency_errors(reference_hz: Sequence[float], candidate_hz: Sequence[float]) -> Tuple[float, ...]:
    if not reference_hz or len(reference_hz) != len(candidate_hz):
        raise ValueError("Reference and candidate frequencies must have equal non-zero length.")
    if any(value <= 0 or not isfinite(value) for value in (*reference_hz, *candidate_hz)):
        raise ValueError("Frequencies must be finite and positive.")
    return tuple((candidate - reference) / reference for reference, candidate in zip(reference_hz, candidate_hz))


def bounded_golden_section(
    objective,
    lower: float,
    upper: float,
    *,
    tolerance: float = 1.0e-4,
    max_iterations: int = 100,
) -> Tuple[float, float]:
    """Minimize a scalar objective on a closed interval with bounded iterations."""
    if not (isfinite(lower) and isfinite(upper) and lower < upper):
        raise ValueError("Calibration bounds must be finite and ordered.")
    if tolerance <= 0 or max_iterations < 1:
        raise ValueError("Tolerance and iteration count must be positive.")

    def evaluate(value: float) -> float:
        result = objective(value)
        if not isfinite(result):
            raise ValueError("Calibration objective must return a finite value.")
        return result

    ratio = (5.0**0.5 - 1.0) / 2.0
    left, right = lower, upper
    x1, x2 = right - ratio * (right - left), left + ratio * (right - left)
    f1, f2 = evaluate(x1), evaluate(x2)
    for _ in range(max_iterations):
        if right - left <= tolerance:
            break
        if f1 <= f2:
            right, x2, f2 = x2, x1, f1
            x1 = right - ratio * (right - left)
            f1 = evaluate(x1)
        else:
            left, x1, f1 = x1, x2, f2
            x2 = left + ratio * (right - left)
            f2 = evaluate(x2)
    best = (left + right) / 2.0
    return best, evaluate(best)


def mean_squared_relative_error(reference_hz: Sequence[float], candidate_hz: Sequence[float]) -> float:
    errors = relative_frequency_errors(reference_hz, candidate_hz)
    return sum(error * error for error in errors) / len(errors)


def validate_reference_modes(rows: Iterable[Tuple[int, float]]) -> Tuple[float, ...]:
    """Validate (mode number, frequency Hz) pairs and return ascending frequencies."""
    ordered = sorted(rows)
    if not ordered or [mode for mode, _ in ordered] != list(range(1, len(ordered) + 1)):
        raise ValueError("Reference modes must be a non-empty, contiguous sequence starting at 1.")
    frequencies = tuple(frequency for _, frequency in ordered)
    if any(not isfinite(value) or value <= 0 for value in frequencies):
        raise ValueError("Reference frequencies must be finite and positive.")
    return frequencies
