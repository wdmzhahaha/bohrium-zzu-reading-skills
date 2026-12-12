---
name: deck-template-fit-forge
description: "Fit an academic deck to a supplied template and format contract (学术PPT模板与格式适配). Use when a case gives a template, a style guide or a formatting checklist — aspect ratio, theme colours, type scale, bullet rules, footer/evidence placement — and wants the deck rebuilt to satisfy it. Rebuilds from a spec, checks aspect, theme, minimum type size and bullet count against the contract, and reports every deviation instead of drifting."
---

# Deck template fit forge

Template adaption is a contract, not a mood board: aspect ratio, palette, type scale and
layout rules are checked, and the deck is rebuilt from the spec so each slide inherits them
instead of being nudged by hand.

## Delivery priorities

Inspect the template before building. Select zero-based master_index and layout_index for repeated layout names, template_layout for its name, and body_index and image_index using actual placeholder IDs. Separate image regions preserve text width. Use title_size and body_size only when prescribed. Inspect all pages after export.
Use slide fields transition and caveat (strings) and qa (list of objects with question,
answer and locator). These go into actual notes and a timed speaker_guide.md. Check
presentation_plan.json for unmatched measurements from common units and missing sources.
For native template slides use verified images where needed. Never substitute a path
string for an actual figure. Check the saved presentation visually before delivery.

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

### Choose the route before building

For an original PPTX or a master-based template, use python-pptx and the native path first.
Replace the example paths with the actual files. Inspect it with
    python /skills/weekly-skill/scripts/native_pptx.py inspect /input/original.pptx
For local edits, use the inspected IDs and exact original text, e.g.
{"edits":[{"slide":2,"shape_id":3,"before":"old text","after":"new text","evidence":"locator"}]}.
Run
    python /skills/weekly-skill/scripts/native_pptx.py edit /input/original.pptx --spec /app/work/edits.json --case /input/case.json --out /app/output
For new slides on the actual master, set each slide's template_layout to an inspected
layout name with title and body placeholders. Provide image and image_source only for
verified original figure crops, with an absolute local image path and source locator.
    python /skills/weekly-skill/scripts/native_pptx.py adapt /input/template.pptx --spec /app/work/deck_spec.json --case /input/case.json --source /input/paper.pdf --out /app/output
If adapting an existing talk to a second template, map each original page to the target
layout and account for every retained figure, note, table and requested change.
The generic deck.py build route below creates a new presentation. Use it for cases
without a master requirement. If native dependencies are absent, use available office
tools or edit a working copy of the OOXML package; disclose any unverified inheritance.
Render the actual PPTX with LibreOffice or the supplied Office tool. Inspect every page
and verify that slide order, notes and editable objects survive reopening. A fallback
layout preview requires this additional check. Review presentation_plan.json against
each original page or figure. Use short exact evidence and separate evidence_locs.
For timed talks set deck.duration_min, audience and each slide's minutes, transition
and qa (question, bounded answer, supporting locator). Check the total time and the
requested page count. Put original quotes in notes when a full citation would crowd
the slide. Account for any unresolved scientific limitation explicitly.

## Generate from a new specification

Read `/input/case.json`, `/input/task.md`, then the template material (a .pptx, a style
guide, or a checklist in the prompt). Work in `/app/work`, deliver to `/app/output`.
`result.json` keeps every `output_contract` key.

1. `python /skills/weekly-skill/scripts/deck.py brief --case /input/case.json --material-dir /input`
2. Transcribe the contract into `deck_spec.json`:

       "deck": {"theme": "graphite", "aspect": "4:3", "duration_min": 12,
                "template": {"aspect": "4:3", "theme": "graphite", "min_body_pt": 14}}

   Then write `slides[]` with the content; body and title sizes come from the contract.
3. Build:

       python /skills/weekly-skill/scripts/deck.py build --spec /app/work/deck_spec.json --out /app/output \
           --case /input/case.json --source /input/<template and content files>

   `template_compliance` fails when the aspect, theme name or minimum body size drifts from
   the contract.

## Formatting rules that decide the score

- Aspect ratio is structural: 4:3 changes the whole layout, so set it before writing slides.
- Theme tokens are the only source of accent colour; a hard-coded colour is a deviation the
  check cannot see, so do not add one.
- Body >= 14 pt (18 pt preferred), title >= 20 pt; a template that demands larger type wins
  over readability preferences.
- Bullet count and footer placement come from the template, not from taste; the evidence
  line stays in the footer band.
- When the template provides its own master, mirror its fields (title position, accent rule)
  in the spec rather than inventing a look.
- Keep the deck's `theme` name in the spec so a rebuild reproduces the same palette.

## Verification and honesty

`result.json` reports `status`, `checks` (with `template_compliance`, `type_floor`,
`text_fit`), `provenance`, `uncertainty` and `change_log`. If the template is a screenshot or
a PDF that cannot be parsed into values, transcribe what is legible and list the ambiguous
points in `uncertainty` instead of guessing a font or a colour.

## Minimal synthetic example

    python /skills/weekly-skill/scripts/deck.py build --spec /skills/weekly-skill/examples/deck-spec.json \
        --out /tmp/example --source /skills/weekly-skill/examples/paper-excerpt.md

`examples/deck-spec.json` is a synthetic 4:3 deck matched to a graphite template contract.
The output is an **illustrative example only**.

## If the extraction stalls

Do not leave `/app/output` empty. Run the built-in fallback, which builds a deck from the
case's outline, or from verbatim source sentences when no outline exists, and marks the
result `partial`:

    python /skills/weekly-skill/scripts/deck.py auto --case /input/case.json --out /app/output

The fallback is reviewable, not authoritative: say in the reply that it is a partial draft.

## Implementation reference

[pptx-automizer](https://github.com/singerla/pptx-automizer) uses the actual
template package as the basis for generation. Inspect the input using
`python /skills/weekly-skill/scripts/native_pptx.py inspect TEMPLATE.pptx`. Set each slide's
`template_layout` to the exact inspected name, then use
`python /skills/weekly-skill/scripts/native_pptx.py adapt TEMPLATE.pptx --spec deck_spec.json --out /app/output --case /input/case.json`.
Native placeholders receive title and body text and inherit the template
master. The result records the output's master/layout inventory and dimensions.
If native tools are absent, use the supplied office tools and disclose any
part of the template contract that could not be verified.

