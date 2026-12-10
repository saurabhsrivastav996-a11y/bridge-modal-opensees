import importlib
import math
import sys
import unittest

from benchmark.modal import (
    bounded_golden_section,
    classify_modes,
    mean_squared_relative_error,
    modal_assurance,
    modal_assurance_matrix,
    relative_frequency_errors,
    validate_reference_modes,
)
from benchmark.model import (
    HSSSection,
    INCH_TO_M,
    ModelConfig,
    create_bridge_mesh,
    solve_modal,
    support_node_ids,
    virtual_sensor_node_ids,
)

try:
    importlib.import_module("openseespy.opensees")
except (ImportError, OSError, RuntimeError):
    OPENSEES_AVAILABLE = False
else:
    OPENSEES_AVAILABLE = True


class ModelInvariantTests(unittest.TestCase):
    def test_truss_shell_mesh_has_two_spans_and_nine_bays_per_span(self):
        config = ModelConfig()
        nodes, beams, shells, rigid_links = create_bridge_mesh(config)
        self.assertEqual(config.total_bays, 18)
        self.assertEqual(config.bay_length_m, 2.44)
        self.assertEqual((len(nodes), len(beams), len(shells), len(rigid_links)), (190, 184, 72, 57))
        self.assertEqual(sum(kind == "diagonal" for _, _, _, kind in beams), 36)
        self.assertEqual(sum(kind == "transverse_hss" for _, _, _, kind in beams), 34)
        self.assertEqual(sum(kind == "transverse_w10x60" for _, _, _, kind in beams), 4)
        self.assertEqual(sum(kind == "support_vertical" for _, _, _, kind in beams), 6)
        self.assertEqual(support_node_ids(config), (1, 3, 28, 30, 55, 57))
        shell_node_ids = {node_id for _, *element_nodes in shells for node_id in element_nodes}
        self.assertEqual(len(shell_node_ids), 95)
        virtual_ids = virtual_sensor_node_ids(config)
        self.assertEqual(len(virtual_ids), 38)
        coordinates = {node_id: (x, y, z) for node_id, x, y, z in nodes}
        self.assertEqual(
            {round(coordinates[node_id][1], 8) for node_id in virtual_ids},
            {0.1, 3.8},
        )
        for station in range(config.total_bays + 1):
            frame_row = nodes[station * 3 : station * 3 + 3]
            self.assertAlmostEqual(frame_row[0][2], 0.1)
            self.assertAlmostEqual(frame_row[1][2], 1.95)
            self.assertAlmostEqual(frame_row[2][2], 3.8)
        self.assertEqual(nodes[57][3], 1.63)
        self.assertAlmostEqual(nodes[95][3], 0.07)
        self.assertEqual((config.truss_center_spacing_m, config.deck_overall_width_m), (3.7, 3.9))

    def test_hss_properties_use_effective_wall_assumption(self):
        section = HSSSection(0.2, 0.3, 0.01)
        section.validate()
        self.assertAlmostEqual(section.effective_wall_m, 0.0093)
        self.assertAlmostEqual(section.area_m2, 0.2 * 0.3 - (0.2 - 0.0186) * (0.3 - 0.0186))
        wall = section.effective_wall_m
        expected_j = 2 * wall * (0.2 - wall) ** 2 * (0.3 - wall) ** 2 / (0.2 + 0.3 - 2 * wall)
        self.assertAlmostEqual(section.j_m4, expected_j)
        self.assertGreater(section.iy_m4, 0)
        self.assertGreater(section.iz_m4, 0)
        self.assertGreater(section.j_m4, 0)
        with self.assertRaises(ValueError):
            HSSSection(0.01, 0.01, 0.01).validate()

    def test_config_uses_task_specified_sections_and_separate_deck_mass(self):
        config = ModelConfig()
        self.assertAlmostEqual(config.top_chord_hss.nominal_wall_m, 3 / 8 * INCH_TO_M)
        self.assertAlmostEqual(config.bottom_chord_hss.nominal_wall_m, 5 / 16 * INCH_TO_M)
        self.assertAlmostEqual(config.web_hss.width_m, 8 * INCH_TO_M)
        self.assertAlmostEqual(config.web_hss.height_m, 6 * INCH_TO_M)
        self.assertAlmostEqual(config.support_vertical_hss.nominal_wall_m, 1 / 2 * INCH_TO_M)
        self.assertAlmostEqual(config.transverse_hss.width_m, 4 * INCH_TO_M)
        self.assertAlmostEqual(config.transverse_hss.height_m, 10 * INCH_TO_M)
        self.assertAlmostEqual(config.deck_thickness_m, 0.064)
        self.assertAlmostEqual(config.cellular_deck_depth_m, 0.038)
        self.assertGreater(config.cellular_deck_and_attachment_mass_kg_m2, 0)
        self.assertAlmostEqual(config.w10x60.area_m2, 17.6 * INCH_TO_M**2)
        self.assertAlmostEqual(config.w10x60.iy_m4, 341 * INCH_TO_M**4)
        self.assertAlmostEqual(config.w10x60.iz_m4, 116 * INCH_TO_M**4)

    def test_invalid_span_and_bay_count_are_rejected(self):
        with self.assertRaises(ValueError):
            create_bridge_mesh(ModelConfig(span_length_m=0.0))
        with self.assertRaises(ValueError):
            create_bridge_mesh(ModelConfig(bays_per_span=0))
        with self.assertRaises(ValueError):
            create_bridge_mesh(ModelConfig(deck_thickness_m=float("nan")))
        with self.assertRaises(ValueError):
            create_bridge_mesh(ModelConfig(spans=1))
        with self.assertRaises(ValueError):
            create_bridge_mesh(ModelConfig(deck_overall_width_m=3.7))

    @unittest.skipUnless(OPENSEES_AVAILABLE and sys.version_info[:2] == (3, 12), "validated Windows OpenSeesPy runtime unavailable")
    def test_solver_returns_positive_sorted_modes_and_conserved_lumped_mass(self):
        config = ModelConfig(eigenmodes=4)
        result = solve_modal(config)
        frequencies = result["frequencies_hz"]
        self.assertEqual(len(frequencies), 4)
        self.assertTrue(all(math.isfinite(value) and value > 0 for value in frequencies))
        self.assertEqual(frequencies, sorted(frequencies))
        self.assertEqual(len(result["shell_elements"]), 72)
        expected_concrete_mass = (
            config.total_length_m
            * config.deck_overall_width_m
            * config.deck_thickness_m
            * config.deck_density_kg_m3
        )
        expected_superimposed_mass = (
            config.total_length_m
            * config.deck_overall_width_m
            * config.cellular_deck_and_attachment_mass_kg_m2
        )
        self.assertAlmostEqual(result["concrete_deck_mass_kg"], expected_concrete_mass)
        self.assertAlmostEqual(
            result["cellular_deck_and_attachment_mass_kg"],
            expected_superimposed_mass,
        )
        self.assertAlmostEqual(
            result["total_mass_kg"],
            result["steel_mass_kg"]
            + result["concrete_deck_mass_kg"]
            + result["cellular_deck_and_attachment_mass_kg"],
        )
        self.assertLess(result["equilibrium_relative_error"], 1.0e-4)
        self.assertAlmostEqual(result["vertical_reaction_n"], result["dead_load_n"], delta=0.1)
        self.assertGreater(result["span_to_deflection_ratio"], 400)
        self.assertEqual(result["support_spring_count"], 6)

    @unittest.skipUnless(OPENSEES_AVAILABLE and sys.version_info[:2] == (3, 12), "validated Windows OpenSeesPy runtime unavailable")
    def test_longitudinal_mesh_refinement_converges_first_six_modes(self):
        base = solve_modal(ModelConfig(eigenmodes=6, mesh_refinement=2))
        refined = solve_modal(ModelConfig(eigenmodes=6, mesh_refinement=4))
        self.assertEqual(len(base["virtual_sensor_node_ids"]), 38)
        self.assertEqual(len(refined["virtual_sensor_node_ids"]), 38)
        self.assertEqual(
            sum(kind == "diagonal" for _, _, _, kind in base["beam_elements"]),
            sum(kind == "diagonal" for _, _, _, kind in refined["beam_elements"]),
        )
        for base_frequency, refined_frequency in zip(base["frequencies_hz"], refined["frequencies_hz"]):
            self.assertLess(abs(base_frequency - refined_frequency) / refined_frequency, 0.01)

    @unittest.skipUnless(OPENSEES_AVAILABLE and sys.version_info[:2] == (3, 12), "validated Windows OpenSeesPy runtime unavailable")
    def test_concrete_stiffness_mass_and_support_sensitivity_directions(self):
        low_concrete = solve_modal(ModelConfig(eigenmodes=1, deck_modulus_scale=20.0 / 27.5))
        high_concrete = solve_modal(ModelConfig(eigenmodes=1, deck_modulus_scale=35.0 / 27.5))
        low_support = solve_modal(ModelConfig(eigenmodes=1, support_vertical_stiffness_n_m=1.0e8))
        high_support = solve_modal(ModelConfig(eigenmodes=1, support_vertical_stiffness_n_m=1.0e12))
        high_mass = solve_modal(ModelConfig(eigenmodes=1, cellular_deck_and_attachment_mass_kg_m2=350.0))
        baseline = solve_modal(ModelConfig(eigenmodes=1))
        self.assertGreater(high_concrete["frequencies_hz"][0], low_concrete["frequencies_hz"][0])
        self.assertGreater(high_support["frequencies_hz"][0], low_support["frequencies_hz"][0])
        self.assertLess(high_mass["frequencies_hz"][0], baseline["frequencies_hz"][0])


class ModalMetricTests(unittest.TestCase):
    def test_mac_is_scale_invariant_and_bounds_orthogonal_modes(self):
        self.assertAlmostEqual(modal_assurance((1.0, 2.0), (3.0, 6.0)), 1.0)
        self.assertAlmostEqual(modal_assurance((1.0, 0.0), (0.0, 1.0)), 0.0)
        self.assertEqual(
            modal_assurance_matrix(((1.0, 0.0), (0.0, 1.0)), ((1.0, 0.0), (0.0, 1.0))),
            ((1.0, 0.0), (0.0, 1.0)),
        )

    def test_mode_classifier_uses_side_to_side_and_lateral_motion(self):
        shapes = (
            {1: (0, 0, 1, 0, 0, 0), 2: (0, 0, 1, 0, 0, 0)},
            {1: (0, 0, 1, 0, 0, 0), 2: (0, 0, -1, 0, 0, 0)},
            {1: (0, 1, 0, 0, 0, 0), 2: (0, 1, 0, 0, 0, 0)},
        )
        labels = classify_modes(shapes, (1, 2))
        self.assertEqual(
            tuple(item["classification"] for item in labels),
            ("vertical bending", "torsional", "lateral"),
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
