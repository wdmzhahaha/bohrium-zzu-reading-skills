#!/usr/bin/env python3
"""Dependency-free PPTX writer plus a deterministic preview renderer.

A deck is described by `deck_spec.json` (slides, bullets, evidence, notes). The writer
emits real OOXML parts (presentation, master, layout, theme, slides, notes) with the
standard library only, so the result opens as an editable .pptx in PowerPoint, Keynote,
WPS and LibreOffice. The preview renderer draws the same layout model with matplotlib so a
reviewer can see the slides without Office installed.
"""
import json
import math
import os
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

EMU_PER_INCH = 914400
EMU_PER_PT = 12700
SLIDE_W = 12192000  # 13.333 in
SLIDE_H = 6858000   # 7.5 in
MM_PER_INCH = 25.4
PT_TO_MM = 25.4 / 72.0

THEMES = {
    "science_blue": {"accent1": "1F4E79", "accent2": "2E75B6", "accent3": "C0504D",
                     "text": "1A1A1A", "muted": "595959", "bg": "FFFFFF"},
    "graphite": {"accent1": "404040", "accent2": "7F7F7F", "accent3": "A6A6A6",
                 "text": "1A1A1A", "muted": "595959", "bg": "FFFFFF"},
    "teal": {"accent1": "0F6E6E", "accent2": "2A9D8F", "accent3": "E76F51",
             "text": "1A1A1A", "muted": "595959", "bg": "FFFFFF"},
}


def _emu_pt(pt):
    return int(round(pt * EMU_PER_PT))


def _p(text, size, bold=False, color="1A1A1A", bullet=False, space_after=6,
       align="l", level=0):
    """One <a:p>. Bullets use a real buChar so the text stays editable as a list."""
    algn = {"l": "l", "c": "ctr", "r": "r"}.get(align, "l")
    parts = ['<a:p>', '<a:pPr algn="%s" marL="%d" indent="%d">'
             % (algn, 285750 * (level + 1) if bullet else 0,
                -285750 if bullet else 0)]
    parts.append('<a:lnSpc><a:spcPct val="100000"/></a:lnSpc>'
                 '<a:spcBef><a:spcPts val="0"/></a:spcBef>'
                 '<a:spcAft><a:spcPts val="%d"/></a:spcAft>' % int(space_after * 100))
    if bullet:
        parts.append('<a:buFont typeface="Arial"/><a:buChar char="&#8226;"/>')
    else:
        parts.append('<a:buNone/>')
    parts.append('</a:pPr>')
    run = '<a:r><a:rPr lang="en-US" sz="%d" b="%d" dirty="0"><a:solidFill><a:srgbClr val="%s"/>' \
          '</a:solidFill><a:latin typeface="+mn-lt"/></a:rPr><a:t>%s</a:t></a:r>' \
          % (int(size * 100), 1 if bold else 0, color, escape(text))
    parts.append(run)
    parts.append('<a:endParaRPr lang="en-US" sz="%d"/>' % int(size * 100))
    parts.append('</a:p>')
    return "".join(parts)


def _textbox(shape_id, name, x, y, w, h, paragraphs, anchor="t", wrap="square"):
    return (
        '<p:sp><p:nvSpPr><p:cNvPr id="%d" name="%s"/><p:cNvSpPr txBox="1"/>'
        '<p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="%d" y="%d"/>'
        '<a:ext cx="%d" cy="%d"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        '<a:noFill/></p:spPr><p:txBody><a:bodyPr wrap="%s" anchor="%s" lIns="0" tIns="0" '
        'rIns="0" bIns="0"><a:normAutofit/></a:bodyPr><a:lstStyle/>%s</p:txBody></p:sp>'
        % (shape_id, escape(name), _emu_pt(x), _emu_pt(y), _emu_pt(w), _emu_pt(h), wrap, anchor,
           "".join(paragraphs)))


def _rect(shape_id, name, x, y, w, h, color):
    return ('<p:sp><p:nvSpPr><p:cNvPr id="%d" name="%s"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            '<p:spPr><a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            '<a:solidFill><a:srgbClr val="%s"/></a:solidFill><a:ln><a:noFill/></a:ln>'
            '</p:spPr></p:sp>'
            % (shape_id, escape(name), _emu_pt(x), _emu_pt(y), _emu_pt(w), _emu_pt(h), color))


class DeckLayout:
    """Slide geometry in points, shared by the OOXML writer and the preview renderer."""

    def __init__(self, spec):
        self.spec = spec
        deck = spec.get("deck") or {}
        self.theme = THEMES.get(str(deck.get("theme") or "science_blue"),
                                THEMES["science_blue"])
        self.title = str(deck.get("title") or "")
        self.subtitle = str(deck.get("subtitle") or "")
        self.author = str(deck.get("author") or "")
        self.slides = []
        aspect = str(deck.get("aspect") or "16:9")
        if aspect.replace(" ", "") in {"4:3", "4x3"}:
            self.w_emu, self.h_emu = 9144000, 6858000
        else:
            self.w_emu, self.h_emu = 12192000, 6858000
        self.width_pt = self.w_emu / EMU_PER_PT
        self.height_pt = self.h_emu / EMU_PER_PT

    def slide(self, raw, index):
        layout = str(raw.get("layout") or "bullets")
        title = str(raw.get("title") or "")
        bullets = [str(b) for b in (raw.get("bullets") or [])]
        evidence = [str(e) for e in (raw.get("evidence") or [])]
        from speaker import note_extras
        notes = (str(raw.get("notes") or "")+"\n"+note_extras(raw)).strip()
        locations = [str(loc) for loc in raw.get("evidence_locs") or [] if loc]
        citation = " · ".join(dict.fromkeys(locations)) or " · ".join(evidence)
        if len(citation) > 110:
            citation = citation[:107].rstrip() + "…"
        if evidence:
            notes += "\n\n" + "\n".join(evidence + locations)
        kicker = str(raw.get("kicker") or "")
        return {"index": index, "layout": layout, "title": title, "bullets": bullets,
                "evidence": evidence, "citation": citation, "notes": notes, "kicker": kicker,
                "title_size": float(raw.get("title_size") or (28 if index else 32)),
                "body_size": float(raw.get("body_size") or 18)}


def build_layout(spec):
    lay = DeckLayout(spec)
    for i, raw in enumerate(spec.get("slides") or []):
        lay.slides.append(lay.slide(raw, i))
    if not lay.slides:
        raise ValueError("deck has no slides")
    return lay


# --------------------------------------------------------------------------- pptx
def _slide_xml(lay, slide):
    shapes = []
    sid = 2
    margin = 60.0
    accent = lay.theme["accent1"]
    text_color = lay.theme["text"]
    muted = lay.theme["muted"]

    if slide["index"] == 0 and slide["layout"] == "title":
        shapes.append(_rect(sid, "accent", 0, 0, lay.width_pt, 8, accent))
        sid += 1
        shapes.append(_textbox(sid, "title", margin, 190, lay.width_pt - 2 * margin, 90,
                               [_p(slide["title"] or lay.title, 34, True, text_color)]))
        sid += 1
        if slide["bullets"]:
            shapes.append(_textbox(sid, "subtitle", margin, 300, lay.width_pt - 2 * margin, 65,
                                   [_p(slide["bullets"][0], 18, False, muted)]))
            sid += 1
        if len(slide["bullets"]) > 1:
            shapes.append(_textbox(sid, "presenter", margin, 380,
                                   lay.width_pt - 2 * margin, 60,
                                   [_p(slide["bullets"][1], 14, False, muted)]))
            sid += 1
    else:
        if slide["kicker"]:
            shapes.append(_textbox(sid, "kicker", margin, 34, lay.width_pt - 2 * margin, 24,
                                   [_p(slide["kicker"].upper(), 11, True, accent)]))
            sid += 1
        shapes.append(_textbox(sid, "title", margin,
                               56 if slide["kicker"] else 40,
                               lay.width_pt - 2 * margin, 80,
                               [_p(slide["title"], slide["title_size"], True, text_color)]))
        sid += 1
        shapes.append(_rect(sid, "rule", margin, 141, 120, 3, accent))
        sid += 1

        body_top = 164.0
        body_h = lay.height_pt - body_top - (56 if slide["evidence"] else 26)
        if slide["layout"] == "two_col" and len(slide["bullets"]) > 3:
            half = (len(slide["bullets"]) + 1) // 2
            left = slide["bullets"][:half]
            right = slide["bullets"][half:]
            col_w = (lay.width_pt - 2 * margin - 30) / 2.0
            shapes.append(_textbox(sid, "body-left", margin, body_top, col_w, body_h,
                                   [_p(b, slide["body_size"], False, text_color, True, 10)
                                    for b in left]))
            sid += 1
            shapes.append(_textbox(sid, "body-right", margin + col_w + 30, body_top,
                                   col_w, body_h,
                                   [_p(b, slide["body_size"], False, text_color, True, 10)
                                    for b in right]))
            sid += 1
        else:
            shapes.append(_textbox(sid, "body", margin, body_top,
                                   lay.width_pt - 2 * margin, body_h,
                                   [_p(b, slide["body_size"], False, text_color, True, 10)
                                    for b in slide["bullets"]]))
            sid += 1

        if slide["evidence"]:
            shapes.append(_textbox(sid, "evidence", margin, lay.height_pt - 44,
                                   lay.width_pt - 2 * margin, 30,
                                   [_p(slide["citation"], 11,
                                       False, muted)]))
            sid += 1

    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/>'
            '<p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/>'
            '<a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/>'
            '</a:xfrm></p:grpSpPr>%s</p:spTree></p:cSld>'
            '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
            % "".join(shapes))


def _notes_xml(slide):
    text = slide["notes"] or ""
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/>'
            '<p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/>'
            '<a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm>'
            '</p:grpSpPr><p:sp><p:nvSpPr><p:cNvPr id="2" name="Notes"/>'
            '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr>'
            '<p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr><p:spPr/>'
            '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="en-US"/>'
            '<a:t>%s</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld>'
            '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:notes>'
            % "</a:t></a:r></a:p><a:p><a:r><a:t>".join(escape(line) for line in text.split("\n")))


def _theme_xml(theme):
    def clr(name, value):
        return '<a:%s><a:srgbClr val="%s"/></a:%s>' % (name, value, name)

    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'name="forged">'
            '<a:themeElements><a:clrScheme name="forged">'
            '<a:dk1><a:srgbClr val="000000"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>'
            + clr("dk2", theme["text"]) + clr("lt2", "F2F2F2")
            + clr("accent1", theme["accent1"]) + clr("accent2", theme["accent2"])
            + clr("accent3", theme["accent3"]) + clr("accent4", theme["muted"])
            + clr("accent5", "8FAADC") + clr("accent6", "D9D9D9")
            + '<a:hlink><a:srgbClr val="1F4E79"/></a:hlink>'
              '<a:folHlink><a:srgbClr val="7F7F7F"/></a:folHlink></a:clrScheme>'
            '<a:fontScheme name="forged"><a:majorFont><a:latin typeface="Calibri Light"/>'
            '<a:ea typeface="Noto Sans CJK SC"/><a:cs typeface=""/></a:majorFont>'
            '<a:minorFont><a:latin typeface="Calibri"/><a:ea typeface="Noto Sans CJK SC"/>'
            '<a:cs typeface=""/></a:minorFont></a:fontScheme>'
            '<a:fmtScheme name="forged">'
            '<a:fillStyleLst><a:solidFill><a:schemeClr val="accent1"/></a:solidFill>'
            '<a:solidFill><a:schemeClr val="accent2"/></a:solidFill>'
            '<a:solidFill><a:schemeClr val="accent3"/></a:solidFill></a:fillStyleLst>'
            '<a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="accent1"/>'
            '</a:solidFill></a:ln><a:ln w="19050"><a:solidFill><a:schemeClr val="accent2"/>'
            '</a:solidFill></a:ln><a:ln w="28575"><a:solidFill><a:schemeClr val="accent3"/>'
            '</a:solidFill></a:ln></a:lnStyleLst>'
            '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle>'
            '<a:effectStyle><a:effectLst/></a:effectStyle>'
            '<a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
            '<a:bgFillStyleLst><a:solidFill><a:schemeClr val="lt1"/></a:solidFill>'
            '<a:solidFill><a:schemeClr val="lt2"/></a:solidFill>'
            '<a:solidFill><a:schemeClr val="accent1"/></a:solidFill></a:bgFillStyleLst>'
            '</a:fmtScheme></a:themeElements></a:theme>')


PRES_NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
           'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
           'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')


def write_pptx(lay, out_path):
    n = len(lay.slides)
    files = {}
    files["[Content_Types].xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
        + "".join('<Override PartName="/ppt/slides/slide%d.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>' % (i + 1) for i in range(n))
        + "".join('<Override PartName="/ppt/notesSlides/notesSlide%d.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>' % (i + 1) for i in range(n))
        + '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
          '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
          '</Types>')

    files["_rels/.rels"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
        '</Relationships>')

    files["docProps/core.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        '<dc:title>%s</dc:title><dc:creator>%s</dc:creator></cp:coreProperties>'
        % (escape(lay.title), escape(lay.author or "forged")))

    files["docProps/app.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        '<Slides>%d</Slides><Application>pptxforge</Application></Properties>' % n)

    ids = "".join('<p:sldId id="%d" r:id="rId%d"/>' % (256 + i, i + 2) for i in range(n))
    files["ppt/presentation.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation %s><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/>'
        '</p:sldMasterIdLst><p:sldIdLst>%s</p:sldIdLst>'
        '<p:sldSz cx="%d" cy="%d"/><p:notesSz cx="6858000" cy="9144000"/>'
        '</p:presentation>' % (PRES_NS, ids, lay.w_emu, lay.h_emu))

    pres_rels = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>']
    for i in range(n):
        pres_rels.append('<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide%d.xml"/>' % (i + 2, i + 1))
    pres_rels.append('<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>' % (n + 2))
    pres_rels.append('</Relationships>')
    files["ppt/_rels/presentation.xml.rels"] = "".join(pres_rels)

    files["ppt/slideMasters/slideMaster1.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldMaster %s><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/>'
        '<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/>'
        '<a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm>'
        '</p:grpSpPr></p:spTree></p:cSld>'
        '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" '
        'accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" '
        'accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
        '</p:sldMaster>' % PRES_NS)

    files["ppt/slideMasters/_rels/slideMaster1.xml.rels"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        '</Relationships>')

    files["ppt/slideLayouts/slideLayout1.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldLayout %s type="blank" preserve="1"><p:cSld name="Blank">'
        '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/>'
        '</p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree>'
        '</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>' % PRES_NS)

    files["ppt/slideLayouts/_rels/slideLayout1.xml.rels"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
        '</Relationships>')

    files["ppt/theme/theme1.xml"] = _theme_xml(lay.theme)

    for i, slide in enumerate(lay.slides):
        files["ppt/slides/slide%d.xml" % (i + 1)] = _slide_xml(lay, slide)
        files["ppt/slides/_rels/slide%d.xml.rels" % (i + 1)] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide%d.xml"/>'
            '</Relationships>' % (i + 1))
        files["ppt/notesSlides/notesSlide%d.xml" % (i + 1)] = _notes_xml(slide)
        files["ppt/notesSlides/_rels/notesSlide%d.xml.rels" % (i + 1)] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="../slides/slide%d.xml"/>'
            '</Relationships>' % (i + 1))

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data.encode("utf-8"))
    return str(out_path)


# --------------------------------------------------------------------------- preview
def write_preview(lay, out_png_prefix, out_pdf=None, dpi=200):
    written, notes = [], []
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Rectangle
        from matplotlib.backends.backend_pdf import PdfPages
    except Exception as exc:
        return {"written": written, "notes": ["matplotlib unavailable: %s" % exc]}

    plt.rcParams["pdf.fonttype"] = 42
    w_in = lay.w_emu / EMU_PER_INCH
    h_in = lay.h_emu / EMU_PER_INCH
    theme = lay.theme
    from matplotlib import font_manager
    available = {font.name for font in font_manager.fontManager.ttflist}
    for family in ("Noto Sans CJK SC", "Source Han Sans SC", "Microsoft YaHei", "SimHei"):
        if family in available:
            plt.rcParams["font.family"] = [family, "DejaVu Sans"]
            break

    def draw(fig, slide):
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, lay.width_pt)
        ax.set_ylim(lay.height_pt, 0)
        ax.axis("off")
        margin = 60.0
        if slide["index"] == 0 and slide["layout"] == "title":
            ax.add_patch(Rectangle((0, 0), lay.width_pt, 8, facecolor="#" + theme["accent1"]))
            ax.text(margin, 235, slide["title"] or lay.title, fontsize=24, fontweight="bold",
                    va="center", color="#" + theme["text"])
            if slide["bullets"]:
                ax.text(margin, 340, slide["bullets"][0], fontsize=13, va="center",
                        color="#" + theme["muted"])
            if len(slide["bullets"]) > 1:
                ax.text(margin, 400, slide["bullets"][1], fontsize=10, va="center",
                        color="#" + theme["muted"])
        else:
            if slide["kicker"]:
                ax.text(margin, 48, slide["kicker"].upper(), fontsize=8, fontweight="bold",
                        va="center", color="#" + theme["accent1"])
            ax.text(margin, 96 if slide["kicker"] else 82, slide["title"],
                    fontsize=slide["title_size"] * 0.75, fontweight="bold", va="center",
                    color="#" + theme["text"])
            ax.add_patch(Rectangle((margin, 141), 120, 3, facecolor="#" + theme["accent1"]))
            y = 182.0
            line_h = slide["body_size"] * 1.5
            two_columns = slide["layout"] == "two_col" and len(slide["bullets"]) > 3
            column_width = (lay.width_pt - 2 * margin - 30) / 2 if two_columns else lay.width_pt - 2 * margin
            body_x = margin
            for index, b in enumerate(slide["bullets"]):
                if two_columns and index == (len(slide["bullets"]) + 1) // 2:
                    body_x = margin + column_width + 30
                    y = 182.0
                wrapped = _wrap(b, max(8, int((column_width - 24) / (slide["body_size"] * 0.55))))
                for k, line in enumerate(wrapped):
                    prefix = "• " if k == 0 else "   "
                    ax.text(body_x, y, prefix + line, fontsize=slide["body_size"] * 0.78,
                            va="center", color="#" + theme["text"])
                    y += line_h * 0.62
                y += 6
            if slide["evidence"]:
                ax.text(margin, lay.height_pt - 34,
                        slide["citation"], fontsize=7.5,
                        va="center", color="#" + theme["muted"])
        return ax

    pages = []
    if out_pdf:
        try:
            pdf = PdfPages(out_pdf)
            for slide in lay.slides:
                fig = plt.figure(figsize=(w_in, h_in), dpi=dpi)
                draw(fig, slide)
                pdf.savefig(fig, facecolor="white")
                plt.close(fig)
            pdf.close()
            written.append(out_pdf)
        except Exception as exc:
            notes.append("PDF preview failed: %s" % exc)
        pages = []

    for slide in lay.slides:
        path = "%s-%02d.png" % (out_png_prefix, slide["index"] + 1)
        try:
            fig = plt.figure(figsize=(w_in, h_in), dpi=dpi)
            draw(fig, slide)
            fig.savefig(path, dpi=dpi, facecolor="white")
            plt.close(fig)
            written.append(path)
        except Exception as exc:
            notes.append("PNG preview failed for slide %d: %s" % (slide["index"] + 1, exc))
    return {"written": written, "notes": notes}


def _wrap(text, width):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines or [""]
