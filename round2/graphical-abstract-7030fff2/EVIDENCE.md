# Local synthetic checks

These checks use illustrative material only. The two commands in SKILL.md
produce the comparison and graph examples. The additional probes below describe
local variations, including negative controls. No formal cases or ratings are included.

1. Reverse the two CSV records without changing the specified order. The PNG
   bytes remained identical in this environment. Duplicate the first record,
   remove a group, or replace one % with g. Each variant was rejected.
2. Replace 92 with 81.50 in the CSV only. The second mark became 45.477 mm
   on the 120 mm canvas and the first stayed unchanged. The paper disagreement
   was flagged for review.
3. Interchange 92% and 48% in the graph labels while retaining their separate
   original quotes. The earlier graph renderer accepted this sample. The current
   claim check located both mismatches and reported partial status.
4. Translate the four labelled claims and pass an additional nested contract field.
   The requested case_id and nested value survived. The Chinese display used
   Source Han Sans SC with regular weight substituted for bold on the test host.
5. Change a nested SVG tspan and one fill, preserving another label and verifying
   original bytes. Replaying edits.json reproduced revised.svg byte for byte.
   The MuPDF fallback produced previews requiring visual review.

## Observed local output excerpts

~~~json
{
  "compare": {
    "status": "complete",
    "outputs": {
      "spec": "figure_spec.json",
      "svg": "electrode.svg",
      "pdf": "electrode.pdf",
      "png": "electrode.png",
      "thumbnail": "thumbnail.png"
    },
    "uncertainty": [],
    "pixels": [
      1417,
      992
    ],
    "marks": [
      {
        "line": 2,
        "group": "Bare",
        "value": "48",
        "unit": "%",
        "length_mm": 26.784
      },
      {
        "line": 3,
        "group": "Coated",
        "value": "92",
        "unit": "%",
        "length_mm": 51.336
      }
    ]
  },
  "graph": {
    "status": "complete",
    "outputs": {
      "svg": "example-graphical-abstract.svg",
      "png": "example-graphical-abstract.png",
      "pdf": "example-graphical-abstract.pdf",
      "spec": "figure_spec.json",
      "thumbnail": "thumbnail.png"
    },
    "uncertainty": []
  },
  "wrong": {
    "status": "partial",
    "outputs": {
      "svg": "example-graphical-abstract.svg",
      "png": "example-graphical-abstract.png",
      "pdf": "example-graphical-abstract.pdf",
      "spec": "figure_spec.json",
      "thumbnail": "thumbnail.png"
    },
    "uncertainty": [
      "nodes.product unsupported measurement: 48 %",
      "nodes.old unsupported measurement: 92 %"
    ]
  },
  "changed": {
    "status": "partial",
    "outputs": {
      "spec": "figure_spec.json",
      "svg": "electrode.svg",
      "pdf": "electrode.pdf",
      "png": "electrode.png",
      "thumbnail": "thumbnail.png"
    },
    "uncertainty": [
      "table and group quote disagree or need unit review for Coated",
      "result quote includes 92 % outside selected table values"
    ],
    "pixels": [
      1417,
      992
    ]
  },
  "chinese": {
    "status": "complete",
    "outputs": {
      "spec": "figure_spec.json",
      "svg": "electrode.svg",
      "pdf": "electrode.pdf",
      "png": "electrode.png",
      "thumbnail": "thumbnail.png"
    },
    "uncertainty": [],
    "pixels": [
      1417,
      992
    ]
  },
  "rev": {
    "status": "partial",
    "outputs": {
      "svg": "revised.svg",
      "original": "original.svg",
      "pdf": "revised.pdf",
      "png": "revised.png",
      "edit_spec": "edits.json"
    },
    "uncertainty": [
      "Inspect revised text bounds and inherited styles against the original at target size.",
      "MuPDF fallback may simplify CSS, filters and fonts. Verify page scale and glyphs."
    ]
  }
}
~~~
