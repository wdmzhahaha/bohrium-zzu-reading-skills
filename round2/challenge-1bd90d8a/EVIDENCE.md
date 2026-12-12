# Local synthetic verification

Run the example listed in SKILL.md. The local outcome below applies only to the provided synthetic inputs. Additional regression probes are described separately from the example.

A separate CSV test retained the literal 1.200 in chart.marks. Changing just one unit from mg to g prevented plotting on a shared axis. The bundled example identifies the one reported error as SD.

~~~json
{
  "status": "complete",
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
      "detail": "3397 bytes"
    },
    {
      "check": "export_png",
      "status": "pass",
      "detail": "1417x944 px at 300 dpi (expected width 1417 px, 120.0 mm)"
    },
    {
      "check": "export_pdf",
      "status": "pass",
      "detail": "21508 bytes; TrueType fonts embedded (selectable text)"
    },
    {
      "check": "svg_readback",
      "status": "pass",
      "detail": "18 text elements, unique IDs and canvas bounds checked"
    }
  ],
  "uncertainty": []
}
~~~
