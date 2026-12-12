# Local synthetic verification

Run the example listed in SKILL.md. The local outcome below applies only to the provided synthetic inputs. Additional regression probes are described separately from the example.

A flow leaving an unknown port was rejected before drawing. The example showed the component count, flow rate, sampling interval and detector wavelength in the SVG.

~~~json
{
  "status": "complete",
  "outputs": {
    "svg": "example-apparatus-route.svg",
    "png": "example-apparatus-route.png",
    "pdf": "example-apparatus-route.pdf"
  },
  "checks": [
    {
      "check": "label_provenance",
      "status": "pass",
      "detail": "all 6 labels appear verbatim in the supplied material"
    },
    {
      "check": "relation_provenance",
      "status": "pass",
      "detail": "all 5 relation quotes located"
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
      "detail": "SVG keeps 6 entity groups and 15 text nodes; every label is selectable and regenerating from the spec re-renders the same layout"
    },
    {
      "check": "export_svg",
      "status": "pass",
      "detail": "5835 bytes"
    },
    {
      "check": "export_png",
      "status": "pass",
      "detail": "2185x1101 px at 300 dpi (expected width 2185 px, 185.0 mm)"
    },
    {
      "check": "export_pdf",
      "status": "pass",
      "detail": "22044 bytes; TrueType fonts embedded (selectable text)"
    },
    {
      "check": "structure_and_sources",
      "status": "pass",
      "detail": "Group centres and node quotations checked. Review semantics manually."
    },
    {
      "check": "svg_readback",
      "status": "pass",
      "detail": "22 text elements, unique IDs and canvas bounds checked"
    }
  ],
  "uncertainty": []
}
~~~
