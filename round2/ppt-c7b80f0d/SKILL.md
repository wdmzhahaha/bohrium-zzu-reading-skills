---
name: paper-to-deck-forge
description: "Turn a supplied paper into an editable, evidence-mapped academic deck (论文转学术PPT). Use when a case asks for a talk built from a paper PDF: a claim-per-slide structure, numbers with units taken from the paper, one evidence quote per content slide, speaker notes for each slide, and a real .pptx plus rendered previews. Never invents results the paper does not report; unresolved claims go to uncertainty."
---

# Paper to deck forge

The deck is generated from a JSON spec, so every slide is a claim, every claim points at a
quote, and the .pptx is rebuilt from the spec rather than hand-patched. That is what makes
"evidence mapping" and "follow-up edits" cheap.

## Delivery priorities

Use a located verbatim quote for each displayed measurement, comparator and time point. Add caveat for limits of inference and image_source for every figure. Inspect unmatched_measurements after building. A matching number does not prove that the population, direction or denominator is right.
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

Read `/input/case.json`, `/input/task.md`, then the actual paper under `/input`. Work in
`/app/work`, deliver to `/app/output`. `result.json` keeps every `output_contract` key.

1. `python /skills/weekly-skill/scripts/deck.py brief --case /input/case.json --material-dir /input` prints the
   contract, the material list and an excerpt. Read the whole paper, including tables and
   captions.
2. Write `deck_spec.json`: `deck` (title, subtitle, author, theme) and `slides[]`. Each
   content slide is one sentence claim, 2-4 bullets, at least one `evidence` quote copied
   **verbatim from the paper**, and `notes` for the speaker.
3. Build:

       python /skills/weekly-skill/scripts/deck.py build --spec /app/work/deck_spec.json --out /app/output \
           --case /input/case.json --source /input/<paper files>

   Writes `<name>.pptx`, per-slide PNG previews, a preview PDF, `deck_spec.json` and
   `result.json`.
4. Editing an existing deck is a spec edit plus a rebuild:

       python /skills/weekly-skill/scripts/deck.py edit --spec /app/work/deck_spec.json \
           --set "slide:3.title=New claim" --set "slide:3.bullets=A|B" --build --out /app/output

## Talk rules that decide the score

- One claim per slide, written as a sentence, not a topic label ("Selectivity holds for
  100 h", not "Stability").
- Numbers keep the paper's unit and precision; a value the paper does not state is omitted.
- Evidence is verbatim: paraphrase in the bullet, quote in `evidence`. The check reports an
  evidence line that cannot be found in the material.
- Notes carry the sentence you would actually say, 1-3 lines; they are part of the
  deliverable, not decoration.
- Bullets: at most 6 per slide, body >= 14 pt (18 pt preferred), title >= 20 pt.
- The title slide's first bullet is the venue/session, the second is presenter and date.
- Build the talk order from the argument (motivation → result → support → takeaway), not
  from the paper's section order; a paper's methods section rarely belongs third.

## Verification and honesty

`result.json` reports `status`, per-check detail, `provenance` (one row per slide with its
claims and evidence), `uncertainty` and `change_log`. If a figure's numbers exist only in
an image, say so in `uncertainty` instead of reading them off approximately. Preview files
are real renders of the same layout model; they are not screenshots of PowerPoint.

## Minimal synthetic example

    python /skills/weekly-skill/scripts/deck.py build --spec /skills/weekly-skill/examples/deck-spec.json \
        --out /tmp/example --source /skills/weekly-skill/examples/paper-excerpt.md

`examples/deck-spec.json` is a synthetic five-slide deck over a four-sentence abstract. The
output is an **illustrative example only**.

## If the extraction stalls

Do not leave `/app/output` empty. Run the built-in fallback, which builds a deck from the
case's outline, or from verbatim source sentences when no outline exists, and marks the
result `partial`:

    python /skills/weekly-skill/scripts/deck.py auto --case /input/case.json --out /app/output

The fallback is reviewable, not authoritative: say in the reply that it is a partial draft.

## Implementation reference

[Paper2Slides](https://github.com/HKUDS/Paper2Slides) separates paper reading,
evidence selection, presentation planning, and generation. Start with `brief`
and inspect the page-indexed source. Build an evidence inventory before writing
slide text. Assign results to the strongest figure or table, report the
comparison and units separately from interpretation, and give limitations a
distinct slide when the case permits. Record `evidence_locs` alongside short
exact `evidence` quotations. When the case supplies an editable PPTX template,
inspect and fill native placeholders using `scripts/native_pptx.py`.

