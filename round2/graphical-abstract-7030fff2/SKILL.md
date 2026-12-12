---
name: graphical-abstract-forge
description: "Create or revise a single-page graphical abstract (图形摘要) from the actual paper and data. Use for an editable figure with a research question, method, principal result and qualified conclusion, including matched comparisons, mechanism diagrams and source-preserving SVG edits. Produce evidence, real exports and a change record."
---

# Graphical abstract forge

Read /input/case.json and the task description first. Use the exact case_id, filenames,
size, language and output_contract. Inspect the materials recursively including
captions, tables and any supplied original artwork. Work in /app/work. Save an
early usable draft, then inspect and revise it. Deliver the final version under
/app/output with result.json. Never use the examples as evidence.

    S=/skills/weekly-skill
    python "$S/scripts/schematic.py" brief --case /input/case.json --material-dir /input

Use the actual material paths. Check the full passages, not just brief excerpts.
Pick the one result that answers the research question. Identify the reference arm,
denominator, conditions, units and limits. Keep inference separate from measurement.
Plan a visible reading order. Put secondary qualifications in a caption when allowed.
Preserve the supplied illustration and edit it locally if requested.

## Choose the route from the material

1. A matched quantitative result from a table fits the comparison layout below.
2. For directed relations, structures or a non-tabular summary use the node layout.
3. For a change to an existing vector drawing start with the SVG edit route.
4. If a case needs another geometry (e.g. microscopic structure, a required
   multi-panel arrangement or uncertainty intervals), author a dedicated SVG or
   plotting script from the material and apply the same evidence and export checks.
   Do not force a source into an incompatible example.

## Comparison layout

Inspect examples/comparison.json. Create a new spec. Set figure.width_mm, height_mm,
dpi and name. Use claims with roles question, approach, result and takeaway. Each
has label (in the requested language), a verbatim source quote, source_file and
source_loc. The result label names the metric. Values are drawn directly from
the table. Keep the takeaway within the measured period and population.

In comparison give the input file basename, group, value and unit column names,
an order list of 2–4 exact group names and the focus group. Use where to select
a single time, treatment or other shared condition by exact column value. Include
group_quotes keyed by group for an independent check when the paper reports
these values. Use short excerpts that bind each arm to a single amount. If the
source table needs reshaping, retain the original, transformation code and original
row identifiers. Never infer a missing unit or collapse replicates by taking one.

    python "$S/scripts/schematic.py" render --spec /app/work/figure_spec.json --case /input/case.json --out /app/output --source /input/paper.pdf /input/measurements.csv

The same arguments with check instead of render and without --out validate
the table selection and source phrases. Use long-format UTF-8 CSV/TSV, one
nonnegative raw value per selected group. Percentages use 0–100. Other units use
zero to the maximum selected value. Track widths share this range. Direct labels
show values without relying on colour. Use only comparable quantities. Resolve
missing or repeated groups, differing units and competing denominators first.
Review the source line, colour, SVG id and length_mm in result.comparison.
Read group_quotes manually for group identity, especially when a sentence has
multiple values. Uncommon units or equivalent spellings may require review.

## Node layout

Use examples/minimal-spec.json for syntax. Set figure.kind to graphical_abstract.
Start with 4–6 concise nodes, one focal result, and a single reading direction.
Give each node an id, label, role, short heading, source and source_loc. Prefer
roles question, approach, result and takeaway, plus baseline when applicable.
Use emphasis on the key observation. Supply exact quotes per edge and group.
Use sequence only for order, association for non-causal connections, inhibition
for negative regulation and activation only when the evidence supports it.
Use groups[].contains for real boundaries. Omit decoration and unused legends.
Use stage integers for explicit horizontal ranks. Inspect arrowheads and units.

    python "$S/scripts/schematic.py" render --spec /app/work/figure_spec.json --case /input/case.json --out /app/output --source /input/paper.pdf

Add --tiff when requested. For a selected change to this spec, use a fresh output
folder. Use --set repeatedly for the claim and its updated evidence.

    python "$S/scripts/schematic.py" edit --spec /app/work/original.json --set "node:target.label=corrected label" --out-spec /app/work/revised.json --render --out /app/output --case /input/case.json --source /input/paper.pdf

The edit command keeps a parent digest and writes a new spec. Re-rendering may move
nodes. For unchanged geometry edit the supplied vector directly. If extraction
stalls, use schematic.py auto --case /input/case.json --out /app/output for a
draft. Check all scientific links yourself and retain partial status for gaps.

## Source-preserving SVG edit

Inspect the actual XML and enumerate text slots including nested tspans.

    python "$S/scripts/svg_edit.py" /input/original.svg

Create /app/work/edits.json with only requested operations. For example

    {"edits":[{"slot":"text-1.1","before":"old","after":"new","reason":"verified correction"}],"attributes":[{"id":"sample","attribute":"fill","before":"#334455","after":"#006951"}],"dpi":300}

    python "$S/scripts/svg_edit.py" /input/original.svg --spec /app/work/edits.json --out /app/output --case /input/case.json

Use stable IDs for existing explicit fill, stroke, stroke-width or numeric geometry
attributes. Check CSS, connectors and clipping at print size. Use self-contained
SVG. Preserve relative assets separately if present. A changed source hash or
starting value requires reinspection. Original bytes, revised SVG, edits.json
and available exports are kept. The saved edit spec can be replayed on the same
original. Inspect the visual result before resolving partial status. If a source
is raster only, keep the original and separate editable annotations. Disclose
any image content that remains raster.

## Delivery

- Reopen SVG, PNG and PDF. Check text selection, crop, glyphs, dimensions, legend,
  colour contrast in grayscale and the 320 px thumbnail. If type is too small,
  shorten labels, reflow and render again. Respect explicit dimensions. For a
  comparison without requested dimensions start at 120 × 84 mm and 300 dpi.
- Check result.json against every requested output_contract field, its type and
  actual file. Supply case-specific values in spec.contract_values. Include
  source locations, uncertainty, change_log, file versions and any manual checks
  actually performed. If names change, update the manifest and verify paths.
  Unresolved scientific or export issues require partial status.
- claim_map locates evidence by PDF page or text line window and flags common
  numeric unit conflicts. A quote match cannot establish direction, identity,
  negation or statistical significance. Group names and interpretations still
  require review. Run the same inputs again after edits, including the source.
- Python 3.9+, Matplotlib and Pillow support drawing and previews. PDF extraction
  uses the packaged fallback and available local readers. SVG edits try Inkscape,
  CairoSVG and PyMuPDF in order. A missing renderer requires a local conversion
  and inspection. No network setup is required. For scans use provided OCR and
  compare each number against the image. Document missing material separately.

## Synthetic smoke tests

    python "$S/scripts/schematic.py" render --spec "$S/examples/comparison.json" --source "$S/examples/source-excerpt.md" "$S/examples/comparison.csv" --out /tmp/demo-table
    python "$S/scripts/schematic.py" render --spec "$S/examples/minimal-spec.json" --source "$S/examples/source-excerpt.md" --out /tmp/demo-graph

See EVIDENCE.md for illustrative output and regression probes. The workflow
uses the separation of composition and editable output discussed in
[AutoFigure-Edit](https://github.com/ResearAI/AutoFigure-Edit).
