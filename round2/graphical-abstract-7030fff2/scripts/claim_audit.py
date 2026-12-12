"""Trace figure claims to source lines or physical PDF pages."""
import hashlib
import re
import unicodedata
from decimal import Decimal
from pdf_fallback import read_pdf_pages


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(s)).replace("−", "-")).strip()


def measures(s):
    pat = (r"(?<![\w.+-])([-+]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)\s*"
           r"(%|°C|mL/min|mg/kg|mg/mL|μg/mL|μM|mM|nM|mg|μg|kg|mL|μL|mm|nm|μm|cm|mV|V|mA|A|kPa|MPa|Pa|Hz|kHz|h|min|ms|s|fold|倍|小时|分钟|秒)(?![a-zA-Z])")
    return {(Decimal(v), unit) for v, unit in re.findall(pat, norm(s))}


def evidence(paths):
    for path in paths:
        if not path.is_file() or path.name in {"case.json","task.md"}:
            continue
        if path.suffix.lower()==".pdf":
            for page, text in read_pdf_pages(path):
                yield path.name, "page "+str(page), norm(text)
        elif path.suffix.lower() in {".txt",".md",".csv",".tsv",".json",".yaml",".yml"}:
            lines=path.read_text(encoding="utf-8-sig",errors="replace").splitlines()
            for i in range(0,len(lines),8):
                yield path.name, f"lines {i+1}-{min(i+15,len(lines))}", norm(" ".join(lines[i:i+15]))


def check_claims(spec, paths):
    index=list(evidence(paths))
    rows, issues=[], []
    for kind in ("nodes","edges","groups","claims"):
        for i, obj in enumerate(spec.get(kind) or [],1):
            key=kind+"."+str(obj.get("id") or obj.get("role") or i)
            quote=norm(obj.get("source",""))
            hits=[f"{file}, {loc}" for file,loc,text in index if quote and quote in text
                  and (not obj.get("source_file") or file==obj["source_file"])]
            label=" ".join(str(obj.get(k,"")) for k in ("heading","label")).strip()
            missing=measures(label)-measures(quote)
            if not hits:
                issues.append(key+" needs a verbatim source passage")
            if missing:
                issues.append(key+" unsupported measurement: "+", ".join(f"{v} {u}" for v,u in sorted(missing)))
            rows.append({"element":key,"label":label,"quote":quote,"matched_at":hits[:4],
                         "declared_location":obj.get("source_loc"),"measurement_conflicts":[str(v)+u for v,u in sorted(missing)]})
    return rows, issues


def audit(result,spec,paths):
    rows,issues=check_claims(spec,paths)
    result["claim_map"]=rows
    result["source_versions"]=[{"file":p.name,"sha256":digest(p)} for p in paths if p.is_file()]
    result.setdefault("checks",[]).append({"check":"quote_and_measurements","status":"partial" if issues else "pass",
        "detail":issues or "Located quoted passages and compared explicit measurements in supported units. Verify meaning independently."})
    if issues:
        result.setdefault("uncertainty",[]).extend(issues)
        if result.get("status")=="complete":
            result["status"]="partial"
