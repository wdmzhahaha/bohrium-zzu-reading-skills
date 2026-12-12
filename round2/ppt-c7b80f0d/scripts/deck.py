#!/usr/bin/env python3
"""deck: build, edit and verify an editable academic deck from a slide spec.

    deck.py brief  --case /input/case.json [--material-dir /input]
    deck.py build  --spec deck_spec.json --out /app/output [--case /input/case.json]
    deck.py edit   --spec deck_spec.json --set "slide:3.title=..." --build --out ...

The deck spec keeps one evidence entry per claim, the speaker notes per slide, and the
theme tokens the case supplies. Everything in the .pptx is generated from that spec, so a
follow-up edit rewrites one slide instead of repairing hand-formatted shapes.
"""
import argparse
import json
import math
import os
import re
import sys
from pathlib import Path

from paper_evidence import extract_candidates
from pdf_fallback import indexed_excerpt, pdf_text, source_materials

import pptxforge
from deck_audit import audit
from delivery import finalize
from native_pptx import render_preview

TOOL_VERSION = "1.1.0"


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def collect_text(paths):
    chunks = []
    for path in paths:
        p = Path(path)
        if not p.exists():
            continue
        if p.suffix.lower() in {".txt", ".md", ".csv", ".tsv", ".json"}:
            chunks.append(p.read_text(encoding="utf-8", errors="replace"))
        elif p.suffix.lower() == ".pdf":
            chunks.append(pdf_text(p))
    return "\n".join(chunks)


def canon(text):
    out = []
    greek = {"\u03b1": "alpha", "\u03b2": "beta", "\u03b3": "gamma", "\u03ba": "kappa",
             "\u03bc": "mu", "\u03c3": "sigma", "\u03b4": "delta"}
    for ch in str(text):
        out.append(greek.get(ch.lower(), ch))
    return re.sub(r"[\s\-\u2010-\u2015\u00b0_/.,;:()\[\]]+", "", "".join(out).lower())


def validate_spec(spec):
    errors, warnings = [], []
    slides = spec.get("slides")
    if not isinstance(slides, list) or not slides:
        return ["deck_spec.slides must be a non-empty list"], warnings
    titles = set()
    for i, slide in enumerate(slides):
        if not isinstance(slide, dict):
            errors.append("slides[%d] must be an object" % i)
            continue
        title = str(slide.get("title") or "").strip()
        if not title:
            errors.append("slides[%d] has no title" % i)
        elif title in titles:
            warnings.append("duplicate slide title %r" % title)
        titles.add(title)
        if not slide.get("bullets") and slide.get("layout") != "title":
            warnings.append("slides[%d] (%s) has no bullets" % (i, title or "?"))
        if len(slide.get("bullets") or []) > 7:
            warnings.append("slides[%d] has %d bullets; six is the readable ceiling"
                            % (i, len(slide["bullets"])))
        body = float(slide.get("body_size") or 18)
        if body < 14:
            warnings.append("slides[%d] body size %0.0f pt is below the 14 pt projection floor"
                            % (i, body))
    return errors, warnings


def check_deck(lay, spec, source_text, preview):
    checks = []

    def add(name, status, detail):
        checks.append({"check": name, "status": status, "detail": detail})

    slides = lay.slides
    body = [s for s in slides if s["layout"] != "title"]
    with_evidence = [s for s in body if s["evidence"]]
    with_notes = [s for s in slides if s["notes"].strip()]
    add("evidence_coverage", "pass" if body and len(with_evidence) == len(body) else "partial",
        "every content slide carries at least one evidence reference"
        if body and len(with_evidence) == len(body)
        else "%d/%d content slides have no evidence reference"
             % (len(body) - len(with_evidence), len(body)))
    add("speaker_notes", "pass" if len(with_notes) == len(slides) else "partial",
        "every slide has speaker notes" if len(with_notes) == len(slides)
        else "%d/%d slides have notes" % (len(with_notes), len(slides)))

    fits = []
    for s in body:
        lines = 0
        for b in s["bullets"]:
            lines += max(1, int(math.ceil(len(b) / 96.0)))
        height = lines * s["body_size"] * 1.35 + 10 * max(0, len(s["bullets"]) - 1)
        avail = lay.height_pt - 150.0 - (56 if s["evidence"] else 26)
        if height > avail:
            fits.append(s["index"] + 1)
    add("text_fit", "pass" if not fits else "partial",
        "bullets fit the body area at the declared size" if not fits
        else "slides %s may overflow; reduce bullets or body size" % fits)

    add("type_floor", "pass" if all(s["body_size"] >= 14 and s["title_size"] >= 20
                                    for s in slides) else "partial",
        "body >= 14 pt, title >= 20 pt for projection")

    hay = canon(source_text) if source_text else ""
    unsupported = []
    if hay:
        for s in body:
            for e in s["evidence"]:
                if e and not any(canon(part) and canon(part) in hay
                                 for part in re.split(r"[;:\u2014]", e)):
                    unsupported.append("slide %d: %s" % (s["index"] + 1, e[:60]))
    add("evidence_provenance", "unknown" if not hay else "partial" if unsupported else "pass",
        "every evidence line appears in the supplied material" if not unsupported
        else "%d evidence lines could not be located in the material: %s"
             % (len(unsupported), "; ".join(unsupported[:3]))
        if hay else "no readable material supplied; evidence lines are recorded verbatim "
                    "from the case input instead")

    if preview["written"]:
        add("preview", "pass", "%d preview files rendered" % len(preview["written"]))
    else:
        add("preview", "partial", "preview renderer unavailable: %s"
            % "; ".join(preview["notes"]) or "unknown")

    worst = "pass"
    for entry in checks:
        if entry["status"] == "fail":
            worst = "fail"
            break
        if entry["status"] in {"partial", "unknown"}:
            worst = "partial"
    return checks, worst



def read_slide_size(pptx_path):
    """Read the slide size back out of the written package, so the check verifies the
    artefact instead of the spec's intention."""
    import zipfile
    try:
        with zipfile.ZipFile(str(pptx_path)) as z:
            xml = z.read("ppt/presentation.xml").decode("utf-8")
        m = re.search(r'<p:sldSz cx="(\d+)" cy="(\d+)"', xml)
        if m:
            return int(m.group(1)), int(m.group(2))
    except Exception:
        return None
    return None


def check_plan(lay, spec, pptx_path=None):
    """Talk-level checks: time budget and template compliance. Both are optional, but a
    case that supplies them is exactly what these two checks are for."""
    extra = []
    deck = spec.get("deck") or {}
    minutes = deck.get("duration_min")
    planned = [float(s.get("minutes") or 0) for s in (spec.get("slides") or [])]
    if minutes:
        total = sum(planned)
        extra.append({"check": "time_budget",
                      "status": "pass" if abs(total - float(minutes)) <= 0.05 and all(v > 0 for v in planned) else "partial",
                      "detail": "planned %0.1f min against a %0.1f min slot"
                                % (total, float(minutes))})
    template = deck.get("template") or {}
    if template:
        problems = []
        want_aspect = str(template.get("aspect") or "").replace(" ", "")
        got = str(deck.get("aspect") or "16:9").replace(" ", "")
        if want_aspect and want_aspect != got:
            problems.append("aspect %s vs required %s" % (got, want_aspect))
        min_body = float(template.get("min_body_pt") or 0)
        small = [s["index"] + 1 for s in lay.slides if s["body_size"] < min_body] if min_body else []
        if small:
            problems.append("body type below %0.0f pt on slides %s" % (min_body, small))
        want_theme = str(template.get("theme") or "")
        if want_theme and want_theme != str(deck.get("theme") or ""):
            problems.append("theme %s vs required %s" % (deck.get("theme"), want_theme))
        if pptx_path and want_aspect:
            emitted = read_slide_size(pptx_path)
            if emitted:
                got_emu = "%dx%d" % emitted
                want_emu = {"4:3": "9144000x6858000",
                            "16:9": "12192000x6858000"}.get(want_aspect)
                if want_emu and got_emu != want_emu:
                    problems.append("emitted slide size is %s, contract needs %s"
                                    % (got_emu, want_emu))
        extra.append({"check": "template_compliance",
                      "status": "pass" if not problems else "partial",
                      "detail": "deck matches the supplied template contract"
                                if not problems else "; ".join(problems)})
    return extra


def cmd_brief(args):
    case_path = Path(args.case)
    case = load_json(case_path) if case_path.exists() else {}
    material_dir = Path(args.material_dir) if args.material_dir else case_path.parent
    materials = source_materials(material_dir, case_path, {".pdf", ".txt", ".md", ".csv", ".tsv", ".json", ".docx", ".pptx"})
    chars, excerpt, inventory = indexed_excerpt(materials, collect_text, args.excerpt)
    contract = case.get("output_contract") or case.get("outputContract") or {}
    print(json.dumps({
        "case_id": case.get("case_id") or case.get("id") or case_path.parent.name,
        "case_keys": sorted(case.keys()),
        "output_contract": contract,
        "materials": inventory,
        "source_text_chars": chars,
        "source_excerpt": excerpt,
        "evidence_candidates": extract_candidates(materials, collect_text),
        "spec_skeleton": {
            "case_id": case.get("case_id") or "",
            "deck": {"title": "<deck title>", "subtitle": "<venue or course>",
                     "author": "<presenter>", "theme": "science_blue"},
            "slides": [
                {"layout": "title", "title": "<paper title>",
                 "bullets": ["<venue>", "<presenter, date>"], "notes": "<opening line>"},
                {"layout": "bullets", "kicker": "<section>", "title": "<claim as a sentence>",
                 "bullets": ["<point with the number and unit from the paper>"],
                 "evidence": ["<verbatim quote or figure/table id>"],
                 "notes": "<what the speaker says>"},
            ],
        },
        "next_steps": [
            "Read the material and decide the argument: one claim per content slide, in the "
            "order the talk needs, not the order of the paper.",
            "Write deck_spec.json with evidence per slide and notes per slide.",
            "Run: python /skills/weekly-skill/scripts/deck.py build --spec deck_spec.json --out /app/output "
            "--case /input/case.json --source <material files>",
        ],
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_build(args):
    spec = load_json(args.spec)
    errors, warnings = validate_spec(spec)
    if errors:
        print(json.dumps({"status": "invalid", "errors": errors, "warnings": warnings},
                         ensure_ascii=False, indent=2), file=sys.stderr)
        return 2
    lay = pptxforge.build_layout(spec)
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    case = load_json(args.case) if args.case and Path(args.case).exists() else {}
    case_id = str(case.get("case_id") or case.get("id") or spec.get("case_id") or "deck")
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "-", str((spec.get("deck") or {}).get("name") or case_id)).strip(".-") or "deck"
    sources = [Path(p) for p in (args.source or [])]
    source_text = collect_text(sources)

    pptx_path = str(outdir / (stem + ".pptx"))
    pptxforge.write_pptx(lay, pptx_path)
    preview_pdf = outdir / (stem + "-preview.pdf")
    native_pdf = render_preview(Path(pptx_path))
    if native_pdf:
        import shutil
        import subprocess
        (outdir / native_pdf).replace(preview_pdf)
        preview = {"written": [str(preview_pdf)], "notes": []}
        if shutil.which("pdftoppm"):
            try:
                subprocess.run(["pdftoppm", "-png", "-r", "130", str(preview_pdf),
                                str(outdir / (stem + "-preview"))], check=True, timeout=100)
                preview["written"].extend(str(p) for p in outdir.glob(stem + "-preview-*.png"))
            except (OSError, subprocess.SubprocessError):
                preview["notes"].append("PDF rendered, raster extraction failed")
    else:
        preview = pptxforge.write_preview(lay, str(outdir / (stem + "-preview")), str(preview_pdf))
        preview["notes"].append("Layout preview only. Office rendering unavailable or failed.")
    Path(outdir / "deck_spec.json").write_text(
        json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")

    checks, worst = check_deck(lay, spec, source_text, preview)
    for entry in check_plan(lay, spec, pptx_path):
        checks.append(entry)
        if entry["status"] == "partial" and worst == "pass":
            worst = "partial"
        elif entry["status"] == "fail":
            worst = "fail"

    status = {"pass": "complete", "partial": "partial", "fail": "needs_review"}[worst]
    provenance = []
    for s in lay.slides:
        provenance.append({"element": "slide:%d" % (s["index"] + 1), "title": s["title"],
                           "claims": len(s["bullets"]), "evidence": s["evidence"],
                           "evidence_locs": spec["slides"][s["index"]].get("evidence_locs") or [],
                           "notes_chars": len(s["notes"])})
    uncertainty = [w for w in warnings]
    uncertainty += ["%s: %s" % (c["check"], c["detail"])
                    for c in checks if c["status"] in {"partial", "unknown"}]
    uncertainty += preview["notes"]

    contract = case.get("output_contract") or case.get("outputContract") or {}
    filled, unmapped = fill_contract(contract, {
        "deck": Path(pptx_path).name,
        "preview_pdf": preview_pdf.name if preview_pdf.is_file() else None,
        "preview_png": sorted(p.name for p in outdir.glob(stem + "-preview-*.png")),
        "provenance": provenance, "uncertainty": uncertainty, "status": status,
        "notes": preview["notes"],
        "summary": "%d slides, %d with evidence, %d with speaker notes"
                   % (len(lay.slides), sum(1 for s in lay.slides if s["evidence"]),
                      sum(1 for s in lay.slides if s["notes"].strip())),
    })
    result = {
        "schema_version": "academic-deck/v1", "tool_version": TOOL_VERSION,
        "case_id": case_id, "status": status, "checks": checks,
        "outputs": {"pptx": Path(pptx_path).name,
                    "preview_pdf": preview_pdf.name if preview_pdf.is_file() else None,
                    "preview_png": sorted(p.name for p in outdir.glob(stem + "-preview-*.png"))},
        "sources": [p.name for p in sources],
        "output_contract": filled, "provenance": provenance,
        "uncertainty": uncertainty, "change_log": spec.get("change_log") or [
            {"step": "build", "detail": "deck_spec.json rendered to .pptx with previews"}],
        "unmapped_contract_keys": sorted(unmapped),
        "deck_spec": "deck_spec.json",
        "slides": [{"index": s["index"] + 1, "layout": s["layout"], "title": s["title"],
                    "bullets": len(s["bullets"]), "evidence": s["evidence"]}
                   for s in lay.slides],
    }
    result["preview_method"] = "office" if native_pdf else "layout"
    audit(result, spec, case, outdir, sources)
    finalize(result, case, spec, outdir)
    status = result["status"]
    (outdir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    print(json.dumps({"status": status,
                      "checks": {c["check"]: c["status"] for c in checks},
                      "written": [Path(pptx_path).name, "deck_spec.json", "result.json"]
                                 + [Path(p).name for p in preview["written"]],
                      "warnings": warnings, "notes": preview["notes"]},
                     ensure_ascii=False, indent=2))
    return 0 if status != "needs_review" else 3


KEY_HINTS = [
    ("pptx", "deck"), ("deck", "deck"), ("slide", "deck"),
    ("pdf", "preview_pdf"), ("preview", "preview_pdf"),
    ("png", "preview_png"), ("image", "preview_png"),
    ("provenance", "provenance"), ("evidence", "provenance"),
    ("uncertain", "uncertainty"), ("gap", "uncertainty"), ("limit", "uncertainty"),
    ("status", "status"), ("summary", "summary"), ("outline", "summary"),
]


def fill_contract(contract, context):
    filled, unmapped = {}, []
    if not isinstance(contract, dict) or not contract:
        return {}, ["output_contract absent or empty"]
    for key in contract:
        low = str(key).lower()
        target = None
        for token, kind in KEY_HINTS:
            if token in low:
                target = kind
                break
        filled[key] = context.get(target) if target else None
        if filled[key] is None:
            unmapped.append(key)
    return filled, unmapped



def _first_sentences(text, limit=3):
    parts = [p.strip() for p in re.split(r"(?<=[.!?。])\s+", text) if len(p.strip()) > 20]
    return parts[:limit]


def cmd_auto(args):
    """Build a reviewable deck from whatever the case input carries.

    A run that cannot finish the full extraction still leaves a real .pptx, previews and an
    honest partial result rather than an empty output directory.
    """
    case_path = Path(args.case)
    case = load_json(case_path) if case_path.exists() else {}
    material_dir = Path(args.material_dir) if args.material_dir else case_path.parent
    materials = source_materials(material_dir, case_path, {".pdf", ".txt", ".md", ".csv", ".tsv", ".json", ".pptx"})
    text = collect_text(materials)

    template = case.get("template") if isinstance(case.get("template"), dict) else {}
    spec = {"case_id": case.get("case_id") or case.get("id") or "case",
            "deck": {"name": "auto-deck",
                     "title": str(case.get("title") or case.get("question") or "Untitled talk"),
                     "subtitle": str(case.get("venue") or ""),
                     "author": str(case.get("author") or ""),
                     "theme": str(template.get("theme") or "science_blue"),
                     "duration_min": case.get("duration_min"),
                     "aspect": str(template.get("aspect") or "16:9")},
            "slides": [], "change_log": []}

    outline = case.get("outline") or case.get("slides")
    if isinstance(outline, list) and outline:
        for item in outline:
            if isinstance(item, dict):
                spec["slides"].append({
                    "layout": str(item.get("layout") or "bullets"),
                    "kicker": str(item.get("kicker") or ""),
                    "title": str(item.get("title") or ""),
                    "bullets": [str(b) for b in (item.get("bullets") or [])][:6],
                    "evidence": [str(e) for e in (item.get("evidence") or [])][:3],
                    "notes": str(item.get("notes") or ""),
                    "minutes": item.get("minutes"),
                    "evidence_locs": item.get("evidence_locs") or []})
        origin = "case.outline"
    else:
        evidence = extract_candidates(materials, collect_text, max_per_role=1)
        active_roles = ("question", "approach", "result", "limitation", "takeaway")
        candidates = []
        for role in active_roles:
            for row in evidence.get(role, ()):
                if all(previous["quote"] != row["quote"] for previous in candidates):
                    candidates.append(row)
        if not candidates:
            candidates = [{"role": "source", "quote": sentence, "source_loc": ""}
                          for sentence in _first_sentences(text, 3)]
        requested = case.get("slide_count")
        if isinstance(requested, int) and requested >= 2:
            candidates = candidates[:requested - 1]
        spec["slides"].append({"layout": "title", "title": spec["deck"]["title"],
                               "bullets": [spec["deck"]["subtitle"] or "auto-generated deck",
                                           spec["deck"]["author"]],
                               "notes": "Opening line: state the question this talk answers."})
        for row in candidates:
            sentence = row["quote"]
            spec["slides"].append({
                "layout": "bullets", "kicker": row["role"].capitalize(),
                "title": sentence if len(sentence) <= 70 else sentence[:68].rstrip() + "…",
                "bullets": [sentence if len(sentence) <= 160 else sentence[:158] + "…"],
                "evidence": [sentence],
                "evidence_locs": [row["source_loc"]] if row["source_loc"] else [],
                "notes": "Evidence to discuss: " + sentence})
        origin = "material-sentences"

    duration = spec["deck"].get("duration_min")
    if origin == "material-sentences" and isinstance(duration, (int, float)) and duration > 0:
        weights = [2 if slide.get("kicker") == "Result" else 1 for slide in spec["slides"]]
        total = sum(weights)
        for slide, weight in zip(spec["slides"], weights):
            slide["minutes"] = round(duration * weight / total, 3)
    spec["draft"] = True
    spec["change_log"].append({"step": "auto", "detail": "deck derived from " + origin})
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    spec_path = outdir / "deck_spec.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    forwarded = argparse.Namespace(spec=str(spec_path), out=str(outdir), case=args.case,
                                   source=args.source or [str(p) for p in materials])
    code = cmd_build(forwarded)
    result_path = outdir / "result.json"
    if result_path.exists():
        result = json.loads(result_path.read_text(encoding="utf-8"))
        if origin == "material-sentences":
            result["status"] = "partial" if result["status"] == "complete" else result["status"]
        result.setdefault("uncertainty", []).append(
            "auto fallback: deck derived from %s; check that every slide states a claim the "
            "material supports" % origin)
        result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2),
                               encoding="utf-8")
    return code



def cmd_import(args):
    """Start from the supplied template or starting deck instead of a blank slate."""
    import pptx_in
    spec = pptx_in.spec_from_pptx(args.pptx, args.title)
    spec["case_id"] = args.case_id or ""
    out = Path(args.spec_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": "imported", "spec": str(out),
                      "slides": len(spec["slides"]),
                      "theme": spec["deck"]["theme"],
                      "aspect": spec["deck"]["aspect"],
                      "template_kept": sorted(spec.get("source_template", {}).keys())},
                     ensure_ascii=False, indent=2))
    return 0


def cmd_edit(args):
    spec = load_json(args.spec)
    changes = []
    for edit in args.set or []:
        path, separator, value = edit.partition("=")
        match = re.fullmatch(r"slide:(\d+)\.([a-z_]+)", path)
        if not separator or not match:
            print("bad edit %r; expected slide:<n>.<field>=<value>" % edit, file=sys.stderr)
            return 2
        index = int(match[1]) - 1
        field = match[2]
        slides = spec.get("slides") or []
        if not (0 <= index < len(slides)):
            print("no slide %d" % (index + 1), file=sys.stderr)
            return 2
        before = slides[index].get(field)
        if field in {"title", "notes", "kicker", "layout"}:
            slides[index][field] = value
        elif field in {"bullets", "evidence"}:
            slides[index][field] = [v.strip() for v in value.split("|") if v.strip()]
        else:
            print("field %r is not editable" % field, file=sys.stderr)
            return 2
        changes.append({"step": "edit", "slide": index + 1, "field": field,
                        "before": before, "after": slides[index][field]})
    spec.setdefault("change_log", []).extend(changes)
    out_spec = Path(args.out_spec or args.spec)
    out_spec.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": "edited", "changes": changes, "spec": str(out_spec)},
                     ensure_ascii=False, indent=2))
    if args.build:
        args.spec = str(out_spec)
        return cmd_build(args)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="deck.py")
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("brief")
    p.add_argument("--case", default="/input/case.json")
    p.add_argument("--material-dir")
    p.add_argument("--excerpt", type=int, default=6000)
    p.set_defaults(func=cmd_brief)

    p = sub.add_parser("build")
    p.add_argument("--spec", required=True)
    p.add_argument("--out", default="/app/output")
    p.add_argument("--case")
    p.add_argument("--source", nargs="*", default=[])
    p.set_defaults(func=cmd_build)

    p_auto = sub.add_parser("auto")
    p_auto.add_argument("--case", default="/input/case.json")
    p_auto.add_argument("--material-dir")
    p_auto.add_argument("--out", default="/app/output")
    p_auto.add_argument("--source", nargs="*", default=[])
    p_auto.set_defaults(func=cmd_auto)

    p_imp = sub.add_parser("import")
    p_imp.add_argument("--pptx", required=True)
    p_imp.add_argument("--spec-out", required=True)
    p_imp.add_argument("--title")
    p_imp.add_argument("--case-id")
    p_imp.set_defaults(func=cmd_import)

    p = sub.add_parser("edit")
    p.add_argument("--spec", required=True)
    p.add_argument("--set", action="append")
    p.add_argument("--out-spec")
    p.add_argument("--build", action="store_true")
    p.add_argument("--out", default="/app/output")
    p.add_argument("--case")
    p.add_argument("--source", nargs="*", default=[])
    p.set_defaults(func=cmd_edit)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
