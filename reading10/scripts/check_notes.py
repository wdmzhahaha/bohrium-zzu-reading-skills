import argparse
import json
import re
import sys
from pathlib import Path


KIND_LABELS = {
    "problem": "研究问题",
    "data": "数据与样本",
    "method": "研究方法",
    "result": "主要结果",
    "conclusion": "作者结论",
    "limitation": "作者报告的局限",
    "inference": "阅读者推断",
}

NUMBER = re.compile(r"[+−-]?(?:\d{1,3}(?:,\d{3})+|\d+|\.\d+)(?:\.\d+)?(?:[eE][+−-]?\d+)?(?:[ \t]*[%％‰])?")


def read_object(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: expected a JSON object")
    return data


def normalize(text):
    return " ".join(text.split())


def require_text(data, field, context):
    value = data.get(field) if isinstance(data, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{context}: {field} must be nonempty text")
    return value.strip()


def require_list(data, field, context, *, allow_empty=False):
    value = data.get(field) if isinstance(data, dict) else None
    if not isinstance(value, list) or (not allow_empty and not value):
        raise ValueError(f"{context}: {field} must be a {'list' if allow_empty else 'nonempty list'}")
    return value


def numbers(text):
    return {re.sub(r"\s+", "", token).replace("％", "%") for token in NUMBER.findall(text)}


def labeled_value(text, label, context):
    pattern = rf"(?<![A-Za-z0-9_]){re.escape(label)}\s*[:：=]?\s*({NUMBER.pattern})"
    matches = re.findall(pattern, text, re.IGNORECASE)
    if len(matches) != 1:
        raise ValueError(f"{context}: label {label!r} must identify exactly one adjacent value")
    return next(iter(numbers(matches[0])))


def check_measurements(claim, statement, evidence, context):
    supplied = require_list(claim, "measurements", context)
    results = []
    labels = set()
    for index, item in enumerate(supplied, 1):
        where = f"{context}, measurement {index}"
        label = normalize(require_text(item, "label", where))
        evidence_label = normalize(require_text(item, "evidence_label", where))
        value = require_text(item, "value", where)
        if not NUMBER.fullmatch(value):
            raise ValueError(f"{where}: value must be one numerical token")
        value = next(iter(numbers(value)))
        index_in_evidence = item.get("evidence_index")
        if type(index_in_evidence) is not int or not 1 <= index_in_evidence <= len(evidence):
            raise ValueError(f"{where}: invalid evidence_index")
        if label.casefold() in labels:
            raise ValueError(f"{where}: duplicate label {label!r}")
        labels.add(label.casefold())
        if labeled_value(statement, label, where) != value:
            raise ValueError(f"{where}: statement value does not match its group label")
        if labeled_value(evidence[index_in_evidence - 1]["quote"], evidence_label, where) != value:
            raise ValueError(f"{where}: source value does not match its group label")
        results.append({"label": label, "evidence_label": evidence_label, "value": value,
                        "evidence_index": index_in_evidence})
    return results


def validate_notes(source, notes):
    title = require_text(source, "source_title", "source")
    passages = {}
    for index, passage in enumerate(require_list(source, "passages", "source", allow_empty=True), 1):
        context = f"passage {index}"
        locator = require_text(passage, "locator", context)
        if locator in passages:
            raise ValueError(f"{context}: duplicate locator {locator!r}")
        passages[locator] = normalize(require_text(passage, "text", context))

    claims = require_list(notes, "claims", "notes", allow_empty=True)
    gaps = require_list(notes, "gaps", "notes", allow_empty=True)
    if not claims and not gaps:
        raise ValueError("notes: supply at least one claim or access gap")

    checked_claims = []
    for index, claim in enumerate(claims, 1):
        context = f"claim {index}"
        kind = require_text(claim, "kind", context)
        if kind not in KIND_LABELS:
            raise ValueError(f"{context}: unknown kind {kind!r}")
        statement = normalize(require_text(claim, "statement", context))
        checked_evidence = []
        evidence_numbers = set()
        for evidence_index, evidence in enumerate(require_list(claim, "evidence", context), 1):
            location = f"{context}, evidence {evidence_index}"
            locator = require_text(evidence, "locator", location)
            quote = normalize(require_text(evidence, "quote", location))
            if locator not in passages:
                raise ValueError(f"{location}: unknown locator {locator!r}")
            if quote not in passages[locator]:
                raise ValueError(f"{location}: quote was not found at {locator!r}")
            checked_evidence.append({"locator": locator, "quote": quote})
            evidence_numbers.update(numbers(quote))
        missing_numbers = sorted(numbers(statement) - evidence_numbers)
        if missing_numbers:
            raise ValueError(f"{context}: numbers absent from evidence: {', '.join(missing_numbers)}")
        checked_claim = {"kind": kind, "statement": statement, "evidence": checked_evidence}
        if "measurements" in claim:
            checked_claim["measurements"] = check_measurements(claim, statement, checked_evidence, context)
        if "section" in claim:
            checked_claim["section"] = normalize(require_text(claim, "section", context))
        checked_claims.append(checked_claim)

    checked_gaps = []
    for index, gap in enumerate(gaps, 1):
        if not isinstance(gap, str) or not gap.strip():
            raise ValueError(f"gap {index}: expected nonempty text")
        checked_gaps.append(normalize(gap))
    return {"source_title": normalize(title), "claims": checked_claims, "gaps": checked_gaps}


def render_markdown(checked):
    groups = {}
    for claim in checked["claims"]:
        kind_label = KIND_LABELS[claim["kind"]]
        section = claim.get("section", kind_label)
        entries = groups.setdefault(section, [])
        statement = claim["statement"]
        if "section" in claim:
            statement = f"**{kind_label}** · {statement}"
        entries.append(f"- {statement}")
        for evidence in claim["evidence"]:
            entries.append(f"  - {normalize(evidence['locator'])} · {evidence['quote']}")

    lines = [f"# {checked['source_title']}", ""]
    for section, entries in groups.items():
        lines.extend([f"## {section}", "", *entries, ""])
    if checked["gaps"]:
        lines.extend(["## 材料缺口", ""])
        lines.extend(f"- {gap}" for gap in checked["gaps"])
        lines.append("")
    return "\n".join(lines)


def check_and_render(source, notes):
    return render_markdown(validate_notes(source, notes))


def main():
    parser = argparse.ArgumentParser(description="Verify and render evidence-grounded paper notes.")
    parser.add_argument("source", type=Path)
    parser.add_argument("notes", type=Path)
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        checked = validate_notes(read_object(args.source), read_object(args.notes))
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if args.format == "json":
        json.dump(checked, sys.stdout, ensure_ascii=False, indent=2)
        print()
    else:
        sys.stdout.write(render_markdown(checked))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
