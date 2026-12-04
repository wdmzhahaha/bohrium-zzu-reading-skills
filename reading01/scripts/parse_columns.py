"""Extract academic PDF blocks and infer conventional two-column reading order."""
import argparse
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from collections import defaultdict
import unicodedata


def make_block(page, index, bbox, content):
    return {"id": f"P{page}B{index}", "bbox": [round(x, 2) for x in bbox], "text": content.strip()}

CAPTION = re.compile(
    r"^(?P<kind>table|fig(?:ure)?\.?|[图表])\s*(?P<label>(?:[A-Za-z]\.?)?\d+[a-z]?)"
    r"(?:\s*[:：.]\s*|\s+(?=[(（A-Z]))", re.I,
)
PAGE_LIMIT = re.compile(r"(\d+)(?::(\d+))?")


def bbox(values):
    return [round(float(x), 2) for x in values]


def inside_fraction(inner, outer):
    width = max(0, min(inner[2], outer[2]) - max(inner[0], outer[0]))
    height = max(0, min(inner[3], outer[3]) - max(inner[1], outer[1]))
    area = (inner[2] - inner[0]) * (inner[3] - inner[1])
    return width * height / area if area > 0 else 0


def overlapping_lines(blocks, box):
    return [line["id"] for block in blocks for line in block.get("lines", [])
            if inside_fraction(line["bbox"], box) >= 0.65]


def caption_candidates(blocks):
    candidates = []
    for block in blocks:
        first = block["text"].splitlines()[0]
        match = CAPTION.match(first)
        if not match:
            continue
        kind = "table" if match["kind"].lower() in {"table", "表"} else "figure"
        tail = first[match.end():]
        if re.match(r"(?:shows?|indicates?|illustrates?|summari[sz]es?|reports?|compares?| depicts?)\b"
                    r"|(?:显示|给出|说明|列出)", tail, re.I):
            continue
        candidates.append({"id": block["id"], "bbox": block["bbox"], "text": block["text"],
                           "kind": kind, "label": match["label"]})
    return candidates


def native_blocks(page, page_index, flags, textpage=None, method="native"):
    records = []
    for number, block in enumerate(page.get_text("dict", flags=flags, textpage=textpage)["blocks"], 1):
        if block["type"] != 0:
            continue
        lines = []
        for index, line in enumerate(block["lines"], 1):
            text = "".join(span["text"] for span in line["spans"]).strip()
            if text:
                lines.append({"id": f"P{page_index}B{number}L{index}", "bbox": bbox(line["bbox"]),
                              "text": text, "direction": list(line["dir"]),
                              "baseline_y": round(line["spans"][0]["origin"][1], 2)})
        if lines:
            record = make_block(page_index, number, block["bbox"], "\n".join(line["text"] for line in lines))
            records.append(dict(record, lines=lines, source=method))
    return records


def table_cells(table, blocks):
    rows = table.extract()
    return rows, [
        {"row": row_no, "column": column_no, "bbox": bbox(cell), "text": rows[row_no - 1][column_no - 1],
         "line_ids": overlapping_lines(blocks, cell)}
        for row_no, row in enumerate(table.rows, 1)
        for column_no, cell in enumerate(row.cells, 1) if cell is not None
    ]


def table_text_rows(blocks, table_box):
    lines = [line for block in blocks for line in block.get("lines", [])
             if abs(line["direction"][0]) >= 0.98 and inside_fraction(line["bbox"], table_box) >= 0.65]
    rows = []
    for line in sorted(lines, key=lambda line: (line["baseline_y"], line["bbox"][0])):
        if not rows or line["baseline_y"] - rows[-1]["baseline_y"] > 1.5:
            rows.append({"baseline_y": line["baseline_y"], "items": []})
        rows[-1]["items"].append({"line_id": line["id"], "bbox": line["bbox"], "text": line["text"]})
    for row in rows:
        row["items"].sort(key=lambda item: item["bbox"][0])
    return rows


def structural_regions(page, blocks, page_index):
    captions = caption_candidates(blocks)
    if not captions:
        return {"status": "no_caption_candidates", "captions": [], "tables": [],
                "image_regions": [], "vector_regions": []}
    def nearby_caption(bbox, kind):
        x0, y0, x1, y1 = bbox
        candidates = []
        for block in captions:
            if block["kind"] != kind:
                continue
            bx0, by0, bx1, by1 = block["bbox"]
            overlap = min(x1, bx1) - max(x0, bx0)
            gap = max(by0 - y1, y0 - by1, 0)
            if overlap >= min(x1 - x0, bx1 - bx0) * 0.5 and gap <= 60:
                candidates.append((gap, block["id"]))
        return min(candidates)[1] if candidates else None
    tables, images, vectors, errors = [], [], [], []
    if any(block["kind"] == "table" for block in captions):
        try:
            for index, table in enumerate(page.find_tables().tables, 1):
                rows, cells = table_cells(table, blocks)
                checks = []
                if any(cell is None for row in rows for cell in row):
                    checks.append("merged_or_unresolved_cells")
                if any(re.search(r"(?m)^\s*[,.;]+\s*$", cell) for row in rows for cell in row if cell):
                    checks.append("isolated_punctuation_check_decimal_alignment")
                caption_id = nearby_caption(table.bbox, "table")
                if caption_id:
                    tables.append({"id": f"P{page_index}T{index}", "bbox": bbox(table.bbox),
                                   "caption_id": caption_id, "rows": rows, "cells": cells,
                                   "positioned_text_rows": table_text_rows(blocks, table.bbox),
                                   "status": "candidate_needs_visual_verification", "checks": checks})
        except (AttributeError, RuntimeError, ValueError) as error:
            errors.append(f"table detection unavailable: {error}")
    for index, info in enumerate(page.get_image_info(), 1):
        image_box = info["bbox"]
        caption_id = nearby_caption(image_box, "figure")
        if caption_id:
            images.append({"id": f"P{page_index}I{index}", "bbox": bbox(image_box), "caption_id": caption_id})
    linked_images = {item["caption_id"] for item in images}
    try:
        if any(c["kind"] == "figure" and c["id"] not in linked_images for c in captions):
            for index, region in enumerate(page.cluster_drawings(), 1):
                if region.width < 32 or region.height < 24:
                    continue
                caption_id = nearby_caption(region, "figure")
                if caption_id and caption_id not in linked_images:
                    vectors.append({"id": f"P{page_index}V{index}", "bbox": bbox(region),
                                    "caption_id": caption_id, "status": "candidate_needs_visual_verification"})
    except (AttributeError, RuntimeError, ValueError) as error:
        errors.append(f"vector detection unavailable: {error}")
    linked = {item["caption_id"] for item in tables + images + vectors}
    return {
        "status": "partial" if errors or any(block["id"] not in linked for block in captions) else "candidates",
        "captions": [dict(c, region_linked=c["id"] in linked) for c in captions],
        "tables": tables, "image_regions": images, "vector_regions": vectors, "errors": errors,
    }


def pymupdf_pages(path, page_range=None, ocr_language=None, tessdata=None):
    import pymupdf

    pages = []
    with pymupdf.open(path) as document:
        if document.needs_pass:
            raise ValueError("encrypted PDF requires an accessible source")
        lo, hi = page_range or (1, len(document))
        if not 1 <= lo <= hi <= len(document):
            raise ValueError(f"requested pages must be within 1–{len(document)}")
        flags = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
        for index in range(lo, hi + 1):
            page = document[index - 1]
            blocks = native_blocks(page, index, flags)
            ocr = {"status": "not_requested"}
            if ocr_language and sum(len(b["text"]) for b in blocks) >= 40:
                ocr = {"status": "native_text_present"}
            elif ocr_language:
                ocr = {"status": "unavailable"}
                try:
                    textpage = page.get_textpage_ocr(flags=flags, language=ocr_language, dpi=220,
                                                    full=True, tessdata=tessdata)
                except Exception as error:  # PyMuPDF versions raise different native OCR exceptions.
                    ocr["reason"] = str(error)
                else:
                    recovered = native_blocks(page, index, flags, textpage, "ocr")
                    if recovered:
                        blocks = recovered
                    ocr = {"status": "review_required" if recovered else "no_ocr_text", "language": ocr_language}
            pages.append({"page": index, "width": page.cropbox.width, "height": page.cropbox.height,
                          "page_label": page.get_label() or None, "rotation": page.rotation,
                          "coordinate_space": "unrotated_page_points_from_top_left", "ocr": ocr,
                          "blocks": blocks, "structures": structural_regions(page, blocks, index)})
    return pages


def poppler_pages(path):
    command = shutil.which("pdftotext")
    if not command:
        raise ValueError("install PyMuPDF or Poppler pdftotext to parse a PDF")
    proc = subprocess.run([command, "-bbox-layout", "-enc", "UTF-8", str(path.resolve()), "-"],
                          capture_output=True, timeout=120)
    if proc.returncode:
        raise ValueError(proc.stderr.decode("utf-8", errors="replace").strip())
    root = ET.fromstring(proc.stdout)
    pages = []
    for index, page in enumerate(root.findall(".//{*}page"), 1):
        blocks = []
        for count, block in enumerate(page.findall(".//{*}block"), 1):
            lines = [" ".join(word.text or "" for word in line.findall("{*}word"))
                     for line in block.findall("{*}line")]
            content = "\n".join(lines).strip()
            if content:
                bbox = [float(block.attrib[key]) for key in ("xMin", "yMin", "xMax", "yMax")]
                blocks.append(make_block(index, count, bbox, content))
        pages.append({"page": index, "width": float(page.attrib["width"]),
                      "height": float(page.attrib["height"]), "rotation": None, "blocks": blocks,
                      "structures": {"status": "unavailable_in_text_fallback", "captions": [],
                                     "tables": [], "image_regions": []}})
    return pages


def load_pdf(path, page_range=None, ocr_language=None, tessdata=None):
    try:
        import pymupdf
    except ImportError:
        pages = poppler_pages(path)
        if page_range:
            lo, hi = page_range
            if not 1 <= lo <= hi <= len(pages):
                raise ValueError(f"requested pages must be within 1–{len(pages)}")
            pages = pages[lo - 1:hi]
        if ocr_language:
            for page in pages:
                page["ocr"] = {"status": "unavailable", "reason": "OCR requires PyMuPDF with Tesseract data"}
        return pages, "pdftotext-bbox-layout"
    return pymupdf_pages(path, page_range, ocr_language, tessdata), "pymupdf-lines"


def position(block):
    x0, y0, _, _ = block["bbox"]
    return y0, x0


def partition(blocks, gutter, padding):
    left, right, crossing = [], [], []
    for block in blocks:
        x0, _, x1, _ = block["bbox"]
        if x1 <= gutter - padding:
            left.append(block)
        elif x0 >= gutter + padding:
            right.append(block)
        else:
            crossing.append(block)
    return left, right, crossing


def detect_gutter(blocks, width, height):
    best = (0, None)
    candidates = sorted(range(40, 61), key=lambda n: abs(50 - n))
    for pct in candidates:
        gutter = width * pct / 100
        left, right, _ = partition(blocks, gutter, width * 0.007)
        if not left or not right:
            continue
        left_chars, right_chars = (sum(len(b["text"]) for b in side) for side in (left, right))
        top = max(min(b["bbox"][1] for b in side) for side in (left, right))
        bottom = min(max(b["bbox"][3] for b in side) for side in (left, right))
        overlap = bottom - top
        if min(left_chars, right_chars) < 35 or overlap < height * 0.08:
            continue
        score = min(left_chars, right_chars) * overlap
        if score > best[0]:
            best = (score, gutter)
    return best[1]


def order_blocks(blocks, gutter, width):
    if gutter is None:
        return [dict(block, column="single") for block in sorted(blocks, key=position)]
    left, right, spanning = partition(blocks, gutter, width * 0.007)
    out = []
    for boundary in sorted(spanning, key=position) + [None]:
        start_y = boundary["bbox"][1] if boundary else float("inf")
        for side, items in (("left", left), ("right", right)):
            before = [item for item in items if (item["bbox"][1] + item["bbox"][3]) / 2 < start_y]
            remaining_ids = {item["id"] for item in before}
            out.extend(dict(item, column=side) for item in sorted(before, key=position))
            items[:] = [item for item in items if item["id"] not in remaining_ids]
        if boundary:
            out.append(dict(boundary, column="spanning"))
    return out


def role(block, page_height):
    content = " ".join(block["text"].split())
    if re.fullmatch(r"\d{1,6}", content) and (block["bbox"][1] < page_height * 0.09 or block["bbox"][3] > page_height * 0.91):
        return "page_number_candidate"
    if caption_candidates([block]):
        return "caption_candidate"
    if re.search(r"(?:\bdoi:\s*10\.\d{4,9}/|https?://doi\.org/10\.)", content, re.I):
        return "reference_candidate"
    if len(content) < 145 and re.match(r"^(?:\d+(?:\.\d+)*\.?\s+\D|Abstract\b|References\b|摘要|参考文献)", content, re.I):
        return "section_candidate"
    return "body"


def margin_key(block, height):
    y0, y1 = block["bbox"][1::2]
    if y0 > height * 0.08 and y1 < height * 0.92:
        return None
    compact = " ".join(block["text"].split()).casefold()
    if not 5 <= len(compact) <= 130:
        return None
    edge = "top" if y0 <= height * 0.08 else "bottom"
    return edge, compact


def repeated_margins(pages):
    occurrences = defaultdict(set)
    for page in pages:
        for block in page["blocks"]:
            key = margin_key(block, page["height"])
            if key:
                occurrences[key].add(page["page"])
    return {key for key, found in occurrences.items() if len(found) >= 3}


def normalized_text(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def evidence_matches(pages, query):
    needle = normalized_text(query)
    if not needle:
        raise ValueError("search text cannot be blank")
    matches = []
    for page in pages:
        for block in page["blocks"]:
            if needle not in normalized_text(block["text"]):
                continue
            lines = block.get("lines") or [{"id": block["id"], "text": block["text"], "bbox": block["bbox"]}]
            for start in range(len(lines)):
                for end in range(start + 1, len(lines) + 1):
                    scope = lines[start:end]
                    if needle in normalized_text(" ".join(line["text"] for line in scope)):
                        if len(scope) == 1 or needle not in normalized_text(" ".join(line["text"] for line in scope[1:])):
                            matches.append({"page": page["page"], "page_label": page.get("page_label"),
                                            "block_id": block["id"], "lines": scope})
                        break
    return matches


def parse_pages(pages, method):
    result = []
    repeated = repeated_margins(pages)
    active_section = None
    for page in pages:
        height, width = page["height"], page["width"]
        blocks = page["blocks"]
        repeated_ids = {block["id"] for block in blocks if margin_key(block, height) in repeated}
        markers = [block for block in blocks
                   if block["id"] in repeated_ids or role(block, height) == "page_number_candidate"]
        body = [block for block in blocks if block not in markers]
        gutter = detect_gutter(body, width, height)
        ordered = order_blocks(body, gutter, width) + [dict(block, column="margin") for block in sorted(markers, key=position)]
        warnings = []
        if not body:
            warnings.append("no_extractable_body_text")
        if page.get("rotation"):
            warnings.append("check_rotated_page_coordinates")
        ocr_status = page.get("ocr", {}).get("status")
        if ocr_status in {"review_required", "unavailable", "no_ocr_text"}:
            warnings.append("ocr_" + ocr_status)
        enriched = []
        for block in ordered:
            block_role = "running_margin" if block["id"] in repeated_ids else role(block, height)
            if block_role == "section_candidate":
                active_section = block["id"]
            section = active_section if block["column"] != "margin" else None
            enriched.append(dict(block, role=block_role, section_candidate_id=section))
        result.append({**page, "columns": 2 if gutter is not None else 1,
                       "gutter_x": round(gutter, 2) if gutter is not None else None,
                       "warnings": warnings, "blocks": enriched})
    return {"extraction_method": method, "pages": result,
            "missing_text_pages": [page["page"] for page in result if "no_extractable_body_text" in page["warnings"]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--geometry", action="store_true", help="use a geometry fixture instead of opening a PDF")
    parser.add_argument("--pages", metavar="FIRST[:LAST]", help="physical PDF pages, inclusive")
    parser.add_argument("--ocr-language", help="Tesseract language codes, e.g. eng+chi_sim")
    parser.add_argument("--tessdata", help="optional path to the installed Tesseract language data")
    parser.add_argument("--find", action="append", default=[], metavar="TEXT", help="locate literal evidence by line")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        if args.geometry:
            pages = json.loads(args.input.read_text(encoding="utf-8-sig"))["pages"]
            method = "geometry-fixture"
        else:
            match = PAGE_LIMIT.fullmatch(args.pages) if args.pages else None
            if args.pages and not match:
                raise ValueError("--pages must be FIRST or FIRST:LAST")
            page_range = (int(match[1]), int(match[2] or match[1])) if match else None
            pages, method = load_pdf(args.input, page_range, args.ocr_language, args.tessdata)
        if not pages:
            raise ValueError("no page records found")
        result = parse_pages(pages, method)
        if args.find:
            result["evidence_queries"] = [{"query": query, "matches": evidence_matches(result["pages"], query)}
                                          for query in args.find]
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.TimeoutExpired, ET.ParseError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
