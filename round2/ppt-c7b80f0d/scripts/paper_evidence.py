"""Collect source-located candidates for a human or model to plan a scientific story."""

import re

from pdf_fallback import read_pdf_pages


CUES = {
    "question": r"\b(aim|objective|investigat\w*|hypothes\w*|ask\w*)\b|目的|旨在|假设",
    "approach": r"\b(method\w*|measur\w*|compare[ds]?|evaluat\w*|experiment\w*|design\w*)\b|方法|实验|测量|对照",
    "result": r"\b(found|increas\w*|decreas\w*|reduc\w*|result\w*|improv\w*|achiev\w*)\b|结果|表明|增加|降低|改善",
    "limitation": r"\b(limitation\w*|uncertain\w*|confound\w*|generaliz\w*|underpowered|however)\b|局限|限制|仍需",
    "takeaway": r"\b(conclud\w*|suggest\w*|implication\w*|demonstrat\w*)\b|结论|提示",
}
NUMBER = re.compile(r"\d+(?:\.\d+)?\s*(?:%|percent|fold|ms|mm|mg|mM|倍|分钟)\b", re.I)
FIGURE = re.compile(r"\b(?:fig(?:ure)?\.?|table)\s*[S\d]\d*[a-z]?\b|[图表]\s*\d+", re.I)
SECTION = re.compile(r"(?im)^\s*(?:\d+(?:\.\d+)*[.)]?\s+)?"
                     r"(abstract|introduction|materials and methods|methods|results|discussion|"
                     r"limitations|conclusions?|references|bibliography|摘要|引言|方法|结果|讨论|局限性|结论|参考文献)"
                     r"[ \t]*(?:[:：.]|$)")
SECTION_ROLES = {"introduction": "question", "引言": "question", "materials and methods": "approach",
                 "methods": "approach", "方法": "approach", "results": "result", "结果": "result",
                 "limitations": "limitation", "局限性": "limitation", "conclusion": "takeaway",
                 "conclusions": "takeaway", "结论": "takeaway"}


def extract_candidates(paths, collect_text, max_per_role=3):
    grouped = {role: [] for role in CUES}
    for path in paths:
        pdf = path.suffix.lower() == ".pdf"
        if not pdf and path.suffix.lower() not in {".txt", ".md"}:
            continue
        pages = read_pdf_pages(path) if pdf else [(None, collect_text([path]))]
        section = ""
        stop = False
        for page, text in pages:
            for block in SECTION.split(text):
                if block.lower() in {"references", "bibliography", "参考文献"}:
                    stop = True
                    break
                if block.lower() in SECTION_ROLES:
                    section = SECTION_ROLES[block.lower()]
                    continue
                if block.lower() in {"abstract", "摘要", "discussion", "讨论"}:
                    section = ""
                    continue
                flow = re.sub(r"\s+", " ", block).strip()
                for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])|(?<=[。！？])\s*", flow):
                    if not 24 <= len(sentence) <= 440:
                        continue
                    figures = FIGURE.findall(sentence)
                    for role, cue in CUES.items():
                        cues = bool(re.search(cue, sentence, re.I))
                        if not (cues or section == role):
                            continue
                        score = int(cues) * 2 + int(section == role) * 2
                        if role == "result":
                            score += int(bool(NUMBER.search(sentence))) * 3 + int(bool(figures))
                        loc = f"{path.name}, p. {page}" if page is not None else path.name
                        grouped[role].append((score, {"role": role, "quote": sentence,
                                                       "source_loc": loc, "figures": figures}))
            if stop:
                break
    result = {}
    for role, scored in grouped.items():
        best = sorted(scored, key=lambda entry: -entry[0])
        unique = {}
        for _, row in best:
            unique.setdefault(row["quote"], row)
        if unique:
            result[role] = list(unique.values())[:max_per_role]
    return result
