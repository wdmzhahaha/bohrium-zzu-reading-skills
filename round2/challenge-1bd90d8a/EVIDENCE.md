# Example-run evidence — challenge-1bd90d8a

These artefacts come from the synthetic example in `examples/`. They are **illustrative,
not official case results**: the platform supplies the real fixed cases at evaluation time.

## Commands actually run

```
    python scripts/schematic.py render --spec examples/chart-spec.json --out /app/output --source <material>
```

## Checks reported by the tool for that run

| check | status | detail |
|---|---|---|
| `value_provenance` | pass | every category label appears in the supplied material |
| `unit_consistency` | pass | all rows share one unit |
| `legend_data_map` | pass | 3 categories x 2 series rendered from the data table; every bar is one row |
| `bar_label_match` | pass | value labels are generated from the same numbers as the bar heights (1 decimals) |
| `export_svg` | pass | 3389 bytes |
| `export_png` | pass | 1417x944 px at 300 dpi (expected width 1417 px, 120.0 mm) |
| `export_pdf` | pass | 19705 bytes; TrueType fonts embedded (selectable text) |

## Artefacts in this package

- `examples/expected/example-expression-chart.pdf` — 19705 bytes, sha256 7d9039cfe3d5
- `examples/expected/example-expression-chart.png` — 35032 bytes, sha256 ef0739c153f6
- `examples/expected/example-expression-chart.svg` — 3389 bytes, sha256 735eb3a7346d
- `examples/expected/result.json` — 2244 bytes, sha256 bd516421d590
- `scripts/schematic.py` — 80702 bytes, sha256 9007ba40de9c

## Comparison protocol

The case's official whiteboard is supplied by the platform, so no baseline is fabricated
here. To reproduce a fair with/without comparison, run the same example spec twice — once
through the normal path and once with the checks disabled (`--naive` behaviour is the
one-column stacking used inside the layout tests) — and compare the check table above:
overlap, edge-collision and text-fit counts are the quality axis; the number of commands to
reach a passing table is the efficiency axis. Report both, never an invented score.

Status of this example run: `complete`.

