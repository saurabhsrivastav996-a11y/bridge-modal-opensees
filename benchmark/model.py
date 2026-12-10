"""Two-span side-truss and shell-deck model for the Dowling Hall benchmark."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, sqrt
import sys
from typing import Dict, List, Tuple


INCH_TO_M = 0.0254
GRAVITY_M_S2 = 9.81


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
class WideFlangeSection:
    """W10x60 AISC/ASTM section data in the transverse-beam local axes."""

    depth_m: float
    flange_width_m: float
    web_thickness_m: float
    flange_thickness_m: float
    area_m2: float
    iy_m4: float
    iz_m4: float

    @property
    def j_m4(self) -> float:
        clear_web_depth = self.depth_m - 2 * self.flange_thickness_m
        return (
            2 * self.flange_width_m * self.flange_thickness_m**3
            + clear_web_depth * self.web_thickness_m**3
        ) / 3

    def validate(self) -> None:
        values = (
            self.depth_m,
            self.flange_width_m,
            self.web_thickness_m,
            self.flange_thickness_m,
            self.area_m2,
            self.iy_m4,
            self.iz_m4,
            self.j_m4,
        )
        if not all(isfinite(value) and value > 0 for value in values):
            raise ValueError("Wide-flange section dimensions and properties must be finite and positive.")
        if 2 * self.flange_thickness_m >= self.depth_m:
            raise ValueError("Wide-flange flanges leave no web depth.")

    def properties(self) -> Dict[str, float]:
        return {
            "designation": "W10x60",
            "depth_m": self.depth_m,
            "flange_width_m": self.flange_width_m,
            "web_thickness_m": self.web_thickness_m,
            "flange_thickness_m": self.flange_thickness_m,
            "area_m2": self.area_m2,
            "iy_m4_strong_axis_transverse_beam": self.iy_m4,
            "iz_m4_weak_axis_transverse_beam": self.iz_m4,
            "j_m4_sharp_corner_approximation": self.j_m4,
        }


@dataclass(frozen=True)
class ModelConfig:
    """Task-specified bridge layout and explicit material/mass assumptions."""

    span_length_m: float = 21.96
    spans: int = 2
    bays_per_span: int = 9
    truss_center_spacing_m: float = 3.7
    deck_overall_width_m: float = 3.9
    truss_height_m: float = 1.63
    steel_youngs_modulus_pa: float = 200.0e9
    steel_poisson_ratio: float = 0.3
    steel_density_kg_m3: float = 7850.0
    deck_youngs_modulus_pa: float = 27.5e9
    deck_poisson_ratio: float = 0.2
    deck_density_kg_m3: float = 2400.0
    deck_thickness_m: float = 0.064
    cellular_deck_depth_m: float = 0.038
    cellular_deck_and_attachment_mass_kg_m2: float = 50.0
    support_vertical_stiffness_n_m: float = 1.0e12
    top_chord_hss: HSSSection = HSSSection(6 * INCH_TO_M, 10 * INCH_TO_M, 3 / 8 * INCH_TO_M)
    bottom_chord_hss: HSSSection = HSSSection(6 * INCH_TO_M, 10 * INCH_TO_M, 5 / 16 * INCH_TO_M)
    web_hss: HSSSection = HSSSection(8 * INCH_TO_M, 6 * INCH_TO_M, 5 / 16 * INCH_TO_M)
    support_vertical_hss: HSSSection = HSSSection(8 * INCH_TO_M, 6 * INCH_TO_M, 1 / 2 * INCH_TO_M)
    transverse_hss: HSSSection = HSSSection(4 * INCH_TO_M, 10 * INCH_TO_M, 5 / 16 * INCH_TO_M)
    w10x60: WideFlangeSection = WideFlangeSection(
        depth_m=10.22 * INCH_TO_M,
        flange_width_m=10.08 * INCH_TO_M,
        web_thickness_m=0.420 * INCH_TO_M,
        flange_thickness_m=0.680 * INCH_TO_M,
        area_m2=17.6 * INCH_TO_M**2,
        iy_m4=341 * INCH_TO_M**4,
        iz_m4=116 * INCH_TO_M**4,
    )
    eigenmodes: int = 8
    elastic_modulus_scale: float = 1.0
    deck_modulus_scale: float = 1.0
    mesh_refinement: int = 1

    @property
    def total_length_m(self) -> float:
        return self.span_length_m * self.spans

    @property
    def total_bays(self) -> int:
        return self.bays_per_span * self.spans

    @property
    def mesh_intervals(self) -> int:
        return self.total_bays * self.mesh_refinement

    @property
    def mesh_station_count(self) -> int:
        return self.mesh_intervals + 1

    @property
    def bay_length_m(self) -> float:
        return self.span_length_m / self.bays_per_span

    @property
    def deck_centroid_elevation_m(self) -> float:
        return self.cellular_deck_depth_m + self.deck_thickness_m / 2

    @property
    def deck_overhang_m(self) -> float:
        return (self.deck_overall_width_m - self.truss_center_spacing_m) / 2

    @property
    def support_stations(self) -> Tuple[int, ...]:
        return tuple(station * self.mesh_refinement for station in (0, self.bays_per_span, self.total_bays))

    @property
    def pier_stations(self) -> Tuple[int, ...]:
        return tuple(station * self.mesh_refinement for station in (self.bays_per_span, self.total_bays))

    def validate(self) -> None:
        positive = (
            self.span_length_m,
            self.truss_center_spacing_m,
            self.deck_overall_width_m,
            self.truss_height_m,
            self.steel_youngs_modulus_pa,
            self.steel_density_kg_m3,
            self.deck_youngs_modulus_pa,
            self.deck_density_kg_m3,
            self.deck_thickness_m,
            self.cellular_deck_depth_m,
            self.elastic_modulus_scale,
            self.deck_modulus_scale,
            self.support_vertical_stiffness_n_m,
        )
        if not all(isfinite(value) and value > 0 for value in positive):
            raise ValueError("Geometry, material, and scale values must be finite and positive.")
        if self.spans != 2 or not isinstance(self.bays_per_span, int) or self.bays_per_span < 1:
            raise ValueError("The benchmark requires two spans and at least one bay per span.")
        if not 0 < self.steel_poisson_ratio < 0.5 or not 0 < self.deck_poisson_ratio < 0.5:
            raise ValueError("Poisson ratios must be between zero and 0.5.")
        if not isinstance(self.eigenmodes, int) or self.eigenmodes < 1:
            raise ValueError("Mode count must be a positive integer.")
        if not isinstance(self.mesh_refinement, int) or self.mesh_refinement < 1:
            raise ValueError("Mesh refinement must be a positive integer.")
        if not isfinite(self.cellular_deck_and_attachment_mass_kg_m2) or self.cellular_deck_and_attachment_mass_kg_m2 < 0:
            raise ValueError("Equivalent steel-deck and attachment mass must be finite and non-negative.")
        if self.deck_overall_width_m <= self.truss_center_spacing_m:
            raise ValueError("Overall deck width must exceed truss center spacing to form positive overhang strips.")
        self.top_chord_hss.validate()
        self.bottom_chord_hss.validate()
        self.web_hss.validate()
        self.support_vertical_hss.validate()
        self.transverse_hss.validate()
        self.w10x60.validate()


Node = Tuple[int, float, float, float]
BeamElement = Tuple[int, int, int, str]
ShellElement = Tuple[int, int, int, int, int]
RigidLink = Tuple[int, int]


def create_bridge_mesh(
    config: ModelConfig,
) -> Tuple[List[Node], List[BeamElement], List[ShellElement], List[RigidLink]]:
    """Create the offset shell deck, framing, and rigid beam-to-deck links."""
    config.validate()
    stations = config.mesh_station_count
    nodes: List[Node] = []
    beams: List[BeamElement] = []
    shells: List[ShellElement] = []
    rigid_links: List[RigidLink] = []

    def frame_node(station: int, transverse: int) -> int:
        return 1 + station * 3 + transverse

    def top_node(station: int, side: int) -> int:
        return 1 + stations * 3 + station * 2 + side

    def shell_node(station: int, transverse: int) -> int:
        return 1 + stations * 5 + station * 5 + transverse

    overhang = config.deck_overhang_m
    frame_y = (
        overhang,
        overhang + config.truss_center_spacing_m / 2.0,
        overhang + config.truss_center_spacing_m,
    )
    shell_y = (
        0.0,
        overhang,
        overhang + config.truss_center_spacing_m / 2.0,
        overhang + config.truss_center_spacing_m,
        config.deck_overall_width_m,
    )
    for station in range(stations):
        x = config.bay_length_m * station / config.mesh_refinement
        for transverse, y in enumerate(frame_y):
            nodes.append((frame_node(station, transverse), x, y, 0.0))
    for station in range(stations):
        x = config.bay_length_m * station / config.mesh_refinement
        for side, y in enumerate((0.0, config.truss_center_spacing_m)):
            nodes.append((top_node(station, side), x, y, config.truss_height_m))
    for station in range(stations):
        x = config.bay_length_m * station / config.mesh_refinement
        for transverse, y in enumerate(shell_y):
            nodes.append((shell_node(station, transverse), x, y, config.deck_centroid_elevation_m))
            if transverse in (1, 2, 3):
                rigid_links.append((frame_node(station, transverse - 1), shell_node(station, transverse)))

    beam_id = 1
    for station in range(stations - 1):
        for side, row in enumerate((0, 2)):
            beams.append((beam_id, frame_node(station, row), frame_node(station + 1, row), "bottom_chord"))
            beam_id += 1
            beams.append((beam_id, top_node(station, side), top_node(station + 1, side), "top_chord"))
            beam_id += 1
    for bay in range(config.total_bays):
        start = bay * config.mesh_refinement
        end = (bay + 1) * config.mesh_refinement
        for side, row in enumerate((0, 2)):
            if bay % 2 == 0:
                diagonal_nodes = (frame_node(start, row), top_node(end, side))
            else:
                diagonal_nodes = (top_node(start, side), frame_node(end, row))
            beams.append((beam_id, *diagonal_nodes, "diagonal"))
            beam_id += 1

    for station in range(0, stations, config.mesh_refinement):
        for side, row in enumerate((0, 2)):
            kind = "support_vertical" if station in config.support_stations else "web"
            beams.append((beam_id, frame_node(station, row), top_node(station, side), kind))
            beam_id += 1
        transverse_kind = "transverse_w10x60" if station in config.pier_stations else "transverse_hss"
        beams.append((beam_id, frame_node(station, 0), frame_node(station, 1), transverse_kind))
        beam_id += 1
        beams.append((beam_id, frame_node(station, 1), frame_node(station, 2), transverse_kind))
        beam_id += 1

    shell_id = beam_id
    for station in range(stations - 1):
        for strip in range(4):
            shells.append(
                (
                    shell_id,
                    shell_node(station, strip),
                    shell_node(station + 1, strip),
                    shell_node(station + 1, strip + 1),
                    shell_node(station, strip + 1),
                )
            )
            shell_id += 1

    return nodes, beams, shells, rigid_links


def support_node_ids(config: ModelConfig) -> Tuple[int, ...]:
    """Return side-truss bearing nodes at the abutments and pier lines."""
    config.validate()
    return tuple(
        1 + station * 3 + row
        for station in config.support_stations
        for row in (0, 2)
    )


def virtual_sensor_node_ids(config: ModelConfig) -> Tuple[int, ...]:
    """Return shell nodes at both truss lines for optional shape comparison."""
    config.validate()
    stations = config.mesh_station_count
    shell_offset = 1 + stations * 5
    return tuple(
        shell_offset + station * 5 + transverse
        for station in range(0, stations, config.mesh_refinement)
        for transverse in (1, 3)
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

    nodes, beams, shells, rigid_links = create_bridge_mesh(config)
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for node_id, x, y, z in nodes:
        ops.node(node_id, x, y, z)

    steel_e = config.steel_youngs_modulus_pa * config.elastic_modulus_scale
    steel_g = steel_e / (2 * (1 + config.steel_poisson_ratio))
    deck_e = config.deck_youngs_modulus_pa * config.deck_modulus_scale
    ops.geomTransf("Linear", 1, 0.0, 0.0, 1.0)
    ops.geomTransf("Linear", 2, 0.0, 0.0, 1.0)
    ops.geomTransf("Linear", 3, 0.0, 1.0, 0.0)
    ops.geomTransf("Linear", 4, 0.0, 1.0, 0.0)
    section_by_kind = {
        "top_chord": config.top_chord_hss,
        "bottom_chord": config.bottom_chord_hss,
        "web": config.web_hss,
        "diagonal": config.web_hss,
        "support_vertical": config.support_vertical_hss,
        "transverse_hss": config.transverse_hss,
        "transverse_w10x60": config.w10x60,
    }
    transformation_by_kind = {
        "top_chord": 1,
        "bottom_chord": 1,
        "web": 3,
        "support_vertical": 3,
        "diagonal": 4,
        "transverse_hss": 2,
        "transverse_w10x60": 2,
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

    deck_section_tag = 1
    ops.section(
        "ElasticMembranePlateSection",
        deck_section_tag,
        deck_e,
        config.deck_poisson_ratio,
        config.deck_thickness_m,
        config.deck_density_kg_m3,
    )
    for element_id, n1, n2, n3, n4 in shells:
        ops.element("ShellMITC4", element_id, n1, n2, n3, n4, deck_section_tag)

    for retained_node, constrained_node in rigid_links:
        ops.rigidLink("beam", retained_node, constrained_node)

    support_reaction_nodes = []
    ground_node_id = max(node_id for node_id, _, _, _ in nodes) + 1
    spring_element_id = max(element_id for element_id, *_ in beams) + len(shells) + 1
    for spring_tag, node_id in enumerate(support_node_ids(config), 1):
        ops.fix(node_id, int(node_id == 1), 1, 0, 0, 0, 0)
        ops.node(ground_node_id, *node_coordinates[node_id])
        ops.fix(ground_node_id, 1, 1, 1, 1, 1, 1)
        ops.uniaxialMaterial("Elastic", spring_tag, config.support_vertical_stiffness_n_m)
        ops.element(
            "zeroLength",
            spring_element_id,
            node_id,
            ground_node_id,
            "-mat",
            spring_tag,
            "-dir",
            3,
        )
        support_reaction_nodes.append(ground_node_id)
        ground_node_id += 1
        spring_element_id += 1

    shell_y = (
        0.0,
        config.deck_overhang_m,
        config.deck_overhang_m + config.truss_center_spacing_m / 2.0,
        config.deck_overhang_m + config.truss_center_spacing_m,
        config.deck_overall_width_m,
    )
    y_tributaries = (
        (shell_y[1] - shell_y[0]) / 2,
        (shell_y[2] - shell_y[0]) / 2,
        (shell_y[3] - shell_y[1]) / 2,
        (shell_y[4] - shell_y[2]) / 2,
        (shell_y[4] - shell_y[3]) / 2,
    )
    for station in range(config.mesh_station_count):
        x_tributary = config.bay_length_m / config.mesh_refinement * (
            0.5 if station in (0, config.mesh_intervals) else 1.0
        )
        for transverse, y_tributary in enumerate(y_tributaries):
            node_id = 1 + config.mesh_station_count * 5 + station * 5 + transverse
            nodal_mass = (
                config.cellular_deck_and_attachment_mass_kg_m2
                * x_tributary
                * y_tributary
            )
            if nodal_mass:
                ops.mass(node_id, nodal_mass, nodal_mass, nodal_mass, 0.0, 0.0, 0.0)

    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("BandGeneral")

    steel_nodal_mass = {node_id: 0.0 for node_id, _, _, _ in nodes}
    for element_id, i_node, j_node, kind in beams:
        element_mass = (
            config.steel_density_kg_m3
            * section_by_kind[kind].area_m2
            * beam_lengths[element_id]
        )
        steel_nodal_mass[i_node] += element_mass / 2.0
        steel_nodal_mass[j_node] += element_mass / 2.0

    gravity_mass = dict(steel_nodal_mass)
    for _, n1, n2, n3, n4 in shells:
        polygon = [node_coordinates[node_id] for node_id in (n1, n2, n3, n4)]
        area = abs(
            sum(
                polygon[index][0] * polygon[(index + 1) % 4][1]
                - polygon[(index + 1) % 4][0] * polygon[index][1]
                for index in range(4)
            )
        ) / 2.0
        shell_mass = area * config.deck_thickness_m * config.deck_density_kg_m3
        for node_id in (n1, n2, n3, n4):
            gravity_mass[node_id] += shell_mass / 4.0
    for station in range(config.mesh_station_count):
        x_tributary = config.bay_length_m / config.mesh_refinement * (
            0.5 if station in (0, config.mesh_intervals) else 1.0
        )
        for transverse, y_tributary in enumerate(y_tributaries):
            node_id = 1 + config.mesh_station_count * 5 + station * 5 + transverse
            gravity_mass[node_id] += (
                config.cellular_deck_and_attachment_mass_kg_m2
                * x_tributary
                * y_tributary
            )

    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for node_id, mass in gravity_mass.items():
        if mass:
            ops.load(node_id, 0.0, 0.0, -mass * GRAVITY_M_S2, 0.0, 0.0, 0.0)
    ops.integrator("LoadControl", 1.0)
    ops.algorithm("Linear")
    ops.analysis("Static")
    if ops.analyze(1) != 0:
        raise RuntimeError("OpenSees failed to converge in the linear dead-load equilibrium step.")
    ops.reactions()
    vertical_reaction_n = sum(ops.nodeReaction(node_id, 3) for node_id in support_reaction_nodes)
    dead_load_n = sum(gravity_mass.values()) * GRAVITY_M_S2
    equilibrium_relative_error = abs(vertical_reaction_n - dead_load_n) / dead_load_n
    if equilibrium_relative_error > 1.0e-4:
        raise RuntimeError(
            "Vertical support reactions do not balance assembled dead load: "
            f"relative error={equilibrium_relative_error:.6g}."
        )
    max_vertical_deflection_m = max(abs(ops.nodeDisp(node_id, 3)) for node_id, _, _, _ in nodes)
    span_to_deflection_ratio = (
        config.span_length_m / max_vertical_deflection_m
        if max_vertical_deflection_m > 0
        else None
    )
    ops.wipeAnalysis()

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
    steel_mass = sum(steel_nodal_mass.values())
    deck_mass = (
        config.total_length_m
        * config.deck_overall_width_m
        * config.deck_thickness_m
        * config.deck_density_kg_m3
    )
    cellular_deck_and_attachment_mass = (
        config.total_length_m
        * config.deck_overall_width_m
        * config.cellular_deck_and_attachment_mass_kg_m2
    )
    sections = {
        "top_chord_hss_10x6x3/8": config.top_chord_hss.properties(),
        "bottom_chord_hss_10x6x5/16": config.bottom_chord_hss.properties(),
        "webs_and_diagonals_hss_8x6x5/16": config.web_hss.properties(),
        "support_verticals_hss_8x6x1/2": config.support_vertical_hss.properties(),
        "transverse_hss_10x4x5/16": config.transverse_hss.properties(),
        "transverse_w10x60_at_pier_lines": config.w10x60.properties(),
    }
    return {
        "config": config,
        "nodes": nodes,
        "beam_elements": beams,
        "shell_elements": shells,
        "rigid_links": rigid_links,
        "support_spring_count": len(support_reaction_nodes),
        "virtual_sensor_node_ids": virtual_sensor_node_ids(config),
        "frequencies_hz": frequencies,
        "mode_shapes": mode_shapes,
        "sections": sections,
        "steel_mass_kg": steel_mass,
        "concrete_deck_mass_kg": deck_mass,
        "cellular_deck_and_attachment_mass_kg": cellular_deck_and_attachment_mass,
        "total_mass_kg": steel_mass + deck_mass + cellular_deck_and_attachment_mass,
        "dead_load_n": dead_load_n,
        "vertical_reaction_n": vertical_reaction_n,
        "equilibrium_relative_error": equilibrium_relative_error,
        "max_vertical_deflection_m": max_vertical_deflection_m,
        "span_to_deflection_ratio": span_to_deflection_ratio,
    }
