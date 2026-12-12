# Synthetic example verification

Input: examples/deck-spec.json
The invocation is in SKILL.md. These results are illustrative and use synthetic source material.
The local run also exercised a separate case identifier and an additional structured output field.

## Example output

~~~json
{
  "outputs": {
    "pptx": "example-template-fit.pptx",
    "preview_pdf": "example-template-fit-preview.pdf",
    "preview_png": [
      "example-template-fit-preview-01.png",
      "example-template-fit-preview-02.png",
      "example-template-fit-preview-03.png",
      "example-template-fit-preview-04.png",
      "example-template-fit-preview-05.png"
    ],
    "presentation_plan": "presentation_plan.json"
  },
  "checks": [
    {
      "check": "evidence_coverage",
      "status": "pass",
      "detail": "every content slide carries at least one evidence reference"
    },
    {
      "check": "speaker_notes",
      "status": "pass",
      "detail": "every slide has speaker notes"
    },
    {
      "check": "text_fit",
      "status": "pass",
      "detail": "bullets fit the body area at the declared size"
    },
    {
      "check": "type_floor",
      "status": "pass",
      "detail": "body >= 14 pt, title >= 20 pt for projection"
    },
    {
      "check": "evidence_provenance",
      "status": "pass",
      "detail": "every evidence line appears in the supplied material"
    },
    {
      "check": "preview",
      "status": "pass",
      "detail": "6 preview files rendered"
    },
    {
      "check": "time_budget",
      "status": "pass",
      "detail": "planned 12.0 min against a 12.0 min slot"
    },
    {
      "check": "template_compliance",
      "status": "pass",
      "detail": "deck matches the supplied template contract"
    },
    {
      "check": "pptx_readback",
      "status": "pass",
      "detail": "5 slides reopened in presentation order"
    }
  ],
  "status": "partial",
  "uncertainty": [
    "Layout preview only. Office rendering unavailable or failed."
  ]
}
~~~

The automated build used the fallback layout preview. A separate WPS check opened the exported PPTX, rendered all five slides and measured text height against each shape. The final sample had no vertical overflow greater than 2 pt.
