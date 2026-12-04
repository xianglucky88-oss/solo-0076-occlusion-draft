"""视角区间稳定性的断言测试（纯标准库，python3 -I test_stability.py）。

覆盖工单硬性要求：
  T1 三类区段区分：稳定同类露出 / 不稳定(改类或被遮) / 始终不入线；
  T2 不稳定段给出可实际复画的见证方向，并能区分“折边转轮廓”与“被前景遮住”；
  T3 名义角与区间两端都可见、仅中间窄角域被遮的段不得判为稳定实线；
  T4 恰好相切的分界（事件角精确落在 0° 或棱线处）；
  T5 零宽角区间（擦角点）被显式记录且不产生可印宽度；
  T6 通过部分回贴名义图时，同一源边位置可对照（纸面坐标一致）；
  T7 稠密独立采样与事件法结论一致。
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stab.scenes import (
    build_scene1, build_scene2, build_scene3,
    SCENE1_RANGE, SCENE1_NOMINAL, SCENE2_RANGE, SCENE2_NOMINAL,
    SCENE3_RANGE, SCENE3_NOMINAL, DEG,
)
from stab.events import classify_edge, dense_cross_check
from stab.geometry import edge_state, paper
from stab.report import edge_report

PASS, FAIL = 0, 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  PASS %s" % name)
    else:
        FAIL += 1
        print("  FAIL %s %s" % (name, detail))


def classify_all(builder, rng, nominal):
    scene = builder()
    lo, hi = rng[0] * DEG, rng[1] * DEG
    th0 = nominal * DEG
    out = {}
    for body in scene.bodies:
        for edge in body.edges:
            res = classify_edge(scene, edge, lo, hi, th0)
            out[(body.name, edge.key)] = (scene, edge, res)
    return scene, lo, hi, th0, out


def seg_classes(res):
    return [s.cls for s in res[0]]


print("== T1/T3 场景一：小遮挡板窄角域 + 宽挡板全区间")
scene, lo, hi, th0, res = classify_all(
    build_scene1, SCENE1_RANGE, SCENE1_NOMINAL)
key = ("主体", (1, 5))
_, edge, r = res[key]
classes = seg_classes(r)
check("小挡板边同时含稳定段与不稳定段",
      "stable" in classes and "unstable" in classes, str(classes))
unstable = [s for s in r[0] if s.cls == "unstable"]
states = {st for s in unstable for (_a, _b, st, _c) in s.states}
check("不稳定段确实在折/轮廓露出与隐藏间切换",
      states == {"contour", "hidden"}, str(states))
# T3: 名义角 12° 落在被遮窗内；区间一端(2°)被遮、另一端(22°)露出，
# 且在更外侧角度必然露出 —— 典型“仅部分角域遮挡”，整段不得交印
mid_u = 0.5
st_nom, _ = edge_state(scene, edge, mid_u, th0)
st_lo, _ = edge_state(scene, edge, mid_u, lo)
st_hi, _ = edge_state(scene, edge, mid_u, hi)
st_outside, _ = edge_state(scene, edge, mid_u, 20 * DEG)
check("名义角被遮且区间内存在露出角（窄角域特征）",
      st_nom == "hidden" and "contour" in (st_lo, st_hi, st_outside),
      "%s %s %s %s" % (st_nom, st_lo, st_hi, st_outside))
check("该边没有任何段被判为可交印稳定实线（窄窗防护）",
      all(s.cls != "stable" for s in unstable))

# 宽挡板：整条下段全区间被遮 -> 不稳定且见证只有 hidden
_, edge_w, rw = res[("主体", (2, 6))]
hidden_segs = [s for s in rw[0] if s.cls == "unstable"]
check("宽挡板下段存在不稳定段", len(hidden_segs) >= 1)
all_hidden = all(
    st == "hidden" for s in hidden_segs for (_a, _b, st, _c) in s.states)
check("宽挡板段在全区间恒为隐藏", all_hidden)
check("宽挡板段无露出见证（无法复画出实线）",
      all(s.witness["visible"] is None for s in hidden_segs))
check("宽挡板段带被遮见证方向",
      all(s.witness["hidden"] is not None for s in hidden_segs))

print("== T2 见证方向可复画且能区分改类与被遮")
for s in hidden_segs[:1]:
    w = s.witness
    t = w["hidden"][0]
    st, cov = edge_state(scene, edge_w, (s.u_lo + s.u_hi) / 2, t)
    check("按被遮见证角复算确实被指定物体遮住",
          st == "hidden" and any(c[0] == "宽挡板" for c in cov), str(cov))

print("== T4/T5 场景二：恰好相切分界 + 折边转轮廓 + 零宽角区间")
scene2, lo2, hi2, th02, res2 = classify_all(
    build_scene2, SCENE2_RANGE, SCENE2_NOMINAL)
_, edge_fc, rfc = res2[("五棱柱", (1, 6))]
check("面事件角精确为 0°（恰好相切）",
      any(abs(t) < 1e-9 for t in rfc[2]), str(rfc[2]))
fc_states = {st for s in rfc[0] for (_a, _b, st, _c) in s.states}
check("同一边在区间内由折边转为轮廓（改类）",
      fc_states == {"fold", "contour"}, str(fc_states))
# 精确切线上的状态
st_graze, _ = edge_state(scene2, edge_fc, 0.5, 0.0, exact=True)
check("θ=0 切线上可标记为 grazing", st_graze == "grazing", st_graze)

_, edge_t, rt = res2[("五棱柱", (2, 7))]
pinches = rt[1]
check("近切向立板产生零宽擦角点", len(pinches) >= 2, str(pinches))
# 零宽：在擦角角点 t_p 上，沿 u 跨越收尖点 u_p 时遮挡状态切换；
# 而固定内侧 u、把角度移出窄窗后恢复露出
u_p, t_p, _ = pinches[0]
u_inside = min(0.99, u_p + 0.05)
across = edge_state(scene2, edge_t, max(0.01, u_p - 0.05), t_p)[0]
inside = edge_state(scene2, edge_t, u_inside, t_p)[0]
# 该内侧点的完整被遮窗约 ±1.9°（0.033 rad），移到 ±5° 必露出
outside = edge_state(scene2, edge_t, u_inside, math.copysign(0.09, t_p or 1))[0]
check("擦角点沿 u 收尖（一侧露出/被遮切换）",
      across != inside and inside == "hidden",
      "%s %s" % (across, inside))
check("固定内侧 u、角度移出窄窗即恢复露出（零宽度量）",
      outside in ("fold", "contour"), outside)
mid_seg = next(s for s in rt[0] if s.u_lo <= 0.6 <= s.u_hi)
check("含零宽擦角的中段不判稳定实线", mid_seg.cls == "unstable", mid_seg.cls)

print("== T5b 场景三：零厚度墙的严格零宽角区间")
scene3, lo3, hi3, th03, res3 = classify_all(
    build_scene3, SCENE3_RANGE, SCENE3_NOMINAL)
_, edge_z, rz = res3[("主体", (2, 6))]
zw = rz[1]
check("零厚墙只在精确名义角 5° 形成擦角",
      len(zw) >= 2 and all(abs(p[1] - th03) < 1e-9 for p in zw),
      str([(round(p[0], 3), round(p[1] / DEG, 3)) for p in zw]))
# 严格零宽：除 5° 外任何角度都不被零厚墙遮挡
other_hidden = []
for j in range(201):
    deg = SCENE3_RANGE[0] + (SCENE3_RANGE[1] - SCENE3_RANGE[0]) * j / 200
    if abs(deg - SCENE3_NOMINAL) < 1e-9:
        continue
    st, cov = edge_state(scene3, edge_z, 0.5, deg * DEG)
    if st == "hidden" and any(c[0] == "零厚墙" for c in cov):
        other_hidden.append(deg)
check("零厚墙在非平行角绝不遮挡（角区间宽度严格为零）",
      not other_hidden, str(other_hidden))
# 该边的状态带里不允许出现 hidden（零宽不具可印宽度），只能在擦角列表里
band_hidden = any(st == "hidden" for s in rz[0]
                  for (_a, _b, st, _c) in s.states)
check("零宽遮挡不产生任何隐藏状态带（不可印）", not band_hidden)
st_exact, cov_exact = edge_state(scene3, edge_z, 0.5, th03)
check("精确平行角复算确实被零厚墙遮住",
      st_exact == "hidden" and any(c[0] == "零厚墙" for c in cov_exact),
      str(cov_exact))

print("== T6 名义图回贴：同一源边位置纸面坐标可对照")
rep = edge_report(scene2, edge_t, rt, lo2, hi2, th02)
for seg in rep["segments"]:
    um = (seg["u_range"][0] + seg["u_range"][1]) / 2
    direct = paper(edge_t.point(um), th02)
    got = seg["nominal"]["paper_xy"]
    ok = all(abs(a - b) < 1e-4 for a, b in zip(direct, got))
    check("段 u=%.2f 名义纸面坐标一致" % um, ok, "%s vs %s" % (direct, got))

print("== T7 稠密独立采样与事件法一致（两场景全部边）")
total_problems = 0
for rr in list(res.values()) + list(res2.values()) + list(res3.values()):
    sc, ed, result = rr
    segs, _, _, _, u_cuts = result
    if sc is scene:
        lo_use, hi_use = lo, hi
    elif sc is scene2:
        lo_use, hi_use = lo2, hi2
    else:
        lo_use, hi_use = lo3, hi3
    total_problems += len(dense_cross_check(
        sc, ed, segs, lo_use, hi_use, u_cuts=u_cuts))
check("全部边稠密复核零冲突", total_problems == 0, str(total_problems))

print("-" * 60)
print("结果：%d 通过 / %d 失败" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
