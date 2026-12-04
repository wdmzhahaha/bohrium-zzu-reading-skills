---
name: evidence-linked-literature-graphs
description: Build a typed, queryable literature knowledge graph with source quotes, safe entity alignment, provenance aggregation and preserved conflicting evidence. Use for 文献知识图谱构建.
---

# Evidence-linked literature graphs

Build a cross-paper graph whose entities and directed edges can be checked against the original sources. Keep reported findings and their scope available to graph queries.

## Competition execution

Read /input/case.json and /input/task.md plus the actual case materials. Use /app/work for extraction and drafts. Follow the original output_contract and case_id in /app/output/result.json. Map the verified output to the required fields and write requested artifacts under /app/output. Record actual sources, statuses, uncertainties and changes. Keep a partial result if any input is unavailable.

## Workflow

1. Build source.json from the materials in scope. The passages array has id, document, location, text and optional verified url. Preserve distinct paper IDs, versions and original location granularity. Attach excerpts for values and scope conditions to the relevant source region. Record inaccessible material.
2. Build claims.json with entities, predicates and assertions arrays. Entities have id, label, type and evidence. Use predicate id, subject_types and object_types to define directional relation constraints. Every assertion has id, subject, predicate, object, statement, polarity (affirmed, negated or uncertain), confidence_reason, optional scope and evidence. Each evidence item has passage_id and a contiguous quote. Include effective sample, dataset, method version or comparison condition with a scope field when it changes interpretation.
3. Resolve aliases only when the source gives an identity basis. Keep same-named entities separate if their identities remain uncertain. Record the alias mapping and source justification in the case deliverable when requested. Preserve dataset versions and different experimental settings. Normalize consistent scope descriptions before aggregating exact duplicates. Keep contradictory evidence and use its locations to explain the disagreement.
4. Run the verifier and queries. Check that the relation and direction are semantically supported and that the task's questions can be answered with source links. Return the verified graph in the required format, preserve edge provenance, and distinguish lack of evidence from a supported negative finding.

When an edge groups assertions, preserve each original statement, source and confidence reason in observations. Use the edge's endpoint and predicate to answer connectivity questions. For numerical questions, list the observations and their experimental conditions separately. If values disagree, label the discrepancy and give both citations. The first edge statement is only a display representative.

## Local example

Python 3.9+ with the standard library suffices. From the Skill directory:

    python scripts/verify_claims.py graph examples/source.json examples/claims.json --entity E1

The resulting JSON has the nodes, an evidence-backed edge, and any conflicts. The optional --predicate selects a relation. Duplicate edges with identical endpoint direction, scope and polarity retain all source evidence. Graph filters check canonical entity IDs. The verifier checks exact quote placement and endpoint types. Review the material for identity, scope and semantic support.
