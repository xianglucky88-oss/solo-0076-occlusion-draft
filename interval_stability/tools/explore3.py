import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.geometry import edge_state, paper
from stab.scenes import build_scene2, SCENE2_RANGE, DEG

scene = build_scene2()
lo, hi = SCENE2_RANGE

for body in scene.bodies:
    print("==", body.name, "edges:", len(body.edges))
    for e in body.edges:
        p0, p1 = e.point(0.0), e.point(1.0)
        if p0[2] == p1[2]:
            kind = "水平"
        else:
            kind = "竖边"
        print(" edge %2d %s %s p0=%s" %
              (e.id, e.key, kind, tuple(round(x, 2) for x in p0)))

print()
body = scene.bodies[0]
for e in body.edges:
    if e.point(0.0)[2] != e.point(1.0)[2]:
        print("-- 竖边", e.id, e.key, e.point(0.0)[:2])
        for u in (0.1, 0.5, 0.9):
            marks = []
            for j in range(33):
                deg = lo + (hi - lo) * j / 32
                st, cov = edge_state(scene, e, u, deg * DEG, exact=True)
                marks.append({"fold": "F", "contour": "C", "off": "x",
                              "hidden": "#", "grazing": "~"}[st])
            print("   u=%.1f %s" % (u, "".join(marks)))
        print("   角度刻度 -8 ... 0 ... +8")
