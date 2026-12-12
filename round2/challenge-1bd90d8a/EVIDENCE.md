# Synthetic example verification

Input: examples/chart-spec.json
The invocation is in SKILL.md. These results are illustrative and use synthetic source material.
The local run also exercised a separate case identifier and an additional structured output field.

## Example output

~~~json
{
  "outputs": {
    "svg": "example-expression-chart.svg",
    "png": "example-expression-chart.png",
    "pdf": "example-expression-chart.pdf"
  },
  "checks": [
    {
      "check": "value_provenance",
      "status": "pass",
      "detail": "every row has a located quote carrying its category, value and supplied error"
    },
    {
      "check": "unit_consistency",
      "status": "pass",
      "detail": "all rows share one unit"
    },
    {
      "check": "legend_data_map",
      "status": "pass",
      "detail": "3 categories x 2 series rendered from the data table; every bar is one row"
    },
    {
      "check": "bar_label_match",
      "status": "pass",
      "detail": "value labels are generated from the same numbers as the bar heights (1 decimals)"
    },
    {
      "check": "export_svg",
      "status": "pass",
      "detail": "3384 bytes"
    },
    {
      "check": "export_png",
      "status": "pass",
      "detail": "1417x944 px at 300 dpi (expected width 1417 px, 120.0 mm)"
    },
    {
      "check": "export_pdf",
      "status": "pass",
      "detail": "19693 bytes; TrueType fonts embedded (selectable text)"
    },
    {
      "check": "svg_readback",
      "status": "pass",
      "detail": "18 text elements, unique IDs and canvas bounds checked"
    }
  ],
  "status": "complete",
  "uncertainty": []
}
~~~
