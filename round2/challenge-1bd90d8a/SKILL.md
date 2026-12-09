---
name: source-value-chart-forge
description: Turn a paper's data table into a provenance-checked, still-editable data figure (科研数据图表生成与编辑). Use when a case supplies numbers, a source table or a results section and asks for a bar, grouped bar, line or error-bar chart that ships as an editable source plus a journal-ready export. Reads the actual table, keeps one quote per row, derives axis ticks, bar heights, value labels and the legend from the same rows, and flags mixed units or labels that the source never states.
---

# Source-value chart forge

A data figure is a table with axes. This skill keeps that identity: the spec's `data` rows
are the single source of truth, and axis ticks, bar heights, value labels, error bars and
the legend are all derived from those rows. Change a number once and everything that
depends on it changes with it.

## Competition execution

Read `/input/case.json` and `/input/task.md`, then the actual material under `/input`
(PDF text, CSV, or the results paragraph). Use `/app/work` for the spec. Write to
`/app/output`, including `result.json` whose `output_contract` keeps every original key
with its original type. Never invent a value, unit, sample size or significance marker the
source does not contain.

1. `python scripts/schematic.py brief --case /input/case.json --material-dir /input`
   prints the contract keys, the material inventory and a text excerpt.
2. Build `figure_spec.json` with `figure.kind = source_value_chart` and one `data` row per
   table cell:

       {"label": "<category exactly as printed>", "value": 1.4, "unit": "fold",
        "series": "<group when the table has two or more conditions>",
        "error": 0.12, "source": "<verbatim quote or table cell reference>"}

   Keep the source's decimal places and units. Copy the category string, not a renamed
   or translated version, otherwise the provenance check flags it.
3. Render:

       python scripts/schematic.py render --spec /app/work/figure_spec.json \
           --out /app/output --case /input/case.json --source /input/<material files>

4. Read the printed checks. `unit_consistency` partial means rows mix units: split the
   axis into two panels or convert explicitly and say so in `uncertainty`. `value_provenance`
   partial means a category label is not in the source text: fix the label or mark it.

## Chart rules that decide the score

- `chart_type`: `bar` (one condition), `grouped bar` (two or more series), `line` (time
  course). Do not draw a line through categorical groups.
- Axis ticks come from the value range, so the axis always starts at 0 for bar charts and
  expands around the data for line charts. Never truncate a bar axis to exaggerate a
  difference.
- `error` is an absolute deviation in the same unit as `value`; the tool draws the whisker
  and reports it, and refuses to guess a significance star.
- `series` names go in the legend verbatim; a legend entry that no row uses stays visible
  in the checks as a mismatch.
- `unit` is one string per table; mixed units are reported rather than silently dropped.
- Canvas: `width_mm` 85 single column, 120 one-and-a-half, 180 double; `dpi` 300 review,
  600 line art.

## Verification and honesty

`result.json` carries `status`, `checks`, `provenance` (one row per data point with its
quote), `chart` (ticks, range, per-series totals) and `uncertainty`. If the source has no
machine-readable table, the rows come from the results text and each one quotes it. If a
value is only shown graphically, record it as unreadable instead of estimating a number.

## Minimal synthetic example

    python scripts/schematic.py render --spec examples/chart-spec.json \
        --out /tmp/example --source examples/chart-source.md

`examples/chart-spec.json` is a two-series, three-category synthetic table. The output is
an **illustrative example only**, not a competition case result.

## If the extraction stalls

Do not leave `/app/output` empty. Run the built-in fallback, which derives a spec from
whatever the case input carries and marks the result `partial` with an explicit uncertainty
line:

    python scripts/schematic.py auto --case /input/case.json --out /app/output

The fallback is reviewable, not authoritative: say in the reply that it is a partial draft.

## Implementation reference

[Vega-Lite](https://github.com/vega/vega-lite) defines marks and axes against tidy
row encodings. Use one row per category and series. The chart compiler validates
unique keys, finite values and nonnegative errors, derives the extent from the
values and uncertainties, and checks each quoted value against the source.
Use `source` for the actual row or an exact results sentence, including the error
magnitude when reported. A path or table number alone is a locator, not a quote.
