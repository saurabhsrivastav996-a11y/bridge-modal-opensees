"""Two-span side-truss and shell-deck model for the Dowling Hall benchmark."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, sqrt
import sys
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class HSSSection:
    """Rectangular HSS properties with nominal wall reduced by 0.93."""

    width_m: float
    height_m: float
    nominal_wall_m: float

    @property
    def effective_wall_m(self) -> float:
        return 0.93 * self.nominal_wall_m

    @property
    def area_m2(self) -> float:
        wall = self.effective_wall_m
        return self.width_m * self.height_m - (self.width_m - 2 * wall) * (self.height_m - 2 * wall)

    @property
    def iy_m4(self) -> float:
        wall = self.effective_wall_m
        inner_width = self.width_m - 2 * wall
        inner_height = self.height_m - 2 * wall
        return (self.width_m * self.height_m**3 - inner_width * inner_height**3) / 12

    @property
    def iz_m4(self) -> float:
        wall = self.effective_wall_m
        inner_width = self.width_m - 2 * wall
        inner_height = self.height_m - 2 * wall
        return (self.height_m * self.width_m**3 - inner_height * inner_width**3) / 12

    @property
    def j_m4(self) -> float:
        wall = self.effective_wall_m
        median_width = self.width_m - wall
        median_height = self.height_m - wall
        median_area = median_width * median_height
        median_perimeter = 2 * (median_width + median_height)
        return 4 * median_area**2 / (median_perimeter / wall)

    def validate(self) -> None:
        values = (self.width_m, self.height_m, self.nominal_wall_m)
        if not all(isfinite(value) and value > 0 for value in values):
            raise ValueError("HSS dimensions and nominal wall thickness must be finite and positive.")
        if 2 * self.effective_wall_m >= min(self.width_m, self.height_m):
            raise ValueError("HSS wall thickness leaves no hollow interior.")

    def properties(self) -> Dict[str, float]:
        return {
            "width_m": self.width_m,
            "height_m": self.height_m,
            "nominal_wall_m": self.nominal_wall_m,
            "effective_wall_m": self.effective_wall_m,
            "area_m2": self.area_m2,
            "iy_m4": self.iy_m4,
            "iz_m4": self.iz_m4,
            "j_m4_thin_wall_approximation": self.j_m4,
        }


@dataclass(frozen=True)
class ModelConfig:
    """Published bridge envelope and explicit assumed member/deck properties."""

    span_length_m: float = 21.96
    spans: int = 2
    bays_per_span: int = 9
    width_m: float = 3.7
    truss_height_m: float = 1.6
    steel_youngs_modulus_pa: float = 200.0e9
    steel_poisson_ratio: float = 0.3
    steel_density_kg_m3: float = 7850.0
    deck_youngs_modulus_pa: float = 30.0e9
    deck_poisson_ratio: float = 0.2
    deck_density_kg_m3: float = 2400.0
    deck_thickness_m: float = 0.15
    chord_hss: HSSSection = HSSSection(0.1524, 0.254, 0.009525)
    web_hss: HSSSection = HSSSection(0.1016, 0.1016, 0.00635)
    transverse_hss: HSSSection = HSSSection(0.2032, 0.1016, 0.00635)
    eigenmodes: int = 8
    elastic_modulus_scale: float = 1.0

    @property
    def total_length_m(self) -> float:
        return self.span_length_m * self.spans

    @property
    def total_bays(self) -> int:
        return self.bays_per_span * self.spans

    @property
    def bay_length_m(self) -> float:
        return self.span_length_m / self.bays_per_span

    def validate(self) -> None:
        positive = (
            self.span_length_m,
            self.width_m,
            self.truss_height_m,
            self.steel_youngs_modulus_pa,
            self.steel_density_kg_m3,
            self.deck_youngs_modulus_pa,
            self.deck_density_kg_m3,
            self.deck_thickness_m,
            self.elastic_modulus_scale,
        )
        if not all(isfinite(value) and value > 0 for value in positive):
            raise ValueError("Geometry, material, and scale values must be finite and positive.")
        if self.spans != 2 or not isinstance(self.bays_per_span, int) or self.bays_per_span < 1:
            raise ValueError("The benchmark requires two spans and at least one bay per span.")
        if not 0 < self.steel_poisson_ratio < 0.5 or not 0 < self.deck_poisson_ratio < 0.5:
            raise ValueError("Poisson ratios must be between zero and 0.5.")
        if not isinstance(self.eigenmodes, int) or self.eigenmodes < 1:
            raise ValueError("Mode count must be a positive integer.")
        self.chord_hss.validate()
        self.web_hss.validate()
        self.transverse_hss.validate()


Node = Tuple[int, float, float, float]
BeamElement = Tuple[int, int, int, str]
ShellElement = Tuple[int, int, int, int, int]


def create_bridge_mesh(
    config: ModelConfig,
) -> Tuple[List[Node], List[BeamElement], List[ShellElement]]:
    """Create deck-grid nodes, side-truss framing, transverse beams, and shell quads."""
    config.validate()
    stations = config.total_bays + 1
    nodes: List[Node] = []
    beams: List[BeamElement] = []
    shells: List[ShellElement] = []

    def deck_node(station: int, transverse: int) -> int:
        return 1 + station * 3 + transverse

    def top_node(station: int, side: int) -> int:
        return 1 + stations * 3 + station * 2 + side

    y_coords = (0.0, config.width_m / 2.0, config.width_m)
    for station in range(stations):
        x = config.bay_length_m * station
        for transverse, y in enumerate(y_coords):
            nodes.append((deck_node(station, transverse), x, y, 0.0))
    for station in range(stations):
        x = config.bay_length_m * station
        for side, y in enumerate((0.0, config.width_m)):
            nodes.append((top_node(station, side), x, y, config.truss_height_m))

    beam_id = 1
    for station in range(stations - 1):
        for side, row in enumerate((0, 2)):
            beams.append((beam_id, deck_node(station, row), deck_node(station + 1, row), "chord"))
            beam_id += 1
            beams.append((beam_id, top_node(station, side), top_node(station + 1, side), "chord"))
            beam_id += 1
            if station % 2 == 0:
                diagonal_nodes = (deck_node(station, row), top_node(station + 1, side))
            else:
                diagonal_nodes = (top_node(station, side), deck_node(station + 1, row))
            beams.append((beam_id, *diagonal_nodes, "diagonal"))
            beam_id += 1

    for station in range(stations):
        for side, row in enumerate((0, 2)):
            beams.append((beam_id, deck_node(station, row), top_node(station, side), "web"))
            beam_id += 1
        beams.append((beam_id, deck_node(station, 0), deck_node(station, 1), "transverse"))
        beam_id += 1
        beams.append((beam_id, deck_node(station, 1), deck_node(station, 2), "transverse"))
        beam_id += 1

    shell_id = beam_id
    for station in range(stations - 1):
        for strip in range(2):
            shells.append(
                (
                    shell_id,
                    deck_node(station, strip),
                    deck_node(station + 1, strip),
                    deck_node(station + 1, strip + 1),
                    deck_node(station, strip + 1),
                )
            )
            shell_id += 1

    return nodes, beams, shells


def support_node_ids(config: ModelConfig) -> Tuple[int, ...]:
    """Return side-truss bearing nodes at abutments and the center pier."""
    config.validate()
    support_stations = (0, config.bays_per_span, config.total_bays)
    return tuple(
        1 + station * 3 + row
        for station in support_stations
        for row in (0, 2)
    )


def solve_modal(config: ModelConfig) -> Dict[str, object]:
    """Build and solve the OpenSeesPy truss, transverse-beam, and shell model."""
    config.validate()
    if sys.platform == "win32" and sys.version_info[:2] != (3, 12):
        raise RuntimeError("The validated Windows OpenSeesPy wheel requires CPython 3.12.")
    try:
        import openseespy.opensees as ops
    except (ImportError, OSError, RuntimeError) as exc:
        raise RuntimeError(
            "OpenSeesPy is required, but its solver module could not be loaded. Install "
            "`python -m pip install -r requirements.txt` in a supported Python/platform "
            "environment and check that its native runtime dependencies are available."
        ) from exc

    nodes, beams, shells = create_bridge_mesh(config)
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for node_id, x, y, z in nodes:
        ops.node(node_id, x, y, z)

    steel_e = config.steel_youngs_modulus_pa * config.elastic_modulus_scale
    steel_g = steel_e / (2 * (1 + config.steel_poisson_ratio))
    deck_e = config.deck_youngs_modulus_pa * config.elastic_modulus_scale
    ops.geomTransf("Linear", 1, 0.0, 0.0, 1.0)
    ops.geomTransf("Linear", 2, 0.0, 1.0, 0.0)
    section_by_kind = {
        "chord": config.chord_hss,
        "web": config.web_hss,
        "diagonal": config.web_hss,
        "transverse": config.transverse_hss,
    }
    transformation_by_kind = {
        "chord": 1,
        "web": 2,
        "diagonal": 2,
        "transverse": 1,
    }
    beam_lengths: Dict[int, float] = {}
    node_coordinates = {node_id: (x, y, z) for node_id, x, y, z in nodes}
    for element_id, i_node, j_node, kind in beams:
        section = section_by_kind[kind]
        x1, y1, z1 = node_coordinates[i_node]
        x2, y2, z2 = node_coordinates[j_node]
        beam_lengths[element_id] = sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2 + (z2 - z1) ** 2)
        ops.element(
            "elasticBeamColumn",
            element_id,
            i_node,
            j_node,
            section.area_m2,
            steel_e,
            steel_g,
            section.j_m4,
            section.iy_m4,
            section.iz_m4,
            transformation_by_kind[kind],
            "-mass",
            config.steel_density_kg_m3 * section.area_m2,
        )

    ops.section(
        "ElasticMembranePlateSection",
        1,
        deck_e,
        config.deck_poisson_ratio,
        config.deck_thickness_m,
        config.deck_density_kg_m3,
    )
    for element_id, n1, n2, n3, n4 in shells:
        ops.element("ShellMITC4", element_id, n1, n2, n3, n4, 1)

    anchor_node = 1
    for node_id in support_node_ids(config):
        ops.fix(node_id, int(node_id == anchor_node), 1, 1, 0, 0, 0)

    eigenvalues = ops.eigen(config.eigenmodes)
    if not eigenvalues or any(value <= 0 or not isfinite(value) for value in eigenvalues):
        raise RuntimeError(f"OpenSees returned non-positive or non-finite eigenvalues: {eigenvalues}")
    frequencies = [sqrt(value) / (2.0 * 3.141592653589793) for value in eigenvalues]
    mode_shapes = [
        {
            node_id: tuple(ops.nodeEigenvector(node_id, mode_number, dof) for dof in range(1, 7))
            for node_id, _, _, _ in nodes
        }
        for mode_number in range(1, len(frequencies) + 1)
    ]
    steel_mass = sum(
        config.steel_density_kg_m3 * section_by_kind[kind].area_m2 * beam_lengths[element_id]
        for element_id, _, _, kind in beams
    )
    deck_mass = (
        config.total_length_m
        * config.width_m
        * config.deck_thickness_m
        * config.deck_density_kg_m3
    )
    sections = {
        "top_and_bottom_chords": config.chord_hss.properties(),
        "webs_and_diagonals": config.web_hss.properties(),
        "transverse_beams": config.transverse_hss.properties(),
    }
    return {
        "config": config,
        "nodes": nodes,
        "beam_elements": beams,
        "shell_elements": shells,
        "frequencies_hz": frequencies,
        "mode_shapes": mode_shapes,
        "sections": sections,
        "steel_mass_kg": steel_mass,
        "deck_mass_kg": deck_mass,
        "total_mass_kg": steel_mass + deck_mass,
    }
