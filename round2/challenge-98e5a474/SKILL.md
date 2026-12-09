---
name: source-bound-schematic-forge
description: Build provenance-checked, still-editable scientific schematics (科研示意图生成与编辑) from supplied paper material. Use when a case asks for a relationship schematic, mechanism/workflow diagram, pathway figure, apparatus route or data-linked chart that must ship as an editable source plus a journal-ready export. Extracts entities, typed relations and groups from the actual source, records one quote per element, renders layered SVG with real text nodes plus PNG/PDF, and blocks invented labels, broken legends and non-editable output.
---

# Source-bound schematic forge

Turn source material into a figure a reviewer can audit: every entity and arrow carries a
quote, the layout is generated from a spec (so one label edits without redrawing the
whole figure), and the export set is checked before it ships.

## Competition execution

Read `/input/case.json` and `/input/task.md` first, then open the actual materials under
`/input`. Use `/app/work` for intermediate specs. Write deliverables to `/app/output`,
including `result.json` whose `output_contract` block keeps **every key of the original
contract** with its original type. Never invent entities, values or page numbers that the
material does not contain; record anything unresolved in `uncertainty`.

Order of work, per case:

1. `python scripts/schematic.py brief --case /input/case.json --material-dir /input`
   lists the contract keys, the material files and an excerpt of their text. Read the
   full material, not just the excerpt.
2. Extract the figure's inventory into `figure_spec.json` (schema in
   `templates/spec_schema.json`): entities with `id`/`label`/`kind`, relations with
   `from`/`to`/`type`, optional `groups`, `legend` and `data` rows. Give every entity and
   every relation a **verbatim** `source` quote and a `source_loc`. Figure out direction
   and hierarchy from the sentence, not from the visual template: activation vs
   inhibition, upstream vs downstream, containment vs sibling.
3. Render and validate in one step:

       python scripts/schematic.py render --spec /app/work/figure_spec.json \
           --out /app/output --case /input/case.json --source /input/<material files>

   This writes `<name>.svg` (layered, one `<g id="node-…">` per entity, every label a
   `<text>`), `<name>.png` at the spec `dpi`, `<name>.pdf` with embedded TrueType fonts,
   `figure_spec.json`, and `result.json`.
4. Read the printed `checks`. `fail` on `legend_completeness` or `node_overlap` means the
   figure is wrong, not merely ugly: add the missing legend entry or give the crowded
   layer a wider canvas (`figure.width_mm`) and re-render.
5. Editing an existing figure is a spec edit plus a re-render, never a redraw:

       python scripts/schematic.py edit --spec /app/work/figure_spec.json \
           --set "node:n3.label=TNF-α" --render --out /app/output --case /input/case.json

   The edit is appended to `change_log` in `result.json`.

## Spec rules that decide the score

- `label` is drawn verbatim. If the material says `NF-kB` and the figure needs `NF-κB`,
  that is a spelling variant, not a new entity; the provenance check accepts Greek
  symbols, spelled-out names and ASCII lookalikes as the same token.
- `type` drives the arrowhead: `activation`/`promotion`/`transport`/`sequence`/`flow`
  arrow, `inhibition`/`repression` blunt bar, `binding` filled dot, `association` dashed
  line, `containment`/`membership` dashed enclosure. Use the type the source states; do
  not draw an arrow where the source only says "associated".
- `group` on a node and `groups[].contains` must agree. A group is a module/compartment,
  not a second copy of a node.
- `legend` must list exactly the relation types drawn; the check fails when a drawn type
  is missing from the legend.
- `data` rows feed the same layout; when a chart case supplies values, keep the unit and
  the source row so a data change can be traced to the redraw.
- Canvas: `width_mm` is the printed width (single column 85, 1.5 column 120, double 180).
  `dpi` 300 for review, 600 for line art submission.

## Verification and honesty

`result.json` reports `status` as `complete`, `partial` or `needs_review` from the checks,
plus `provenance` (one row per entity, relation and group), `uncertainty`, `change_log`
and `sources`. A missing material, an unreadable PDF, or a font that cannot render CJK
must appear in `uncertainty` with what a reviewer should inspect — never silently drop a
label or fabricate a value. If matplotlib is absent, the SVG is still written and the
result is marked `partial` instead of claiming a raster export.

## Minimal synthetic example

    python scripts/schematic.py render --spec examples/minimal-spec.json \
        --out /tmp/example --source examples/source-excerpt.md

`examples/source-excerpt.md` is a synthetic paragraph and `examples/minimal-spec.json` a
9-entity, 9-relation M1-polarisation schematic. The output in this folder is an
**illustrative example only**; it is not a competition case result.

## If the extraction stalls

Do not leave `/app/output` empty. Run the built-in fallback, which derives a spec from
whatever the case input carries and marks the result `partial` with an explicit uncertainty
line:

    python scripts/schematic.py auto --case /input/case.json --out /app/output

The fallback is reviewable, not authoritative: say in the reply that it is a partial draft.

## Implementation reference

[ELK](https://github.com/kieler/elkjs) separates directed layering, ports and routing.
Use integer node `stage` only when the source fixes a rank. The renderer layers the
forward graph around feedback edges while retaining their original arrow direction.
Specify concise relationship labels and use stable IDs to exercise the editable
source path. Example: `--set "node:n1.label=New label"`. Update the evidence for a
changed scientific claim. Inspect the actual SVG and its PDF export after the edit.
