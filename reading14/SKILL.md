---
name: source-grounded-nanopublications
description: Extract atomic scholarly claims with verifiable quotations and provenance, and export structured JSON or four-graph RDF TriG. Use for Nanopublication and atomic evidence-linked assertions.
---

# Scientific claims with provenance

Turn supported claims from the supplied paper into independently checkable records. Keep negations, uncertainty, experimental conditions and quantifier scope explicit. Use the actual authors, identifiers and bibliographic fields from the materials.

## Competition execution

Read /input/case.json and /input/task.md plus the actual case materials. Use /app/work for extraction and drafts. Follow the original output_contract and case_id in /app/output/result.json. Map the verified output to the required fields and write requested artifacts under /app/output. Record actual sources, statuses, uncertainties and changes. Keep a partial result if any input is unavailable.

## Workflow

1. Identify the requested scope and locate relevant claims in the actual source. Make a separate UTF-8 source.json with passages, each with id, document, location, text, and an optional verified url. Add a documents array for known paper metadata, using each passage's document ID to reference the corresponding entry. A document may carry a verified title, DOI, authors, four-digit year and explicit source version. Omit unavailable fields and report material gaps. Record access gaps by page, section, table, or figure. Cross-check text from scans, equations or tables against their rendered locations.
2. Divide compound statements into atomic claims, retaining the smallest sufficient evidence including any necessary comparator or conditions. Keep observations, reported absence and hypotheses distinct. Create claims.json with entities, predicates, and assertions arrays. Entities have id, label and type. Predicates have id, subject_types and object_types. Assertions have id, subject, predicate, object, statement, polarity (affirmed, negated or uncertain), confidence_reason, optional scope and evidence. Each evidence item has passage_id and a contiguous quote. For repeated text, supply the one-based occurrence or expand the quote within that passage. Assign direct, inferred, context or contradictory support based on the quote's role. Include at least one supporting quotation per exported assertion. The verifier records exact positions in whitespace-normalized passage text. Preserve distinct endpoints and relation direction. Use confidence_reason to explain directness, ambiguity and limitations, and assign a numeric confidence only when the case defines a rubric.
3. Run the verifier, inspect errors and remove unsupported claims from the successful output. Make sure each quotation actually supports the independent claim, especially for negation, direction, measurement context and cross-figure evidence. Emit separate records for materially different conditions. Report any disagreement or unresolved support with source locations.
4. Deliver the requested output. The optional TriG export has one head, assertion, provenance and publication-info graph per claim. It represents polarity and scope explicitly and preserves each source quote in a provenance node. Its identifiers are local and deterministic. Only attach publication attribution or timestamps when actually supplied or generated and requested.

## Check each export

The verifier checks numerical tokens in the statement and scope against the quoted evidence. Attach the relevant cell or sentence for every value and its condition. For explicit inline numbers on more than one named group, attach a value_bindings list. Each row has statement_label, source_label, passage_id and value. Labels immediately precede the value in their respective texts and should be unique in the cited quote. The verifier checks that the named value is the same in both texts and records the supporting quote position. If the data only appear as separate table cells, retain a visual check of the labeled row and column and describe the binding in the original case fields. Evidence ordering and exact duplicate quotations are normalized. The local export identifier incorporates the typed endpoint labels, evidence, scope, and statement. A changed exported claim gets a different identifier. Retain paper metadata, source identifiers, quotation offsets and support type in RDF provenance, and validate the four named graphs using a TriG parser when available.

## Local example

Python 3.9+ with the standard library suffices. Run from the Skill directory.

    python scripts/verify_claims.py nanopub examples/source.json examples/claims.json
    python scripts/verify_claims.py nanopub examples/source.json examples/claims.json --format trig

The synthetic example exports A1 and verified evidence for its stated conditions. The TriG example has four named graphs. The structural model follows https://nanopub.net/docs/guidelines/ and https://www.w3.org/TR/trig/. The verifier checks references, allowed endpoint types and exact quote placement. Semantic support requires inspection of the original context.
