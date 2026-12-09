# Example-run evidence — graphical-abstract-7030fff2

These artefacts come from the synthetic example in `examples/`. They are **illustrative,
not official case results**: the platform supplies the real fixed cases at evaluation time.

## Commands actually run

```
    python scripts/schematic.py render --spec examples/minimal-spec.json --out /app/output --source <material>
```

## Checks reported by the tool for that run

| check | status | detail |
|---|---|---|
| `label_provenance` | pass | all 5 labels appear verbatim in the supplied material |
| `relation_provenance` | pass | all relations carry a source quote |
| `legend_completeness` | pass | legend matches the 3 relation types actually drawn |
| `node_overlap` | pass | no node boxes overlap |
| `text_fit` | pass | all labels fit their boxes |
| `edge_collision` | pass | no relation line crosses an unrelated entity box |
| `editable_source` | pass | SVG keeps 5 entity groups and 5 text nodes; every label is selectable and regenerating from the spec re-renders the same layout |
| `export_svg` | pass | 4011 bytes |
| `export_png` | pass | 1417x1133 px at 300 dpi (expected width 1417 px, 120.0 mm) |
| `export_pdf` | pass | 22271 bytes; TrueType fonts embedded (selectable text) |

## Artefacts in this package

- `examples/expected/example-graphical-abstract.pdf` — 22271 bytes, sha256 102ab3081142
- `examples/expected/example-graphical-abstract.png` — 60343 bytes, sha256 58cfa5f986e8
- `examples/expected/example-graphical-abstract.svg` — 4011 bytes, sha256 7020df43d8d3
- `examples/expected/result.json` — 4221 bytes, sha256 10924c676a05
- `scripts/schematic.py` — 80702 bytes, sha256 9007ba40de9c

## Comparison protocol

The case's official whiteboard is supplied by the platform, so no baseline is fabricated
here. To reproduce a fair with/without comparison, run the same example spec twice — once
through the normal path and once with the checks disabled (`--naive` behaviour is the
one-column stacking used inside the layout tests) — and compare the check table above:
overlap, edge-collision and text-fit counts are the quality axis; the number of commands to
reach a passing table is the efficiency axis. Report both, never an invented score.

Status of this example run: `complete`.

