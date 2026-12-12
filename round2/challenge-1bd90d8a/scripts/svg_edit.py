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
    original = read(args.source)
    slots = nodes(original)
    before = {key: node.data for key, node in slots.items()}
    if not args.spec:
        print(json.dumps(before, ensure_ascii=False, indent=2))
        return
    spec = json.loads(args.spec.read_bytes())
    case = json.loads(args.case.read_bytes()) if args.case else {}
    changes = spec.get("edits") or []
    expected = dict(before)
    if not changes:
        raise ValueError("supply at least one requested text edit")
    for change in changes:
        key = change["slot"]
        if key not in slots or slots[key].data != change["before"]:
            raise ValueError(f"unexpected starting text at {key}")
        if not isinstance(change["after"], str) or change["after"] == change["before"]:
            raise ValueError("provide revised text")
        slots[key].data = expected[key] = change["after"]
    destination = args.out / "revised.svg"
    if destination.resolve() == args.source.resolve():
        raise ValueError("keep the input file separate")
    args.out.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(original.toxml(encoding="UTF-8"))
    reopened = nodes(read(destination))
    if {key: node.data for key, node in reopened.items()} != expected:
        raise ValueError("text changes did not survive SVG round trip")
    outputs = {"svg": destination.name}
    uncertainty = ["Inspect revised text bounds against the original display size."]
    try:
        import cairosvg
        for extension, export in (("png", cairosvg.svg2png), ("pdf", cairosvg.svg2pdf)):
            target = destination.with_suffix("." + extension)
            export(url=str(destination), write_to=str(target), dpi=int(spec.get("dpi", 300)))
            outputs[extension] = target.name
    except Exception as error:
        uncertainty.append(f"Use the provided SVG renderer to complete the previews: {error}")
    result = {"case_id": case.get("case_id") or spec.get("case_id"), "status": "partial",
              "outputs": outputs, "change_log": changes, "uncertainty": uncertainty,
              "provenance": [{"source": args.source.name, "sha256": hashlib.sha256(args.source.read_bytes()).hexdigest(),
                              "text_slots": len(before), "changed_slots": [k for k in before if before[k] != expected[k]]}],
              "checks": [{"check": "unchanged_text", "status": "pass", "detail": "All text slots compared after export"}]}
    finalize(result, case, spec, args.out)
    (args.out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
