# Value brief

## Who benefits?

Municipal bridge engineers and public-works teams responsible for pedestrian bridges and urban overpasses can use this model as a transparent example of how structural assumptions affect vibration predictions.

## Which decision could it support?

It demonstrates how a baseline analytical model can help decide which bridges merit closer investigation or instrumented monitoring. It is not a screening tool ready for operational decisions: the geometry, sections, supports, and environmental effects must be validated for each real bridge.

## What is the cost and operational trade-off?

Modeling and periodic remote vibration measurements may cost less and disrupt traffic less than lane closures, scaffolding, or permanent wired sensors. This benchmark only demonstrates the workflow; it does not establish a cost saving or replace inspections and load ratings.

## What remains unknown?

Weather alone can shift a footbridge's natural frequencies by several percent; the cited Dowling Hall study reports shifts in the approximate 4–8% range across its monitored temperature range. A raw frequency change cannot therefore be treated as evidence of damage without temperature context and a validated baseline.

## What the model actually contains

The default mesh uses two 21.96 m side-truss spans with nine 2.44 m bays each, a 1.63 m truss height, 3.70 m truss center spacing, and a 3.90 m deck width. It uses task-specified HSS 10×6 chord sizes, HSS 8×6 webs/support verticals, HSS 10×4 transverse stringers, and W10×60 pier-line beams. HSS properties are calculated using effective wall `0.93t`; the concrete shell is 64 mm thick and offset 70 mm above the frame centerline. The 38 mm cellular steel deck and attachments use a separate equivalent surface mass of 50 kg/m²; this is an explicit assumption because their weights were not supplied.

Moser and Moaveni (2011) provide the approximately 44 m overall geometry, two-span bridge description, and six published mean frequencies used by the reproduction scripts. Detailed member sizes and the 3.90 m overall deck width are task-provided model inputs, not independently verified as-built data.

The scripts generate the model summary, modal tables, 3D geometry with support and virtual shape-sampling markers, six-panel mode plots with FE mode labels, static gravity/reaction balance, a three-level longitudinal mesh comparison, and sensitivity runs for concrete stiffness, surface mass, and vertical support stiffness. Bounded calibration varies those same three parameters and reports both residual frequency errors and a baseline-to-calibrated FE MAC at consistent virtual coordinates. That MAC compares two model runs only; measured mode-shape ordinates are not available in the cited paper.

The static reaction check is not a bridge load rating. The mesh study splits chord and shell element lengths while retaining the specified 18-bay truss and transverse framing layout, so it is not a redesign or a complete study of every mesh direction. The 38 displayed virtual samples are not physical sensor locations. The model is linear elastic and idealizes bearings; it omits explicit pier members, rotational bearing stiffness, partial composite action, nonlinear behavior, and measured mode shapes. A frequency match is not validation.

With the specified baseline defaults, the first six model frequencies are about 6.07, 6.70, 8.09, 9.06, 13.07, and 13.57 Hz. The latest bounded three-parameter fit selects concrete modulus 34.96 GPa, equivalent surface mass 157 kg/m², and vertical support stiffness `9.69e11 N/m`; its RMS relative frequency error is 7.81%, down from 14.11% at baseline. The concrete modulus lies near the top of its allowed range, and parameters can compensate for one another. This residual documents a model-to-reference gap; it does not identify as-built properties.
