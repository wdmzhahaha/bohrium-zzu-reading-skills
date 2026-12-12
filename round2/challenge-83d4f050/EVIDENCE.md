# Local synthetic verification

Run the example listed in SKILL.md. The local outcome below applies only to the provided synthetic inputs. Additional regression probes are described separately from the example.

The exported SVG retained the kinase, cytokine and transcription factor kinds on narrow columns. A separate reversed activation against a direct inhibition clause triggered a conflict. Complex, indirect and negated claims require manual interpretation.

~~~json
{
  "status": "complete",
  "outputs": {
    "svg": "example-mechanism.svg",
    "png": "example-mechanism.png",
    "pdf": "example-mechanism.pdf"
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
      "detail": "SVG keeps 9 entity groups and 18 text nodes; every label is selectable and regenerating from the spec re-renders the same layout"
    },
    {
      "check": "export_svg",
      "status": "pass",
      "detail": "7222 bytes"
    },
    {
      "check": "export_png",
      "status": "pass",
      "detail": "2244x1261 px at 300 dpi (expected width 2244 px, 190.0 mm)"
    },
    {
      "check": "export_pdf",
      "status": "pass",
      "detail": "24601 bytes; TrueType fonts embedded (selectable text)"
    },
    {
      "check": "structure_and_sources",
      "status": "pass",
      "detail": "Group centres and node quotations checked. Review semantics manually."
    },
    {
      "check": "svg_readback",
      "status": "pass",
      "detail": "25 text elements, unique IDs and canvas bounds checked"
    }
  ],
  "uncertainty": []
}
~~~
