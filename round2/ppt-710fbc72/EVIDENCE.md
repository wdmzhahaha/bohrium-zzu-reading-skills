# Example-run evidence — ppt-710fbc72

These artefacts come from the synthetic example in `examples/`. They are **illustrative,
not official case results**: the platform supplies the real fixed cases at evaluation time.

## Commands actually run

```
    python scripts/deck.py build --spec examples/deck-spec.json --out /app/output --source <material>
```

## Checks reported by the tool for that run

| check | status | detail |
|---|---|---|
| `evidence_coverage` | pass | every content slide carries at least one evidence reference |
| `speaker_notes` | pass | every slide has speaker notes |
| `text_fit` | pass | bullets fit the body area at the declared size |
| `type_floor` | pass | body >= 14 pt, title >= 20 pt for projection |
| `evidence_provenance` | pass | every evidence line appears in the supplied material |
| `preview` | pass | 6 slide previews rendered |
| `template_compliance` | pass | deck matches the supplied template contract |

## Artefacts in this package

- `examples/expected/example-template-fit-preview-01.png` — 35716 bytes, sha256 207b24b52155
- `examples/expected/example-template-fit-preview.pdf` — 47139 bytes, sha256 af7f2b3a1f2d
- `examples/expected/example-template-fit.pptx` — 15794 bytes, sha256 2d1396f57b9b
- `examples/expected/result.json` — 4270 bytes, sha256 d6c709486550
- `scripts/deck.py` — 23492 bytes, sha256 eee27977f4e6

## Comparison protocol

The case's official whiteboard is supplied by the platform, so no baseline is fabricated
here. To reproduce a fair with/without comparison, run the same example spec twice — once
through the normal path and once with the checks disabled (`--naive` behaviour is the
one-column stacking used inside the layout tests) — and compare the check table above:
overlap, edge-collision and text-fit counts are the quality axis; the number of commands to
reach a passing table is the efficiency axis. Report both, never an invented score.

Status of this example run: `complete`.

