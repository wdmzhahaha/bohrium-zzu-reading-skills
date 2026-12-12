"""Read the exported presentation and build a page-by-page source and timing ledger."""
import json
import re
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from pdf_fallback import read_pdf_pages


def normalize(text):
    text = unicodedata.normalize("NFKC", str(text)).casefold().replace("−", "-")
    return re.sub(r"\s+", "", text)


def index_materials(paths):
    entries = []
    for path in paths:
        path = Path(path)
        if not path.is_file() or path.name in {"case.json", "task.md"}:
            continue
        if path.suffix.lower() == ".pdf":
            for number, text in read_pdf_pages(path):
                entries.append((f"{path.name}, p. {number}", normalize(text)))
        elif path.suffix.lower() in {".txt", ".md", ".csv", ".tsv", ".json"}:
            lines = path.read_text(encoding="utf8", errors="replace").splitlines()
            for first in range(0, len(lines), 10):
                stop = min(first + 18, len(lines))
                entries.append((f"{path.name}, lines {first+1}-{stop}", normalize(" ".join(lines[first:stop]))))
    return entries


def readback(pptx):
    import posixpath
    with zipfile.ZipFile(pptx) as archive:
        def xml(name):
            return ET.fromstring(archive.read(name))

        def targets(part):
            parent, name = posixpath.split(part)
            path = posixpath.join(parent, "_rels", name + ".rels")
            if path not in archive.namelist():
                return {}
            return {rel.get("Id"): posixpath.normpath(posixpath.join(parent, rel.get("Target"))).lstrip("/")
                    for rel in xml(path) if rel.get("TargetMode") != "External"}

        pres = "ppt/presentation.xml"
        relationships = targets(pres)
        size = xml(pres).find("./{*}sldSz")
        canvas = int(size.get("cx")), int(size.get("cy"))
        pages = []
        for slide in xml(pres).findall("./{*}sldIdLst/{*}sldId"):
            rid = next(v for k, v in slide.attrib.items() if k.endswith("}id"))
            part = relationships[rid]
            rels = list(targets(part).values())
            layout = next((p for p in rels if p.startswith("ppt/slideLayouts/")), "")
            notes = next((p for p in rels if p.startswith("ppt/notesSlides/")), "")
            geometry = []
            for shape in xml(part).findall("./{*}cSld/{*}spTree/{*}sp"):
                if not any((t.text or "").strip() for t in shape.iterfind(".//{*}t")):
                    continue
                pos = shape.find("./{*}spPr/{*}xfrm/{*}off")
                extent = shape.find("./{*}spPr/{*}xfrm/{*}ext")
                if pos is None or extent is None:
                    continue  # A placeholder can inherit its geometry from the layout.
                x, y = int(pos.get("x")), int(pos.get("y"))
                w, h = int(extent.get("cx")), int(extent.get("cy"))
                if min(w, h) < 12700 or x < 0 or y < 0 or x+w > canvas[0] or y+h > canvas[1]:
                    geometry.append({"name": shape.find("./{*}nvSpPr/{*}cNvPr").get("name"),
                                     "box_emu": [x,y,w,h]})
            pages.append({"layout_part": layout, "notes_part": notes, "invalid_boxes": geometry,
                          "text": "\n".join(t.text or "" for t in xml(part).iterfind(".//{*}t")),
                          "notes": "\n".join(t.text or "" for t in xml(notes).iterfind(".//{*}t")) if notes else "",
                          "layout_present": layout in archive.namelist()})
        return pages


def audit(result, spec, case, out, paths):
    deck = spec.get("deck") or {}
    plan = spec.get("slides") or []
    pages = readback(out / result["outputs"]["pptx"])
    index = index_materials(paths)
    ledger = []
    issues = []
    required = case.get("slide_count") or deck.get("slide_count")
    if str(required).isdigit() and len(pages) != int(required):
        issues.append(f"requested {required} slides, found {len(pages)}")
    if plan and len(plan) != len(pages):
        issues.append("slide count differs from spec")
    elapsed = 0.0
    for i, page in enumerate(pages, 1):
        raw = plan[i-1] if i <= len(plan) else {}
        title = raw.get("title", "")
        missing = [str(t) for t in [title, *raw.get("bullets", [])] if normalize(t) not in normalize(page["text"])]
        if missing:
            issues.append(f"slide {i}: missing text {missing[:2]}")
        if page["invalid_boxes"]:
            issues.append(f"slide {i}: invalid text bounds {page['invalid_boxes']}")
        if not page["layout_present"]:
            issues.append(f"slide {i}: layout link is missing")
        notes = raw.get("notes") or ""
        if notes and normalize(notes) not in normalize(page["notes"]):
            issues.append(f"slide {i}: speaker notes differ")
        if plan and not notes:
            issues.append(f"slide {i}: speaker notes absent")
        refs = []
        for quote in raw.get("evidence") or []:
            key = normalize(quote)
            hits = [loc for loc, material in index if len(key) >= 4 and key in material]
            refs.append({"quote": quote, "locations": hits[:5]})
            if not hits:
                issues.append(f"slide {i}: verify quote {str(quote)[:65]}")
        if plan and raw.get("layout") != "title" and not refs:
            issues.append(f"slide {i}: add evidence")
        duration = float(raw.get("minutes") or 0)
        ledger.append({"slide": i, "claim": title, "role": raw.get("kicker", ""),
                       "start_min": round(elapsed, 3), "duration_min": duration,
                       "speaker_notes": page["notes"], "source_matches": refs,
                       "declared_locations": raw.get("evidence_locs", []),
                       "layout": page["layout_part"], "questions": raw.get("qa", []),
                       "transition": raw.get("transition", "")})
        elapsed += duration
    target = case.get("duration_min") or deck.get("duration_min")
    if target and (abs(elapsed - float(target)) > 0.05 or any(row["duration_min"] <= 0 for row in ledger)):
        issues.append(f"allocate every page within the time slot: {elapsed:.2f} / {target} min")
    result["presentation_plan"] = ledger
    result["audience"] = case.get("audience") or deck.get("audience")
    result["duration_min"] = round(elapsed, 3)
    result["slide_count"] = len(pages)
    from speaker import review, note_extras
    review(result, spec, out, ledger, issues)
    for i,(slide,page) in enumerate(zip(plan,pages),1):
        if normalize(note_extras(slide)) not in normalize(page["notes"]):
            issues.append(f"slide {i}: missing transition or Q&A in saved speaker notes")
    result.setdefault("checks", []).append({"check": "pptx_readback", "status": "partial" if issues else "pass",
                                           "detail": issues or f"{len(pages)} slides reopened in presentation order"})
    result.setdefault("uncertainty", []).extend(issues)
    if issues and result["status"] == "complete":
        result["status"] = "partial"
    (out / "presentation_plan.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf8")
    result["outputs"]["presentation_plan"] = "presentation_plan.json"
    return result
