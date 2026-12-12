"""Inspect an existing SVG and patch only explicitly selected text nodes."""
import argparse
import hashlib
import json
from pathlib import Path
from xml.dom import minidom

from delivery import finalize


def nodes(document):
    result = {}
    for index, text in enumerate(document.getElementsByTagNameNS("*", "text"), 1):
        # Traverse mixed text and tspans in the same order as the actual XML.
        def walk(parent):
            for child in parent.childNodes:
                if child.nodeType in (child.TEXT_NODE, child.CDATA_SECTION_NODE) and child.data.strip():
                    yield child
                if child.nodeType == child.ELEMENT_NODE and child.localName == "tspan":
                    yield from walk(child)
        for part, child in enumerate(walk(text), 1):
            result[f"text-{index}.{part}"] = child
    return result


def read(path):
    data = path.read_bytes()
    if b"<!ENTITY" in data.upper():
        raise ValueError("SVG entity declarations require manual review")
    doc = minidom.parseString(data)
    if doc.documentElement.localName != "svg":
        raise ValueError("expected an SVG document")
    return doc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--spec", type=Path)
    parser.add_argument("--case", type=Path)
    parser.add_argument("--out", type=Path, default=Path("/app/output"))
    args = parser.parse_args()
    original_hash=hashlib.sha256(args.source.read_bytes()).hexdigest()
    original = read(args.source)
    slots = nodes(original)
    before = {key: node.data for key, node in slots.items()}
    if not args.spec:
        print(json.dumps(before, ensure_ascii=False, indent=2))
        return
    spec = json.loads(args.spec.read_bytes())
    case = json.loads(args.case.read_bytes()) if args.case else {}
    if spec.get("original_sha256") and spec["original_sha256"]!=original_hash:
        raise ValueError("source version changed; inspect the current drawing again")
    changes = spec.get("edits") or []
    expected = dict(before)
    attributes = spec.get("attributes") or []
    if not changes and not attributes:
        raise ValueError("supply at least one requested text edit")
    for change in changes:
        key = change["slot"]
        if key not in slots or slots[key].data != change["before"]:
            raise ValueError(f"unexpected starting text at {key}")
        if not isinstance(change["after"], str) or change["after"] == change["before"]:
            raise ValueError("provide revised text")
        slots[key].data = expected[key] = change["after"]
    import re
    def inventory(doc):
        items = [el for el in doc.getElementsByTagName("*") if el.hasAttribute("id")]
        by_id = {el.getAttribute("id"): el for el in items}
        if len(items) != len(by_id):
            raise ValueError("duplicate SVG ids")
        return by_id
    items = inventory(original)
    for edit in attributes:
        el = items.get(edit["id"])
        key = edit["attribute"]
        if el is None or not el.hasAttribute(key) or el.getAttribute(key) != edit["before"]:
            raise ValueError("unknown target or starting attribute differs")
        after = str(edit["after"])
        if key in {"fill","stroke"}:
            valid = re.fullmatch(r"#[a-fA-F0-9]{6}|none", after)
        elif key in {"stroke-width","x","y","cx","cy","x1","x2","y1","y2","width","height","r"}:
            valid = re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", after)
            if valid and key in {"width","height","r","stroke-width"}:
                valid = float(after)>0
        else:
            valid = False
        if not valid or after == edit["before"]:
            raise ValueError("invalid or unchanged presentation attribute")
        el.setAttribute(key, after)
    destination = args.out / "revised.svg"
    if args.source.resolve() in [destination.resolve(),(args.out/"original.svg").resolve()]:
        raise ValueError("keep the input file separate")
    args.out.mkdir(parents=True, exist_ok=True)
    backup=args.out/"original.svg"
    if backup.exists() and backup.read_bytes()!=args.source.read_bytes():
        raise ValueError("use a fresh output folder for a different original")
    backup.write_bytes(args.source.read_bytes())
    destination.write_bytes(original.toxml(encoding="UTF-8"))
    saved = read(destination)
    def snapshot(doc):
        return [(el.tagName, sorted(el.attributes.items())) for el in doc.getElementsByTagName("*")]
    if snapshot(saved) != snapshot(original):
        raise ValueError("geometry or styling changed unexpectedly")
    reopened = nodes(saved)
    if {key: node.data for key, node in reopened.items()} != expected:
        raise ValueError("text changes did not survive SVG round trip")
    if any(hashlib.sha256(p.read_bytes()).hexdigest()!=original_hash for p in (args.source,backup)):
        raise ValueError("source bytes differ after edit")
    outputs = {"svg": destination.name, "original": backup.name}
    uncertainty = ["Inspect revised text bounds and inherited styles against the original at target size."]
    import shutil, subprocess
    dpi=int(spec.get("dpi",300))
    if not 72<=dpi<=1200:
        raise ValueError("dpi must be between 72 and 1200")
    png,pdf=destination.with_suffix(".png"),destination.with_suffix(".pdf")
    renderer=None
    errors=[]
    def export(engine):
        if engine=="inkscape":
            for f in (png,pdf):
                subprocess.run(["inkscape",str(destination.resolve()),"--export-filename="+str(f.resolve()),
                                "--export-dpi="+str(dpi)],check=True,capture_output=True,timeout=80)
        elif engine=="cairosvg":
            import cairosvg
            cairosvg.svg2png(bytestring=destination.read_bytes(),write_to=str(png),dpi=96,scale=dpi/96)
            cairosvg.svg2pdf(bytestring=destination.read_bytes(),write_to=str(pdf),dpi=96)
        else:
            try:
                import pymupdf as fitz
            except ImportError:
                import fitz
            with fitz.open(stream=destination.read_bytes(),filetype="svg") as svg:
                pdf.write_bytes(svg.convert_to_pdf())
            with fitz.open(pdf) as rendered:
                rendered[0].get_pixmap(dpi=dpi).save(str(png))
        if png.read_bytes()[:4]!=bytes([137,80,78,71]) or not pdf.read_bytes().startswith(b"%PDF-"):
            raise ValueError("invalid preview")
    for engine in ["inkscape","cairosvg","pymupdf"]:
        if engine=="inkscape" and not shutil.which("inkscape"):
            continue
        try:
            export(engine)
            renderer=engine
            outputs.update(pdf=pdf.name,png=png.name)
            break
        except Exception as exc:
            errors.append(str(exc)[:140])
    if not renderer:
        uncertainty.append("Complete both exports using a local renderer. "+" | ".join(errors))
    elif renderer=="pymupdf":
        uncertainty.append("MuPDF fallback may simplify CSS, filters and fonts. Verify page scale and glyphs.")
    edit_record={"original_sha256":original_hash,"revised_sha256":hashlib.sha256(destination.read_bytes()).hexdigest(),
                 "edits":changes,"attributes":attributes,"dpi":dpi,"preview_engine":renderer}
    (args.out/"edits.json").write_text(json.dumps(edit_record,indent=2,ensure_ascii=False),encoding="utf8")
    outputs["edit_spec"]="edits.json"
    result = {"case_id": case.get("case_id") or spec.get("case_id"), "status": "partial",
              "outputs": outputs, "change_log": changes + attributes, "uncertainty": uncertainty,
              "provenance": [{"source": args.source.name, "sha256": hashlib.sha256(args.source.read_bytes()).hexdigest(),
                              "text_slots": len(before), "changed_slots": [k for k in before if before[k] != expected[k]]}],
              "checks": [{"check":"original_bytes_and_revised_attributes","status":"pass",
                          "detail":"Source SHA-256 unchanged. Reopened element attributes match intended edit."},
                          {"check": "unchanged_text", "status": "pass", "detail": "All text slots compared after export"}]}
    finalize(result, case, spec, args.out)
    (args.out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
