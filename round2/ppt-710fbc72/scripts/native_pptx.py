"""Inspect and edit native PowerPoint packages using python-pptx when available."""

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from delivery import finalize
from deck_audit import audit


def presentation(path):
    try:
        from pptx import Presentation
    except ImportError as exc:
        raise ValueError("native PPTX editing requires python-pptx in the runtime") from exc
    return Presentation(str(path))


def describe(deck):
    return {"size_emu": [int(deck.slide_width), int(deck.slide_height)],
            "masters": [{"layouts": [
                {"name": layout.name, "placeholders": [
                    {"index": p.placeholder_format.idx, "name": p.name,
                     "type": int(p.placeholder_format.type),
                     "box_emu": [p.left, p.top, p.width, p.height]}
                    for p in layout.placeholders]}
                for layout in master.slide_layouts]}
                for master in deck.slide_masters],
            "slides": [{"index": i, "layout": slide.slide_layout.name, "shapes": [
                {"id": shape.shape_id, "name": shape.name, "text": shape.text}
                for shape in slide.shapes if shape.has_text_frame]}
                for i, slide in enumerate(deck.slides, 1)]}


def add_template_slide(deck, item):
    layouts = [layout for master in deck.slide_masters for layout in master.slide_layouts]
    if "master_index" in item:
        layouts = list(deck.slide_masters[int(item["master_index"])].slide_layouts)
    if "layout_index" in item:
        if "master_index" not in item:
            raise ValueError("select master_index with layout_index")
        layouts = [layouts[int(item["layout_index"])]]
    name = item.get("template_layout")
    if name:
        candidates = [layout for layout in layouts if layout.name == name]
    else:
        wants_title = item.get("layout") == "title"
        candidates = [layout for layout in layouts if any(
            int(p.placeholder_format.type) in ({4} if wants_title else {2, 7})
            for p in layout.placeholders)]
    if not candidates or (name and len(candidates) != 1):
        raise ValueError(f"select an unambiguous template layout for {item.get('title')!r}")
    slide = deck.slides.add_slide(candidates[0])
    title = slide.shapes.title
    if title is None:
        raise ValueError(f"layout {slide.slide_layout.name!r} has no title placeholder")
    title.text = str(item.get("title") or "")
    bullets = [str(b) for b in item.get("bullets") or [] if b]
    body = next((p for p in slide.placeholders if int(p.placeholder_format.type) in {2, 4, 7}), None)
    if "body_index" in item:
        body = slide.placeholders[int(item["body_index"])]
        if not body.has_text_frame or body.shape_id == title.shape_id:
            raise ValueError("choose a text body placeholder different from title")
    if item.get("title_size"):
        from pptx.util import Pt
        for para in title.text_frame.paragraphs:
            para.font.size = Pt(float(item["title_size"]))
    if bullets and body is None:
        raise ValueError(f"layout {slide.slide_layout.name!r} has no editable body placeholder")
    if bullets:
        body.text_frame.clear()
        for i, bullet in enumerate(bullets):
            para = body.text_frame.paragraphs[0] if not i else body.text_frame.add_paragraph()
            para.text = bullet
        if item.get("body_size"):
            from pptx.util import Pt
            for para in body.text_frame.paragraphs:
                para.font.size = Pt(float(item["body_size"]))
    # Optional source image occupies the right half of the original body placeholder.
    if item.get("image"):
        if body is None or not all([body.width, body.height]):
            raise ValueError("image slides require a body placeholder with known dimensions")
        image = Path(item["image"])
        if not image.is_file():
            raise ValueError(f"source image not found: {image}")
        if "image_index" in item:
            region = slide.placeholders[int(item["image_index"])]
            if region.shape_id in (title.shape_id,body.shape_id):
                raise ValueError("select a separate picture region")
            left, top, width, height = region.left, region.top, region.width, region.height
        else:
            left, top = body.left + int(body.width/2), body.top
            width, height = int(body.width/2), body.height
            body.width = int(body.width*0.46)
        if not all([width, height]):
            raise ValueError("unknown picture region")
        picture = slide.shapes.add_picture(str(image), left, top)
        scale = min(width / picture.width, height / picture.height)
        picture.width, picture.height = int(picture.width * scale), int(picture.height * scale)
        picture.left = int(left + (width-picture.width)/2)
        picture.top = int(top + (height-picture.height)/2)
        picture.name = str(item.get("image_source") or image.name)
    from speaker import note_extras
    notes = [str(item.get("notes") or ""), note_extras(item)]
    notes.extend(str(e) for e in item.get("evidence") or [])
    notes.extend(str(loc) for loc in item.get("evidence_locs") or [])
    slide.notes_slide.notes_text_frame.text = "\n".join(line for line in notes if line)


def apply_edits(deck, operations):
    """Replace an exact editable shape's text while retaining its shape and layout."""
    reports = []
    for edit in operations:
        index = int(edit["slide"])
        if not 1 <= index <= len(deck.slides):
            raise ValueError(f"slide {index} is out of range")
        slide = deck.slides[index - 1]
        targets = [shape for shape in slide.shapes if shape.has_text_frame
                   and shape.shape_id == int(edit["shape_id"])]
        if len(targets) != 1:
            raise ValueError(f"slide {index} has no editable shape {edit['shape_id']}")
        shape = targets[0]
        before = shape.text
        if before != edit["before"]:
            raise ValueError(f"slide {index}, shape {shape.shape_id}: starting text differs")
        after = str(edit["after"])
        if before == after:
            raise ValueError(f"slide {index}, shape {shape.shape_id}: edit changes nothing")
        # Retain paragraph and run properties for all unchanged characters.
        from difflib import SequenceMatcher
        paragraphs = shape.text_frame.paragraphs
        if len(paragraphs) != len(after.split("\n")):
            raise ValueError("paragraph count differs; use a structural rebuild")
        for para, replacement in zip(paragraphs, after.split("\n")):
            if para.text == replacement:
                continue
            runs = list(para.runs)
            original = "".join(r.text for r in runs)
            if original != para.text:
                raise ValueError("field or soft break requires a dedicated edit")
            if not runs:
                para.add_run().text = replacement
                continue
            owners = [j for j,r in enumerate(runs) for _ in r.text]
            chunks = [""]*len(runs)
            for mode,a,b,c,d in SequenceMatcher(None,original,replacement,autojunk=False).get_opcodes():
                if mode=="equal":
                    for k in range(a,b):
                        chunks[owners[k]] += original[k]
                elif mode!="delete":
                    target = owners[min(a,len(owners)-1)] if owners else 0
                    chunks[target] += replacement[c:d]
            for r,chunk in zip(runs,chunks):
                r.text = chunk
        reports.append({"slide": index, "shape_id": shape.shape_id, "before": before,
                        "after": after, "evidence": edit.get("evidence"),
                        "layout": slide.slide_layout.name})
    return reports


def copy_master_report(before, after):
    return {"size_unchanged": before["size_emu"] == after["size_emu"],
            "master_layouts_unchanged": before["masters"] == after["masters"],
            "slide_layouts": [item["layout"] for item in after["slides"]]}


def render_preview(path):
    binary = shutil.which("soffice") or shutil.which("libreoffice")
    if not binary:
        return None
    try:
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp, "profile").resolve().as_uri()
            proc = subprocess.run([binary, f"-env:UserInstallation={profile}", "--headless",
                                   "--convert-to", "pdf", "--outdir", temp, str(path.resolve())],
                                  capture_output=True, timeout=90)
            pdf = Path(temp, path.stem + ".pdf")
            if proc.returncode == 0 and pdf.is_file() and pdf.read_bytes().startswith(b"%PDF-"):
                shutil.copyfile(pdf, path.with_suffix(".pdf"))
                return pdf.name
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def cli():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("inspect", "adapt", "edit"):
        sub = commands.add_parser(command)
        sub.add_argument("original", type=Path)
        if command != "inspect":
            sub.add_argument("--spec", type=Path, required=True)
            sub.add_argument("--out", type=Path, required=True)
            sub.add_argument("--case", type=Path)
            sub.add_argument("--source", nargs="*", type=Path, default=[])
    args = parser.parse_args()
    deck = presentation(args.original)
    before = describe(deck)
    if args.command == "inspect":
        print(json.dumps(before, indent=2, ensure_ascii=False))
        return
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    changes = []
    if args.command == "adapt":
        # Remove only the template's example slides. Keep its master and layout parts.
        slide_ids = deck.slides._sldIdLst
        for slide_id in list(slide_ids):
            deck.part.drop_rel(slide_id.rId)
            slide_ids.remove(slide_id)
        for item in spec["slides"]:
            add_template_slide(deck, item)
        if not len(deck.slides):
            raise ValueError("at least one slide is required")
    else:
        changes = apply_edits(deck, spec["edits"])
        if not changes:
            raise ValueError("at least one edit is required")
    args.out.mkdir(parents=True, exist_ok=True)
    output = args.out / "presentation.pptx"
    if output.resolve() == args.original.resolve():
        raise ValueError("choose an output directory distinct from the original")
    deck.save(str(output))
    after = describe(presentation(output))
    report = copy_master_report(before, after)
    report["page_diff"] = [{"page":i+1, "changed":old!=new,
                            "layout_before":old["layout"], "layout_after":new["layout"]}
                           for i,(old,new) in enumerate(zip(before["slides"],after["slides"]))] if args.command=="edit" else []
    preview = render_preview(output)
    case = json.loads(args.case.read_text(encoding="utf-8")) if args.case else {}
    provenance = changes if changes else [{"slide": i, "evidence": slide.get("evidence") or []}
                                           for i, slide in enumerate(spec["slides"], 1)]
    outputs = {"pptx": output.name, "preview_pdf": preview}
    uncertainty = [] if preview else ["Render the native PPTX with the provided office renderer for inspection."]
    if not report["size_unchanged"] or not report["master_layouts_unchanged"]:
        uncertainty.append("Slide dimensions or master layout inventory changed.")
    if args.command == "edit":
        affected = {(change["slide"], change["shape_id"]): change["after"] for change in changes}
        if len(before["slides"]) != len(after["slides"]):
            uncertainty.append("Slide count changed during a local edit.")
        for old, new in zip(before["slides"], after["slides"]):
            expected = {shape["id"]: affected.get((old["index"], shape["id"]), shape["text"])
                        for shape in old["shapes"]}
            actual = {shape["id"]: shape["text"] for shape in new["shapes"]}
            if expected != actual or old["layout"] != new["layout"]:
                uncertainty.append(f"Unexpected change on slide {old['index']}.")
        report["verified_text_edits"] = not any("Unexpected change" in u for u in uncertainty)
    else:
        changes.append({"step": "adapt", "template": args.original.name,
                        "layouts": report["slide_layouts"]})
    result = {"case_id": case.get("case_id") or case.get("id") or spec.get("case_id"),
              "status": "partial" if uncertainty else "complete", "outputs": outputs,
              "template": report, "provenance": provenance,
              "change_log": changes, "uncertainty": uncertainty,
              "sources": [args.original.name] + [p.name for p in args.source],
              "slides": after["slides"], "output_contract": {}}
    (args.out / "deck_spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf8")
    result["deck_spec"] = "deck_spec.json"
    audit(result, spec, case, args.out, args.source)
    finalize(result, case, spec, args.out)
    (args.out / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    try:
        cli()
    except (ValueError, KeyError, OSError) as error:
        raise SystemExit(str(error))
