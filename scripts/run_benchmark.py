from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmark.model import ModelConfig, solve_modal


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
        "chord": "#a23b3b",
        "web": "#374b5c",
        "diagonal": "#526d82",
        "transverse": "#d18b36",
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


def _style_3d_axis(axis, config, coordinates=None):
    axis.set_xlabel("Longitudinal X (m)")
    axis.set_ylabel("Transverse Y (m)")
    axis.set_zlabel("Elevation Z (m)")
    if coordinates is None:
        coordinates = [
            (x, y, z)
            for x in (0.0, config.total_length_m)
            for y in (0.0, config.width_m)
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
        "model": "3D two-side-truss framing with transverse elastic beams and a ShellMITC4 deck",
        "geometry_source": "Moser & Moaveni (2011), pp. 4-5: approximately 44 m overall length, 3.7 m width, two-span continuous steel frame",
        "modal_reference_source": "Moser & Moaveni (2011), Table 1, p. 12",
        "source_backed_geometry": {"overall_length_m": 44.0, "width_m": 3.7, "span_count": 2},
        "modeling_assumptions": [
            "21.96 m equal spans and 9 bays per span (43.92 m total, rounded consistently with the published 44 m overall length)",
            "1.6 m side-truss depth, Warren-style diagonals, HSS member sizes, bearing restraints, and material properties",
            "0.15 m elastic concrete deck represented by ShellMITC4 elements; deck composite action is not modeled",
            "HSS flat-wall properties use 0.93 times nominal wall thickness; corner radii are ignored and torsional J uses a thin-wall closed-section approximation",
        ],
        "configuration": {
            "span_length_m": config.span_length_m,
            "spans": config.spans,
            "bays_per_span": config.bays_per_span,
            "total_bays": config.total_bays,
            "bay_length_m": config.bay_length_m,
            "width_m": config.width_m,
            "truss_height_m": config.truss_height_m,
            "steel_youngs_modulus_pa": config.steel_youngs_modulus_pa,
            "steel_density_kg_m3": config.steel_density_kg_m3,
            "deck_youngs_modulus_pa": config.deck_youngs_modulus_pa,
            "deck_density_kg_m3": config.deck_density_kg_m3,
            "deck_thickness_m": config.deck_thickness_m,
            "elastic_modulus_scale": config.elastic_modulus_scale,
            "eigenmodes": config.eigenmodes,
        },
        "hss_properties": result["sections"],
        "hss_wall_thickness_assumption": "effective wall = 0.93 * nominal wall",
        "node_count": len(result["nodes"]),
        "beam_element_count": len(result["beam_elements"]),
        "shellmitc4_element_count": len(result["shell_elements"]),
        "steel_mass_kg": result["steel_mass_kg"],
        "deck_mass_kg": result["deck_mass_kg"],
        "total_mass_kg": result["total_mass_kg"],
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
        axis.set_title(f"Mode {index + 1}: {frequencies[index]:.2f} Hz")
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
    parser.add_argument("--width-m", type=float, default=3.7)
    args = parser.parse_args()
    config = ModelConfig(
        span_length_m=args.span_length_m,
        width_m=args.width_m,
        eigenmodes=args.modes,
    )
    result = solve_modal(config)
    write_artifacts(result, args.output)
    print("Experimental MAC remains unavailable without measured shape ordinates at matching model coordinates.")


if __name__ == "__main__":
    main()
