"""Validate evidence-bound scientific assertions and export reviewable records."""
import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path


def text(row, key, required=True):
    value = row.get(key, "")
    if not isinstance(value, str) or (required and not value.strip()):
        raise ValueError(f"{row.get('id', 'record')}: {key} must be text")
    return " ".join(value.split())


def keyed(data, field):
    records = data.get(field)
    if not isinstance(records, list):
        raise ValueError(f"{field} must be a list")
    result = {}
    for row in records:
        if not isinstance(row, dict):
            raise ValueError(f"{field} rows must be objects")
        key = text(row, "id")
        if key in result:
            raise ValueError(f"{field}: duplicate id {key}")
        result[key] = row
    return result


def evidence(row, passages):
    records = row.get("evidence")
    if not isinstance(records, list) or not records:
        raise ValueError(f"{row['id']}: at least one evidence quotation is required")
    resolved = []
    for item in records:
        if not isinstance(item, dict):
            raise ValueError("evidence entries must be objects")
        key, quote = text(item, "passage_id"), text(item, "quote")
        if key not in passages:
            raise ValueError(f"{row['id']}: unknown passage {key}")
        source = passages[key]
        if quote not in text(source, "text"):
            raise ValueError(f"{row['id']}: quotation is absent from passage {key}")
        resolved.append({"passage_id": key, "document": text(source, "document"),
                         "location": text(source, "location"), "quote": quote,
                         "url": text(source, "url", required=False)})
    return resolved


def prepare(source, model, mode):
    passages = keyed(source, "passages")
    entities = keyed(model, "entities")
    predicates = keyed(model, "predicates")
    assertions = keyed(model, "assertions")
    checked_entities = {}
    for key, row in entities.items():
        checked_entities[key] = {"id": key, "label": text(row, "label"), "type": text(row, "type")}
        if mode == "graph" or "evidence" in row:
            checked_entities[key]["evidence"] = evidence(row, passages)
    states = defaultdict(set)
    checked_claims = []
    for key, row in assertions.items():
        subject, predicate, obj = (text(row, k) for k in ("subject", "predicate", "object"))
        if subject not in entities or obj not in entities or predicate not in predicates:
            raise ValueError(f"{key}: unknown subject, object or predicate")
        rule = predicates[predicate]
        for field, entity_id in (("subject_types", subject), ("object_types", obj)):
            allowed = rule.get(field)
            if not isinstance(allowed, list) or checked_entities[entity_id]["type"] not in allowed:
                raise ValueError(f"{key}: invalid {field} for {entity_id} under {predicate}")
        polarity = text(row, "polarity")
        if polarity not in ("affirmed", "negated", "uncertain"):
            raise ValueError(f"{key}: invalid polarity {polarity}")
        scope = text(row, "scope", required=False)
        checked_claims.append({
            "id": key, "subject": subject, "predicate": predicate, "object": obj,
            "polarity": polarity, "scope": scope, "statement": text(row, "statement"),
            "confidence_reason": text(row, "confidence_reason"), "evidence": evidence(row, passages),
        })
        states[(subject, predicate, obj, scope)].add(polarity)
    conflicts = [
        {"subject": s, "predicate": p, "object": o, "scope": scope, "polarity": sorted(flags)}
        for (s, p, o, scope), flags in states.items()
        if {"affirmed", "negated"} <= flags
    ]
    return {"entities": list(checked_entities.values()), "assertions": checked_claims, "conflicts": conflicts}


def graph_edges(claims):
    groups = {}
    for claim in claims:
        key = tuple(claim[k] for k in ("subject", "predicate", "object", "polarity", "scope"))
        observation = {
            "assertion_id": claim["id"], "statement": claim["statement"],
            "confidence_reason": claim["confidence_reason"], "evidence": list(claim["evidence"]),
        }
        if key not in groups:
            groups[key] = {**claim, "evidence": list(claim["evidence"]), "source_assertion_ids": [claim["id"]],
                           "observations": [observation]}
            continue
        current = groups[key]
        current["observations"].append(observation)
        current["source_assertion_ids"].append(claim["id"])
        for item in claim["evidence"]:
            if item not in current["evidence"]:
                current["evidence"].append(item)
    return list(groups.values())


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def literal(value):
    return json.dumps(value, ensure_ascii=False)


def safe_source_iri(value, fallback):
    if re.fullmatch(r"https?://[^\s<>\"{}|^\\\x60]+", value):
        return f"<{value}>"
    return f"<urn:sha256:{digest(fallback)}>"


def trig(result):
    parts = [
        "@prefix np: <http://www.nanopub.org/nschema#> .",
        "@prefix prov: <http://www.w3.org/ns/prov#> .",
        "@prefix dct: <http://purl.org/dc/terms/> .",
        "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .",
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
        "@prefix claim: <urn:research-claim:vocabulary:> .",
    ]
    labels = {row["id"]: row["label"] for row in result["entities"]}
    for record in result["assertions"]:
        identifier = f"urn:sha256:{digest(record)}"
        nanopub, head, assertion, provenance, pubinfo = [
            f"<{identifier}{suffix}>" for suffix in ("", ":head", ":assertion", ":provenance", ":pubinfo")
        ]
        item = f"<{identifier}:claim>"
        subject = f"<{identifier}:entity:{digest(record['subject'])}>"
        obj = f"<{identifier}:entity:{digest(record['object'])}>"
        parts.extend((
            f"{head} {{",
            f"  {nanopub} a np:Nanopublication ;",
            f"    np:hasAssertion {assertion} ; np:hasProvenance {provenance} ; np:hasPublicationInfo {pubinfo} .",
            "}",
            f"{assertion} {{",
            f"  {item} a claim:ScientificClaim ; claim:subject {subject} ; claim:object {obj} ;",
            f"    claim:relation {literal(record['predicate'])} ; claim:polarity {literal(record['polarity'])} ;",
            f"    claim:scope {literal(record['scope'])} ; rdf:value {literal(record['statement'])} .",
            f"  {subject} rdfs:label {literal(labels[record['subject']])} .",
            f"  {obj} rdfs:label {literal(labels[record['object']])} .",
            "}",
            f"{provenance} {{",
            f"  {assertion} claim:confidenceReason {literal(record['confidence_reason'])} .",
        ))
        for index, entry in enumerate(record["evidence"], 1):
            node = f"<{identifier}:evidence:{index}>"
            origin = safe_source_iri(entry["url"], entry["document"])
            parts.extend((
                f"  {assertion} prov:wasDerivedFrom {node} .",
                f"  {node} prov:wasDerivedFrom {origin} ; dct:identifier {literal(entry['document'])} ;",
                f"    claim:location {literal(entry['location'])} ; rdf:value {literal(entry['quote'])} .",
            ))
        parts.extend(("}", f"{pubinfo} {{",
                      f"  {nanopub} dct:identifier {literal(record['id'])} .", "}", ""))
    return "\n".join(parts)


def load(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: expected a JSON object")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("graph", "nanopub"))
    parser.add_argument("source", type=Path)
    parser.add_argument("claims", type=Path)
    parser.add_argument("--format", choices=("json", "trig"), default="json")
    parser.add_argument("--entity", help="filter graph edges by a canonical entity ID")
    parser.add_argument("--predicate", help="filter graph edges by a predicate ID")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if args.mode != "graph" and (args.entity or args.predicate):
        parser.error("query filters require graph mode")
    if args.mode == "graph" and args.format == "trig":
        parser.error("TriG export requires nanopub mode")
    try:
        result = prepare(load(args.source), load(args.claims), args.mode)
        if args.mode == "graph":
            if args.entity and not any(row["id"] == args.entity for row in result["entities"]):
                raise ValueError(f"unknown query entity {args.entity}")
            edges = graph_edges(result.pop("assertions"))
            result["edges"] = [row for row in edges
                               if (not args.entity or args.entity in (row["subject"], row["object"]))
                               and (not args.predicate or args.predicate == row["predicate"])]
        rendered = trig(result) if args.format == "trig" else json.dumps(result, ensure_ascii=False, indent=2)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
