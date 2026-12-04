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

DOI = re.compile(r"10\.\d{4,9}/\S+", re.I)
SUPPORT_KINDS = {"direct", "inferred", "context", "contradictory", "unclassified"}


def source_documents(source):
    documents = {}
    for key, row in keyed({"documents": source.get("documents", [])}, "documents").items():
        metadata = {field: text(row, field, required=False) for field in ("title", "year", "version")}
        raw_doi = text(row, "doi", required=False)
        doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", raw_doi, flags=re.I).casefold()
        if doi and not DOI.fullmatch(doi):
            raise ValueError(f"{key}: invalid DOI")
        if doi:
            metadata["doi"] = doi
        authors = row.get("authors", [])
        if not isinstance(authors, list) or not all(isinstance(a, str) and a.strip() for a in authors):
            raise ValueError(f"{key}: authors must be an array of names")
        if authors:
            metadata["authors"] = [" ".join(author.split()) for author in authors]
        if metadata["year"] and not re.fullmatch(r"\d{4}", metadata["year"]):
            raise ValueError(f"{key}: year must be four digits")
        documents[key] = {field: datum for field, datum in metadata.items() if datum}
    return documents


def evidence(row, passages, documents=None):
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
        offsets = [match.start() for match in re.finditer(re.escape(quote), text(source, "text"))]
        if not offsets:
            raise ValueError(f"{row['id']}: quotation is absent from passage {key}")
        result = {"passage_id": key, "document": text(source, "document"),
                  "location": text(source, "location"), "quote": quote,
                  "url": text(source, "url", required=False)}
        if documents is not None:
            occurrence = item.get("occurrence")
            if occurrence is None and len(offsets) == 1:
                occurrence = 1
            if type(occurrence) is not int or not 1 <= occurrence <= len(offsets):
                raise ValueError(f"{row['id']}: choose a valid occurrence for the repeated quote in {key}")
            support = text(item, "support", required=False) or "unclassified"
            if support not in SUPPORT_KINDS:
                raise ValueError(f"{row['id']}: invalid evidence support type")
            if documents and result["document"] not in documents:
                raise ValueError(f"{row['id']}: source document {result['document']!r} is outside the document registry")
            doc = documents.get(result["document"], {})
            start = offsets[occurrence - 1]
            result.update(normalized_offsets=[start, start + len(quote)], support=support, document_metadata=doc)
            if doc.get("doi") and not result["url"]:
                result["url"] = "https://doi.org/" + doc["doi"]
        resolved.append(result)
    return resolved


QUANTITY = re.compile(
    r"(?<![A-Za-z0-9.])[+−-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+−-]?\d+)?(?:\s*[%％‰])?"
)


def quantities(value):
    return {re.sub(r"\s+", "", token).replace("％", "%").replace("−", "-")
            for token in QUANTITY.findall(value)}



def adjacent_quantities(content, label):
    pattern = rf"(?<![A-Za-z0-9_]){re.escape(label)}\s*[:：=]?\s*({QUANTITY.pattern})"
    return [next(iter(quantities(match.group(1)))) for match in re.finditer(pattern, content, re.I)]


def value_bindings(assertion, statement, references):
    bindings = assertion.get("value_bindings", [])
    if not isinstance(bindings, list):
        raise ValueError(f"{assertion['id']}: value_bindings must be an array")
    checked = []
    for item in bindings:
        if not isinstance(item, dict):
            raise ValueError(f"{assertion['id']}: value bindings must be objects")
        fields = {field: text(item, field) for field in ("statement_label", "source_label", "passage_id", "value")}
        value = fields["value"]
        if not QUANTITY.fullmatch(value):
            raise ValueError(f"{assertion['id']}: expected one value in the binding")
        normalized = next(iter(quantities(value)))
        statement_matches = adjacent_quantities(statement, fields["statement_label"])
        source_matches = [(ref, adjacent_quantities(ref["quote"], fields["source_label"])) for ref in references
                          if ref["passage_id"] == fields["passage_id"]]
        source_matches = [(ref, matches) for ref, matches in source_matches if matches]
        if statement_matches != [normalized] or len(source_matches) != 1 or source_matches[0][1] != [normalized]:
            raise ValueError(f"{assertion['id']}: bound value does not match its statement and source labels")
        checked.append({**fields, "normalized_offsets": source_matches[0][0]["normalized_offsets"]})
    return checked

def prepare(source, model, mode):
    passages = keyed(source, "passages")
    documents = source_documents(source) if mode == "nanopub" else None
    entities = keyed(model, "entities")
    predicates = keyed(model, "predicates")
    assertions = keyed(model, "assertions")
    checked_entities = {}
    for key, row in entities.items():
        checked_entities[key] = {"id": key, "label": text(row, "label"), "type": text(row, "type")}
        if mode == "graph" or "evidence" in row:
            checked_entities[key]["evidence"] = evidence(row, passages, documents)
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
        statement = text(row, "statement")
        excerpts = evidence(row, passages, documents)
        provenance = {}
        if mode == "nanopub":
            supported_numbers = set().union(*(quantities(item["quote"]) for item in excerpts))
            missing = (quantities(statement) | quantities(scope)) - supported_numbers
            if missing:
                raise ValueError(f"{key}: unsupported numerical tokens in statement or scope: {sorted(missing)}")
            unique = {json.dumps(item, sort_keys=True, ensure_ascii=False): item for item in excerpts}
            excerpts = [unique[key] for key in sorted(unique)]
            if {item["support"] for item in excerpts} <= {"context", "contradictory"}:
                raise ValueError(f"{key}: the primary assertion needs supporting evidence")
            provenance["value_bindings"] = value_bindings(row, statement, excerpts)
        checked_claims.append({
            "id": key, "subject": subject, "predicate": predicate, "object": obj,
            "polarity": polarity, "scope": scope, "statement": statement,
            "confidence_reason": text(row, "confidence_reason"), "evidence": excerpts, **provenance,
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
        if key not in groups:
            groups[key] = {**claim, "evidence": list(claim["evidence"]), "source_assertion_ids": [claim["id"]]}
            continue
        current = groups[key]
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
    entities = {row["id"]: row for row in result["entities"]}
    for record in result["assertions"]:
        subject_entity, object_entity = (entities[record[role]] for role in ("subject", "object"))
        endpoint_fields = [
            {field: entity[field] for field in ("id", "label", "type")}
            for entity in (subject_entity, object_entity)
        ]
        identifier = f"urn:sha256:{digest({'schema_version': 3, 'assertion': record, 'endpoints': endpoint_fields})}"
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
            f"  {subject} rdfs:label {literal(subject_entity['label'])} ; claim:entityType {literal(subject_entity['type'])} .",
            f"  {obj} rdfs:label {literal(object_entity['label'])} ; claim:entityType {literal(object_entity['type'])} .",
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
                f"  {node} claim:supportType {literal(entry['support'])} ; claim:quoteStart {entry['normalized_offsets'][0]} ;",
                f"    claim:quoteEnd {entry['normalized_offsets'][1]} .",
            ))
            metadata = entry["document_metadata"]
            for key, pred in (("title", "dct:title"), ("doi", "dct:identifier"), ("year", "dct:date"),
                              ("version", "claim:sourceVersion")):
                if key in metadata:
                    parts.append(f"  {origin} {pred} {literal(metadata[key])} .")
            for author in metadata.get("authors", []):
                parts.append(f"  {origin} dct:creator {literal(author)} .")
        for index, binding in enumerate(record["value_bindings"], 1):
            binding_node = f"<{identifier}:value:{index}>"
            parts.extend((f"  {item} claim:boundValue {binding_node} .",
                          f"  {binding_node} claim:statementLabel {literal(binding['statement_label'])} ;",
                          f"    claim:sourceLabel {literal(binding['source_label'])} ; rdf:value {literal(binding['value'])} ;",
                          f"    dct:identifier {literal(binding['passage_id'])} ;",
                          f"    claim:quoteStart {binding['normalized_offsets'][0]} ;",
                          f"    claim:quoteEnd {binding['normalized_offsets'][1]} ."))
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
