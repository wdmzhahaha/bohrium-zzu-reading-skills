---
name: academic-deck-forge
description: Generate and edit an editable academic .pptx from a slide spec (学术PPT生成与编辑). Use when a case wants a deck built from supplied material or an existing deck revised — change one slide's claim, bullets or notes and rebuild, keeping the same theme, type scale and evidence mapping. Produces a real OOXML .pptx plus rendered PNG/PDF previews, with a change log per edit.
---

# Academic deck forge

Slides come from a spec, so "编辑" is a spec edit plus a rebuild. Nothing is hand-drawn,
nothing is lost between revisions, and every slide keeps the claim → evidence → notes link.

## Competition execution

Read `/input/case.json`, `/input/task.md`, then the material (paper, outline, or an existing
deck under `/input`). Work in `/app/work`, deliver to `/app/output`. `result.json` keeps
every `output_contract` key.

1. `python scripts/deck.py brief --case /input/case.json --material-dir /input`
2. Write `deck_spec.json` (or copy the supplied deck's text into it): `deck` + `slides[]`,
   one claim per slide, `evidence` quotes verbatim, `notes` per slide.
3. Build:

       python scripts/deck.py build --spec /app/work/deck_spec.json --out /app/output \
           --case /input/case.json --source /input/<material files>

4. Revise without breaking style — each edit is appended to `change_log`:

       python scripts/deck.py edit --spec /app/work/deck_spec.json \
           --set "slide:2.title=Sharper claim" \
           --set "slide:2.bullets=first point|second point" \
           --set "slide:2.notes=new spoken line" --build --out /app/output

   `|` separates bullets or evidence items; `slide:<n>` is 1-based.

## Editing rules

- Edit the claim, the bullets, the notes or the kicker; layout, theme and type scale stay
  inherited from `deck`, so a revision does not drift into a new visual style.
- After an edit, re-read the printed checks: `text_fit` catches a bullet set that no longer
  fits, `evidence_provenance` catches a claim whose quote was not updated with it.
- When the case supplies an existing .pptx, extract its text and structure into
  `deck_spec.json` first, then rebuild; do not append slides to a file you cannot format.
- Keep the deck's `theme` name in the spec so the rebuild uses the same accent colours.

## Verification and honesty

`result.json` reports `status`, `checks`, `provenance` (per slide: claims, evidence, notes
length), `change_log` and `uncertainty`. Preview PNGs and the preview PDF are renders of the
same layout model as the .pptx. If the case's source numbers live only inside an image,
record that in `uncertainty` rather than approximating them.

## Minimal synthetic example

    python scripts/deck.py build --spec examples/deck-spec.json \
        --out /tmp/example --source examples/paper-excerpt.md

The example deck is synthetic and its follow-up edit is shown in `examples/edits.md`. Both
are **illustrative only**.

## If the extraction stalls

Do not leave `/app/output` empty. Run the built-in fallback, which builds a deck from the
case's outline, or from verbatim source sentences when no outline exists, and marks the
result `partial`:

    python scripts/deck.py auto --case /input/case.json --out /app/output

The fallback is reviewable, not authoritative: say in the reply that it is a partial draft.

## Implementation reference

[python-pptx](https://github.com/scanny/python-pptx) exposes the starting deck's
slides and shapes as editable objects. If the case supplies a starting PPTX,
use `python scripts/native_pptx.py inspect START.pptx`, then run
`python scripts/native_pptx.py edit START.pptx --spec edits.json --out /app/output --case /input/case.json`.
Supply `{"edits":[{"slide":2,"shape_id":3,"before":"exact original text","after":"revised text","evidence":"source locator"}]}`.
Use shape IDs and exact before text from inspection. Reopen the output and verify
the changed shape, slide order and retained layout. Render the actual edited
deck with the provided office renderer when the script has no installed renderer.
