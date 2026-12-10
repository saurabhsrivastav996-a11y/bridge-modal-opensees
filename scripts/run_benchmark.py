from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmark.model import ModelConfig, solve_modal, support_node_ids, virtual_sensor_node_ids
from benchmark.modal import classify_modes


def _matplotlib():
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        return plt
    except ImportError as exc:
        raise RuntimeError("Matplotlib is required to generate figures; install requirements.txt.") from exc


def _draw_shell_deck(axis, result, displacements=None, scale=0.0, colors="#9ecae1", alpha=0.72):
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    coordinates = {node_id: (x, y, z) for node_id, x, y, z in result["nodes"]}
    polygons = []
    facecolors = []
    color_map = None
    if displacements is not None:
        import matplotlib

        vertical = [displacements[node_id][2] for node_id in coordinates]
        peak = max((abs(value) for value in vertical), default=0.0) or 1.0
        color_map = matplotlib.colormaps["coolwarm"]
        from matplotlib import colors as mpl_colors
        normalizer = mpl_colors.Normalize(-1.0, 1.0)
    for _, n1, n2, n3, n4 in result["shell_elements"]:
        polygon = []
        for node_id in (n1, n2, n3, n4):
            x, y, z = coordinates[node_id]
            if displacements is not None:
                ux, uy, uz = displacements[node_id][:3]
                x, y, z = x + scale * ux, y + scale * uy, z + scale * uz
            polygon.append((x, y, z))
        polygons.append(polygon)
        if color_map is not None:
            mean_vertical = sum(displacements[node_id][2] for node_id in (n1, n2, n3, n4)) / 4
            facecolors.append(color_map(normalizer(mean_vertical / peak)))
    collection = Poly3DCollection(
        polygons,
        facecolors=facecolors if facecolors else colors,
        edgecolors="#52758a",
        linewidths=0.3,
        alpha=alpha,
    )
    axis.add_collection3d(collection)


def _draw_beams(axis, result, displacements=None, scale=0.0, by_kind=False):
    coordinates = {node_id: (x, y, z) for node_id, x, y, z in result["nodes"]}
    palette = {
        "top_chord": "#a23b3b",
        "bottom_chord": "#753333",
        "web": "#374b5c",
        "support_vertical": "#182f42",
        "diagonal": "#526d82",
        "transverse_hss": "#d18b36",
        "transverse_w10x60": "#8f6c2f",
    }
    for _, i_node, j_node, kind in result["beam_elements"]:
        line = []
        for node_id in (i_node, j_node):
            x, y, z = coordinates[node_id]
            if displacements is not None:
                ux, uy, uz = displacements[node_id][:3]
                x, y, z = x + scale * ux, y + scale * uy, z + scale * uz
            line.append((x, y, z))
        axis.plot(
            [point[0] for point in line],
            [point[1] for point in line],
            [point[2] for point in line],
            color=palette[kind] if by_kind else "#334155",
            linewidth=1.0 if by_kind else 0.55,
            alpha=0.9,
        )


def _draw_reference_markers(axis, result):
    coordinates = {node_id: (x, y, z) for node_id, x, y, z in result["nodes"]}
    support_points = [coordinates[node_id] for node_id in support_node_ids(result["config"])]
    virtual_points = [coordinates[node_id] for node_id in virtual_sensor_node_ids(result["config"])]
    axis.scatter(
        [point[0] for point in support_points],
        [point[1] for point in support_points],
        [point[2] for point in support_points],
        marker="^",
        s=34,
        color="#111827",
        label="Idealized support nodes",
        depthshade=False,
    )
    axis.scatter(
        [point[0] for point in virtual_points],
        [point[1] for point in virtual_points],
        [point[2] for point in virtual_points],
        marker="o",
        s=11,
        color="#ef476f",
        label="Virtual shape-sampling nodes",
        depthshade=False,
    )
    axis.legend(loc="upper left", fontsize=8)


def _style_3d_axis(axis, config, coordinates=None):
    axis.set_xlabel("Longitudinal X (m)")
    axis.set_ylabel("Transverse Y (m)")
    axis.set_zlabel("Elevation Z (m)")
    if coordinates is None:
        coordinates = [
            (x, y, z)
            for x in (0.0, config.total_length_m)
            for y in (0.0, config.deck_overall_width_m)
            for z in (0.0, config.truss_height_m)
        ]
    spans = [
        max(values) - min(values) if values else 1.0
        for values in ([point[index] for point in coordinates] for index in range(3))
    ]
    minimums = [min(point[index] for point in coordinates) for index in range(3)]
    maximums = [max(point[index] for point in coordinates) for index in range(3)]
    margins = [max(span * 0.04, 0.05) for span in spans]
    axis.set_xlim(minimums[0] - margins[0], maximums[0] + margins[0])
    axis.set_ylim(minimums[1] - margins[1], maximums[1] + margins[1])
    axis.set_zlim(minimums[2] - margins[2], maximums[2] + margins[2])
    axis.set_box_aspect((max(spans[0], 1.0), max(spans[1], 0.5) * 2.2, max(spans[2], 0.5) * 1.7))
    axis.view_init(elev=24, azim=-58)


def write_artifacts(result: dict, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    config = result["config"]
    mode_classifications = classify_modes(
        result["mode_shapes"],
        result["virtual_sensor_node_ids"],
    )
    with (output / "modal_results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("mode", "frequency_hz"))
        writer.writerows((index, frequency) for index, frequency in enumerate(result["frequencies_hz"], 1))

    with (output / "mode_shapes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("mode", "node_id", "x_m", "y_m", "z_m", "ux", "uy", "uz", "rx", "ry", "rz"))
        coordinates = {node_id: (x, y, z) for node_id, x, y, z in result["nodes"]}
        for mode_number, shape in enumerate(result["mode_shapes"], 1):
            for node_id, components in shape.items():
                writer.writerow((mode_number, node_id, *coordinates[node_id], *components))

    summary = {
        "model": "3D side-truss frame with transverse HSS/W beams and an offset ShellMITC4 concrete deck",
        "geometry_source": "Moser & Moaveni (2011), pp. 4-5: approximately 44 m overall length, 3.7 m width, two-span continuous steel frame",
        "modal_reference_source": "Moser & Moaveni (2011), Table 1, p. 12",
        "published_reference_geometry": {"overall_length_m": 44.0, "reported_width_m": 3.7, "span_count": 2},
        "task_specified_geometry": {
            "span_length_m": config.span_length_m,
            "spans": config.spans,
            "total_length_m": config.total_length_m,
            "truss_center_spacing_m": config.truss_center_spacing_m,
            "deck_overall_width_m": config.deck_overall_width_m,
            "side_frame_height_m": config.truss_height_m,
            "bays_per_span": config.bays_per_span,
        },
        "modeling_assumptions": [
            "AISC flat-wall thickness is modeled as 0.93 times HSS nominal thickness; corner radii are ignored and HSS torsional J uses the specified thin-wall closed-section formula",
            "W10x60 area and inertias use ASTM A6 tabulated properties; its torsional J is computed from idealized flange/web rectangles",
            "The 38 mm cellular steel deck is not modeled as a structural shell; steel deck, glycol pipes, and other attachments are represented by a separate 50 kg/m2 equivalent mass",
            "The 64 mm concrete shell centroid is offset 70 mm above the bottom-chord/stringer centerline using rigid beam links; no nonlinear or partial-composite connector behavior is modeled",
            "Bearings use vertical elastic springs with the configured high baseline stiffness; transverse restraints and one west longitudinal restraint are idealized; pier member flexibility is not included",
        ],
        "task_specified_sections": {
            "top_chord": "HSS 10x6x3/8",
            "bottom_chord": "HSS 10x6x5/16",
            "transverse_stringers": "HSS 10x4x5/16",
            "pier_line_stringers": "W10x60",
            "regular_webs": "HSS 8x6x5/16",
            "support_verticals": "HSS 8x6x1/2",
        },
        "configuration": {
            "span_length_m": config.span_length_m,
            "spans": config.spans,
            "bays_per_span": config.bays_per_span,
            "total_bays": config.total_bays,
            "bay_length_m": config.bay_length_m,
            "truss_center_spacing_m": config.truss_center_spacing_m,
            "deck_overall_width_m": config.deck_overall_width_m,
            "truss_height_m": config.truss_height_m,
            "steel_youngs_modulus_pa": config.steel_youngs_modulus_pa,
            "steel_density_kg_m3": config.steel_density_kg_m3,
            "deck_youngs_modulus_pa": config.deck_youngs_modulus_pa,
            "deck_density_kg_m3": config.deck_density_kg_m3,
            "deck_thickness_m": config.deck_thickness_m,
            "deck_modulus_scale": config.deck_modulus_scale,
            "cellular_deck_depth_m": config.cellular_deck_depth_m,
            "cellular_deck_and_attachment_mass_kg_m2": config.cellular_deck_and_attachment_mass_kg_m2,
            "support_vertical_stiffness_n_m": config.support_vertical_stiffness_n_m,
            "mesh_refinement": config.mesh_refinement,
            "deck_centroid_elevation_m": config.deck_centroid_elevation_m,
            "elastic_modulus_scale": config.elastic_modulus_scale,
            "eigenmodes": config.eigenmodes,
        },
        "section_properties": result["sections"],
        "section_local_axes": {
            "longitudinal_chords": "local z vertical, local y transverse",
            "verticals_and_diagonals": "local y in the side-truss plane, local z transverse",
            "transverse_beams": "local z vertical, local y longitudinal",
            "w10x60": "major-axis inertia is Iy for vertical bending of transverse beams",
        },
        "hss_wall_thickness_assumption": "effective wall = 0.93 * nominal wall",
        "node_count": len(result["nodes"]),
        "support_spring_count": result["support_spring_count"],
        "beam_element_count": len(result["beam_elements"]),
        "shellmitc4_element_count": len(result["shell_elements"]),
        "rigid_offset_link_count": len(result["rigid_links"]),
        "virtual_shape_sample_count": len(result["virtual_sensor_node_ids"]),
        "virtual_shape_sample_note": "38 shell nodes on the two truss lines; illustrative coordinates, not physical sensor locations",
        "mode_classifications": mode_classifications,
        "steel_mass_kg": result["steel_mass_kg"],
        "concrete_deck_mass_kg": result["concrete_deck_mass_kg"],
        "cellular_deck_and_attachment_mass_kg": result["cellular_deck_and_attachment_mass_kg"],
        "total_mass_kg": result["total_mass_kg"],
        "gravity_check": {
            "dead_load_n": result["dead_load_n"],
            "vertical_support_reaction_n": result["vertical_reaction_n"],
            "relative_equilibrium_error": result["equilibrium_relative_error"],
            "max_vertical_deflection_m": result["max_vertical_deflection_m"],
            "span_to_deflection_ratio": result["span_to_deflection_ratio"],
            "acceptance_tolerance": 1.0e-4,
        },
        "frequencies_hz": result["frequencies_hz"],
        "measured_mode_shape_mac": "Not computed: source paper does not provide coordinate-aligned numerical ordinates.",
    }
    with (output / "model_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)

    plt = _matplotlib()
    import matplotlib
    from matplotlib import colors as mpl_colors
    from matplotlib.cm import ScalarMappable

    fig = plt.figure(figsize=(12, 7.5))
    axis = fig.add_subplot(111, projection="3d")
    _draw_shell_deck(axis, result)
    _draw_beams(axis, result, by_kind=True)
    _draw_reference_markers(axis, result)
    _style_3d_axis(axis, config, [(x, y, z) for _, x, y, z in result["nodes"]])
    axis.set_title("Dowling Hall benchmark: 3D trusses, transverse framing, and shell deck")
    fig.tight_layout()
    fig.savefig(output / "geometry_3d.png", dpi=170)
    plt.close(fig)

    frequencies = result["frequencies_hz"]
    fig, axis = plt.subplots(figsize=(8, 4.5))
    axis.bar(range(1, len(frequencies) + 1), frequencies, color="#286090")
    axis.set(title="Model eigenfrequencies", xlabel="Mode", ylabel="Frequency (Hz)")
    axis.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(output / "model_eigenfrequencies.png", dpi=160)
    plt.close(fig)

    mode_count = min(6, len(frequencies))
    fig = plt.figure(figsize=(17, 9.5))
    scalar_map = ScalarMappable(norm=mpl_colors.Normalize(-1.0, 1.0), cmap=matplotlib.colormaps["coolwarm"])
    for index in range(mode_count):
        shape = result["mode_shapes"][index]
        peak = max(
            (sum(component * component for component in values[:3]) ** 0.5 for values in shape.values()),
            default=0.0,
        ) or 1.0
        scale = 0.06 * config.total_length_m / peak
        axis = fig.add_subplot(2, 3, index + 1, projection="3d")
        _draw_shell_deck(axis, result, displacements=shape, scale=scale, alpha=0.86)
        _draw_beams(axis, result, displacements=shape, scale=scale)
        displayed_nodes = [
            (
                x + scale * shape[node_id][0],
                y + scale * shape[node_id][1],
                z + scale * shape[node_id][2],
            )
            for node_id, x, y, z in result["nodes"]
        ]
        _style_3d_axis(axis, config, displayed_nodes)
        axis.set_title(
            f"Mode {index + 1}: {frequencies[index]:.2f} Hz\n"
            f"{mode_classifications[index]['classification']}"
        )
    fig.colorbar(scalar_map, ax=fig.axes, shrink=0.66, pad=0.03, label="Normalized vertical displacement")
    fig.suptitle("Six-panel 3D mode shapes (deformations scaled for visibility)", y=0.98)
    fig.savefig(output / "mode_shapes_3d.png", dpi=170, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote modal data, 3D geometry, six-panel 3D mode shapes, and frequency plot to {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the assumption-explicit 3D bridge modal benchmark.")
    parser.add_argument("--output", type=Path, default=Path("results"))
    parser.add_argument("--modes", type=int, default=8)
    parser.add_argument("--span-length-m", type=float, default=21.96)
    parser.add_argument("--truss-spacing-m", type=float, default=3.7)
    parser.add_argument("--deck-width-m", type=float, default=3.9)
    args = parser.parse_args()
    config = ModelConfig(
        span_length_m=args.span_length_m,
        truss_center_spacing_m=args.truss_spacing_m,
        deck_overall_width_m=args.deck_width_m,
        eigenmodes=args.modes,
    )
    result = solve_modal(config)
    write_artifacts(result, args.output)
    print("Experimental MAC remains unavailable without measured shape ordinates at matching model coordinates.")


if __name__ == "__main__":
    main()
