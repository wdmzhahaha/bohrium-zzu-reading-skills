import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


def pdf_pages(path, layout):
    pdftotext = shutil.which("pdftotext")
    if pdftotext:
        command = [pdftotext, "-enc", "UTF-8"]
        if layout:
            command.append("-layout")
        result = subprocess.run(
            [*command, str(path.resolve()), "-"],
            capture_output=True,
            encoding="utf-8",
            timeout=120,
        )
        if result.returncode:
            raise ValueError(result.stderr.strip() or f"pdftotext exited with {result.returncode}")
        pages = result.stdout.split("\f")
        if len(pages) > 1 and not pages[-1].strip():
            pages.pop()
        return pages, "pdftotext-layout" if layout else "pdftotext"

    try:
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError
    except ImportError as error:
        raise ValueError("PDF extraction requires Poppler pdftotext or pypdf 5+") from error

    try:
        reader = PdfReader(path)
        if reader.is_encrypted and not reader.decrypt(""):
            raise ValueError("encrypted PDF requires an accessible copy")
        options = {"extraction_mode": "layout"} if layout else {}
        pages = [page.extract_text(**options) or "" for page in reader.pages]
    except PdfReadError as error:
        raise ValueError(f"PDF could not be read: {error}") from error
    return pages, "pypdf-layout" if layout else "pypdf"


def build_index(path, title, layout):
    pages, method = pdf_pages(path, layout)
    if not pages:
        raise ValueError("PDF has no readable page records")
    passages = []
    empty_text_pages = []
    for page_number, text in enumerate(pages, 1):
        blocks = [part.strip() for part in re.split(r"\n[ \t]*\n(?:[ \t]*\n)*", text) if part.strip()]
        if not blocks:
            empty_text_pages.append(page_number)
        for block_number, block in enumerate(blocks, 1):
            passages.append({
                "locator": f"PDF p.{page_number} / block {block_number}",
                "page": page_number,
                "text": block,
            })
    return {
        "source_title": title or path.stem,
        "source_file": path.name,
        "page_count": len(pages),
        "extraction_method": method,
        "text_missing_pages": empty_text_pages,
        "passages": passages,
    }


def main():
    parser = argparse.ArgumentParser(description="Index a local PDF by physical page and extracted text block.")
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--title", help="use the verified paper title in the index")
    parser.add_argument("--layout", action="store_true", help="retain physical spacing for table inspection")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        result = build_index(args.pdf, args.title, args.layout)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
