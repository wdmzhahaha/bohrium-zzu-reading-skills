# Example-run evidence — challenge-9034312d

These artefacts come from the synthetic example in `examples/`. They are **illustrative,
not official case results**: the platform supplies the real fixed cases at evaluation time.

## Commands actually run

```
    python scripts/schematic.py render --spec examples/minimal-spec.json --out /app/output --source <material>
```

## Checks reported by the tool for that run

| check | status | detail |
|---|---|---|
| `label_provenance` | pass | all 6 labels appear verbatim in the supplied material |
| `relation_provenance` | pass | all relations carry a source quote |
| `legend_completeness` | pass | legend matches the 2 relation types actually drawn |
| `node_overlap` | pass | no node boxes overlap |
| `text_fit` | pass | all labels fit their boxes |
| `edge_collision` | pass | no relation line crosses an unrelated entity box |
| `editable_source` | pass | SVG keeps 6 entity groups and 11 text nodes; every label is selectable and regenerating from the spec re-renders the same layout |
| `export_svg` | pass | 4931 bytes |
| `export_png` | pass | 1889x1062 px at 300 dpi (expected width 1890 px, 160.0 mm) |
| `export_pdf` | pass | 21829 bytes; TrueType fonts embedded (selectable text) |

## Artefacts in this package

- `examples/expected/example-apparatus-route.pdf` — 21829 bytes, sha256 507ca0c99651
- `examples/expected/example-apparatus-route.png` — 77726 bytes, sha256 a4f4833b7e23
- `examples/expected/example-apparatus-route.svg` — 4931 bytes, sha256 a14631c354b7
- `examples/expected/result.json` — 4474 bytes, sha256 9b5c58f4f300
- `scripts/schematic.py` — 80702 bytes, sha256 9007ba40de9c

## Comparison protocol

The case's official whiteboard is supplied by the platform, so no baseline is fabricated
here. To reproduce a fair with/without comparison, run the same example spec twice — once
through the normal path and once with the checks disabled (`--naive` behaviour is the
one-column stacking used inside the layout tests) — and compare the check table above:
overlap, edge-collision and text-fit counts are the quality axis; the number of commands to
reach a passing table is the efficiency axis. Report both, never an invented score.

Status of this example run: `complete`.

