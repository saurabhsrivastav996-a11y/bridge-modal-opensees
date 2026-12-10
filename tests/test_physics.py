import unittest

from benchmark.modal import (
    bounded_golden_section,
    mean_squared_relative_error,
    modal_assurance,
    modal_assurance_matrix,
    relative_frequency_errors,
    validate_reference_modes,
)
from benchmark.model import ModelConfig, create_grillage


class ModelInvariantTests(unittest.TestCase):
    def test_grillage_has_symmetric_three_girder_topology(self):
        config = ModelConfig(span_m=48.0, width_m=4.0, bays=8)
        nodes, elements = create_grillage(config)
        self.assertEqual(len(nodes), 3 * (config.bays + 1))
        self.assertEqual(len(elements), 3 * config.bays + 2 * (config.bays + 1))
        for station in range(config.bays + 1):
            node_slice = nodes[station * 3 : station * 3 + 3]
            self.assertEqual([node[2] for node in node_slice], [0.0, 2.0, 4.0])
            self.assertEqual(node_slice[0][1], node_slice[2][1])

    def test_invalid_span_and_bay_count_are_rejected(self):
        with self.assertRaises(ValueError):
            create_grillage(ModelConfig(span_m=0.0))
        with self.assertRaises(ValueError):
            create_grillage(ModelConfig(bays=1))
        with self.assertRaises(ValueError):
            create_grillage(ModelConfig(deck_mass_kg_m=float("nan")))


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
