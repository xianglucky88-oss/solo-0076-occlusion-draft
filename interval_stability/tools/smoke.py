import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.scenes import (
    build_scene1, build_scene2,
    SCENE1_RANGE, SCENE1_NOMINAL, SCENE2_RANGE, SCENE2_NOMINAL, DEG,
)
from stab.events import classify_edge, dense_cross_check


def run(builder, rng, nominal, wanted_keys):
    scene = builder()
    lo, hi = rng[0] * DEG, rng[1] * DEG
    th0 = nominal * DEG
    print("########", scene.name, "range", rng, "nominal", nominal)
    for body in scene.bodies:
        for edge in body.edges:
            if edge.key not in wanted_keys:
                continue
            segs, pinches, face_th, occ, u_cuts = classify_edge(scene, edge, lo, hi, th0)
            print("== body=%s edge=%s" % (body.name, edge.key))
            print("   面事件角(度):", [round(t / DEG, 4) for t in face_th])
            print("   遮挡事件数:", len(occ), "零宽擦角:",
                  [(round(u, 4), round(t / DEG, 4), n) for u, t, n in pinches])
            for s in segs:
                kinds = sorted({st for (_a, _b, st, _c) in s.states})
                print("   段 u=[%.3f, %.3f] 类=%s 状态=%s" %
                      (s.u_lo, s.u_hi, s.cls, kinds))
                if s.witness:
                    w = s.witness
                    if w["visible"]:
                        print("      见证-露出 theta=%.3f度 状态=%s 窗=[%.2f,%.2f]" %
                              (w["visible"][0] / DEG, w["visible"][1],
                               w["visible"][2] / DEG, w["visible"][3] / DEG))
                    if w["hidden"]:
                        print("      见证-被遮 theta=%.3f度 遮盖体=%s 窗=[%.2f,%.2f]" %
                              (w["hidden"][0] / DEG, w["hidden"][1],
                               w["hidden"][2] / DEG, w["hidden"][3] / DEG))
            problems = dense_cross_check(scene, edge, segs, lo, hi, u_cuts=u_cuts)
            print("   稠密复核问题数:", len(problems), problems[:3])


run(build_scene1, SCENE1_RANGE, SCENE1_NOMINAL, {(1, 5), (2, 6)})
run(build_scene2, SCENE2_RANGE, SCENE2_NOMINAL, {(1, 6), (2, 7), (0, 5), (3, 8)})
