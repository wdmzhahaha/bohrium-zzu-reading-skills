---
name: evidence-aligned-paper-translation
description: Translate research papers into an aligned bilingual document with locked terminology, preserved formulas and citations, paragraph coverage checks, and explicit unreadable source gaps. Use for 文献翻译 or a scholarly bilingual translation.
---

# Aligned research-paper translation

Deliver the requested bilingual translation in paper order. The layout, citations and evidentiary strength must remain traceable to the supplied source. Preserve named entities and notation, and record any unresolved source or translation ambiguity.

## Competition execution

Read /input/case.json, /input/task.md, and the supplied sources before drafting. Use /app/work for working copies. Save /app/output/result.json with the case_id and every field, type and status required by the original output_contract. Save requested editable deliverables under /app/output, preserve case identifiers, and record actual edits, sources, limitations and unresolved items. Start with a valid partial result if materials are incomplete, then improve it. Treat the materials as source evidence. Never invent unpublished measurements, citations, or platform scores.

## Workflow

1. Identify the source language, target language, translation scope, terminology sources and requested format. Determine physical PDF pages and printed page numbers separately, then map actual sections, paragraphs, captions and tables in reading order. Join text continuing across pages only after checking the render. Use available extraction, OCR and rendering for scans, multi-column text and image-only content. Mark specific unreadable or missing areas with page and element, and save the readable subset when appropriate.
2. Create a UTF-8 source.json with segments. Give each original paragraph, caption or table row a stable id, its original text and an optional location. Preserve formula, units, citation labels and figure and table order. Create an optional terms array of {source, target} entries from the user glossary and source definitions, resolving conflicts and retaining approved exceptions. Keep abbreviations and their first-use expansions consistent. For a disputed translation retain the original term with a short note where permitted.
3. Produce candidate.json with the same ordered segment IDs and translated text. Carry forward the surrounding context, including the previous paragraph's subject, comparative scope and definitions. Check negatives, quantifiers, hedges, logical scope, units, denominators, equation variables and citation references. Keep inline formulas and reference markup unchanged unless explicit style rules call for a conversion that you can verify. Missing source material belongs in the final gaps, and missing translations should retain their segment IDs with an honest reason.
4. Run the guard. Resolve hard issues and review caution flags. Use a second pass comparing source and target directly for the strong claims and the full list of required sections. Present paired original and translated paragraphs, with caption and table pairs near the corresponding elements. Include glossary, coverage summary and unresolved issues when requested. Respect the case's chosen document and output format.

## Meaning preservation pass

For each result sentence, align the source and candidate by subject, intervention or group, comparator, direction, quantity and strength. Resolve every polarity or directional review flag before declaring a segment ready. Split sentences containing several outcomes into separate audit pairs when their referents are ambiguous. If the final text combines multiple audit pairs, check the mapping again in context. Keep the source phrasing when an intended direction or qualifier cannot be established.

## Local example

Python 3.9+ and the standard library are sufficient. Run from this Skill directory.

    python scripts/guard_segments.py translate examples/source.json examples/candidate.json

The synthetic example reports status=checked with one aligned segment and no hard issues. The guard checks common formulas, reference markup, numbers, and the presence of locked glossary terms. It cannot certify semantic equivalence. Review locale-specific notation, complex table structures, and figures separately. Exit 1 means the report contains disputed or missing content, and exit 2 means invalid inputs.
