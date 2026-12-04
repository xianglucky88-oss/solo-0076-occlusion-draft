import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.scenes import build_scene3, SCENE3_RANGE, DEG
from stab.geometry import edge_state

scene = build_scene3()
main, sheet = scene.bodies
edge = next(e for e in main.edges if e.key == (2, 6))
print("sheet normal", tuple(round(x, 4) for x in sheet.normal))
for u in (0.2, 0.5, 0.8):
    marks = []
    for j in range(41):
        deg = SCENE3_RANGE[0] + (SCENE3_RANGE[1] - SCENE3_RANGE[0]) * j / 40
        st, cov = edge_state(scene, edge, u, deg * DEG)
        marks.append({"fold": "F", "contour": "C", "off": "x",
                      "hidden": "#", "grazing": "~"}[st])
    print("u=%.1f %s" % (u, "".join(marks)))
# 精确 θ*=5° 与偏离 0.001°
for deg in (4.999, 5.0, 5.001):
    st, cov = edge_state(scene, edge, 0.5, deg * DEG, exact=True)
    print("theta=%.3f state=%s covers=%s" % (deg, st, [c[0] for c in cov]))
