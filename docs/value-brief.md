# Value brief

## What this benchmark provides

This repository contains a reproducible 3D OpenSeesPy model with two HSS side trusses, transverse HSS framing, and a ShellMITC4 deck. The default mesh is 18 longitudinal bays, with nine bays in each of two 21.96 m spans, and two shell elements across the deck width per bay. It produces modal frequencies and node shapes, a 3D model view, a six-panel 3D mode-shape figure, a modulus-sensitivity sweep, a source-frequency comparison, and a bounded global-modulus fit.

The HSS area and second moments of area are computed from the configured rectangular hollow dimensions. The effective wall is 0.93 times nominal thickness; corner radii are ignored and the torsion constant uses a thin-wall closed-section approximation. The model uses a 0.15 m elastic deck shell. These section and deck values are configurable demonstration assumptions, not as-built bridge data.

## Evidence boundary

Moser and Moaveni (2011) report an approximately 44 m overall length, 3.7 m width, and two-span continuous steel-frame bridge (pp. 4–5), plus six mean identified frequencies in Table 1 (p. 12). The model's two equal 21.96 m spans total 43.92 m, consistent with the paper's rounded overall length. The 1.6 m truss depth, Warren-style web layout, HSS dimensions, deck thickness/material, and support restraints are explicit modeling assumptions; the cited paper does not provide an as-built HSS schedule.

Frequency comparison and scalar calibration use the published frequency means. Frequency fit alone does not validate the structure and may hide compensating mass and stiffness errors. The model is a teaching benchmark, not an as-built reconstruction or safety model.

With the checked-in defaults, the first six model frequencies are approximately 5.06, 6.18, 7.03, 8.11, 9.38, and 9.81 Hz. The bounded global-modulus fit selects a scale of about 1.161 and leaves approximately 15.8% RMS relative frequency error; modes 5 and 6 remain about 23% low. These results are a diagnostic of the assumed model, not validation.

The paper provides mode-shape plots, not coordinate-aligned numerical ordinates at this mesh's nodes. Experimental MAC is therefore unavailable. The project keeps MAC helpers and an optional measured-shape input path, but it does not infer a MAC matrix from plotted images or frequency-only data.

## Intended value

- An editable bridge-modeling workflow using line members for trusses/transverse framing and ShellMITC4 for the deck.
- Programmatic HSS section properties with an explicit effective-wall assumption.
- Focused invariant tests for mesh topology, section calculation, modal metrics, and solver behavior.
- A one-command reproduction runner that generates the model summary, plots, sensitivity analysis, frequency comparison, and bounded calibration output.
- A traceable separation between published dimensions/frequencies and assumed structural details.

## Limitations

This is a linear elastic idealization. It omits actual HSS schedule verification, corner radii, joints and connection eccentricities, composite action, detailed bearing properties, temperature-dependent behavior, damping, and measured boundary conditions. Published frequencies are means over a changing environmental range, not a single-condition target. No experimental mode shapes are available for MAC. Computed frequencies and their fit to published means must not be interpreted as validation.
