"""One-page matched comparisons from a declared primary table."""
import csv
import io
import json
import re
from decimal import Decimal
from pathlib import Path
import xml.etree.ElementTree as ET
from delivery import finalize
from claim_audit import audit, measures, norm, evidence


def bind(spec, sources):
    cfg = spec["comparison"]
    candidates = [p for p in sources if p.name == cfg["file"] and p.suffix.lower() in {".csv",".tsv"}]
    if len(candidates)!=1:
        raise ValueError("pass the named long-format CSV/TSV once via --source")
    path = candidates[0]
    text = path.read_text(encoding="utf-8-sig")
    rd = csv.DictReader(io.StringIO(text), delimiter="\t" if path.suffix.lower()==".tsv" else ",")
    keys = rd.fieldnames or []
    columns = [cfg[k] for k in ("group","value","unit")]
    where = cfg.get("where",{})
    if len(set(columns))!=3 or len(set(keys))!=len(keys) or (set(columns)|set(where))-set(keys):
        raise ValueError("use distinct, existing group, value and unit headers and valid filter columns")
    selected = cfg["order"]
    if not isinstance(selected,list) or not 2<=len(selected)<=4 or len(set(selected))!=len(selected):
        raise ValueError("select 2 to 4 distinct comparable groups in order")
    rows = {}
    for row in rd:
        if None in row or None in row.values():
            raise ValueError("incomplete or ragged record")
        if not all(row[k].strip()==str(v) for k,v in where.items()):
            continue
        name,value,unit = [row[k].strip() for k in columns]
        if name not in selected:
            continue
        if name in rows:
            raise ValueError("multiple measurements for "+name+"; select one comparable condition via where")
        if not re.fullmatch(r"[+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?",value):
            raise ValueError("use finite nonnegative raw measurements without embedded units")
        number = Decimal(value)
        if not unit or (unit=="%" and number>100):
            raise ValueError("verify unit and percentage range")
        rows[name]={"group":name,"value":value,"unit":unit,"file":path.name,"line":rd.line_num,
                    "columns":columns,"condition":where}
    if set(rows)!=set(selected) or len({r["unit"] for r in rows.values()})!=1:
        raise ValueError("missing groups or unequal units")
    if cfg.get("focus") not in rows:
        raise ValueError("focus must name a selected group")
    return [rows[g] for g in selected]


def render(spec, case, sources, out, metrics, tiff):
    import matplotlib as mpl
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from PIL import Image
    rows = bind(spec,sources)
    claims = {x["role"]:x["label"] for x in spec["claims"]}
    if set(claims)!={"question","approach","result","takeaway"} or len(spec["claims"])!=4:
        raise ValueError("supply one question, approach, result metric and qualified takeaway")
    fig = spec["figure"]
    w,h = float(fig["width_mm"]),float(fig["height_mm"])
    dpi = int(fig.get("dpi",300))
    if min(w,h)<=0 or not 72<=dpi<=2400 or w*h*(dpi/25.4)**2>65000000:
        raise ValueError("check canvas and resolution; limit of 65 megapixels")
    W,H = w*72/25.4,h*72/25.4
    stem = re.sub(r"[^A-Za-z0-9_.-]+","-",fig.get("name") or "abstract")
    focus = spec["comparison"]["focus"]
    ceiling = Decimal(100) if rows[0]["unit"]=="%" else max(Decimal(r["value"]) for r in rows)
    if not ceiling:
        raise ValueError("no positive reference length for this scale")
    issues = []
    ink,blue,muted = "#142B43","#006951","#465D72"
    font = metrics.font_family(bool(re.search(r"[\u3000-\u9fff]",str(claims)+str(rows))))
    family = font or "DejaVu Sans"
    with mpl.rc_context({"font.family":family,"svg.fonttype":"none","svg.hashsalt":"ga-v1",
                         "pdf.fonttype":42,"text.usetex":False,"savefig.bbox":None}):
        canvas = plt.figure(figsize=(w/25.4,h/25.4),dpi=120)
        ax = canvas.add_axes([0,0,1,1])
        ax.set(xlim=(0,W),ylim=(H,0))
        ax.axis("off")
        renderer = canvas.canvas.get_renderer()
        sizes = {}
        def rect(gid,x,y,width,height,color):
            shape=Rectangle((x*W,y*H),width*W,height*H,facecolor=color,edgecolor="none")
            shape.set_gid(gid)
            ax.add_patch(shape)
        def text(gid,content,x,y,width,height,pt,color=ink,bold=False,right=False):
            if not str(content).strip():
                raise ValueError("empty text in "+gid)
            label=ax.text(x*W,y*H,str(content),fontsize=pt,color=color,va="center",
                          ha="right" if right else "left",weight="bold" if bold else "normal")
            label.set_gid(gid)
            if hasattr(label,"set_parse_math"):
                label.set_parse_math(False)
            bbox=label.get_window_extent(renderer)
            scale=min(1, width*W*canvas.dpi/72/max(1,bbox.width),height*H*canvas.dpi/72/max(1,bbox.height))
            label.set_fontsize(pt*scale)
            sizes[gid]=round(label.get_fontsize(),2)
            if sizes[gid]<float(fig.get("min_pt",7)):
                issues.append(gid+" below minimum type size, shorten text or enlarge canvas")
        unit = rows[0]["unit"]
        bar_width = .465
        rect("method-strip",.05,.188,.9,.003,"#B4C6CD")
        text("question",claims["question"],.05,.088,.9,.128,18,bold=True)
        text("approach",claims["approach"],.05,.245,.9,.079,11,muted)
        text("metric",claims["result"],.05,.356,.9,.089,13,blue,True)
        band=.39/len(rows)
        for i,row in enumerate(rows):
            y=.413+band*(i+.5)
            main=row["group"]==focus
            color=blue if main else muted
            gid="row-"+str(i+1)
            ratio=float(Decimal(row["value"])/ceiling)
            text(gid+"-group",row["group"],.05,y,.255,band*.8,11,ink,main)
            rect(gid+"-track",.325,y-band*.22,bar_width,band*.44,"#E8EEF0")
            rect(gid+"-mark",.325,y-band*.22,bar_width*ratio,band*.44,color)
            suffix=unit if unit=="%" else " "+unit
            text(gid+"-value",row["value"]+suffix,.95,y,.145,band*.85,14,color,True,True)
            row.update(svg_id=gid+"-mark",length_mm=round(w*ratio*bar_width,6),color=color,baseline=0,ceiling=str(ceiling))
        rect("conclusion-strip",0,.84,1,.16,ink)
        text("takeaway",claims["takeaway"],.05,.92,.9,.115,12,"white",True)
        outputs={"spec":"figure_spec.json"}
        for fmt in (["svg","pdf","png","tiff"] if tiff else ["svg","pdf","png"]):
            dest=out/(stem+"."+fmt)
            canvas.savefig(dest,dpi=dpi,format=fmt,facecolor="white")
            outputs[fmt]=dest.name
        plt.close(canvas)
    with Image.open(out/outputs["png"]) as im:
        pixels=list(im.size)
        if any(abs(got-target*dpi/25.4)>1.5 for got,target in zip(pixels,(w,h))):
            issues.append("PNG dimensions differ from specification")
        im.thumbnail((320,3200))
        im.save(out/"thumbnail.png")
        outputs["thumbnail"]="thumbnail.png"
    svg=ET.parse(out/outputs["svg"])
    for row in rows:
        path=svg.find(".//{*}g[@id='"+row["svg_id"]+"']/{*}path")
        if path is None:
            issues.append("missing vector "+row["svg_id"])
            continue
        coords=[float(v) for v in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?",path.get("d",""))]
        xs=coords[::2]
        if not xs or abs((max(xs)-min(xs))*25.4/72-row["length_mm"])>.005:
            issues.append("length readback failed for "+row["group"])
    if b"/FontFile" not in (out/outputs["pdf"]).read_bytes():
        issues.append("PDF font embedding not confirmed")
    (out/outputs["spec"]).write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding="utf8")
    result={"case_id":case.get("case_id") or spec.get("case_id"),"summary":claims["takeaway"],
            "status":"partial" if issues else "complete","uncertainty":issues,"outputs":outputs,
            "sources":[p.name for p in sources],"figure_spec":outputs["spec"],"canvas_mm":[w,h],
            "comparison":rows,"font_pt":sizes,"pixels":pixels,"dpi":dpi,"font_family":family,
            "checks":[{"check":"table_to_svg_and_exports","status":"partial" if issues else "pass",
                       "detail":list(issues) or "Read back bar lengths, PNG size and PDF font stream"}],
            "change_log":spec.get("change_log") or [{"step":"bind_table","file":spec["comparison"]["file"]}]}
    audit(result,spec,sources)
    # Flag disagreement with the paper while keeping the primary table unchanged.
    refs=spec["comparison"].get("group_quotes",{})
    passages=list(evidence([p for p in sources if p.name!=spec["comparison"]["file"]]))
    conflicts=[]
    for row in rows:
        name=row["group"]
        quote=norm(refs.get(name,""))
        if refs:
            row["paper_quote"]=quote
            row["matched_at"]=[file+", "+loc for file,loc,text in passages if quote and quote in text]
            if not row["matched_at"]:
                conflicts.append("locate independent source for "+name)
            elif (Decimal(row["value"]),row["unit"]) not in measures(quote):
                conflicts.append("table and group quote disagree or need unit review for "+name)
    stated=set()
    for item in spec["claims"]:
        if item["role"]=="result":
            stated |= measures(item.get("source",""))
    for value,unit in stated:
        if unit==rows[0]["unit"] and value not in {Decimal(row["value"]) for row in rows}:
            conflicts.append(f"result quote includes {value} {unit} outside selected table values")
    if conflicts:
        result["status"]="partial"
        result["uncertainty"].extend(conflicts)
    result["checks"].append({"check":"paper_table_agreement",
        "status":"partial" if conflicts else ("pass" if refs else "not_requested"),
        "detail":conflicts or ("Group quotes located with matching amounts. Check group identity manually." if refs else "No independent group quotes supplied.")})
    result["provenance"]=result["claim_map"]+rows
    finalize(result,case,spec,out)
    (out/"result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps({"status":result["status"],"issues":result["uncertainty"]},ensure_ascii=False))
    return 0
