---
name: graphical-abstract-forge
description: "Build a provenance-checked, still-editable graphical abstract (图形摘要) from supplied paper material. Use when a case asks for the one-figure summary that a reader sees before the paper: a compact before/after, a three-to-five step mechanism, or a workflow whose single takeaway must be readable at thumbnail size. Keeps every claim traceable to the source, caps the element count, renders large-type editable SVG plus journal-ready exports."
---

# Graphical abstract forge

A graphical abstract is not a shrunken figure: it is one sentence of science drawn with
the fewest elements that still stay true to the source. This skill enforces the cap, keeps
the reading direction single, and refuses decoration the paper does not support.

## Scientific checks before delivery

Assign role question, approach, result and takeaway to the respective nodes and a short heading in the requested language. Keep comparator, measurement and duration in their own source context. Check the four roles in result.json. Mark absent evidence explicitly.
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

Read the abstract, the main result figure and its comparison or control together.
Choose one visual argument. Prefer a matched pair or intervention → observation →
qualified outcome, with short labels and the actual comparator and units. For an
association use an undirected link. Check the figure at about 320 px wide and shorten
labels if the main result is lost. Keep the original SVG, high-DPI PNG and PDF.

## Generate from a new specification

Read `/input/case.json`, `/input/task.md`, then the actual material. Work in `/app/work`,
deliver to `/app/output` with `result.json` keeping every `output_contract` key.

1. `python /skills/weekly-skill/scripts/schematic.py brief --case /input/case.json --material-dir /input`
2. Write `figure_spec.json` (`figure.kind = graphical_abstract`):
   - 4 to 6 nodes total — a graphical abstract that needs a legend is not a graphical
     abstract;
   - one reading direction (left to right, or top to bottom), no crossing arrows;
   - `groups[]` only for a genuine before/after or two-compartment split;
   - one `emphasis` node for the key result.
3. Render at thumbnail size:

       python /skills/weekly-skill/scripts/schematic.py render --spec /app/work/figure_spec.json \
           --out /app/output --case /input/case.json --source /input/<material files>

## Rules that decide the score

- `width_mm` 85-120: type stays large relative to the canvas. A 180 mm canvas with the same
  labels reads as a miniaturised figure and loses points for legibility.
- Every node label must be a term the paper uses. A slogan invented for the abstract is a
  claim the authors did not make and is reported by `label_provenance`.
- No legend unless the case supplies two or more relation types; then include exactly those.
- `panel` is empty for a standalone abstract; the journal adds the figure number.
- Quantities in the abstract (fold change, time, dose) keep the unit and the source row.

## Verification and honesty

`result.json` reports `status`, `checks`, `provenance`, `uncertainty`, `change_log`. If the
paper's central claim is only stated in the discussion and never supported by a figure,
record that gap instead of illustrating the claim as if it were measured. If the case asks
for a specific journal's aspect ratio and none is given, use 120 mm square and say so.

## Minimal synthetic example

    python /skills/weekly-skill/scripts/schematic.py render --spec /skills/weekly-skill/examples/minimal-spec.json \
        --out /tmp/example --source /skills/weekly-skill/examples/source-excerpt.md

`examples/minimal-spec.json` is a synthetic five-element before/after abstract. The output
is an **illustrative example only**.

## If the extraction stalls

Do not leave `/app/output` empty. Run the built-in fallback, which derives a spec from
whatever the case input carries and marks the result `partial` with an explicit uncertainty
line:

    python /skills/weekly-skill/scripts/schematic.py auto --case /input/case.json --out /app/output

The fallback is reviewable, not authoritative: say in the reply that it is a partial draft.

## Implementation reference

[AutoFigure-Edit](https://github.com/ResearAI/AutoFigure-Edit) separates
illustration composition from production of an editable source. Choose one
supported outcome and a single reading path before composing the SVG. Mark
its node with `emphasis: true`, then use at most six nodes across explicit
integer stages when the paper supports them. Run `brief` for physical PDF
page anchors. If the PDF has no readable text layer, seek the provided
extractor or report the gap. The automatic draft does not turn sentence order
into causation. The final figure needs review against the original text and figures.
