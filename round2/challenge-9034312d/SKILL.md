---
name: apparatus-route-forge
description: "Draw provenance-checked experimental apparatus and technical-route diagrams (实验装置与技术路线图) from supplied material. Use when a case needs a rig schematic (reactor, flow cell, optical path, sampling train), an instrument block diagram, or a research technical route that maps objectives to methods and outputs. Extracts instruments, connections, sample flow and stage order from the actual text, keeps one quote per element, and ships an editable SVG plus journal-ready exports."
---

# Apparatus and technical route forge

Two figure families share one grammar: apparatus diagrams answer "what is connected to
what, and what flows through it", technical routes answer "which stage produces which
output, in what order". Both are auditable only if every block, port and stage comes from
the source, so both are built from the same typed spec.

## Scientific checks before delivery

For repeated physical components use integer quantity or distinct IDs for independently connected units. Record named ports as a list of strings on each node. Use from_port and to_port together on an edge when specified. The renderer rejects unknown ports and prints the interface pair. Inspect each port pair and flow unit against the material.
Keep label and source separate. Supply exact quotes and source_loc, including units. Review entity_inventory. Pattern checks are limited to simple direct clauses.

## Run against the actual work order

Read /input/case.json and /input/task.md first. Copy the exact case_id. List the actual
files recursively and inspect each required source, including supplemental materials.
Use /app/work for working copies. Run scripts by absolute path from there. The case
takes precedence over example counts, sizes, language, style and file names.
Create an initial deliverable early and inspect it before the final revision.
Use the original output_contract as a checklist. In the spec, supply contract_values
for case-specific fields with the requested types, including nested structures. Check
the actual result.json after rendering. Correct every missing field or inaccurate
mapping, verify every named path exists, and report remaining gaps as partial.
Keep scientific interpretation separate from a successful file check.
Use Python 3.9+ with the installed environment. All helper scripts are packaged here.
No network or package installation is required. Use the provided PDF, OCR and rendering
tools if an optional library is missing. Never use example content as case evidence.

### Select the right editing path

If an existing SVG needs only text changes, inspect its actual text slots first:
    python /skills/weekly-skill/scripts/svg_edit.py /input/original.svg
Use the real path. Write /app/work/edits.json with edits such as
{"edits":[{"slot":"text-1.1","before":"exact text","after":"requested text","reason":"work order"}]}.
Repeat the command with --spec /app/work/edits.json --case /input/case.json --out /app/output.
This compares all text after saving and keeps the vector elements. Inspect both previews
for clipping and complete any missing export with the provided renderer. For structure
or data changes, keep the original data, edit a copy of the spec and render the revision.
For new drawings, use the workflow below. Matplotlib handles PNG and PDF. Inspect the
editable SVG separately at its intended size, including labels, arrows and legend.

## Generate from a new specification

Read `/input/case.json`, `/input/task.md`, then the real material (methods section,
apparatus description, technical-route paragraph or a supplied sketch). Work in `/app/work`,
write to `/app/output`, keep every `output_contract` key in `result.json`.

1. `python /skills/weekly-skill/scripts/schematic.py brief --case /input/case.json --material-dir /input`
2. Build `figure_spec.json` (`figure.kind = apparatus_route` or `workflow`):
   - apparatus: one node per component (reactor, pump, detector, column, sensor), one edge
     per connection with `type` `flow` (sample/energy path) or `sequence` (order);
   - technical route: one node per stage, `sequence` edges, and a node per deliverable so
     the route shows what each stage produces.
3. Render:

       python /skills/weekly-skill/scripts/schematic.py render --spec /app/work/figure_spec.json \
           --out /app/output --case /input/case.json --source /input/<material files>

## Apparatus rules that decide the score

- A connection exists only if the source says it does. Cable/pipe order matters: keep the
  real upstream first, so the sample path reads in the direction the method describes.
- Label units where the source gives them (flow rate, temperature, pressure, wavelength) in
  the node label or edge label, verbatim with the unit. Never invent a set point.
- Stage numbering in a technical route follows the methods order, not the visual balance.
  Use `figure.panel` only when the case asks for a panel letter.
- Group by physical module (sample handling, detection, data processing) with `groups[]`;
  a group is not a stage.
- Canvas: 180 mm double column for apparatus, 120 mm for a route; `dpi` 300 review,
  600 line art.

## Verification and honesty

`result.json` carries `status`, `checks`, `provenance`, `uncertainty`, `change_log`. If the
method text describes a component without saying how it connects, draw the component and
record the missing link in `uncertainty` — do not invent a plausible tube. If a sketch is
supplied as an image, describe only what is legible and say which parts were not.

## Minimal synthetic example

    python /skills/weekly-skill/scripts/schematic.py render --spec /skills/weekly-skill/examples/minimal-spec.json \
        --out /tmp/example --source /skills/weekly-skill/examples/source-excerpt.md

`examples/minimal-spec.json` is a synthetic four-stage route with a sampling loop. The
output is an **illustrative example only**.

## If the extraction stalls

Do not leave `/app/output` empty. Run the built-in fallback, which derives a spec from
whatever the case input carries and marks the result `partial` with an explicit uncertainty
line:

    python /skills/weekly-skill/scripts/schematic.py auto --case /input/case.json --out /app/output

The fallback is reviewable, not authoritative: say in the reply that it is a partial draft.

## Implementation reference

[Paper2Any](https://github.com/OpenDCAI/Paper2Any) separates technical-roadmap
structure from rendering to editable outputs. Use integer node `stage` values
to hold material transfer, signal collection, or parallel controls in the
correct columns even when links return to an earlier stage. Record the source
locator and rationale for each link. Preserve explicit units and operating
conditions in the annotation quoted from the material. In the final review,
trace each sample or signal from the input to its endpoint.
