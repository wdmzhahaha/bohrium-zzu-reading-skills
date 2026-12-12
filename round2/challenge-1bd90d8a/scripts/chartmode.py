#!/usr/bin/env python3
"""Source-value chart mode: data rows drive the whole figure.

Every category, value, unit and series comes from the spec's `data` rows, each of which
keeps its own source quote. The renderer draws an axis frame, ticks, bars/lines, value
labels, error bars and a legend from that table only -- change a value in the spec and the
figure, the ticks and the labels change together, which is what "图例与数据映射一致"
asks for.
"""
import math

MM_PER_INCH = 25.4
PT_TO_MM = 25.4 / 72.0

PALETTES = {
    "okabe_ito": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9",
                  "#D55E00", "#F0E442", "#5F5F5F"],
    "greys": ["#333333", "#666666", "#8C8C8C", "#B3B3B3", "#D9D9D9"],
    "journal_default": ["#1F4E79", "#C0504D", "#4F81BD", "#9BBB59", "#F79646",
                        "#8064A2", "#4BACC6", "#7F7F7F"],
}


def _num(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def chart_geometry(spec, metrics):
    data = spec.get("data") or []
    for row in data:
        if not isinstance(row, dict) or not str(row.get("label") if row.get("label") is not None else "").strip() or _num(row.get("value")) is None:
            raise ValueError("each chart row needs a category and a finite numeric value")
        if row.get("error") not in (None, "") and (_num(row["error"]) is None or _num(row["error"]) < 0):
            raise ValueError("error magnitudes must be finite nonnegative numbers")
    if not data:
        raise ValueError("chart mode needs data rows with numeric values")
    fig = spec.get("figure") or {}
    width = float(fig.get("width_mm") or 120)
    height = float(fig.get("height_mm") or 80)
    dpi = int(fig.get("dpi") or 300)
    palette = PALETTES.get(str(fig.get("palette") or "okabe_ito"), PALETTES["okabe_ito"])
    chart_type = str(fig.get("chart_type") or "bar")

    if chart_type not in {"bar", "line", "grouped_bar", "grouped-bar"}:
        raise ValueError("choose bar or categorical line; use another renderer for other chart types")
    units = {str(row.get("unit") or "").strip() for row in data}
    if len(units) > 1:
        raise ValueError("mixed or missing units: split panels or document an explicit conversion")
    if any(r.get("error") not in ("", None) for r in data) and not fig.get("error_type"):
        raise ValueError("supply figure.error_type from the source, or use 'unspecified' with uncertainty")
    categories, series = [], []
    for row in data:
        cat = str(row.get("label"))
        if cat not in categories:
            categories.append(cat)
        name = str(row.get("series") or "")
        if name not in series:
            series.append(name)

    if len(series) > len(palette) or (len(series)>1 and "" in series):
        raise ValueError("supply distinct series names and enough colours or split panels")
    labels = {}
    values = {}
    errors = {}
    for row in data:
        key = (str(row.get("label")), str(row.get("series") or ""))
        if key in values:
            raise ValueError("duplicate category/series: %s / %s" % key)
        labels[key] = str(row["value"]).strip()
        values[key] = _num(row.get("value"))
        err = _num(row.get("error"))
        if err is not None:
            errors[key] = abs(err)

    low = min(value - errors.get(key, 0.0) for key, value in values.items())
    high = max(value + errors.get(key, 0.0) for key, value in values.items())
    if chart_type != "line":
        low, high = min(0.0, low), max(0.0, high)
    span = high - low or max(abs(high) * 0.2, 1e-12)
    ymin = 0.0 if low == 0.0 and chart_type != "line" else low - span * 0.12
    ymax = high + span * 0.12

    unit = ""
    for row in data:
        if row.get("unit"):
            unit = str(row["unit"])
            break

    pad_l, pad_r = 15.0, 4.0
    pad_t = 6.0 + (3.0 if fig.get("panel") else 0.0)
    multi = len([x for x in series if x]) > 1
    pad_b = 22.0 if multi else 12.0
    plot_w, plot_h = width - pad_l - pad_r, height - pad_t - pad_b
    if plot_w <= 10 or plot_h <= 10:
        raise ValueError("canvas too small for a chart with an axis frame")

    def y_of(v):
        return pad_t + plot_h * (1.0 - (v - ymin) / (ymax - ymin))

    band = plot_w / max(1, len(categories))
    groups = max(1, len(series)) if series != [""] else 1
    bar_gap = 0.28
    bar_w = band * (1.0 - bar_gap) / groups

    bars = []
    for ci, cat in enumerate(categories):
        for si, name in enumerate(series):
            key = (cat, name)
            if key not in values:
                continue
            v = values[key]
            x = pad_l + ci * band + band * bar_gap / 2.0 + si * bar_w
            if chart_type.startswith("line"):
                x = pad_l + (ci + 0.5) * band - bar_w * 0.46
            bars.append({
                "text": labels[key], "index": ci,
                "category": cat, "series": name, "value": v,
                "x": x, "w": bar_w * 0.92,
                "y0": y_of(0.0), "y1": y_of(v),
                "color": palette[si % len(palette)],
                "error": errors.get(key),
            })

    # nice ticks
    raw_step = (ymax - ymin) / 5.0 or 1.0
    mag = 10 ** math.floor(math.log10(abs(raw_step)))
    step = min([s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw_step] or [mag])
    first, last = math.ceil(ymin / step), math.floor(ymax / step)
    ticks = [i * step for i in range(first, last + 1)]
    decimals = max(0, -int(math.floor(math.log10(step)))) if step < 1 else 0

    axis = str(fig.get("y_title") or "Value")
    if unit and unit not in axis:
        axis += f" ({unit})"
    if errors:
        axis += " ± " + str(fig["error_type"])
    return {
        "data": data, "categories": categories, "series": series,
        "values": values, "bars": bars, "ticks": ticks, "decimals": decimals,
        "width": width, "height": height, "dpi": dpi, "unit": unit,
        "pad_l": pad_l, "pad_r": pad_r, "pad_t": pad_t, "pad_b": pad_b,
        "plot_w": plot_w, "plot_h": plot_h, "band": band,
        "ymin": ymin, "ymax": ymax, "y_of": y_of, "chart_type": chart_type,
        "palette": palette,
        "x_title": str(fig.get("x_title") or ""),
        "y_title": axis,
        "panel": str(fig.get("panel") or ""),
        "title": str(fig.get("title") or ""),
        "ylim": (ymin, ymax),
    }


def _fmt(value, decimals):
    return format(value, ".12g")


def line_segments(geo):
    """A missing observation interrupts the path for that series."""
    for series in geo["series"]:
        segment = []
        for bar in geo["bars"]:
            if bar["series"] != series:
                continue
            if segment and bar["index"] != segment[-1]["index"] + 1:
                yield segment
                segment = []
            segment.append(bar)
        if segment:
            yield segment


def chart_svg(geo, metrics):
    W, H = geo["width"], geo["height"]
    e = []
    add = e.append
    family = metrics.font_family(False) or "DejaVu Sans"
    add('<?xml version="1.0" encoding="UTF-8"?>')
    add('<svg xmlns="http://www.w3.org/2000/svg" width="%0.2fmm" height="%0.2fmm" '
        'viewBox="0 0 %0.2f %0.2f" font-family="%s">' % (W, H, W, H, family))
    add('<title>%s</title>' % _esc(geo["title"] or "source-value chart"))
    add('<defs><style>'
        '.axis{stroke:#333333;stroke-width:0.6;fill:none}'
        '.tick{stroke:#333333;stroke-width:0.5}'
        '.ticklabel{font-size:%0.2fpx;fill:#222222}'
        '.catlabel{font-size:%0.2fpx;fill:#222222}'
        '.axis-title{font-size:%0.2fpx;fill:#111111}'
        '.value{font-size:%0.2fpx;fill:#111111}'
        '.legend{font-size:%0.2fpx;fill:#222222}'
        '.panel{font-size:3.53px;font-weight:bold;fill:#111111}'
        '</style></defs>' % (5.6 * PT_TO_MM, 5.8 * PT_TO_MM, 6.4 * PT_TO_MM,
                             5.2 * PT_TO_MM, 5.8 * PT_TO_MM))

    x0 = geo["pad_l"]
    x1 = geo["pad_l"] + geo["plot_w"]
    top, bottom = geo["pad_t"], geo["pad_t"] + geo["plot_h"]
    add('<g id="layer-axis">')
    add('<line class="axis" x1="%0.2f" y1="%0.2f" x2="%0.2f" y2="%0.2f"/>' % (x0, bottom, x0, top))
    add('<line class="axis" x1="%0.2f" y1="%0.2f" x2="%0.2f" y2="%0.2f"/>' % (x0, bottom, x1, bottom))
    for tick in geo["ticks"]:
        y = geo["y_of"](tick)
        add('<line class="tick" x1="%0.2f" y1="%0.2f" x2="%0.2f" y2="%0.2f"/>'
            % (x0 - 1.5, y, x0, y))
        add('<text class="ticklabel" x="%0.2f" y="%0.2f" text-anchor="end">%s</text>'
            % (x0 - 2.2, y + 1.0, _esc(_fmt(tick, geo["decimals"]))))
    for i, cat in enumerate(geo["categories"]):
        cx = geo["pad_l"] + (i + 0.5) * geo["band"]
        add('<text class="catlabel" x="%0.2f" y="%0.2f" text-anchor="middle">%s</text>'
            % (cx, bottom + 4.6, _esc(cat)))
    add('</g>')

    add('<g id="layer-series">')
    if geo["chart_type"].startswith("line"):
        for segment in line_segments(geo):
            color = segment[0]["color"]
            path = " ".join("%.3f,%.3f" % (b["x"] + b["w"] / 2, b["y1"]) for b in segment)
            if len(segment) > 1:
                add('<polyline fill="none" stroke="%s" stroke-width="0.32" points="%s"/>' % (color, path))
            for bar in segment:
                x = bar["x"] + bar["w"] / 2
                if bar["error"]:
                    low = geo["y_of"](bar["value"] - bar["error"])
                    high = geo["y_of"](bar["value"] + bar["error"])
                    add(f'<path d="M{x},{low} V{high} M{x-1},{low} h2 M{x-1},{high} h2" stroke="{color}" stroke-width="0.25"/>')
                add('<circle cx="%.3f" cy="%.3f" r="0.8" fill="%s"/>' % (x, bar["y1"], color))
    else:
        for bar in geo["bars"]:
            y = min(bar["y0"], bar["y1"])
            h = abs(bar["y1"] - bar["y0"])
            add('<rect x="%0.2f" y="%0.2f" width="%0.2f" height="%0.2f" fill="%s" '
                'stroke="#2B2B2B" stroke-width="0.3"/>'
                % (bar["x"], y, bar["w"], h, bar["color"]))
            if bar["error"]:
                cx = bar["x"] + bar["w"] / 2.0
                half = geo["plot_h"] * (bar["error"] / (geo["ymax"] - geo["ymin"]))
                ey = bar["y1"]
                add('<line class="tick" x1="%0.2f" y1="%0.2f" x2="%0.2f" y2="%0.2f"/>'
                    % (cx, ey - half, cx, ey + half))
                add('<line class="tick" x1="%0.2f" y1="%0.2f" x2="%0.2f" y2="%0.2f"/>'
                    % (cx - 1.0, ey - half, cx + 1.0, ey - half))
                add('<line class="tick" x1="%0.2f" y1="%0.2f" x2="%0.2f" y2="%0.2f"/>'
                    % (cx - 1.0, ey + half, cx + 1.0, ey + half))
            add('<text class="value" x="%0.2f" y="%0.2f" text-anchor="middle">%s</text>'
                % (bar["x"] + bar["w"] / 2.0, geo["y_of"](bar["value"] + (bar["error"] or 0)) - 1.9,
                   _esc(bar["text"])))
    add('</g>')

    if geo["y_title"]:
        add('<text class="axis-title" transform="translate(%0.2f,%0.2f) rotate(-90)" '
            'text-anchor="middle">%s</text>'
            % (geo["pad_l"] - 10.0, geo["pad_t"] + geo["plot_h"] / 2.0, _esc(geo["y_title"])))
    if geo["x_title"]:
        add('<text class="axis-title" x="%0.2f" y="%0.2f" text-anchor="middle">%s</text>'
            % (geo["pad_l"] + geo["plot_w"] / 2.0, geo["height"] - 2.2, _esc(geo["x_title"])))

    names = [s for s in geo["series"] if s]
    if len(names) > 1:
        lx = geo["pad_l"]
        ly = geo["pad_t"] + geo["plot_h"] + 9.6
        add('<g id="layer-legend">')
        for i, name in enumerate(names):
            add('<rect x="%0.2f" y="%0.2f" width="3.0" height="2.0" fill="%s"/>'
                % (lx + i * geo["plot_w"] / len(names), ly - 1.6, geo["palette"][i % len(geo["palette"])]))
            add('<text class="legend" x="%0.2f" y="%0.2f">%s</text>'
                % (lx + i * geo["plot_w"] / len(names) + 4.0, ly, _esc(name)))
        add('</g>')

    if geo["panel"]:
        add('<text class="panel" x="4.0" y="5.0">%s</text>' % _esc(geo["panel"]))
    if geo["title"]:
        add('<text class="axis-title" x="%0.2f" y="%0.2f" text-anchor="middle">%s</text>'
            % (geo["width"] / 2.0, 5.0, _esc(geo["title"])))
    add('</svg>')
    return "\n".join(e) + "\n"


def chart_mpl(geo, out_png, out_pdf=None, out_tiff=None):
    written, notes = [], []
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Rectangle
        from matplotlib.lines import Line2D
    except Exception as exc:
        return {"written": written, "notes": ["matplotlib unavailable: %s" % exc]}

    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["ps.fonttype"] = 42
    fig = plt.figure(figsize=(geo["width"] / MM_PER_INCH, geo["height"] / MM_PER_INCH),
                     dpi=geo["dpi"])
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, geo["width"])
    ax.set_ylim(geo["height"], 0)
    ax.axis("off")

    x0 = geo["pad_l"]
    x1 = geo["pad_l"] + geo["plot_w"]
    top, bottom = geo["pad_t"], geo["pad_t"] + geo["plot_h"]
    ax.plot([x0, x0], [bottom, top], color="#333333", linewidth=0.6)
    ax.plot([x0, x1], [bottom, bottom], color="#333333", linewidth=0.6)
    for tick in geo["ticks"]:
        y = geo["y_of"](tick)
        ax.plot([x0 - 1.5, x0], [y, y], color="#333333", linewidth=0.5)
        ax.text(x0 - 2.2, y, _fmt(tick, geo["decimals"]), fontsize=5.6,
                ha="right", va="center", color="#222222")
    for i, cat in enumerate(geo["categories"]):
        cx = geo["pad_l"] + (i + 0.5) * geo["band"]
        ax.text(cx, bottom + 4.6, cat, fontsize=5.8, ha="center", va="center", color="#222222")

    if geo["chart_type"].startswith("line"):
        for segment in line_segments(geo):
            xs = [b["x"] + b["w"] / 2 for b in segment]
            ys = [b["y1"] for b in segment]
            errors = [(b["error"] or 0) * geo["plot_h"] / (geo["ymax"] - geo["ymin"]) for b in segment]
            ax.errorbar(xs, ys, yerr=errors if any(errors) else None, color=segment[0]["color"],
                        marker="o", markersize=3.5, linewidth=0.9, capsize=2.5)
    else:
        for bar in geo["bars"]:
            y = min(bar["y0"], bar["y1"])
            h = abs(bar["y1"] - bar["y0"])
            ax.add_patch(Rectangle((bar["x"], y), bar["w"], h, facecolor=bar["color"],
                                   edgecolor="#2B2B2B", linewidth=0.3))
            if bar["error"]:
                cx = bar["x"] + bar["w"] / 2.0
                half = geo["plot_h"] * (bar["error"] / (geo["ymax"] - geo["ymin"]))
                ey = bar["y1"]
                ax.plot([cx, cx], [ey - half, ey + half], color="#333333", linewidth=0.5)
                ax.plot([cx - 1.0, cx + 1.0], [ey - half, ey - half], color="#333333", linewidth=0.5)
                ax.plot([cx - 1.0, cx + 1.0], [ey + half, ey + half], color="#333333", linewidth=0.5)
            ax.text(bar["x"] + bar["w"] / 2.0, geo["y_of"](bar["value"] + (bar["error"] or 0)) - 1.9,
                    bar["text"], fontsize=5.2, ha="center",
                    va="center", color="#111111")

    if geo["y_title"]:
        ax.text(geo["pad_l"] - 10.0, geo["pad_t"] + geo["plot_h"] / 2.0, geo["y_title"],
                fontsize=6.4, ha="center", va="center", rotation=90, color="#111111")
    if geo["x_title"]:
        ax.text(geo["pad_l"] + geo["plot_w"] / 2.0, geo["height"] - 2.2, geo["x_title"],
                fontsize=6.4, ha="center", va="center", color="#111111")

    names = [s for s in geo["series"] if s]
    if len(names) > 1:
        lx, ly = geo["pad_l"], geo["pad_t"] + geo["plot_h"] + 10.6
        for i, name in enumerate(names):
            ax.add_patch(Rectangle((lx + i * geo["plot_w"] / len(names), ly - 2.6), 3.0, 2.0,
                                   facecolor=geo["palette"][i % len(geo["palette"])]))
            ax.text(lx + i * geo["plot_w"] / len(names) + 4.0, ly, name, fontsize=5.8, ha="left", va="center")

    if geo["panel"]:
        ax.text(4.0, 5.0, geo["panel"], fontsize=10, fontweight="bold", ha="left", va="center")
    if geo["title"]:
        ax.text(geo["width"] / 2.0, 5.0, geo["title"], fontsize=6.4, ha="center", va="center")

    try:
        fig.savefig(out_png, dpi=geo["dpi"], facecolor="white")
        written.append(out_png)
    except Exception as exc:
        notes.append("PNG export failed: %s" % exc)
    if out_pdf:
        try:
            fig.savefig(out_pdf, format="pdf", facecolor="white")
            written.append(out_pdf)
        except Exception as exc:
            notes.append("PDF export failed: %s" % exc)
    if out_tiff:
        try:
            fig.savefig(out_tiff, format="tiff", dpi=geo["dpi"], facecolor="white",
                        pil_kwargs={"compression": "tiff_lzw"})
            written.append(out_tiff)
        except Exception as exc:
            notes.append("TIFF export failed: %s" % exc)
    plt.close(fig)
    return {"written": written, "notes": notes}


def _esc(value):
    return (str(value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))

def bind_table(spec, paths):
    """Read long-format data directly from one declared source."""
    import csv
    import hashlib
    cfg = spec["table"]
    files = [p for p in paths if p.name == cfg["file"] and p.suffix.lower() in (".csv",".tsv")]
    if len(files) != 1:
        raise ValueError("pass the exact CSV or TSV via --source once")
    path = files[0]
    columns = cfg["columns"]
    if not {"label","value"} <= set(columns) or set(columns)-{"label","value","unit","error","series"}:
        raise ValueError("map label and value, optionally unit, error and series")
    lines = path.read_text(encoding="utf-8-sig").splitlines(keepends=True)
    reader = csv.DictReader(lines, delimiter="\t" if path.suffix.lower()==".tsv" else ",")
    names = reader.fieldnames or []
    if len(names) != len(set(names)) or set(columns.values())-set(names):
        raise ValueError("ambiguous headers or missing column")
    data = []
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"ragged row at {reader.line_num}")
        item = {key:row[name].strip() for key,name in columns.items()}
        if "unit" not in item and cfg.get("unit"):
            item["unit"] = cfg["unit"]
        item.update(source_loc=f"{path.name} line {reader.line_num}", source=lines[reader.line_num-1].strip())
        data.append(item)
    spec["data"] = data
    cfg["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
