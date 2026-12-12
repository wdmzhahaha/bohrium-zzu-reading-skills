# Local synthetic verification

Run the example listed in SKILL.md. The local outcome below applies only to the provided synthetic inputs. Additional regression probes are described separately from the example.

Four scientific roles, a separate comparator and the duration were read back from the exported SVG. The label reflow check covers headers as well as scientific text.

~~~json
{
  "status": "complete",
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
      "detail": "SVG keeps 5 entity groups and 13 text nodes; every label is selectable and regenerating from the spec re-renders the same layout"
    },
    {
      "check": "export_svg",
      "status": "pass",
      "detail": "5003 bytes"
    },
    {
      "check": "export_png",
      "status": "pass",
      "detail": "1984x1133 px at 300 dpi (expected width 1984 px, 168.0 mm)"
    },
    {
      "check": "export_pdf",
      "status": "pass",
      "detail": "23321 bytes; TrueType fonts embedded (selectable text)"
    },
    {
      "check": "structure_and_sources",
      "status": "pass",
      "detail": "Group centres and node quotations checked. Review semantics manually."
    },
    {
      "check": "svg_readback",
      "status": "pass",
      "detail": "19 text elements, unique IDs and canvas bounds checked"
    }
  ],
  "uncertainty": []
}
~~~
