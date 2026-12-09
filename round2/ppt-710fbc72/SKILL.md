---
name: deck-template-fit-forge
description: Fit an academic deck to a supplied template and format contract (学术PPT模板与格式适配). Use when a case gives a template, a style guide or a formatting checklist — aspect ratio, theme colours, type scale, bullet rules, footer/evidence placement — and wants the deck rebuilt to satisfy it. Rebuilds from a spec, checks aspect, theme, minimum type size and bullet count against the contract, and reports every deviation instead of drifting.
---

# Deck template fit forge

Template adaption is a contract, not a mood board: aspect ratio, palette, type scale and
layout rules are checked, and the deck is rebuilt from the spec so each slide inherits them
instead of being nudged by hand.

## Competition execution

Read `/input/case.json`, `/input/task.md`, then the template material (a .pptx, a style
guide, or a checklist in the prompt). Work in `/app/work`, deliver to `/app/output`.
`result.json` keeps every `output_contract` key.

1. `python scripts/deck.py brief --case /input/case.json --material-dir /input`
2. Transcribe the contract into `deck_spec.json`:

       "deck": {"theme": "graphite", "aspect": "4:3", "duration_min": 12,
                "template": {"aspect": "4:3", "theme": "graphite", "min_body_pt": 14}}

   Then write `slides[]` with the content; body and title sizes come from the contract.
3. Build:

       python scripts/deck.py build --spec /app/work/deck_spec.json --out /app/output \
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

    python scripts/deck.py build --spec examples/deck-spec.json \
        --out /tmp/example --source examples/paper-excerpt.md

`examples/deck-spec.json` is a synthetic 4:3 deck matched to a graphite template contract.
The output is an **illustrative example only**.

## If the extraction stalls

Do not leave `/app/output` empty. Run the built-in fallback, which builds a deck from the
case's outline, or from verbatim source sentences when no outline exists, and marks the
result `partial`:

    python scripts/deck.py auto --case /input/case.json --out /app/output

The fallback is reviewable, not authoritative: say in the reply that it is a partial draft.

## Implementation reference

[pptx-automizer](https://github.com/singerla/pptx-automizer) uses the actual
template package as the basis for generation. Inspect the input using
`python scripts/native_pptx.py inspect TEMPLATE.pptx`. Set each slide's
`template_layout` to the exact inspected name, then use
`python scripts/native_pptx.py adapt TEMPLATE.pptx --spec deck_spec.json --out /app/output --case /input/case.json`.
Native placeholders receive title and body text and inherit the template
master. The result records the output's master/layout inventory and dimensions.
If native tools are absent, use the supplied office tools and disclose any
part of the template contract that could not be verified.
