"""Text-only PDF fallback for a standard-library runtime."""

import re
import zlib


MAX_BYTES = 24_000_000
OBJECT = re.compile(rb"(?m)^\s*(\d+)\s+\d+\s+obj\b")
REFERENCE = rb"(\d+)\s+\d+\s+R\b"
TOKEN = re.compile(
    rb"%[^\r\n]*|\((?:\\[\s\S]|[^\\()])*\)|<([\da-fA-F\s]+)>|"
    rb"/[^\s<>\[\]()/%]+|\[|\]|[^\s<>\[\]()/%]+"
)


def _refs(data):
    return [int(value) for value in re.findall(REFERENCE, data)]


def _field(data, key):
    match = re.search(rb"/" + key + rb"\s*(\[.*?\]|" + REFERENCE + rb")", data, re.S)
    return _refs(match[1]) if match else []


def _stream(data):
    parts = re.split(rb"\bstream\r?\n", data, maxsplit=1)
    if len(parts) != 2:
        return b""
    header, payload = parts
    length = re.search(rb"/Length\s+(\d+)\b(?!\s+\d+\s+R)", header)
    payload = payload[:int(length[1])] if length else payload.split(b"endstream", 1)[0]
    filters = re.search(rb"/Filter\s*(\[[^]]*\]|/\w+)", header)
    if not filters:
        return payload
    if re.findall(rb"/\w+", filters[1]) == [b"/FlateDecode"]:
        try:
            decoder = zlib.decompressobj()
            result = decoder.decompress(payload, MAX_BYTES + 1)
            if decoder.eof and len(result) <= MAX_BYTES:
                return result
        except zlib.error:
            pass
    return b""


def _objects(pdf):
    objects = {}
    matches = list(OBJECT.finditer(pdf))
    for start, following in zip(matches, matches[1:] + [None]):
        end = following.start() if following else len(pdf)
        body = pdf[start.end():end].rsplit(b"endobj", 1)[0]
        objects[int(start[1])] = body
    budget = MAX_BYTES
    for obj in tuple(objects.values()):
        if not re.search(rb"/Type\s*/ObjStm\b", obj):
            continue
        offset = re.search(rb"/First\s+(\d+)", obj)
        if not offset or budget <= 0:
            continue
        payload = _stream(obj)
        budget -= len(payload)
        first = int(offset[1])
        pairs = re.findall(rb"(\d+)\s+(\d+)", payload[:first])
        for (oid, begin), (_, end) in zip(pairs, pairs[1:] + [(b"0", str(len(payload) - first).encode())]):
            objects.setdefault(int(oid), payload[first + int(begin):first + int(end)])
    return objects


def _unicode_map(data):
    mapping = {}
    for kind, block in re.findall(rb"begin(bfchar|bfrange)\b(.*?)end\1\b", data, re.S):
        for row in block.splitlines():
            values = re.findall(rb"<([\da-fA-F]+)>", row)
            try:
                if kind == b"bfchar" and len(values) == 2:
                    src, dest = [bytes.fromhex(v.decode()) for v in values]
                    mapping[src] = dest.decode("utf-16-be")
                elif kind == b"bfrange" and len(values) >= 3:
                    first, last = (int(v, 16) for v in values[:2])
                    width = len(values[0]) // 2
                    for offset, code in enumerate(range(first, min(last + 1, first + 4096))):
                        if b"[" in row:
                            if offset + 2 >= len(values):
                                break
                            dest = bytes.fromhex(values[offset + 2].decode())
                        else:
                            dest = (int(values[2], 16) + offset).to_bytes(len(values[2]) // 2, "big")
                        mapping[code.to_bytes(width, "big")] = dest.decode("utf-16-be")
            except (ValueError, OverflowError):
                continue
    return mapping


def _literal(token):
    escapes = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}

    def unescape(match):
        value = match[1]
        if value[:1] in b"01234567":
            return bytes([int(value, 8) % 256])
        if value.startswith((b"\r", b"\n")):
            return b""
        return escapes.get(value, value)

    if token.startswith(b"("):
        return re.sub(rb"\\([0-7]{1,3}|\r\n|[\s\S])", unescape, token[1:-1])
    value = re.sub(rb"\s+", b"", token[1:-1]).decode("ascii")
    return bytes.fromhex(value + ("0" if len(value) % 2 else ""))


def _decode(token, font):
    value = _literal(token)
    mapping, composite = font
    if value.startswith(b"\xfe\xff"):
        return value[2:].decode("utf-16-be", errors="replace")
    if not mapping:
        return "" if composite else value.decode("cp1252", errors="replace")
    widths = sorted({len(key) for key in mapping}, reverse=True)
    result = []
    while value:
        width = next((n for n in widths if value[:n] in mapping), 0)
        if width:
            result.append(mapping[value[:width]])
        else:
            width = min(widths)
            result.append("\ufffd")
        value = value[width:]
    return "".join(result)


def _page_content(data, fonts):
    output, args = [], []
    font = ({}, False)
    active = False
    for match in TOKEN.finditer(data):
        token = match[0]
        if token == b"BT":
            active = True
        elif token == b"ET":
            active = False
            output.append("\n")
        elif not active or token.startswith(b"%"):
            continue
        elif token == b"Tf":
            if len(args) >= 2:
                font = fonts.get(args[-2][1:], ({}, False))
        elif token in {b"Tj", b"TJ", b"'", b'"'}:
            if token in {b"'", b'"'}:
                output.append("\n")
            for arg in args:
                if arg.startswith((b"(", b"<")):
                    output.append(_decode(arg, font))
                elif token == b"TJ" and re.fullmatch(rb"-\d+(?:\.\d+)?", arg) and float(arg) < -130:
                    output.append(" ")
        elif token in {b"Td", b"TD", b"T*", b"Tm"}:
            if token in {b"T*", b"Tm"} or (args and args[-1] not in {b"0", b"0.0"}):
                output.append("\n")
        elif token.startswith((b"(", b"<", b"/", b"[", b"]")) or re.fullmatch(rb"[+\-]?[\d.]+", token):
            args.append(token)
            continue
        args.clear()
    return "\n".join(line.strip() for line in "".join(output).splitlines() if line.strip())


def extract_pages(path):
    """Return (physical page, text) pairs for readable text layers."""
    with path.open("rb") as file:
        pdf = file.read(MAX_BYTES + 1)
    if len(pdf) > MAX_BYTES or not pdf.startswith(b"%PDF-") or re.search(rb"/Encrypt\s+\d+\s+\d+\s+R", pdf):
        return []
    objects = _objects(pdf)
    page_roots = next((_field(obj, b"Pages") for obj in objects.values()
                       if re.search(rb"/Type\s*/Catalog\b", obj)), [])
    pages, seen = [], set()
    pending = list(reversed(page_roots or list(objects)))
    while pending:
        oid = pending.pop()
        if oid in seen:
            continue
        seen.add(oid)
        obj = objects.get(oid, b"")
        if re.search(rb"/Type\s*/Page\b", obj):
            pages.append(obj)
        else:
            pending.extend(reversed(_field(obj, b"Kids")))
    result = []
    budget = MAX_BYTES
    for number, page in enumerate(pages, 1):
        holder = page
        ancestors = set()
        while not re.search(rb"/Resources\b", holder):
            parent = _field(holder, b"Parent")
            if not parent or parent[0] in ancestors:
                break
            ancestors.add(parent[0])
            holder = objects.get(parent[0], b"")
        resources = _field(holder, b"Resources")
        resource = objects.get(resources[0], b"") if resources else holder
        inline = re.search(rb"/Font\s*<<(.*?)>>", resource, re.S)
        indirect = _field(resource, b"Font")
        fonts = inline[1] if inline else objects.get(indirect[0], b"") if indirect else b""
        decoders = {}
        for name, oid in re.findall(rb"/([^\s/<>]+)\s+" + REFERENCE, fonts):
            font = objects.get(int(oid), b"")
            cmap = _field(font, b"ToUnicode")
            decoders[name] = (_unicode_map(_stream(objects.get(cmap[0], b""))) if cmap else {},
                              bool(re.search(rb"/Subtype\s*/Type0\b", font)))
        chunks = []
        content = _field(page, b"Contents")
        if len(content) == 1 and objects.get(content[0], b"").lstrip().startswith(b"["):
            content = _refs(objects[content[0]])
        for oid in content:
            if budget <= 0:
                break
            chunk = _stream(objects.get(oid, b""))
            budget -= len(chunk)
            chunks.append(chunk)
        text = _page_content(b"\n".join(chunks), decoders)
        if text:
            result.append((number, text))
    return result

def read_pdf_pages(path):
    """Try installed PDF readers, then use the offline text-layer fallback."""
    import shutil
    import subprocess

    if shutil.which("pdftotext"):
        try:
            proc = subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", str(path), "-"],
                                  capture_output=True, encoding="utf-8", errors="replace", timeout=60)
            if proc.returncode == 0 and proc.stdout.strip():
                return [(i, text.strip()) for i, text in enumerate(proc.stdout.split("\f"), 1)
                        if text.strip()]
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        import fitz
        with fitz.open(str(path)) as document:
            pages = [(i, page.get_text().strip()) for i, page in enumerate(document, 1)]
        if any(text for _, text in pages):
            return [(i, text) for i, text in pages if text]
    except Exception:
        pass
    try:
        from pypdf import PdfReader
        pages = [(i, (page.extract_text() or "").strip())
                 for i, page in enumerate(PdfReader(path).pages, 1)]
        if any(text for _, text in pages):
            return [(i, text) for i, text in pages if text]
    except Exception:
        pass
    try:
        from pdfminer.high_level import extract_text
        pages = extract_text(str(path)).split("\f")
        if any(text.strip() for text in pages):
            return [(i, text.strip()) for i, text in enumerate(pages, 1) if text.strip()]
    except Exception:
        pass
    try:
        return extract_pages(path)
    except (OSError, ValueError, OverflowError):
        return []


def pdf_text(path):
    return "\n".join(text for _, text in read_pdf_pages(path))


def source_materials(directory, case_path, suffixes):
    """Keep task instructions and case metadata out of scientific evidence."""
    controls = {"case.json", "task.md", "challenge.json", "resources.yaml"}
    return sorted(path for path in directory.rglob("*") if path.is_file()
                  and path.suffix.lower() in suffixes and path.name.lower() not in controls
                  and path.resolve() != case_path.resolve())


def indexed_excerpt(paths, collect_text, limit):
    """Expose physical PDF page locations and extraction gaps in the brief."""
    chunks, materials, total = [], [], 0
    for path in paths:
        is_pdf = path.suffix.lower() == ".pdf"
        pages = read_pdf_pages(path) if is_pdf else [(None, collect_text([path]))]
        size = sum(len(text) for _, text in pages)
        materials.append({"path": str(path), "bytes": path.stat().st_size,
                          "source_text_chars": size, "readable_pages": [page for page, _ in pages]
                          if is_pdf else None})
        total += size
        for page, text in pages:
            if text.strip():
                label = f"{path.name}, p. {page}" if page is not None else path.name
                chunks.append(f"[{label}]\n{text.strip()}")
    return total, "\n\n".join(chunks)[:limit], materials
