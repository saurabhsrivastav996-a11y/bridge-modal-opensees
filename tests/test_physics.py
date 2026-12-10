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
from benchmark.model import HSSSection, ModelConfig, create_bridge_mesh, solve_modal, support_node_ids

try:
    importlib.import_module("openseespy.opensees")
except (ImportError, OSError, RuntimeError):
    OPENSEES_AVAILABLE = False
else:
    OPENSEES_AVAILABLE = True


class ModelInvariantTests(unittest.TestCase):
    def test_truss_shell_mesh_has_two_spans_and_nine_bays_per_span(self):
        config = ModelConfig()
        nodes, beams, shells = create_bridge_mesh(config)
        self.assertEqual(config.total_bays, 18)
        self.assertEqual(config.bay_length_m, 2.44)
        self.assertEqual((len(nodes), len(beams), len(shells)), (95, 184, 36))
        self.assertEqual(sum(kind == "diagonal" for _, _, _, kind in beams), 36)
        self.assertEqual(sum(kind == "transverse" for _, _, _, kind in beams), 38)
        self.assertEqual(support_node_ids(config), (1, 3, 28, 30, 55, 57))
        shell_node_ids = {node_id for _, *element_nodes in shells for node_id in element_nodes}
        self.assertEqual(len(shell_node_ids), 57)
        for station in range(config.total_bays + 1):
            deck_row = nodes[station * 3 : station * 3 + 3]
            self.assertEqual([node[2] for node in deck_row], [0.0, 1.85, 3.7])
        self.assertEqual(nodes[57][3], config.truss_height_m)

    def test_hss_properties_use_effective_wall_assumption(self):
        section = HSSSection(0.2, 0.3, 0.01)
        section.validate()
        self.assertAlmostEqual(section.effective_wall_m, 0.0093)
        self.assertAlmostEqual(section.area_m2, 0.2 * 0.3 - (0.2 - 0.0186) * (0.3 - 0.0186))
        self.assertGreater(section.iy_m4, 0)
        self.assertGreater(section.iz_m4, 0)
        self.assertGreater(section.j_m4, 0)
        with self.assertRaises(ValueError):
            HSSSection(0.01, 0.01, 0.01).validate()

    def test_invalid_span_and_bay_count_are_rejected(self):
        with self.assertRaises(ValueError):
            create_bridge_mesh(ModelConfig(span_length_m=0.0))
        with self.assertRaises(ValueError):
            create_bridge_mesh(ModelConfig(bays_per_span=0))
        with self.assertRaises(ValueError):
            create_bridge_mesh(ModelConfig(deck_thickness_m=float("nan")))
        with self.assertRaises(ValueError):
            create_bridge_mesh(ModelConfig(spans=1))

    @unittest.skipUnless(OPENSEES_AVAILABLE and sys.version_info[:2] == (3, 12), "validated Windows OpenSeesPy runtime unavailable")
    def test_solver_returns_positive_sorted_modes_and_conserved_lumped_mass(self):
        config = ModelConfig(eigenmodes=4)
        result = solve_modal(config)
        frequencies = result["frequencies_hz"]
        self.assertEqual(len(frequencies), 4)
        self.assertTrue(all(math.isfinite(value) and value > 0 for value in frequencies))
        self.assertEqual(frequencies, sorted(frequencies))
        self.assertEqual(len(result["shell_elements"]), 36)
        self.assertAlmostEqual(
            result["total_mass_kg"],
            result["steel_mass_kg"] + result["deck_mass_kg"],
        )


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
