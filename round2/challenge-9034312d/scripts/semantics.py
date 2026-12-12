"""Derive display labels, group containment and inspect directed evidence."""
import copy
import re
import unicodedata


def display(spec, norm):
    view = copy.deepcopy(spec)
    nodes = {str(n["id"]): n for n in view["nodes"]}
    groups = view.setdefault("groups", [])
    parents = {}
    for edge in view.get("edges", []):
        a, b = str(edge["from"]), str(edge["to"])
        t = norm(edge["type"])
        if t in {"membership", "containment"}:
            parent, child = (b, a) if t == "membership" else (a, b)
            parents.setdefault(parent, []).append(child)
        endpoints = []
        for key, nid in [("from_port", a), ("to_port", b)]:
            port = edge.get(key)
            if port:
                allowed = nodes[nid].get("ports", [])
                if port not in allowed:
                    raise ValueError(f"{nid}: unknown port {port}")
                endpoints.append(str(port))
        if endpoints:
            edge["label"] = " · ".join(filter(None, [" → ".join(endpoints), edge.get("label")]))
    # One physical boundary per parent. Nested enclosures require an explicit drawing.
    for parent, children in parents.items():
        members = list(dict.fromkeys([parent, *children]))
        if any(child in parents for child in children):
            raise ValueError("Nested or cyclic containment: split into named panels or author nested SVG groups")
        match = [g for g in groups if set(members) <= set(map(str, g["contains"]))]
        if not match:
            if any(set(members).intersection(map(str, g["contains"])) for g in groups):
                raise ValueError("Ambiguous containment: provide a single group for parent and children")
            groups.append({"id": "scope-"+parent, "contains": members,
                           "label": nodes[parent]["label"].replace("\n", " "),
                           "source": nodes[parent].get("source", "")})
    for n in nodes.values():
        parts = []
        if n.get("heading"):
            parts.append(str(n["heading"]))
        if n.get("show_kind") or view.get("figure", {}).get("show_kinds"):
            if n.get("kind"):
                parts.append("["+str(n["kind"])+"]")
        if n.get("quantity") is not None:
            count = n["quantity"]
            if type(count) is not int or count < 1:
                raise ValueError("quantity must be a positive integer")
            parts.append("×"+str(count))
        if parts:
            n["_original_label"] = n["label"]
            n["label"] = " ".join(parts)+"\n"+n["label"]
    return view


def compact(value):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(value))).casefold().replace("−", "-")


def audit_graph(result, spec, view, lay, source, norm):
    issues, rows = [], []
    labels = {str(n["id"]): n["label"] for n in spec["nodes"]}
    material = compact(source)
    forms = {"activation": r"activates?|激活", "inhibition": r"inhibits?|抑制",
             "flow": r"flows?to|流向", "transport": r"transportsto|转运至"}
    for edge in spec.get("edges", []):
        a, b = str(edge["from"]), str(edge["to"])
        rel = norm(edge["type"])
        q = compact(edge.get("source", ""))
        left, right = compact(labels[a]), compact(labels[b])
        direct = [(x, y, kind) for x, y in ((left, right), (right, left))
                  for kind, pattern in forms.items()
                  if re.search(re.escape(x)+"(?:"+pattern+")"+re.escape(y), q)]
        finding = "manual semantic review"
        if direct and rel in forms and left != right:
            if (left, right, rel) not in direct:
                issues.append(f"{a} to {b}: check direction or polarity against the cited clause")
                finding = "possible conflict"
            else:
                finding = "direct pattern match"
        rows.append({"from": a, "to": b, "type": rel, "from_port": edge.get("from_port"),
                     "to_port": edge.get("to_port"), "source": edge.get("source"),
                     "located": bool(q and q in material), "interpretation_check": finding})
    bounds = []
    for group, box in zip([g for g in view.get("groups", []) if g.get("contains")], lay.groups):
        inside = [nid for nid, n in lay.nodes.items() if box["x"] <= n["cx"] <= box["x"]+box["w"]
                  and box["y"] <= n["cy"] <= box["y"]+box["h"]]
        if set(inside) != set(map(str, group["contains"])):
            issues.append(f"check membership inside {box['id']}")
        bounds.append({"id": box["id"], "members": inside, "label": box["label"]})
    inventory = []
    for n in spec["nodes"]:
        q = compact(n.get("source", ""))
        if not q or q not in material:
            issues.append(f"{n['id']}: verify exact source or provide a verbatim quote")
        inventory.append({"id": n["id"], "kind": n.get("kind"), "label": n["label"],
                          "quantity": n.get("quantity"), "ports": n.get("ports", []),
                          "role": n.get("role"), "source_loc": n.get("source_loc"),
                          "quote": n.get("source"), "located": bool(q and q in material)})
    if spec.get("figure", {}).get("kind") == "graphical_abstract":
        roles = {n.get("role") or n.get("kind") for n in spec["nodes"]}
        missing = [r for r in ("question","approach","result","takeaway") if r not in roles]
        if missing:
            issues.append("check abstract coverage: "+", ".join(missing))
    result["entity_inventory"] = inventory
    result["relation_review"] = rows
    result["group_membership"] = bounds
    result["checks"].append({"check":"structure_and_sources","status":"partial" if issues else "pass",
                             "detail": issues or "Group centres and node quotations checked. Review semantics manually."})
    if issues:
        result["uncertainty"].extend(issues)
        if result["status"] == "complete":
            result["status"] = "partial"
