---
name: column-aware-paper-parsing
description: Parse research PDF pages into ordered text blocks with physical page numbers and bounding boxes, repairing two-column reading order and reporting gaps. Use for 文献文档解析 and multi-column paper extraction.
---

# Column-aware PDF extraction

Extract the requested source text and layout regions with verifiable physical page and block locations. Focus on reading order in mixed single- and two-column scientific papers. The parser preserves geometry and its inferred order for visual review.

## Competition execution

Read /input/case.json and /input/task.md and open the actual supplied PDFs. Use /app/work for extraction and previews. Follow the original output_contract in /app/output/result.json, including case_id, source, verified results, status and remaining gaps. Keep requested editable and preview artifacts under /app/output. First make a list of requested outputs from the case. For each requested term, value or conclusion, retrieve its literal source lines, record its physical page and bounding box, and check that its nearby condition, unit and referent agree. Put unresolved items in the case’s gaps or uncertainty field. Populate every original output_contract key using the specified type, including document and case metadata. The script emits extraction evidence for the case result.

## Run and verify

1. Use Python 3.9+ with PyMuPDF available, or Poppler pdftotext on PATH. Run from this Skill directory, using the verified source path.

       python scripts/parse_columns.py paper.pdf > paper-blocks.json
       python scripts/parse_columns.py paper.pdf --pages 2:4 --find "retrieval accuracy" > focus.json
       python scripts/parse_columns.py scanned.pdf --ocr-language eng+chi_sim > scan-candidates.json

2. JSON pages include physical page number, page size, inferred column count, optional gutter position and ordered blocks. Blocks have stable IDs, source coordinates in PDF points from the top-left, role candidates and preserved text. Match extraction to the rendered page. Printed page numbers, when needed, come from the actual page and are distinct from physical pages.
3. The PyMuPDF path adds line IDs and unrotated top-left line boxes. Printed PDF page labels can be recorded independently of physical numbering. Search ignores Unicode compatibility and whitespace differences and returns the smallest consecutive lines in a block. Use shorter terms if a quote spans multiple blocks. Repeated margin text and section candidates have explicit roles. Verify two-column pages visually, especially full-width headers and cross-column figures or tables. Review page-marker, caption and section candidates before promoting them to final roles. Preserve condition and label text during any line reconstruction. Keep cross-page paragraphs separate until their continuation is clear. Map tables, figures and equations to their actual location and structural role when requested. For exact formulas or cells, verify the rendered source and report extraction gaps explicitly.
4. Empty text pages need a render and OCR in the supplied runtime when available. Keep image-derived text distinct and link it to the source region. If reading order remains ambiguous or material is locked or corrupt, return an honest partial result by page and describe what a reviewer should inspect.

## Structural completeness pass

For each requested page, create a checklist of sections, captions, tables, figures, formulas, footnotes and unreadable regions. Mark each expected item as verified, partial or missing and record its physical page and bounding box. The parser links nearby caption blocks to detected table or raster-image regions. It preserves candidate cells and flags merged cells and isolated decimal punctuation. Compare candidate rows with the rendered page. Reconstruct headers, row groups and decimal values only after visual confirmation. A figure without a raster region can be a vector drawing. The parser supplies candidate vector boxes and per-cell text with line IDs where the detected cell geometry supports a match. Compare the detected cells against positioned_text_rows. That view combines only literal PDF text lines that share a physical baseline and sorts them by horizontal position. It can expose decimals or subrows mangled by the grid detector. Retain the exact line IDs for each value. Verify stacked labels and merged headers on the render before linking the values to their labels. Keep column headers and row labels with every extracted value. For equations preserve the source label and confirm each symbol in the rendered formula. For tables with complex spans or OCR numerals, report a partial result unless the visual comparison resolves ambiguity. Scan text-free pages or isolate a troublesome region using the supplied OCR tool when available. Report exact page-level gaps when OCR or source recovery is unavailable.

## Minimal synthetic example

Use the geometry fixture to check the reading-order logic without a PDF dependency.

    python scripts/parse_columns.py --geometry examples/two-columns.json

The output includes L1, L2, R1, R2 in that order, with the spanning H1 heading first. The heuristic expects a conventional central reading gutter. It flags likely text-free pages and rotated PyMuPDF pages for review, and its role labels are structural candidates.
