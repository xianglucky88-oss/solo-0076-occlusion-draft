"""把分段结果组织成交印工单可读的报告结构。

三类区段（对应工单措辞）：
  stable    始终按同类露出 —— 可交印稳定实线
  unstable  只在部分方向露出、改类、或被前景遮住 —— 不可交印，附可复画见证方向
  never-line 始终被挡或不入线 —— 不印
另附零宽擦角（只在单个角度相切的点），它们不产生任何可印宽度，但必须显式记录，
防止把“名义角与两端都可见、仅中间极窄角域被遮”的段误交印。
"""

from .geometry import paper
from .events import VISIBLE

STATE_CN = {
    "fold": "折边实线",
    "contour": "轮廓实线",
    "off": "不入线(自遮挡)",
    "hidden": "隐藏(前景遮挡)",
    "grazing": "切线上",
}

CLASS_CN = {
    "stable": "稳定-可交印",
    "unstable": "不稳定-不可交印",
    "never-line": "始终不入线",
}


def _deg(rad):
    import math
    return rad * 180.0 / math.pi


def edge_report(scene, edge, result, lo, hi, theta0):
    segments, pinches, face_thetas, all_theta, u_cuts = result
    body = edge.body
    p0 = body.verts[edge.a]
    p1 = body.verts[edge.b]

    out = {
        "body": body.name,
        "edge": list(edge.key),
        "world_endpoints": [list(p0), list(p1)],
        "face_event_angles_deg": [round(_deg(t), 4) for t in face_thetas],
        "nominal_angle_deg": round(_deg(theta0), 4),
        "segments": [],
        "zero_width_pinches": [
            {"u": round(u, 5), "theta_deg": round(_deg(t), 4), "kind": kind}
            for (u, t, kind) in pinches
        ],
    }

    for seg in segments:
        entry = {
            "u_range": [round(seg.u_lo, 5), round(seg.u_hi, 5)],
            "class": seg.cls,
            "class_cn": CLASS_CN[seg.cls],
            "subtype": getattr(seg, "subtype", None),
            "subtype_cn": {"reclass": "线型改类", "occluded": "前景遮挡"}.get(
                getattr(seg, "subtype", None)),
            "state_bands": [
                {
                    "theta_deg": [round(_deg(a), 4), round(_deg(b), 4)],
                    "state": st,
                    "state_cn": STATE_CN[st],
                    "occluders": [c[0] for c in cov],
                }
                for (a, b, st, cov) in seg.states
            ],
            "witness": None,
            # 名义图回贴：该段在名义角处的纸面坐标与状态，便于与名义图同位置对照
            "nominal": None,
        }

        # 名义图回贴（取段中点）
        um = (seg.u_lo + seg.u_hi) / 2
        nst, ncov = seg.nominal_state(theta0)
        entry["nominal"] = {
            "u": round(um, 5),
            "paper_xy": [round(x, 5) for x in paper(edge.point(um), theta0)],
            "state": nst,
            "state_cn": STATE_CN[nst],
            "occluders": [c[0] for c in ncov],
        }

        if seg.witness:
            w = seg.witness
            wit = {}
            if w["visible"]:
                tm, st, a, b = w["visible"]
                wit["redraw_visible"] = {
                    "theta_deg": round(_deg(tm), 4),
                    "state": st,
                    "state_cn": STATE_CN[st],
                    "band_deg": [round(_deg(a), 4), round(_deg(b), 4)],
                    "paper_xy": [round(x, 5) for x in paper(edge.point(um), tm)],
                }
            if w["hidden"]:
                tm, occs, a, b = w["hidden"]
                wit["redraw_hidden"] = {
                    "theta_deg": round(_deg(tm), 4),
                    "occluders": occs,
                    "band_deg": [round(_deg(a), 4), round(_deg(b), 4)],
                    "paper_xy": [round(x, 5) for x in paper(edge.point(um), tm)],
                }
            if w["off"]:
                tm, a, b = w["off"]
                wit["redraw_off"] = {
                    "theta_deg": round(_deg(tm), 4),
                    "band_deg": [round(_deg(a), 4), round(_deg(b), 4)],
                }
            if w.get("reclass_from"):
                wit["reclass"] = {
                    "from": w["reclass_from"],
                    "from_cn": STATE_CN[w["reclass_from"]],
                    "to": w["reclass_to"],
                    "to_cn": STATE_CN[w["reclass_to"]],
                }
            entry["witness"] = wit
        out["segments"].append(entry)

    return out


def scene_summary(reports):
    counts = {"stable": 0, "unstable": 0, "never-line": 0}
    pinch_count = 0
    for rep in reports:
        for seg in rep["segments"]:
            counts[seg["class"]] += 1
        pinch_count += len(rep["zero_width_pinches"])
    return {"segment_counts": counts, "zero_width_pinch_count": pinch_count}
