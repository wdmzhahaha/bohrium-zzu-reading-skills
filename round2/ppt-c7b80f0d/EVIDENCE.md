# Example-run evidence — ppt-c7b80f0d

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

## Artefacts in this package

- `examples/expected/example-paper-to-deck-preview-01.png` — 41021 bytes, sha256 46d510446ab3
- `examples/expected/example-paper-to-deck-preview.pdf` — 47260 bytes, sha256 085b4eb16892
- `examples/expected/example-paper-to-deck.pptx` — 15809 bytes, sha256 f615079e58b7
- `examples/expected/result.json` — 4131 bytes, sha256 94727d4ca336
- `scripts/deck.py` — 23492 bytes, sha256 eee27977f4e6

## Comparison protocol

The case's official whiteboard is supplied by the platform, so no baseline is fabricated
here. To reproduce a fair with/without comparison, run the same example spec twice — once
through the normal path and once with the checks disabled (`--naive` behaviour is the
one-column stacking used inside the layout tests) — and compare the check table above:
overlap, edge-collision and text-fit counts are the quality axis; the number of commands to
reach a passing table is the efficiency axis. Report both, never an invented score.

Status of this example run: `complete`.

