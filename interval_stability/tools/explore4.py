import sys
import math

sys.path.insert(0, "/workspace/interval_stability")
from stab.geometry import edge_state
from stab.scenes import build_scene2, DEG

scene = build_scene2()
body = scene.bodies[0]
edge = next(e for e in body.edges if e.key == (2, 7))

for u in (0.05, 0.25, 0.5, 0.75, 0.95):
    prev = None
    wins = []
    start = None
    for j in range(1601):
        deg = -8.0 + 16.0 * j / 1600
        st, cov = edge_state(scene, edge, u, deg * DEG)
        if st == "hidden" and start is None:
            start = deg
        if st != "hidden" and start is not None:
            wins.append((round(start, 3), round(deg, 3)))
            start = None
    if start is not None:
        wins.append((round(start, 3), 8.0))
    print("u=%.2f hidden windows(deg): %s" % (u, wins))

# 沿 u 找遮挡刚出现/消失的临界 u（零宽擦角位置）
print()
for deg in (-4, -2, -1, 0, 1, 2, 4, 6):
    inside = []
    for j in range(201):
        u = j / 200
        st, _ = edge_state(scene, edge, u, deg * DEG)
        if st == "hidden":
            inside.append(u)
    if inside:
        print("theta=%+d deg: u in [%.3f, %.3f]" % (deg, min(inside), max(inside)))
    else:
        print("theta=%+d deg: 无遮挡" % deg)
