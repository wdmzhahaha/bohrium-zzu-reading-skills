---
name: talk-narrative-forge
description: "Organise supplied material into an academic talk and deliver it as an editable .pptx (学术汇报内容组织). Use when a case asks for the content structure of a report — what goes on which slide, in what order, with what time budget and what each slide actually says. Produces an outline with a stated narrative arc, per-slide minutes that add up to the slot, speaker notes, and a real deck with rendered previews."
---

# Talk narrative forge

Content organisation is decided before any slide exists: one arc, one claim per slide, and
a minute budget that adds up. The deck is then a rendering of that plan.

## Delivery priorities

Set deck.rehearsal=true, deck.objective and audience. Give every nonfinal slide a transition. Include a focused question with answer and source locator plus a caveat for the main uncertainty. Read speaker_guide.md with a timer. Estimated reading time assumes 240 Chinese characters or 150 English words per minute and excludes discussion.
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

Read `/input/case.json`, `/input/task.md`, then the material. Work in `/app/work`, deliver
to `/app/output`. `result.json` keeps every `output_contract` key.

1. `python /skills/weekly-skill/scripts/deck.py brief --case /input/case.json --material-dir /input`
2. Decide the arc first, in `deck_spec.json`:
   - `deck.duration_min` — the slot the case states;
   - each slide's `minutes` — so the sum matches the slot;
   - section `kicker` per slide — motivation / method / result / implication;
   - one sentence claim per slide, plus `evidence` and `notes`.
3. Build:

       python /skills/weekly-skill/scripts/deck.py build --spec /app/work/deck_spec.json --out /app/output \
           --case /input/case.json --source /input/<material files>

   `time_budget` passes when the planned minutes are within one minute of the slot.

## Organisation rules that decide the score

- The opening slide states the question, not the paper title alone; the closing slide states
  the takeaway with the number that supports it.
- Order by argument, not by the source's section order. Background earns a slide only if a
  listener needs it to understand the result.
- Budget time by importance: motivation 10-15%, results 50-60%, method only what the
  audience must know to trust the result.
- Six bullets is the ceiling; a slide that needs more is two slides or a figure.
- Every content slide carries `evidence`; every slide carries `notes` — the notes are the
  actual sentences to say, not a summary of the bullet.
- A section opener is a slide with a claim, not a bare divider.

## Verification and honesty

`result.json` reports `status`, `checks` (including `time_budget`, `speaker_notes`,
`evidence_coverage`), `provenance` per slide, `uncertainty` and `change_log`. If the case
gives no slot length, state the assumed duration in `uncertainty` rather than inventing one.
If the material has no result section, plan the talk around what exists and say what is
missing.

## Minimal synthetic example

    python /skills/weekly-skill/scripts/deck.py build --spec /skills/weekly-skill/examples/deck-spec.json \
        --out /tmp/example --source /skills/weekly-skill/examples/paper-excerpt.md

`examples/deck-spec.json` is a synthetic 12-minute plan. The output is an **illustrative
example only**.

## If the extraction stalls

Do not leave `/app/output` empty. Run the built-in fallback, which builds a deck from the
case's outline, or from verbatim source sentences when no outline exists, and marks the
result `partial`:

    python /skills/weekly-skill/scripts/deck.py auto --case /input/case.json --out /app/output

The fallback is reviewable, not authoritative: say in the reply that it is a partial draft.

## Implementation reference

[Paper2Slides](https://github.com/baharayazi/Paper2Slides) plans slide claims
before grounding individual slides in source figures and writing notes.
Use `evidence_locs` and exact quotations per slide. Map each page to a function
such as question, approach, result, limitation or takeaway. Put the result
before any optional background that is unnecessary to interpret it.
Set the supplied audience, slide count, and `duration_min`, and record
per-slide `minutes`. Use the notes for transitions and scope caveats instead
of duplicating on-slide text.
