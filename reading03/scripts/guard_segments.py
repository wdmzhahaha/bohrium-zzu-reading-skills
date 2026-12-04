"""Audit aligned scholarly edits or translations against a separate source manifest."""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

MARKS = re.compile(
    r"\\(?:[A-Za-z]*cite[A-Za-z]*|ref|eqref|autoref|cref|Cref|label)\*?"
    r"(?:\s*\[[^\]\n]*\]){0,2}\s*\{[^{}\n]+\}"
    r"|(?<!\\)\$\$[\s\S]+?(?<!\\)\$\$"
    r"|(?<![\\$])\$(?!\$)[^\n$]+?(?<!\\)\$(?!\$)"
    r"|\\\([\s\S]+?\\\)|\\\[[\s\S]+?\\\]"
    r"|\[(?:\s*@[\w:.-]+[^]\n]*|\d+(?:\s*[,–—-]\s*\d+)*)\]"
)
NUMBER = re.compile(
    r"(?<![A-Za-z0-9.])[+−-]?(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?|\.\d+)"
    r"(?:[eE][+−-]?\d+)?(?:[ \t]*(?:[%％‰]|[µμu]m|mL|mg|kg|mm|cm|km|nm|ms|Hz|kHz|MHz|GHz|MPa|Pa|°[CF])(?![A-Za-z]))?"
)
CAUTION = {
    "negation": r"\b(?:not|never|neither|no evidence|without)\b|未见|未能|并未|没有|无证据",
    "uncertainty": r"\b(?:may|might|could|possible|suggest\w*|likely)\b|可能|或许|提示",
    "causal_language": r"\b(?:caus(?:e|es|ed|al)|led to|proves?|demonstrates?)\b|导致|证实|因果",
    "increase": r"\b(?:increas(?:e|es|ed|ing)|rose|ris(?:e|es|ing)|higher|grew)\b|增加|升高|上升|升至|高于",
    "decrease": r"\b(?:decreas(?:e|es|ed|ing)|fell|fall(?:s|ing)?|lower|declin(?:e|es|ed|ing))\b|减少|降低|降至|下降|低于",
    "improvement": r"\b(?:improv(?:e|es|ed|ing|ements?)|outperform(?:s|ed|ing)?)\b|改善|好转|优于",
    "deterioration": r"\bworsen(?:s|ed|ing)?\b|\bdeteriorat(?:e|es|ed|ing|ion)\b|恶化|变差|劣于",
    "significance": r"\b(?:statistically significant|significantly)\b|统计学显著|显著",
}


def load(path):
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"{path.name}: expected a JSON object")
    return value


def segments(data, field):
    records = data.get("segments")
    if not isinstance(records, list) or not records:
        raise ValueError("segments must be a nonempty array")
    result = {}
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("each segment must be an object")
        key = record.get("id")
        text = record.get(field)
        if not isinstance(key, str) or not key.strip() or not isinstance(text, str):
            raise ValueError(f"each segment needs a string id and {field}")
        if key in result:
            raise ValueError(f"duplicate segment: {key}")
        result[key] = record
    return result


def signatures(pattern, text, numeric=False):
    matches = (m.group(0) for m in pattern.finditer(text))
    if numeric:
        matches = (re.sub(r"\s+", "", m).replace("％", "%").replace("−", "-") for m in matches)
    return Counter(matches)


def counts(text, phrase):
    pattern = rf"(?<![A-Za-z0-9_]){re.escape(phrase)}(?![A-Za-z0-9_])"
    return len(re.findall(pattern, text, re.IGNORECASE))


def terms(source):
    glossary = source.get("terms", [])
    if not isinstance(glossary, list):
        raise ValueError("terms must be an array")
    result = {}
    for row in glossary:
        if not isinstance(row, dict):
            raise ValueError("each term must be an object")
        original, target = row.get("source"), row.get("target")
        if not all(isinstance(s, str) and s.strip() for s in (original, target)):
            raise ValueError("each term needs source and target text")
        key, target = original.strip().casefold(), target.strip()
        if key in result and result[key] != target:
            raise ValueError(f"conflicting glossary targets for {original.strip()}")
        result[key] = target
    return result


def audit(source, candidate, mode):
    original = segments(source, "text")
    revised = segments(candidate, "text")
    glossary = terms(source)
    issues = []
    reviews = []
    changes = []

    def issue(segment_id, kind, **details):
        issues.append({"id": segment_id, "kind": kind, **details})

    if list(original) != list(revised):
        issue(None, "segment_alignment", missing=sorted(original.keys() - revised.keys()),
              added=sorted(revised.keys() - original.keys()), expected_order=list(original))
    for key in original.keys() & revised.keys():
        if not original[key]["text"].strip():
            raise ValueError(f"{key}: source segment text is empty")
    for key, record in original.items():
        if key not in revised:
            continue
        before = record["text"]
        after = revised[key]["text"]
        if not after.strip():
            issue(key, "missing_output", reason=revised[key].get("reason", ""))
            continue
        for category, pattern in (("protected_markup", MARKS), ("quantities", NUMBER)):
            removing = signatures(pattern, before, numeric=pattern is NUMBER)
            adding = signatures(pattern, after, numeric=pattern is NUMBER)
            if adding != removing:
                issue(key, category, missing=list((removing - adding).elements()),
                      added=list((adding - removing).elements()))
        for original_term, target in glossary.items():
            required = counts(before, original_term)
            if required and not counts(after, target):
                issue(key, "glossary", source_term=original_term, expected=target)
        for category, pattern in CAUTION.items():
            if bool(re.search(pattern, before, re.IGNORECASE)) != bool(re.search(pattern, after, re.IGNORECASE)):
                reviews.append({"id": key, "kind": category})
        if before != after:
            reason = revised[key].get("reason")
            if mode == "polish" and (not isinstance(reason, str) or not reason.strip()):
                issue(key, "missing_revision_reason")
            changes.append({"id": key, "location": record.get("location"), "original": before,
                            "revised": after, "reason": reason})
    return {
        "status": "needs_revision" if issues else "checked",
        "source_segments": len(original), "output_segments": len(revised),
        "issues": issues, "review_flags": reviews, "changes": changes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("polish", "translate"))
    parser.add_argument("source", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        result = audit(load(args.source), load(args.candidate), args.mode)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(result["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
