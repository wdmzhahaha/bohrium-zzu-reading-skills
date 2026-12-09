---
name: talk-narrative-forge
description: Organise supplied material into an academic talk and deliver it as an editable .pptx (学术汇报内容组织). Use when a case asks for the content structure of a report — what goes on which slide, in what order, with what time budget and what each slide actually says. Produces an outline with a stated narrative arc, per-slide minutes that add up to the slot, speaker notes, and a real deck with rendered previews.
---

# Talk narrative forge

Content organisation is decided before any slide exists: one arc, one claim per slide, and
a minute budget that adds up. The deck is then a rendering of that plan.

## Competition execution

Read `/input/case.json`, `/input/task.md`, then the material. Work in `/app/work`, deliver
to `/app/output`. `result.json` keeps every `output_contract` key.

1. `python scripts/deck.py brief --case /input/case.json --material-dir /input`
2. Decide the arc first, in `deck_spec.json`:
   - `deck.duration_min` — the slot the case states;
   - each slide's `minutes` — so the sum matches the slot;
   - section `kicker` per slide — motivation / method / result / implication;
   - one sentence claim per slide, plus `evidence` and `notes`.
3. Build:

       python scripts/deck.py build --spec /app/work/deck_spec.json --out /app/output \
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

    python scripts/deck.py build --spec examples/deck-spec.json \
        --out /tmp/example --source examples/paper-excerpt.md

`examples/deck-spec.json` is a synthetic 12-minute plan. The output is an **illustrative
example only**.

## If the extraction stalls

Do not leave `/app/output` empty. Run the built-in fallback, which builds a deck from the
case's outline, or from verbatim source sentences when no outline exists, and marks the
result `partial`:

    python scripts/deck.py auto --case /input/case.json --out /app/output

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
