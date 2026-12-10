import importlib
import math
import sys
import unittest

from benchmark.modal import (
    bounded_golden_section,
    mean_squared_relative_error,
    modal_assurance,
    modal_assurance_matrix,
    relative_frequency_errors,
    validate_reference_modes,
)
from benchmark.model import ModelConfig, create_grillage, solve_modal, support_node_ids

try:
    importlib.import_module("openseespy.opensees")
except (ImportError, OSError, RuntimeError):
    OPENSEES_AVAILABLE = False
else:
    OPENSEES_AVAILABLE = True


class ModelInvariantTests(unittest.TestCase):
    def test_grillage_has_symmetric_three_girder_topology(self):
        config = ModelConfig(length_m=48.0, width_m=4.0, bays=8)
        nodes, elements = create_grillage(config)
        self.assertEqual(len(nodes), 3 * (config.bays + 1))
        self.assertEqual(len(elements), 3 * config.bays + 2 * (config.bays + 1))
        for station in range(config.bays + 1):
            node_slice = nodes[station * 3 : station * 3 + 3]
            self.assertEqual([node[2] for node in node_slice], [0.0, 2.0, 4.0])
            self.assertEqual(node_slice[0][1], node_slice[2][1])
        self.assertEqual(support_node_ids(config), (1, 2, 3, 13, 14, 15, 25, 26, 27))

    def test_invalid_span_and_bay_count_are_rejected(self):
        with self.assertRaises(ValueError):
            create_grillage(ModelConfig(length_m=0.0))
        with self.assertRaises(ValueError):
            create_grillage(ModelConfig(bays=1))
        with self.assertRaises(ValueError):
            create_grillage(ModelConfig(deck_mass_kg_m=float("nan")))
        with self.assertRaises(ValueError):
            create_grillage(ModelConfig(bays=3))

    @unittest.skipUnless(OPENSEES_AVAILABLE and sys.version_info[:2] == (3, 12), "validated Windows OpenSeesPy runtime unavailable")
    def test_solver_returns_positive_sorted_modes_and_conserved_lumped_mass(self):
        config = ModelConfig(length_m=44.0, width_m=3.7, bays=4, eigenmodes=4)
        result = solve_modal(config)
        frequencies = result["frequencies_hz"]
        self.assertEqual(len(frequencies), 4)
        self.assertTrue(all(math.isfinite(value) and value > 0 for value in frequencies))
        self.assertEqual(frequencies, sorted(frequencies))
        expected_mass = (
            3 * config.steel_density_kg_m3 * config.girder_area_m2 * config.length_m
            + config.deck_mass_kg_m * config.length_m
            + (config.bays + 1)
            * config.steel_density_kg_m3
            * config.crossbeam_area_m2
            * config.width_m
        )
        self.assertAlmostEqual(sum(result["mass_by_node_kg"].values()), expected_mass)


class ModalMetricTests(unittest.TestCase):
    def test_mac_is_scale_invariant_and_bounds_orthogonal_modes(self):
        self.assertAlmostEqual(modal_assurance((1.0, 2.0), (3.0, 6.0)), 1.0)
        self.assertAlmostEqual(modal_assurance((1.0, 0.0), (0.0, 1.0)), 0.0)
        self.assertEqual(
            modal_assurance_matrix(((1.0, 0.0), (0.0, 1.0)), ((1.0, 0.0), (0.0, 1.0))),
            ((1.0, 0.0), (0.0, 1.0)),
        )

    def test_frequency_metrics_validate_input(self):
        self.assertAlmostEqual(relative_frequency_errors((2.0,), (2.2,))[0], 0.1)
        self.assertAlmostEqual(mean_squared_relative_error((2.0, 4.0), (2.2, 3.6)), 0.01)
        with self.assertRaises(ValueError):
            relative_frequency_errors((0.0,), (1.0,))
        with self.assertRaises(ValueError):
            modal_assurance((0.0,), (1.0,))

    def test_reference_modes_must_be_contiguous_and_positive(self):
        self.assertEqual(validate_reference_modes(((2, 4.0), (1, 2.0))), (2.0, 4.0))
        with self.assertRaises(ValueError):
            validate_reference_modes(((2, 4.0),))

    def test_bounded_calibration_minimizes_inside_bounds(self):
        optimum, loss = bounded_golden_section(lambda value: (value - 1.25) ** 2, 0.5, 2.0)
        self.assertTrue(0.5 <= optimum <= 2.0)
        self.assertAlmostEqual(optimum, 1.25, delta=1.0e-3)
        self.assertLess(loss, 1.0e-6)
        with self.assertRaises(ValueError):
            bounded_golden_section(lambda value: value, 2.0, 1.0)


if __name__ == "__main__":
    unittest.main()
