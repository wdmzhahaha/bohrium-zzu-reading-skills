# Local synthetic verification

Run the example listed in SKILL.md. The local outcome below applies only to the provided synthetic inputs. Additional regression probes are described separately from the example.

A membership relation generated a boundary whose two members were read back from layout coordinates. A separate ID-based SVG fill change left the text intact. The editor requires visual review for inherited styles and label fit.

~~~json
{
  "status": "complete",
  "outputs": {
    "svg": "example-m1-polarisation.svg",
    "png": "example-m1-polarisation.png",
    "pdf": "example-m1-polarisation.pdf"
  },
  "checks": [
    {
      "check": "label_provenance",
      "status": "pass",
      "detail": "all 9 labels appear verbatim in the supplied material"
    },
    {
      "check": "relation_provenance",
      "status": "pass",
      "detail": "all 8 relation quotes located"
    },
    {
      "check": "legend_completeness",
      "status": "pass",
      "detail": "legend matches the 2 relation types actually drawn"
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
      "detail": "SVG keeps 9 entity groups and 9 text nodes; every label is selectable and regenerating from the spec re-renders the same layout"
    },
    {
      "check": "export_svg",
      "status": "pass",
      "detail": "6231 bytes"
    },
    {
      "check": "export_png",
      "status": "pass",
      "detail": "2007x1261 px at 300 dpi (expected width 2008 px, 170.0 mm)"
    },
    {
      "check": "export_pdf",
      "status": "pass",
      "detail": "23837 bytes; TrueType fonts embedded (selectable text)"
    },
    {
      "check": "structure_and_sources",
      "status": "pass",
      "detail": "Group centres and node quotations checked. Review semantics manually."
    },
    {
      "check": "svg_readback",
      "status": "pass",
      "detail": "16 text elements, unique IDs and canvas bounds checked"
    }
  ],
  "uncertainty": []
}
~~~
