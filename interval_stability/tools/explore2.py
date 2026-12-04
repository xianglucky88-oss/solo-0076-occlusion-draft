import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.geometry import edge_state, paper
from stab.scenes import build_scene1, DEG

scene = build_scene1()
main = scene.bodies[0]

for e in main.edges:
    if e.a in (1,) and e.b in (5,):  # 近小挡板的竖边 (1,5)
        target = e
    if e.key == (2, 6):
        wide_target = e

for name, e in (("small-target", target), ("wide-target", wide_target)):
    print("====", name, e.key)
    for u in (0.05, 0.3, 0.5, 0.7, 0.95):
        row = []
        for deg in [x * 0.5 for x in range(4, 45)]:
            th = deg * DEG
            st, cov = edge_state(scene, e, u, th)
            mark = {"fold": "F", "contour": "C", "off": "x",
                    "hidden": "#", "grazing": "~"}[st]
            row.append(mark)
        print(" u=%.2f %s" % (u, "".join(row)))
        # 打印被遮角度窗
        wins = []
        prev = None
        start = None
        for deg in [x * 0.5 for x in range(4, 45)]:
            th = deg * DEG
            st, cov = edge_state(scene, e, u, th)
            if st == "hidden" and start is None:
                start = deg
            if st != "hidden" and start is not None:
                wins.append((start, deg))
                start = None
        if start is not None:
            wins.append((start, 22.0))
        print("       hidden windows:", wins)
