# Synthetic example verification

Input: examples/minimal-spec.json
The invocation is in SKILL.md. These results are illustrative and use synthetic source material.
The local run also exercised a separate case identifier and an additional structured output field.

## Example output

~~~json
{
  "outputs": {
    "svg": "example-graphical-abstract.svg",
    "png": "example-graphical-abstract.png",
    "pdf": "example-graphical-abstract.pdf"
  },
  "checks": [
    {
      "check": "label_provenance",
      "status": "pass",
      "detail": "all 5 labels appear verbatim in the supplied material"
    },
    {
      "check": "relation_provenance",
      "status": "pass",
      "detail": "all 4 relation quotes located"
    },
    {
      "check": "legend_completeness",
      "status": "pass",
      "detail": "legend matches the 3 relation types actually drawn"
    },
    {
      "check": "node_overlap",
      "status": "pass",
      "detail": "no node boxes overlap"
    },
    {
      "check": "text_fit",
      "status": "pass",
      "detail": "all labels fit their boxes"
    },
    {
      "check": "edge_collision",
      "status": "pass",
      "detail": "no relation line crosses an unrelated entity box"
    },
    {
      "check": "editable_source",
      "status": "pass",
      "detail": "SVG keeps 5 entity groups and 14 text nodes; every label is selectable and regenerating from the spec re-renders the same layout"
    },
    {
      "check": "export_svg",
      "status": "pass",
      "detail": "5051 bytes"
    },
    {
      "check": "export_png",
      "status": "pass",
      "detail": "1417x1133 px at 300 dpi (expected width 1417 px, 120.0 mm)"
    },
    {
      "check": "export_pdf",
      "status": "pass",
      "detail": "22325 bytes; TrueType fonts embedded (selectable text)"
    },
    {
      "check": "svg_readback",
      "status": "pass",
      "detail": "20 text elements, unique IDs and canvas bounds checked"
    }
  ],
  "status": "complete",
  "uncertainty": []
}
~~~
