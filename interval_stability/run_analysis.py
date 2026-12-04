"""命令行入口：对两个核对场景跑视角区间稳定性分析。

用法：
  python3 -I run_analysis.py            # 输出文本报告 + JSON 证据到 out/
  python3 -I run_analysis.py --json     # 只输出 JSON
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from stab.scenes import (
    build_scene1,
    build_scene2,
    build_scene3,
    SCENE1_RANGE,
    SCENE1_NOMINAL,
    SCENE2_RANGE,
    SCENE2_NOMINAL,
    SCENE3_RANGE,
    SCENE3_NOMINAL,
    DEG,
)
from stab.events import classify_edge, dense_cross_check
from stab.report import edge_report, scene_summary, STATE_CN, CLASS_CN


from stab.events import classify_edge, dense_cross_check
from stab.report import edge_report, scene_summary, STATE_CN, CLASS_CN
from stab.svg import scene_svg


def analyze(builder, rng, nominal, out_dir):
    scene = builder()
    lo, hi = rng[0] * DEG, rng[1] * DEG
    theta0 = nominal * DEG
    reports = []
    check_failures = []
    edge_results = []
    for body in scene.bodies:
        for edge in body.edges:
            result = classify_edge(scene, edge, lo, hi, theta0)
            edge_results.append((body, edge, result))
            segments, pinches, face_thetas, all_theta, u_cuts = result
            problems = dense_cross_check(
                scene, edge, segments, lo, hi, u_cuts=u_cuts
            )
            if problems:
                check_failures.append({"edge": list(edge.key), "problems": problems})
            reports.append(edge_report(scene, edge, result, lo, hi, theta0))

    svg = scene_svg(scene, [(b, e, r) for (b, e, r) in edge_results], theta0)
    svg_path = os.path.join(out_dir, scene.name + ".svg")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(svg)

    payload = {
        "scene": scene.name,
        "angle_range_deg": list(rng),
        "nominal_angle_deg": nominal,
        "summary": scene_summary(reports),
        "cross_check_failures": check_failures,
        "svg_path": svg_path,
        "edges": reports,
    }
    path = os.path.join(out_dir, scene.name + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return payload


def print_text(payload):
    print("=" * 72)
    print("场景 %s  视角区间 %s°  名义角 %s°" %
          (payload["scene"], payload["angle_range_deg"],
           payload["nominal_angle_deg"]))
    print("分段统计 %s  零宽擦角 %d 处  稠密复核失败 %d" %
          (payload["summary"]["segment_counts"],
           payload["summary"]["zero_width_pinch_count"],
           len(payload["cross_check_failures"])))
    for rep in payload["edges"]:
        unstable = [s for s in rep["segments"] if s["class"] == "unstable"]
        pinches = rep["zero_width_pinches"]
        stable_segs = [s for s in rep["segments"] if s["class"] == "stable"]
        never_segs = [s for s in rep["segments"] if s["class"] == "never-line"]
        if not unstable and not pinches:
            # 折叠纯稳定/纯不入线边为一行
            tags = []
            if stable_segs:
                kinds = sorted({b["state_cn"] for s in stable_segs
                                for b in s["state_bands"]})
                tags.append("稳定可交印(%s)" % "/".join(kinds))
            if never_segs:
                tags.append("全程不入线")
            print("体[%s] 源边 %-7s %s" % (rep["body"], rep["edge"], "；".join(tags)))
            continue
        print("-" * 72)
        print("体[%s] 源边 %s 端点 %s" %
              (rep["body"], rep["edge"], rep["world_endpoints"]))
        if rep["face_event_angles_deg"]:
            print("  面事件角(折边/轮廓/不入线分界) %s°" %
                  rep["face_event_angles_deg"])
        for seg in rep["segments"]:
            if seg["class"] == "never-line":
                print("  段 u∈[%.3f, %.3f] 始终不入线" %
                      (seg["u_range"][0], seg["u_range"][1]))
                continue
            print("  段 u∈[%.3f, %.3f] %s" %
                  (seg["u_range"][0], seg["u_range"][1], seg["class_cn"]))
            for band in seg["state_bands"]:
                print("      θ%s° : %s %s" %
                      (band["theta_deg"], band["state_cn"],
                       ("<- " + ",".join(band["occluders"]))
                       if band["occluders"] else ""))
            nom = seg["nominal"]
            print("      名义回贴 u=%.3f 纸面%s 状态=%s" %
                  (nom["u"], nom["paper_xy"], nom["state_cn"]))
            w = seg["witness"]
            if w:
                if w.get("reclass"):
                    rc = w["reclass"]
                    print("      改类核对: %s -> %s（折边/轮廓/不入线间转换）" %
                          (rc["from_cn"], rc["to_cn"]))
                if w.get("redraw_visible"):
                    rv = w["redraw_visible"]
                    print("      可复画-露出: 转到 %.4f° 得 %s（窗 %s°）纸面%s" %
                          (rv["theta_deg"], rv["state_cn"], rv["band_deg"],
                           rv["paper_xy"]))
                if w.get("redraw_hidden"):
                    rh = w["redraw_hidden"]
                    print("      可复画-被遮: 转到 %.4f° 被 %s 遮住（窗 %s°）纸面%s" %
                          (rh["theta_deg"], ",".join(rh["occluders"]),
                           rh["band_deg"], rh["paper_xy"]))
                if w.get("redraw_off"):
                    ro = w["redraw_off"]
                    print("      可复画-不入线: 转到 %.4f°（窗 %s°）" %
                          (ro["theta_deg"], ro["band_deg"]))
        for p in pinches:
            print("  零宽擦角点 u=%.4f θ=%.4f°（仅该单点角度相切，不具可印宽度）" %
                  (p["u"], p["theta_deg"]))


def main():
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
    os.makedirs(out_dir, exist_ok=True)
    json_only = "--json" in sys.argv
    payloads = [
        analyze(build_scene1, SCENE1_RANGE, SCENE1_NOMINAL, out_dir),
        analyze(build_scene2, SCENE2_RANGE, SCENE2_NOMINAL, out_dir),
        analyze(build_scene3, SCENE3_RANGE, SCENE3_NOMINAL, out_dir),
    ]
    if not json_only:
        for p in payloads:
            print_text(p)
    failed = sum(len(p["cross_check_failures"]) for p in payloads)
    print("=" * 72)
    print("JSON 证据已写入 %s/，稠密交叉核对失败总数 %d" % (out_dir, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
