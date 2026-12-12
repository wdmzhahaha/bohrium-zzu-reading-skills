#!/usr/bin/env python3
"""Read an existing .pptx into a deck spec, so a supplied template or starting deck can be
adapted instead of replaced.

No third-party dependency: the package is a zip of OOXML parts, so this walks
`ppt/slides/slideN.xml`, reads each shape's text runs and geometry, and records the theme
colours and fonts from `ppt/theme/theme1.xml`. The result is a spec the deck builder can
re-emit, which is what "adapt the provided template" actually requires.

    python pptx_in.py --pptx template.pptx --out deck_spec.json [--title "..."]
"""
import argparse
import json
import re
import sys
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
}
EMU_PER_PT = 12700


def _emu_pt(value):
    try:
        return round(int(value) / EMU_PER_PT, 1)
    except (TypeError, ValueError):
        return None


def read_theme(zf):
    """Pull the accent colours and font names the template actually uses."""
    out = {"colors": {}, "major_font": "", "minor_font": ""}
    try:
        xml = zf.read("ppt/theme/theme1.xml")
    except KeyError:
        return out
    root = ET.fromstring(xml)
    for scheme in root.findall(".//a:clrScheme", NS):
        for child in list(scheme):
            name = child.tag.split("}")[-1]
            clr = child.find(".//a:srgbClr", NS)
            if clr is not None:
                out["colors"][name] = clr.get("val")
    for tag, key in (("majorFont", "major_font"), ("minorFont", "minor_font")):
        node = root.find(".//a:%s/a:latin" % tag, NS)
        if node is not None:
            out[key] = node.get("typeface") or ""
    return out


def read_slide_size(zf):
    try:
        xml = zf.read("ppt/presentation.xml")
    except KeyError:
        return None
    m = re.search(rb'<p:sldSz cx="(\d+)" cy="(\d+)"', xml)
    if not m:
        return None
    cx, cy = int(m.group(1)), int(m.group(2))
    aspect = "16:9" if abs(cx / cy - 16 / 9) < 0.05 else (
        "4:3" if abs(cx / cy - 4 / 3) < 0.05 else "%0.3f:1" % (cx / cy))
    return {"cx": cx, "cy": cy, "aspect": aspect,
            "width_pt": round(cx / EMU_PER_PT, 1), "height_pt": round(cy / EMU_PER_PT, 1)}


def _shape_text(shape):
    body = shape.find("p:txBody", NS)
    if body is None:
        return None
    lines, current = [], []
    for para in body.findall("a:p", NS):
        para_text = "".join(t.text or "" for t in para.findall(".//a:t", NS)).strip()
        if para_text:
            current.append(para_text)
    if current:
        lines.append("\n".join(current))
    return lines[0] if lines else None


def read_slides(zf):
    slides = []
    names = sorted(n for n in zf.namelist()
                   if re.match(r"ppt/slides/slide\d+\.xml$", n))
    for name in names:
        root = ET.fromstring(zf.read(name))
        texts = []
        for shape in root.findall(".//p:sp", NS):
            text = _shape_text(shape)
            if not text:
                continue
            off = shape.find(".//a:off", NS)
            ext = shape.find(".//a:ext", NS)
            ph = shape.find(".//p:ph", NS)
            texts.append({"text": text,
                          "placeholder": ph.get("type") if ph is not None else None,
                          "x_pt": _emu_pt(off.get("x")) if off is not None else None,
                          "y_pt": _emu_pt(off.get("y")) if off is not None else None,
                          "w_pt": _emu_pt(ext.get("cx")) if ext is not None else None,
                          "h_pt": _emu_pt(ext.get("cy")) if ext is not None else None})
        slides.append({"part": name, "shapes": texts})
    return slides


def spec_from_pptx(path, title=None):
    with zipfile.ZipFile(str(path)) as zf:
        theme = read_theme(zf)
        size = read_slide_size(zf)
        slides = read_slides(zf)

    accent = theme["colors"].get("accent1", "1F4E79")
    theme_name = {(True): "science_blue"}.get(True)
    for name, tokens in (("science_blue", "1F4E79"), ("teal", "0F6E6E"),
                         ("graphite", "404040")):
        if theme["colors"].get("accent1", "").upper() == tokens:
            theme_name = name
            break

    spec = {"case_id": "", "deck": {"name": "imported-deck",
                                    "title": title or "",
                                    "subtitle": "", "author": "",
                                    "theme": theme_name,
                                    "aspect": (size or {}).get("aspect", "16:9")},
            "slides": [], "change_log": [],
            "source_template": {"file": Path(path).name,
                                "slide_size_pt": size,
                                "theme_colors": theme["colors"],
                                "major_font": theme["major_font"],
                                "minor_font": theme["minor_font"],
                                "accent1": accent}}

    for i, slide in enumerate(slides):
        shapes = [s for s in slide["shapes"] if s["text"]]
        if not shapes:
            spec["slides"].append({"layout": "bullets", "title": "(empty slide)",
                                   "bullets": [], "evidence": [], "notes": ""})
            continue
        title_shape = next((s for s in shapes if s["placeholder"] in {"title", "ctrTitle"}), None)
        if title_shape is None:
            title_shape = min(shapes, key=lambda s: (s["y_pt"] is None, s["y_pt"] or 0))
        kicker_shape = None
        for cand in shapes:
            if cand is title_shape:
                continue
            text = cand["text"].split("\n")[0].strip()
            if text and text.isupper() and len(text) <= 24 and (cand["y_pt"] or 999) < 70:
                kicker_shape = cand
                break
        rest = [s for s in shapes if s is not title_shape and s is not kicker_shape]
        bullets = []
        for s in rest:
            bullets.extend(line.strip() for line in s["text"].split("\n") if line.strip())
        is_title = i == 0 and (title_shape.get("placeholder") in {"ctrTitle", "title"}
                               or (title_shape.get("y_pt") or 0) < 200)
        spec["slides"].append({"layout": "title" if is_title else "bullets",
                               "kicker": kicker_shape["text"].split("\n")[0] if kicker_shape else "",
                               "title": title_shape["text"].split("\n")[0],
                               "bullets": bullets[:8],
                               "evidence": [], "notes": "",
                               "imported_shape_count": len(shapes)})
    spec["change_log"].append({"step": "import", "detail":
                               "deck_spec derived from %s (%d slides, theme %s)"
                               % (Path(path).name, len(slides), spec["deck"]["theme"])})
    return spec


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pptx_in.py")
    ap.add_argument("--pptx", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title")
    args = ap.parse_args(argv)
    spec = spec_from_pptx(args.pptx, args.title)
    Path(args.out).write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": "imported", "slides": len(spec["slides"]),
                      "theme": spec["deck"]["theme"], "aspect": spec["deck"]["aspect"],
                      "template": spec.get("source_template", {}).get("file")},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
