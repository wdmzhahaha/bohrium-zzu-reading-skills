---
name: pathway-mechanism-forge
description: "Draw provenance-checked biological mechanism and pathway figures (生物机制图与通路图) from supplied paper material. Use when a case needs an activation/inhibition map, a signalling cascade, a compartment diagram or a pathway model where the direction of every arrow and the membership of every compartment must match the source text. Extracts entities, typed relations and compartments, refuses activation drawn where the source says inhibition, and ships an editable SVG plus journal-ready exports with one quote per element."
---

# Pathway mechanism forge

Mechanism figures fail in a characteristic way: the picture reads cleanly but claims
something the paper never said — inhibition drawn as activation, downstream placed
upstream, containment drawn as sibling. This skill makes direction and membership
first-class fields so they can be checked instead of eyeballed.

## Scientific checks before delivery

Set figure.show_kinds=true and enter each verified kind (gene, protein, complex, cell) separately. Mark compartments with groups. Use transport for movement, binding for a binding event and modification with a specific label for modification. Review direct-clause conflicts in relation_review and trace each feedback direction in SVG and PDF.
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

Read `/input/case.json`, `/input/task.md`, then the actual material. Work in `/app/work`,
deliver to `/app/output` with `result.json` keeping every `output_contract` key.

1. `python /skills/weekly-skill/scripts/schematic.py brief --case /input/case.json --material-dir /input`
2. Write `figure_spec.json` (`figure.kind = mechanism_diagram`): one node per molecule,
   cell type, compartment or process; one edge per stated interaction.
3. Render:

       python /skills/weekly-skill/scripts/schematic.py render --spec /app/work/figure_spec.json \
           --out /app/output --case /input/case.json --source /input/<material files>

4. Fix what the checks report instead of accepting it: `legend_completeness` fail means a
   drawn relation type is missing from the legend; `edge_collision` partial means the flow
   is too dense for the canvas.

## Direction and membership rules

- `type` must be the relation the sentence states: "A activates B" → `activation`;
  "A inhibits/represses/suppresses B" → `inhibition`; "A and B interact" → `binding`;
  "A is associated with B" → `association` (no arrowhead, dashed); "A is part of /
  contained in B" → `containment`/`membership`, drawn as a compartment, never as an arrow.
- Direction comes from the sentence subject, not from where the gene sits in the diagram.
  When two sources disagree, keep the stronger claim and put the conflict in `uncertainty`.
- A compartment (`groups[]`) is a location, an organelle or a cell state; a cascade is not a
  compartment. Members of a group are drawn inside one dashed box and nowhere else.
- Do not add a gene, drug, concentration, time point or unit that the material does not
  state. A label that cannot be found in the source is reported by `label_provenance`.
- `emphasis` marks at most one or two nodes: the mechanism's central effector, not every
  kinase in the chain.

## Verification and honesty

`result.json` reports `status`, per-check detail, `provenance` (entity, relation, group with
quotes), `uncertainty` and `change_log`. Missing figures in the source, a pathway whose
direction is described only vaguely, or a compartment that the text never names all belong
in `uncertainty` with the sentence that caused the doubt. Partial results stay partial.

## Minimal synthetic example

    python /skills/weekly-skill/scripts/schematic.py render --spec /skills/weekly-skill/examples/minimal-spec.json \
        --out /tmp/example --source /skills/weekly-skill/examples/source-excerpt.md

`examples/minimal-spec.json` is a synthetic M1-polarisation pathway with one feedback loop
and two compartments. The output is an **illustrative example only**.

## If the extraction stalls

Do not leave `/app/output` empty. Run the built-in fallback, which derives a spec from
whatever the case input carries and marks the result `partial` with an explicit uncertainty
line:

    python /skills/weekly-skill/scripts/schematic.py auto --case /input/case.json --out /app/output

The fallback is reviewable, not authoritative: say in the reply that it is a partial draft.

## Implementation reference

[SBGNViz.js](https://github.com/iVis-at-Bilkent/sbgnviz.js) distinguishes
entities, processes, compartments and relation semantics. For each edge, add
`source_loc`, `rationale`, and `interpretation` (for example,
`observed`, `author-proposed`, or `inferred`). Explain why the exact source
sentence supports the arrow type and direction, including effects or conditions
that narrow the claim. An association stays an association. Feedback remains
directed in the editable output. A located quotation is a technical check.
