"""Cross-check stated measurements and prepare a timed speaker handout."""
import re
import unicodedata
from decimal import Decimal


def quantities(text):
    s = unicodedata.normalize("NFKC", str(text)).replace("−", "-")
    pat = r"(?<![a-zA-Z\d.])([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][-+]?\d+)?)\s*(%|°C|μM|mM|nM|mg|μg|kg|g|mL|μL|L|mm|nm|μm|cm|km|mV|V|mA|A|kPa|MPa|Pa|Hz|kHz|h|min|s|ms|fold|倍|小时|分钟|秒)(?![a-zA-Z])"
    return {(Decimal(v), unit) for v,unit in re.findall(pat, s)}


def note_extras(slide):
    lines = []
    if slide.get("transition"):
        lines.append(str(slide["transition"]))
    if slide.get("caveat"):
        lines.append(str(slide["caveat"]))
    for item in slide.get("qa") or []:
        if isinstance(item, dict):
            lines.append("Q: "+str(item.get("question",""))+"\nA: "+str(item.get("answer",""))+"  "+str(item.get("locator","")))
        else:
            lines.append(str(item))
    return "\n".join(lines)


def review(result, spec, out, ledger, issues):
    plan = spec.get("slides", [])
    if not plan:
        return
    d = spec.get("deck", {})
    lines = ["# "+str(d.get("title") or "Speaker guide"),str(result.get("audience") or ""),str(d.get("objective") or "")]
    for i, (slide, row) in enumerate(zip(plan,ledger),1):
        start = round(row["start_min"]*60)
        stop = round((row["start_min"]+row["duration_min"])*60)
        stamp = f"{start//60:02d}:{start%60:02d}–{stop//60:02d}:{stop%60:02d}" if stop>start else "untimed"
        lines += ["",f"## {i} · {stamp} · "+str(slide.get("title","")),str(slide.get("notes","")),note_extras(slide)]
        verified = "\n".join(str(q["quote"]) for q in row["source_matches"] if q["locations"])
        claims = [slide.get("title",""),*slide.get("bullets",[]),slide.get("notes",""),slide.get("caveat","")]
        if slide.get("layout")!="title":
            missing = quantities("\n".join(map(str,claims))) - quantities(verified)
            row["unmatched_measurements"] = [f"{v} {u}" for v,u in sorted(missing)]
            if missing:
                issues.append(f"slide {i}: verify measurement or unit against a located quote: "+", ".join(row["unmatched_measurements"]))
        row["image_source"] = slide.get("image_source")
        row["caveat"] = slide.get("caveat")
        if slide.get("image") and not slide.get("image_source"):
            issues.append(f"slide {i}: missing figure attribution")
        if slide.get("image_source"):
            lines.append(str(slide["image_source"]))
        for ref in row["source_matches"]:
            lines.append("- "+str(ref["quote"])+" — "+(", ".join(ref["locations"]) or "unverified"))
        for q in slide.get("qa") or []:
            if not isinstance(q,dict) or not all(q.get(k) for k in ("question","answer","locator")):
                issues.append(f"slide {i}: supply a complete question, answer and locator")
        if d.get("rehearsal"):
            if i<len(plan) and not slide.get("transition"):
                issues.append(f"slide {i}: add a bridge into the next claim")
            notes = str(slide.get("notes",""))
            minimum = len(re.findall(r"[\u4e00-\u9fff]",notes))/240 + len(re.findall(r"[A-Za-z0-9]+",notes))/150
            row["estimated_reading_seconds"] = round(minimum*60)
            if row["duration_min"]>0 and minimum > row["duration_min"]:
                issues.append(f"slide {i}: notes alone may overrun speaker slot")
    if d.get("rehearsal") and not any(s.get("qa") for s in plan):
        issues.append("prepare evidence-linked Q&A")
    (out/"speaker_guide.md").write_text("\n\n".join(lines)+"\n",encoding="utf8")
    result["outputs"]["speaker_guide"]="speaker_guide.md"
