# Local synthetic verification

Run the example listed in SKILL.md. The local outcome below applies only to the provided synthetic inputs. Additional regression probes are described separately from the example.

The builder used the layout preview fallback because LibreOffice was unavailable here. WPS separately opened and exported all five actual slides. No text frame exceeded its height by more than two points in that check. This does not establish pixel equality with any other office engine.

The separate speaker guide finished at 12:00. Both the first transition and the answer setting a 100 h evidence boundary were read back from actual slide notes.

~~~json
{
  "status": "partial",
  "outputs": {
    "pptx": "example-talk-plan.pptx",
    "preview_pdf": "example-talk-plan-preview.pdf",
    "preview_png": [
      "example-talk-plan-preview-01.png",
      "example-talk-plan-preview-02.png",
      "example-talk-plan-preview-03.png",
      "example-talk-plan-preview-04.png",
      "example-talk-plan-preview-05.png"
    ],
    "speaker_guide": "speaker_guide.md",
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
      "check": "pptx_readback",
      "status": "pass",
      "detail": "5 slides reopened in presentation order"
    }
  ],
  "uncertainty": [
    "Layout preview only. Office rendering unavailable or failed."
  ]
}
~~~
