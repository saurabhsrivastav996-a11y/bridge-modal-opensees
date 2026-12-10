"""A compact 3D grillage model for the Dowling Hall footbridge."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, sqrt
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class ModelConfig:
    """Analyst-selected geometry and section properties; see README assumptions."""

    span_m: float = 55.0
    width_m: float = 3.6
    bays: int = 20
    youngs_modulus_pa: float = 200.0e9
    steel_density_kg_m3: float = 7850.0
    girder_area_m2: float = 0.12
    girder_iy_m4: float = 0.012
    girder_iz_m4: float = 0.004
    girder_j_m4: float = 0.001
    crossbeam_area_m2: float = 0.06
    crossbeam_iy_m4: float = 0.0018
    crossbeam_iz_m4: float = 0.0007
    crossbeam_j_m4: float = 0.0003
    deck_mass_kg_m: float = 1250.0
    eigenmodes: int = 8
    elastic_modulus_scale: float = 1.0

    def validate(self) -> None:
        positive = (
            self.span_m,
            self.width_m,
            self.youngs_modulus_pa,
            self.steel_density_kg_m3,
            self.girder_area_m2,
            self.girder_iy_m4,
            self.girder_iz_m4,
            self.girder_j_m4,
            self.crossbeam_area_m2,
            self.crossbeam_iy_m4,
            self.crossbeam_iz_m4,
            self.crossbeam_j_m4,
            self.elastic_modulus_scale,
        )
        if not all(isfinite(value) for value in positive):
            raise ValueError("Geometry, material, and section values must be finite.")
        if self.span_m <= 0 or self.width_m <= 0:
            raise ValueError("Span and width must be positive.")
        if not isinstance(self.bays, int) or self.bays < 2:
            raise ValueError("At least two longitudinal bays are required.")
        if any(value <= 0 for value in positive[2:]):
            raise ValueError("Material properties, section properties, and modulus scale must be positive.")
        if not isfinite(self.deck_mass_kg_m) or self.deck_mass_kg_m < 0:
            raise ValueError("Deck mass per length must be finite and non-negative.")
        if not isinstance(self.eigenmodes, int) or self.eigenmodes < 1 or self.elastic_modulus_scale <= 0:
            raise ValueError("Mode count and modulus scale must be positive.")


def create_grillage(config: ModelConfig) -> Tuple[List[Tuple[int, float, float, float]], List[Tuple[int, int, int, str]]]:
    """Return (node_id, x, y, z) nodes and typed elastic beam connectivity."""
    config.validate()
    nodes: List[Tuple[int, float, float, float]] = []
    elements: List[Tuple[int, int, int, str]] = []
    stations = config.bays + 1
    y_coords = (0.0, config.width_m / 2.0, config.width_m)

    for station in range(stations):
        x = config.span_m * station / config.bays
        for girder, y in enumerate(y_coords):
            node_id = 1 + station * 3 + girder
            nodes.append((node_id, x, y, 0.0))

    element_id = 1
    for station in range(stations - 1):
        for girder in range(3):
            left = 1 + station * 3 + girder
            right = left + 3
            elements.append((element_id, left, right, "girder"))
            element_id += 1
    for station in range(stations):
        for girder in range(2):
            left = 1 + station * 3 + girder
            elements.append((element_id, left, left + 1, "crossbeam"))
            element_id += 1

    return nodes, elements


def solve_modal(config: ModelConfig) -> Dict[str, object]:
    """Build and solve the OpenSeesPy eigenproblem, returning frequencies and shapes."""
    config.validate()
    try:
        import openseespy.opensees as ops
    except (ImportError, OSError, RuntimeError) as exc:
        raise RuntimeError(
            "OpenSeesPy is required, but its solver module could not be loaded. Install "
            "`python -m pip install -r requirements.txt` in a supported Python/platform "
            "environment and check that its native runtime dependencies are available."
        ) from exc

    nodes, elements = create_grillage(config)
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for node_id, x, y, z in nodes:
        ops.node(node_id, x, y, z)

    modulus = config.youngs_modulus_pa * config.elastic_modulus_scale
    shear_modulus = modulus / (2.0 * (1.0 + 0.3))
    ops.geomTransf("Linear", 1, 0.0, 0.0, 1.0)
    ops.geomTransf("Linear", 2, 0.0, 0.0, 1.0)
    girder = (
        config.girder_area_m2,
        modulus,
        shear_modulus,
        config.girder_j_m4,
        config.girder_iy_m4,
        config.girder_iz_m4,
    )
    crossbeam = (
        config.crossbeam_area_m2,
        modulus,
        shear_modulus,
        config.crossbeam_j_m4,
        config.crossbeam_iy_m4,
        config.crossbeam_iz_m4,
    )
    for element_id, i_node, j_node, kind in elements:
        section = girder if kind == "girder" else crossbeam
        ops.element("elasticBeamColumn", element_id, i_node, j_node, *section, 1 if kind == "girder" else 2)

    last_station = config.bays
    for girder_index in range(3):
        left_support = 1 + girder_index
        right_support = 1 + last_station * 3 + girder_index
        ops.fix(left_support, 1, 1, 1, 0, 0, 0)
        ops.fix(right_support, 0, 1, 1, 0, 0, 0)

    bay_length = config.span_m / config.bays
    girder_line_mass = config.steel_density_kg_m3 * config.girder_area_m2
    crossbeam_line_mass = config.steel_density_kg_m3 * config.crossbeam_area_m2
    mass_by_node: Dict[int, float] = {}
    for station in range(config.bays + 1):
        tributary = bay_length * (0.5 if station in (0, config.bays) else 1.0)
        for girder_index in range(3):
            node_id = 1 + station * 3 + girder_index
            deck_share = config.deck_mass_kg_m / 3.0
            girder_share = girder_line_mass * tributary
            crossbeam_share = crossbeam_line_mass * config.width_m * (0.25 if girder_index in (0, 2) else 0.5)
            mass_by_node[node_id] = (
                girder_share + deck_share * tributary + crossbeam_share
            )
            nodal_mass = mass_by_node[node_id]
            ops.mass(node_id, nodal_mass, nodal_mass, nodal_mass, 0.0, 0.0, 0.0)

    eigenvalues = ops.eigen("-fullGenLapack", config.eigenmodes)
    if not eigenvalues or any(value <= 0 for value in eigenvalues):
        raise RuntimeError(f"OpenSees returned non-positive eigenvalues: {eigenvalues}")
    frequencies = [sqrt(value) / (2.0 * 3.141592653589793) for value in eigenvalues]
    mode_shapes = []
    for mode_number in range(1, len(frequencies) + 1):
        mode_shapes.append(
            {
                node_id: tuple(ops.nodeEigenvector(node_id, mode_number, dof) for dof in range(1, 7))
                for node_id, _, _, _ in nodes
            }
        )
    return {
        "config": config,
        "nodes": nodes,
        "elements": elements,
        "frequencies_hz": frequencies,
        "mode_shapes": mode_shapes,
        "mass_by_node_kg": mass_by_node,
    }
