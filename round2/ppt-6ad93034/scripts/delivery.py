"""Verify the delivered files and bind requested fields to actual runtime values."""
import xml.etree.ElementTree as ET
from pathlib import Path


def check_svg(path, spec):
    root = ET.parse(path).getroot()
    ids = [n.get("id") for n in root.iter() if n.get("id")]
    texts = list(root.iter("{http://www.w3.org/2000/svg}text"))
    problems = []
    if not texts or len(ids) != len(set(ids)):
        problems.append("missing editable text or duplicate object IDs")
    if spec.get("edits") or not root.get("viewBox"):
        return problems, len(texts)
    width, height = map(float, root.get("viewBox").split()[-2:])
    for item in texts:
        if item.get("transform"):
            continue
        x, y = float(item.get("x", 0)), float(item.get("y", 0))
        if not (0 <= x <= width and 0 <= y <= height):
            problems.append("text anchor outside canvas: " + str(item.text))
    for node in spec.get("nodes", []):
        if "node-" + str(node["id"]) not in ids:
            problems.append("missing node " + str(node["id"]))
    for elem in root.iter("{http://www.w3.org/2000/svg}rect"):
        for pos, length, bound in (("x", "width", width), ("y", "height", height)):
            start = float(elem.get(pos, "0"))
            if start < -0.05 or start + float(elem.get(length, "0")) > bound + 0.05:
                problems.append("shape extends outside canvas")
    return problems, len(texts)


def finalize(result, case, spec, directory):
    directory = Path(directory)
    outputs = result["outputs"]
    findings = []
    checks = result.setdefault("checks", [])
    for kind, value in list(outputs.items()):
        names = value if isinstance(value, list) else [value]
        actual = [name for name in names if name and (directory / name).is_file()
                  and (directory / name).stat().st_size]
        if not actual or len(actual) != len(names):
            findings.append("missing output: " + kind)
            outputs[kind] = actual if isinstance(value, list) else None
    if outputs.get("svg"):
        errors, count = check_svg(directory / outputs["svg"], spec)
        findings.extend(errors)
        checks.append({"check": "svg_readback", "status": "partial" if errors else "pass",
                       "detail": "; ".join(errors[:5]) or f"{count} text elements, unique IDs and canvas bounds checked"})
    result["case_id"] = case.get("case_id") or case.get("id") or result.get("case_id")
    result.setdefault("uncertainty", []).extend(spec.get("uncertainty") or [])
    result["uncertainty"].extend(findings)
    contract = case.get("output_contract") or case.get("outputContract") or {}
    supplied = spec.get("contract_values") or spec.get("output_contract") or {}
    values = dict(outputs)
    values.update(result)
    values.update({"editable_source": outputs.get("svg") or outputs.get("pptx"),
                   "source_file": outputs.get("svg") or outputs.get("pptx"),
                   "evidence_map": result.get("provenance"), "slide_evidence": result.get("provenance"),
                   "slide_count": result.get("slide_count"), "slide_plan": result.get("presentation_plan"),
                   "outline": result.get("presentation_plan"), "notes": [row["speaker_notes"] for row in result.get("presentation_plan", [])],
                   "speaker_notes": [s.get("notes", "") for s in spec.get("slides", [])],
                   "preview": outputs.get("png") or outputs.get("preview_pdf"),
                   "exports": outputs, "artifacts": outputs, "edit_log": result.get("change_log")})
    if isinstance(contract, list):
        contract = {k: None for k in contract if isinstance(k, str)}
    if isinstance(contract, dict) and contract:
        bound = {}
        for key in contract:
            value = supplied.get(key, values.get(key))
            if value is None and key.endswith(("_file", "_path")):
                value = values.get(key.rsplit("_", 1)[0])
            if value is None and key not in supplied:
                value = result.get("output_contract", {}).get(key)
            bound[key] = value
        result["output_contract"] = bound
        result["unmapped_contract_keys"] = [k for k, value in bound.items() if value is None]
        if result["unmapped_contract_keys"]:
            findings.append("unresolved fields: " + ", ".join(result["unmapped_contract_keys"]))
            result["uncertainty"].append(findings[-1])
    if findings or spec.get("draft") or spec.get("uncertainty") or result.get("preview_method") == "layout":
        if result.get("status") == "complete":
            result["status"] = "partial"
    if "status" in result.get("output_contract", {}):
        result["output_contract"]["status"] = result["status"]
    return result
