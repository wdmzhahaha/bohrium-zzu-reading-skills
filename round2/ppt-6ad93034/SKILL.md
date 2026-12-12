---
name: academic-deck-forge
description: "Generate and edit an editable academic .pptx from a slide spec (学术PPT生成与编辑). Use when a case wants a deck built from supplied material or an existing deck revised — change one slide's claim, bullets or notes and rebuild, keeping the same theme, type scale and evidence mapping. Produces a real OOXML .pptx plus rendered PNG/PDF previews, with a change log per edit."
---

# Academic deck forge

Slides come from a spec, so "编辑" is a spec edit plus a rebuild. Nothing is hand-drawn,
nothing is lost between revisions, and every slide keeps the claim → evidence → notes link.

## Delivery priorities

Use native_pptx.py edit for a text correction. Keep paragraph count constant. Unchanged words retain their runs. Check template.page_diff after reopening, including every unrequested page. Complex fields and structural changes require separate handling.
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

Read `/input/case.json`, `/input/task.md`, then the material (paper, outline, or an existing
deck under `/input`). Work in `/app/work`, deliver to `/app/output`. `result.json` keeps
every `output_contract` key.

1. `python /skills/weekly-skill/scripts/deck.py brief --case /input/case.json --material-dir /input`
2. Write `deck_spec.json` (or copy the supplied deck's text into it): `deck` + `slides[]`,
   one claim per slide, `evidence` quotes verbatim, `notes` per slide.
3. Build:

       python /skills/weekly-skill/scripts/deck.py build --spec /app/work/deck_spec.json --out /app/output \
           --case /input/case.json --source /input/<material files>

4. Revise without breaking style — each edit is appended to `change_log`:

       python /skills/weekly-skill/scripts/deck.py edit --spec /app/work/deck_spec.json \
           --set "slide:2.title=Sharper claim" \
           --set "slide:2.bullets=first point|second point" \
           --set "slide:2.notes=new spoken line" --build --out /app/output

   `|` separates bullets or evidence items; `slide:<n>` is 1-based.


## Editing rules

- Edit the claim, the bullets, the notes or the kicker; layout, theme and type scale stay
  inherited from `deck`, so a revision does not drift into a new visual style.
- After an edit, re-read the printed checks: `text_fit` catches a bullet set that no longer
  fits, `evidence_provenance` catches a claim whose quote was not updated with it.
- Keep the deck's `theme` name in the spec so the rebuild uses the same accent colours.

## Verification and honesty

`result.json` reports `status`, `checks`, `provenance` (per slide: claims, evidence, notes
length), `change_log` and `uncertainty`. Preview PNGs and the preview PDF are renders of the
same layout model as the .pptx. If the case's source numbers live only inside an image,
record that in `uncertainty` rather than approximating them.

## Minimal synthetic example

    python /skills/weekly-skill/scripts/deck.py build --spec /skills/weekly-skill/examples/deck-spec.json \
        --out /tmp/example --source /skills/weekly-skill/examples/paper-excerpt.md

The example deck is synthetic and its follow-up edit is shown in `examples/edits.md`. Both
are **illustrative only**.

## If the extraction stalls

Do not leave `/app/output` empty. Run the built-in fallback, which builds a deck from the
case's outline, or from verbatim source sentences when no outline exists, and marks the
result `partial`:

    python /skills/weekly-skill/scripts/deck.py auto --case /input/case.json --out /app/output

The fallback is reviewable, not authoritative: say in the reply that it is a partial draft.

## Implementation reference

[python-pptx](https://github.com/scanny/python-pptx) exposes the starting deck's
slides and shapes as editable objects. If the case supplies a starting PPTX,
use `python /skills/weekly-skill/scripts/native_pptx.py inspect START.pptx`, then run
`python /skills/weekly-skill/scripts/native_pptx.py edit START.pptx --spec edits.json --out /app/output --case /input/case.json`.
Supply `{"edits":[{"slide":2,"shape_id":3,"before":"exact original text","after":"revised text","evidence":"source locator"}]}`.
Use shape IDs and exact before text from inspection. Reopen the output and verify
the changed shape, slide order and retained layout. Render the actual edited
deck with the provided office renderer when the script has no installed renderer.
